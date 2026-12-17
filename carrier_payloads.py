"""Import each phone's original carrier files from its exact Apple firmware.

Host-only operations. No device service, restore, backup, or installation.
macOS uses a read-only APFS mount; Windows/Linux use a pinned native APFS reader.
"""
from functools import lru_cache
import hashlib
import hmac
import io
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import shutil
import subprocess
import tarfile
import tempfile
import urllib.parse
import urllib.request

from carrier_signature_audit import read_package, _check_signatures
import carrier_store as store
from carrier_paths import data_root
from carrier_https import https_context

NAMES = {"mvno": "TMobile_MVNO_US", "wholesale": "TMobile_Wholesale_US"}
IPSW_VERSION = "3.1.741"
IPSW_DIGESTS = {
    "arm64": "546af036b81c957ac7ddc71098ef65d2a8efebb70c81cce65bac4b9499091e8a",
    "x86_64": "6f46730c3924ccce1dd5300d45ca5e24cb69651ee17c53290302510f23f29975",
}
IPSW_BINARY_DIGESTS = {
    "arm64": "c3ae23e24c817c2b4a24e9b908ec2be6f5cd544d91986f4f77ea23c3aaa0d9fc",
    "x86_64": "8275526c9e923778ca4cb0ed6f56f9c7a5faa3993557d6841b9352935742838c",
}
BUNDLED_SHA256 = "ba0084366c00c03f919154b17cc2d334418dcb12f2dc00f6c112f1792fb6f596"


def ensure(ok, text):
    if not ok:
        raise ValueError(text)


def version_tuple(value):
    ensure(isinstance(value, str) and re.fullmatch(r'[0-9]+(?:\.[0-9]+){0,3}', value),
           'Unknown carrier version format; cannot establish a safe upgrade order.')
    parts = tuple(int(v) for v in value.split('.'))
    return parts + (0,) * (4 - len(parts))


def identity(state):
    ensure(all(isinstance(getattr(state, name, None), str) for name in
               ('product', 'hardware', 'version', 'build')), 'Device identity fields must be strings.')
    ensure(re.fullmatch(r"iPhone[0-9]+,[0-9]+", state.product), "An iPhone product identifier is required.")
    ensure(re.fullmatch(r"[A-Za-z0-9]{3,24}", state.hardware), "Missing or invalid hardware identifier.")
    ensure(re.fullmatch(r"[0-9]+(?:\.[0-9]+){0,3}", state.version), "Unrecognized iOS version.")
    ensure(int(state.version.split('.')[0]) >= 27, "This app requires iOS 27 or later.")
    ensure(re.fullmatch(r"[A-Za-z0-9]{4,24}", state.build), "Missing or invalid build identifier.")
    return {"product": state.product, "hardware": state.hardware.lower(),
            "version": state.version, "build": state.build}


def cache_path(root, state=None):
    if state is not None:
        identity(state)
    return data_root(root) / '.carrier-cache' / 'verified-payloads.zip'


def load_bundled(root):
    path = Path(root) / 'bundled.carrierpack'
    ensure(path.is_file() and not path.is_symlink(), 'The included bundle pack is missing.')
    ensure(path.stat().st_size <= store.MAX_CACHE_BYTES, 'The included bundle pack is too large.')
    data = path.read_bytes()
    ensure(store.digest(data) == BUNDLED_SHA256, 'The included bundle pack changed.')
    return store.decode(data, portable=True)


def locate(root, state, *, for_update=False):
    key = store.entry_key(identity(state))
    cached = cache_path(root)
    candidates = []
    if cached.exists():
        content = store.read(cached)
        if key in content[0]:
            candidates.append(('cached', content, key))
    if (Path(root) / 'bundled.carrierpack').exists():
        content = load_bundled(root)
        if key in content[0]:
            candidates.append(('included', content, key))
    if len(candidates) == 2:
        versions = []
        for _, (entries, objects), _ in candidates:
            validate_entry(state, entries[key], objects, root=root)
            versions.append({target: version_tuple(entries[key]['bundles'][target]['version']) for target in NAMES})
        # An app update can ship a newer pair than the local cache. Prefer a
        # complete pair that does not regress either target; never mix editions
        # or let an older cache silently shadow a newer included pair.
        if all(versions[0][t] >= versions[1][t] for t in NAMES):
            return candidates[0]
        if all(versions[1][t] >= versions[0][t] for t in NAMES):
            return candidates[1]
        if for_update:
            # Only an import may use this manifest to resolve the conflict.
            # save_payload rechecks BOTH pairs before committing its result.
            return candidates[0]
        raise ValueError('Included and cached carrier pairs each contain a newer target. '
                         'Import a current signed pair for both targets before switching; no files changed.')
    if candidates:
        return candidates[0]
    raise MissingPayload('No verified payload for this exact model/board/iOS/build. Run setup-device with this CLI.')


class MissingPayload(ValueError):
    pass


@lru_cache(maxsize=1)
def _portable_seeds():
    """Use only the checksum-pinned archive shipped alongside this code.

    Bind every byte of each included pair. Production takes precedence
    and every signature group is still checked at each use.
    """
    entries, objects = load_bundled(Path(__file__).resolve().parent)
    return frozenset(_binding(key, entry['manifest'], _entry_files(entry, objects))
                     for key, entry in entries.items())


def _entry_files(entry, objects):
    return {t: {n: objects[sha] for n, sha in entry['bundles'][t]['files'].items()} for t in NAMES}


def pair_digest(bundles):
    """Bind both targets, every relative path, signature and original file byte."""
    inventory = {target: {name: store.digest(data) for name, data in files.items()}
                 for target, files in bundles.items()}
    return store.digest(json.dumps(inventory, sort_keys=True, separators=(',', ':')).encode())


def _binding(device_hash, manifest_hash, bundles):
    """Hash three fixed-length SHA-256 hex strings."""
    return store.digest((device_hash + manifest_hash + pair_digest(bundles)).encode())


def firmware_binding(state, raw, bundles):
    return _binding(store.entry_key(identity(state)), store.digest(raw), bundles)


class SignatureError(ValueError):
    """A well-formed carrier group did not verify with the selected key."""


class UnverifiedCache(ValueError):
    """Local proof is missing or does not authenticate the original files."""


def _local_proof(root, binding, *, create=False):
    # The random key never leaves the host's private state directory. The
    # receipt is useful only here, even if an exported pack is copied.
    path = cache_path(root).parent / 'firmware.key'
    if create and not path.exists():
        with store.lock(path):
            if not path.exists():
                store.atomic_write(path, os.urandom(32))
    if not path.exists():
        return None
    ensure(not path.is_symlink() and path.is_file() and path.stat().st_size == 32,
           'Invalid local firmware verification key.')
    return hmac.digest(path.read_bytes(), binding.encode(), 'sha256').hex()


def validate_pair(state, manifest_bytes, bundles, *, root=None, proof=None):
    # Try the production key for the whole pair, even on a developer build.
    # A failed group never inherits a signer from another group or target.
    try:
        return {t: validate_files(t, bundles[t]) for t in NAMES}
    except SignatureError:
        if state is None or manifest_bytes is None:
            raise
        binding = firmware_binding(state, manifest_bytes, bundles)
        if binding not in _portable_seeds():
            if root is None or proof is None:
                raise
            expected = _local_proof(root, binding)
            if not (expected and isinstance(proof, str) and store.HEX.fullmatch(proof)
                    and hmac.compare_digest(proof, expected)):
                raise UnverifiedCache('Beta files do not match a verified download on this computer. '
                                      'Run setup-device --refresh without a pack to verify the Apple firmware.')
        return {t: _validate_files(t, bundles[t], development=True) for t in NAMES}


def validate_files(target, files):
    """Standalone carrier updates always require production signatures."""
    return _validate_files(target, files, development=False)


def _validate_files(target, files, *, development):
    ensure(target in NAMES, 'Unknown carrier target.')
    ensure(isinstance(files, dict) and 'Info.plist' in files, 'Missing carrier Info.plist.')
    info = plistlib.loads(files['Info.plist'])
    ensure(isinstance(info, dict), 'Unsupported carrier Info.plist format.')
    ensure(info.get('CFBundleIdentifier') == 'com.apple.' + NAMES[target], "Wrong carrier bundle identity.")
    ensure(info.get('CFBundleDeviceFamily') == 'iPhone', "The bundle is not for iPhone.")
    version_tuple(info.get('CFBundleVersion'))
    signatures = _check_signatures(files, development=development)
    failed = sum(not g['signature_valid'] for g in signatures.values())
    if failed:
        raise SignatureError(
            f"An Apple carrier signature failed verification for {NAMES[target]} "
            f"({failed}/{len(signatures)} groups). "
            "The bundle may be changed or use an unsupported signing key (including a beta key). "
            "An independently verified Apple key is required; do not bypass this check.")
    return info, signatures


def validate_entry(state, entry, objects, *, root=None):
    ensure(entry['device'] == identity(state), 'Payload identity does not match this phone.')
    manifest_bytes = objects[entry['manifest']]
    image = validate_manifest(plistlib.loads(manifest_bytes), state)
    ensure(entry['filesystem_image'] == image, 'Payload filesystem image mismatch.')
    bundles = _entry_files(entry, objects)
    verified = validate_pair(state, manifest_bytes, bundles, root=root, proof=entry.get('firmware_proof'))
    _check_compatibility(state, verified)
    for target in NAMES:
        metadata = entry['bundles'][target]
        info, groups = verified[target]
        ensure(metadata['version'] == info['CFBundleVersion'] and metadata['signature_groups'] == sorted(groups),
               'Bundle metadata does not match its signed files.')
    return manifest_bytes, bundles


def _check_compatibility(state, verified):
    board = state.hardware.lower().removesuffix('ap')
    for info, groups in verified.values():
        overrides = set(groups) - {'common'}
        ensure(not overrides or any(board in group.lower().split('_') for group in overrides),
               'Signed override groups do not include this hardware board.')
        if 'MinimumOSVersion' in info:
            ensure(version_tuple(state.version) >= version_tuple(info['MinimumOSVersion']),
                   'Carrier update requires a newer iOS version.')


def read_cached(root, state, target):
    _, (entries, objects), key = locate(root, state)
    _, bundles = validate_entry(state, entries[key], objects, root=root)
    return bundles[target]


def update_status(root, state):
    """Compare verified local files with one reported line; no online freshness claim."""
    source, (entries, objects), key = locate(root, state)
    entry = entries[key]
    validate_entry(state, entry, objects, root=root)
    line = getattr(state, 'line', None)
    active = str(line.get('CFBundleVersion', '')) if line else ''
    current = str(line.get('CFBundleIdentifier', '')) if line else ''
    try:
        active_order = version_tuple(active)
    except ValueError:
        active_order = None
    targets = {}
    for target, name in NAMES.items():
        available = entry['bundles'][target]['version']
        order = version_tuple(available)
        if line is None:
            action = 'select_one_line'
        elif current not in {'com.apple.' + n for n in NAMES.values()}:
            action = 'unsupported_line'
        elif active_order is None:
            action = 'unknown_active_version'
        elif order < active_order:
            action = 'newer_signed_pair_required'
        elif current != 'com.apple.' + name:
            action = 'switch_available'
        elif order > active_order:
            action = 'refresh_available'
        else:
            action = 'matches_prepared_version'
        targets[target] = {'prepared_version': available, 'action': action}
    return {'source': source, 'origin': entry.get('origin', 'firmware'),
            'active_version': active or None, 'targets': targets,
            'online_update_check': False,
            'latest_available_version': None}


def export_pack(root, state, output):
    _, content, key = locate(root, state)
    validate_entry(state, content[0][key], content[1], root=root)
    return store.export_entry(content, key, output)


def import_pack(root, state, path):
    entries, objects = store.read(path, portable=True)
    key = store.entry_key(identity(state))
    ensure(key in entries, 'The bundle pack has no entry for this exact model/board/iOS/build.')
    manifest_bytes, bundles = validate_entry(state, entries[key], objects, root=root)
    return save_payload(root, state, manifest_bytes, entries[key]['source_url'], bundles,
                        origin=entries[key].get('origin', 'firmware'), proof=entries[key].get('firmware_proof'))


INSTALL_VARIANTS = frozenset({
    'Customer Erase Install (IPSW)', 'Customer Upgrade Install (IPSW)',
    'Developer Erase Install (IPSW)', 'Developer Upgrade Install (IPSW)',
})


def validate_manifest(manifest, state):
    expected = identity(state)
    ensure(isinstance(manifest, dict), 'Unsupported BuildManifest: expected a dictionary.')
    ensure(manifest.get('ProductVersion') == expected['version']
           and manifest.get('ProductBuildVersion') == expected['build'], "Firmware does not match the phone's exact iOS version/build.")
    products = manifest.get('SupportedProductTypes')
    ensure(isinstance(products, list) and all(isinstance(v, str) for v in products),
           'Unsupported BuildManifest product list.')
    ensure(expected['product'] in products, "Firmware is for a different iPhone model.")
    identities = manifest.get('BuildIdentities')
    ensure(isinstance(identities, list) and all(isinstance(v, dict) for v in identities),
           'Unsupported BuildManifest identity list.')
    paths = set()
    for candidate in identities:
        info = candidate.get('Info')
        ensure(isinstance(info, dict) and isinstance(info.get('DeviceClass'), str),
               'Unsupported BuildManifest hardware identity.')
        if (info['DeviceClass'].lower() != expected['hardware']
                or candidate.get('Ap,ProductType', expected['product']) != expected['product']):
            continue
        if info.get('Variant') not in INSTALL_VARIANTS:
            continue
        component = candidate.get('Manifest')
        for part in ('OS', 'Info'):
            ensure(isinstance(component, dict), 'Unsupported BuildManifest filesystem component.')
            component = component.get(part)
        ensure(isinstance(component, dict) and isinstance(component.get('Path'), str),
               'Unsupported BuildManifest filesystem path.')
        paths.add(component['Path'])
    ensure(len(paths) == 1 and '' not in paths,
           'Cannot identify exactly one supported Customer or Developer IPSW filesystem image for this hardware. '
           'A changed firmware format requires an app update.')
    name = next(iter(paths))
    ensure(re.fullmatch(r'[A-Za-z0-9_-]+\.dmg(?:\.aea)?', name), "Unexpected filesystem image path.")
    return name


def save_payload(root, state, manifest_bytes, source, bundles, origin='firmware', *, proof=None):
    """Validate the full pair, deduplicate bytes, and atomically bound the cache."""
    manifest = plistlib.loads(manifest_bytes)
    image = validate_manifest(manifest, state)
    record = {'device': identity(state), 'source_url': source, 'filesystem_image': image, 'origin': origin,
              'manifest': store.digest(manifest_bytes), 'sequence': 0, 'bundles': {}}
    objects = {record['manifest']: manifest_bytes}
    verified = validate_pair(state, manifest_bytes, bundles, root=root, proof=proof)
    if proof is not None:
        binding = firmware_binding(state, manifest_bytes, bundles)
        if binding not in _portable_seeds() and proof == _local_proof(root, binding):
            record['firmware_proof'] = proof
    for target in NAMES:
        files = bundles[target]
        info, signatures = verified[target]
        record['bundles'][target] = {'version': info['CFBundleVersion'], 'signature_groups': sorted(signatures),
                                     'files': {name: store.digest(data) for name, data in sorted(files.items())}}
        objects.update({store.digest(data): data for data in files.values()})
    validate_entry(state, record, objects, root=root)

    def prevent_downgrade(previous, previous_objects):
        # Compare versions in signed Info.plist, never unvalidated index labels.
        try:
            validate_entry(state, previous, previous_objects, root=root)
        except UnverifiedCache:
            # A fresh download can restore missing local trust only for
            # byte-identical files. Never discard an unverifiable version.
            if proof is None:
                raise
            validate_entry(state, dict(previous, firmware_proof=proof), previous_objects, root=root)
        for target in NAMES:
            ensure(version_tuple(record['bundles'][target]['version']) >=
                   version_tuple(previous['bundles'][target]['version']),
                   'Refusing to downgrade the prepared ' + target + ' bundle. '
                   'Keep the newer signed carrier update pair; existing cache preserved.')

    included = Path(root) / 'bundled.carrierpack'
    if included.exists():
        included_entries, included_objects = load_bundled(root)
        key = store.entry_key(identity(state))
        if key in included_entries:
            prevent_downgrade(included_entries[key], included_objects)
    destination = cache_path(root)
    stats = store.put(destination, record, objects, validate_existing=prevent_downgrade)
    if stats['evicted_entries']:
        print('Cache limit: removed ' + str(stats['evicted_entries']) + ' older prepared entries.', flush=True)
    return destination


def import_carrier_updates(root, state, mvno, wholesale):
    """Accept an original signed update pair for already prepared exact firmware."""
    _, (entries, objects), key = locate(root, state, for_update=True)
    entry = entries[key]
    manifest_bytes, previous = validate_entry(state, entry, objects, root=root)
    bundles = {target: read_package(path)[1] for target, path in
               (('mvno', mvno), ('wholesale', wholesale))}
    active_version = str((state.line or {}).get('CFBundleVersion', ''))
    for target, files in bundles.items():
        info, _ = validate_files(target, files)
        floor = max(version_tuple(active_version),
                    version_tuple(plistlib.loads(previous[target]['Info.plist'])['CFBundleVersion']))
        ensure(version_tuple(info['CFBundleVersion']) >= floor,
               'Carrier update pair would downgrade an active or cached bundle.')
        if 'MinimumOSVersion' in info:
            ensure(version_tuple(state.version) >= version_tuple(info['MinimumOSVersion']),
                   'Carrier update requires a newer iOS version.')
    return save_payload(root, state, manifest_bytes, entry['source_url'], bundles,
                        origin='imported Apple-signed carrier update pair')


def apple_url(url):
    p = urllib.parse.urlsplit(url)
    ensure(p.scheme == 'https' and p.hostname is not None and not p.username and not p.password
           and (p.hostname == 'apple.com' or p.hostname.endswith('.apple.com')
                or p.hostname == 'cdn-apple.com' or p.hostname.endswith('.cdn-apple.com'))
           and p.port in (None, 443) and p.path.endswith('.ipsw') and not p.fragment,
           "Firmware URL must be an HTTPS Apple-hosted IPSW.")
    return url


def get_bytes(url, limit):
    request = urllib.request.Request(url, headers={'User-Agent': 'LightSpeedSwap/0.7.6 (local firmware importer)'})
    with urllib.request.urlopen(request, timeout=45, context=https_context()) as response:
        data = response.read(limit + 1)
    ensure(len(data) <= limit, "Download exceeded the expected size.")
    return data


def appledb_urls(result, ident):
    """Read discovery metadata only; the Apple manifest/signatures remain authoritative."""
    ensure(isinstance(result, dict), 'Unsupported AppleDB build record.')
    version = result.get('version')
    # AppleDB uses display labels (e.g. "27.3 beta"), unlike lockdown's "27.3".
    # Only known channel suffixes may be removed; never match a version prefix.
    match = re.fullmatch(r'([0-9]+(?:\.[0-9]+){0,3})(?: (?:beta|RC)(?: [0-9]+)?)?',
                         version) if isinstance(version, str) else None
    ensure(result.get('osStr') == 'iOS' and result.get('build') == ident['build']
           and match is not None and match.group(1) == ident['version'],
           'AppleDB record does not match the exact iOS version/build.')
    sources = result.get('sources')
    ensure(isinstance(sources, list), 'Unsupported AppleDB sources.')
    urls = set()
    for source in sources:
        ensure(isinstance(source, dict), 'Unsupported AppleDB source.')
        if source.get('type') != 'ipsw':
            continue
        devices = source.get('deviceMap')
        ensure(isinstance(devices, list) and all(isinstance(v, str) for v in devices),
               'Unsupported AppleDB device list.')
        if ident['product'] not in devices:
            continue
        boards = source.get('boardMap')
        if boards is not None:
            ensure(isinstance(boards, list) and all(isinstance(v, str) for v in boards),
                   'Unsupported AppleDB board list.')
            if ident['hardware'] not in {v.lower() for v in boards}:
                continue
        links = source.get('links')
        ensure(isinstance(links, list), 'Unsupported AppleDB links.')
        for link in links:
            ensure(isinstance(link, dict), 'Unsupported AppleDB link.')
            if link.get('active') is True:
                ensure(isinstance(link.get('url'), str), 'Unsupported AppleDB download URL.')
                # The published API adds HTTP mirrors alongside HTTPS originals.
                # Ignore them; do not rewrite or fetch an insecure mirror URL.
                if urllib.parse.urlsplit(link['url']).scheme == 'http':
                    continue
                urls.add(apple_url(link['url']))
    return urls


def firmware_url(state):
    ident = identity(state)
    recovery = (f"No unique exact-build IPSW for {ident['product']} / iOS {ident['version']} / "
                f"{ident['build']}. Supply --firmware-url with the official Apple IPSW URL "
                "for this exact model/build. Firmware lookup does not establish beta signing support.")
    # Public model/build only. Never includes UDID, SIM identifiers or GID1.
    try:
        result = json.loads(get_bytes('https://api.ipsw.me/v4/device/' + ident['product'] + '?type=ipsw',
                                      16 * 1024 * 1024))
        ensure(isinstance(result, dict) and isinstance(result.get('firmwares'), list),
               'Unsupported IPSW.me firmware index.')
        ensure(result.get('identifier', ident['product']) == ident['product'],
               'IPSW.me returned a different device.')
        urls = set()
        for item in result['firmwares']:
            ensure(isinstance(item, dict), 'Unsupported IPSW.me firmware record.')
            if item.get('buildid') == ident['build'] and item.get('version') == ident['version']:
                ensure(isinstance(item.get('url'), str), 'Unsupported IPSW.me download URL.')
                urls.add(apple_url(item['url']))
    except (OSError, ValueError) as error:
        # Index outages and missing beta metadata must not require a manual URL.
        primary_problem = 'IPSW.me lookup failed: ' + str(error)
        urls = set()
    else:
        primary_problem = 'IPSW.me has no exact-build entry.'
    ensure(len(urls) <= 1, 'IPSW.me returned multiple exact-build images. ' + recovery)
    if urls:
        return next(iter(urls))
    try:
        result = json.loads(get_bytes('https://api.appledb.dev/ios/iOS;' + ident['build'] + '.json',
                                      4 * 1024 * 1024))
        urls = appledb_urls(result, ident)
    except (OSError, ValueError) as error:
        raise ValueError(recovery + ' ' + primary_problem + ' AppleDB lookup failed: ' + str(error)) from error
    ensure(len(urls) == 1, recovery + ' ' + primary_problem +
           f' AppleDB returned {len(urls)} matching active IPSW URLs.')
    return next(iter(urls))


def ensure_ipsw(root):
    if platform.system() in {'Windows', 'Linux'}:
        from carrier_native import prepare_tool
        return prepare_tool(root, get_bytes, 'ipsw')
    ensure(platform.system() == 'Darwin', "Automatic firmware import requires macOS, Windows, or Linux.")
    arch = platform.machine()
    ensure(arch in IPSW_DIGESTS, "Unsupported Mac architecture.")
    folder = data_root(root) / '.carrier-tools' / (IPSW_VERSION + '-' + arch)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    binary = folder / 'ipsw'
    ensure(not binary.is_symlink(), 'Refusing a symlink at the firmware reader path.')
    if binary.exists():
        ensure(binary.stat().st_size < 200 * 1024 * 1024
               and store.digest(binary.read_bytes()) == IPSW_BINARY_DIGESTS[arch],
               'Cached firmware reader checksum mismatch.')
        return binary
    print('Downloading the pinned firmware reader (about 30 MB)...', flush=True)
    url = 'https://github.com/blacktop/ipsw/releases/download/v' + IPSW_VERSION + '/ipsw_' + IPSW_VERSION + '_macOS_' + arch + '.tar.gz'
    data = get_bytes(url, 64 * 1024 * 1024)
    ensure(store.digest(data) == IPSW_DIGESTS[arch], 'Firmware reader archive checksum mismatch.')
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as tar:
        members = [v for v in tar.getmembers() if Path(v.name).name == 'ipsw']
        ensure(len(members) == 1 and members[0].isfile() and members[0].size < 200 * 1024 * 1024,
               'Unexpected firmware reader archive.')
        with tar.extractfile(members[0]) as source:
            executable = source.read()
        ensure(store.digest(executable) == IPSW_BINARY_DIGESTS[arch], 'Firmware reader executable checksum mismatch.')
        store.atomic_write(binary, executable)
        binary.chmod(0o700)
    # The archive existed only in memory; retain just the verified executable.
    return binary


def ensure_firmware_tools(root):
    tool = ensure_ipsw(root)
    if platform.system() != 'Darwin':
        from carrier_native import prepare_tool
        prepare_tool(root, get_bytes, '7zip')
    return tool


def command(args, timeout=2700, capture=False):
    try:
        result = subprocess.run([str(v) for v in args], check=True, timeout=timeout,
                                stdout=subprocess.PIPE if capture else None)
        return result.stdout if capture else None
    except subprocess.TimeoutExpired as exc:
        raise ValueError('Firmware preparation timed out. The phone was not changed.') from exc


def find_one(work, filename):
    matches = list(Path(work).rglob(filename))
    ensure(len(matches) == 1, 'Firmware extraction did not produce exactly one ' + filename)
    return matches[0]


def extract_macos(image, work):
    mount = Path(work) / 'mount'
    mount.mkdir()
    # No installer is run: this is only a read-only mount of a downloaded image.
    marker = Path(work) / 'mount-state-uncertain.txt'
    marker.write_text('Preserve the backing image until a successful detach.\n')
    command(['/usr/bin/hdiutil', 'attach', '-readonly', '-nobrowse', '-plist', '-mountpoint', mount, image],
            timeout=120, capture=True)
    try:
        base = mount / 'System/Library/Carrier Bundles/iPhone'
        return {target: read_package(base / (name + '.bundle'))[1] for target, name in NAMES.items()}
    finally:
        # Do not force a detach or delete a possibly still mounted image.
        command(['/usr/bin/hdiutil', 'detach', mount], timeout=60, capture=True)
        marker.unlink()


def _read_image(image, work, root):
    if platform.system() == 'Darwin':
        return extract_macos(image, work)
    from carrier_native import extract, prepare_tool
    return extract(image, work, prepare_tool(root, get_bytes, '7zip'), NAMES)


def extract_files(image, work, root, *, state=None, manifest_bytes=None):
    """Portable pack builder. No local enrollment from an arbitrary image."""
    bundles = _read_image(image, work, root)
    validate_pair(state, manifest_bytes, bundles)
    return bundles


def developer_os_digest(manifest, state):
    """Require an explicit developer OS for this exact product and board."""
    image = validate_manifest(manifest, state)
    matches = []
    for row in manifest['BuildIdentities']:
        info = row['Info']
        if (info['DeviceClass'].lower() != state.hardware.lower()
                or row.get('Ap,ProductType', state.product) != state.product
                or info.get('Variant') not in INSTALL_VARIANTS):
            continue
        component = row['Manifest']['OS']
        contents = info.get('VariantContents')
        if ('Ap,ProductType' not in row or not info['Variant'].startswith('Developer ')
                or info.get('BuildNumber') != state.build
                or not isinstance(contents, dict) or contents.get('OS') != 'Development'
                or component.get('Trusted') is not True or component['Info']['Path'] != image):
            return None
        if component['Info'].get('HashMethod') != 'sha2-384':
            return None
        matches.append(component.get('Digest'))
    if matches and all(isinstance(d, bytes) and len(d) == 48 and d == matches[0] for d in matches):
        return matches[0]
    return None


def _verify_os_image(image, expected):
    # Apple's Digest covers the decrypted DMG. Check the complete file,
    # including any bytes recovered from a local download checkpoint.
    actual = hashlib.sha384()
    with image.open('rb') as source:
        for chunk in iter(lambda: source.read(4 * 1024**2), b''):
            actual.update(chunk)
    ensure(hmac.compare_digest(actual.digest(), expected),
           'Decrypted firmware SHA-384 does not match the Apple manifest. No carrier files cached.')


def describe_prepared(root, state):
    report = update_status(root, state)
    versions = ', '.join(t + ' ' + v['prepared_version'] for t, v in report['targets'].items())
    print('Verified exact-build payloads: ' + versions + '. No phone write.', flush=True)
    if any(v['action'] == 'newer_signed_pair_required' for v in report['targets'].values()):
        print('The active carrier version is newer. Import a current Apple-signed pair with '
              'update-carriers before switching to an older prepared target.', flush=True)
    print('Run status to compare the prepared and active versions. Local files do not establish '
          'the latest carrier update available from Apple.', flush=True)
    return report


def setup_device(root, state, url=None, bundle_pack=None, refresh=False):
    identity(state)
    ensure(not (bundle_pack is not None and (refresh or url is not None)),
           'Choose a bundle pack or a firmware refresh, not both.')
    if bundle_pack is not None:
        destination = import_pack(root, state, bundle_pack)
        print('Verified and imported the small bundle pack. No firmware download or phone write.', flush=True)
        describe_prepared(root, state)
        return destination
    # An explicit URL is also a request to fetch that firmware, even with a cache.
    if not refresh and url is None:
        try:
            prepared = describe_prepared(root, state)
        except MissingPayload:
            pass
        else:
            return cache_path(root) if prepared['source'] == 'cached' else Path(root) / 'bundled.carrierpack'
    url = apple_url(url or firmware_url(state))
    tool = ensure_firmware_tools(root)
    parent = data_root(root) / '.carrier-cache'
    parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    work = Path(tempfile.mkdtemp(prefix='.firmware-', dir=parent))
    print('Preparing original files for ' + state.product + ' / iOS ' + state.version + ' / ' + state.build, flush=True)
    print('One-time firmware download: several GB. No backup, restore or phone write. Later switches use the small cached bundles.', flush=True)
    try:
        from carrier_remote import RemoteFirmware
        with RemoteFirmware(url) as archive:
            manifest_bytes = archive.manifest()
            manifest = plistlib.loads(manifest_bytes)
            image_name = validate_manifest(manifest, state)
            image = work / image_name
            archive.download_image(image_name, image, resume_dir=parent)
        if image.suffix == '.aea':
            command([tool, 'fw', 'aea', image, '--output', image.parent])
            image = image.with_suffix('')
            ensure(image.is_file(), 'Decrypted firmware image was not produced.')
            image.with_suffix(image.suffix + '.aea').unlink()
        expected = developer_os_digest(manifest, state)
        if expected is not None:
            print('Verifying the decrypted Apple firmware image...', flush=True)
            _verify_os_image(image, expected)
        bundles = _read_image(image, work, root)
        proof = None
        try:
            validate_pair(state, manifest_bytes, bundles)
        except SignatureError:
            # This is the only enrollment path: a fresh Apple HTTPS restore
            # image, after exact manifest selection and successful extraction.
            # No imported files, archive metadata or caller-provided keys.
            binding = firmware_binding(state, manifest_bytes, bundles)
            if binding in _portable_seeds() or expected is None:
                raise
            verified = {t: _validate_files(t, bundles[t], development=True) for t in NAMES}
            _check_compatibility(state, verified)
            proof = _local_proof(root, binding, create=True)
            print('Verified both beta bundles against the Apple development key. '
                  'This computer can reuse the verified files offline.', flush=True)
        destination = save_payload(root, state, manifest_bytes, url, bundles, proof=proof)
        describe_prepared(root, state)
        return destination
    finally:
        # A failed detach can leave the mount live; preserve its backing image.
        if not os.path.ismount(work / 'mount') and not (work / 'mount-state-uncertain.txt').exists():
            shutil.rmtree(work)
        else:
            print('Firmware mount cleanup is unconfirmed. Working files retained at ' + str(work), flush=True)
