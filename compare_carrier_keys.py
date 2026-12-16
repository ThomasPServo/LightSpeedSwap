"""Compare named carrier verification keys in Apple SystemOS, never in a bundle.

Diagnostic only. Uses the pinned ipsw helper and exact Apple HTTPS firmware.
No changes to trust policy. Does not run any code from a mounted image.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import carrier_remote
import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace

from cryptography.hazmat.primitives.asymmetric import ec

import carrier_payloads as payloads
from carrier_remote import RemoteFirmware
from carrier_signature_audit import APPLE_PRODUCTION_P384
from diagnose_24d5036h import REQUEST


REFERENCE = dict(product='iPhone19,3', hardware='V64AP', version='27.2', build='24B119',
                 firmware_url='https://updates.cdn-apple.com/2026FallFCS/fdde63b6-6de4-4199-a5d4-7ba4e46b758e/iPhone19,2,iPhone19,3,iPhone19,7_27.2_24B119_Restore.ipsw')
REFERENCE_MANIFEST = '0334b9eaa90fc2486186b7c2c329d62bebdb6a9d398f62837fc719fe4f576631'
LIBRARY = '/usr/lib/CarrierBundleUtilities.dylib'
SYMBOLS = {'production': '__ZN10PublicKeys35pkcs1_sha2_384_production_publickeyE',
           'development': '__ZN10PublicKeys36pkcs1_sha2_384_development_publickeyE'}


def get_keys(tool, cache, work):
    lookup = work / 'public-keys.json'
    lookup.write_text(json.dumps([{'pattern': '^' + name + '$', 'image': LIBRARY}
                                  for name in SYMBOLS.values()]))
    query = [tool, 'dyld', 'symaddr', cache]
    try:
        results = json.loads(subprocess.check_output(query + ['--in', lookup], timeout=180)) or []
    except subprocess.CalledProcessError:
        results = []
    points = {}
    for label, name in SYMBOLS.items():
        addresses = {item['address'] for item in results
                     if item.get('name') == name and item.get('address')}
        if not addresses:
            # Some SystemOS caches omit the local symbol file. Look up just
            # the public export by its full name in the same library.
            line = subprocess.check_output(query + [name, '--image', LIBRARY, '--no-color'],
                                           text=True, timeout=180)
            print(line.strip())
            addresses = {int(x, 16) for row in line.splitlines() if name in row
                         for x in re.findall(r'0x[0-9a-fA-F]{8,16}', row)}
        payloads.ensure(len(addresses) == 1, 'Expected one address for ' + name)
        address = hex(addresses.pop())
        print('Named export', name, address, cache)
        data = subprocess.check_output([tool, 'dyld', 'dump', cache, address,
                                        '--size', '97', '--bytes'], timeout=90)
        payloads.ensure(len(data) == 97 and data[0] == 4, 'Expected an uncompressed P-384 point')
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP384R1(), data)
        print(name, address, 'SHA256', hashlib.sha256(data).hexdigest(), 'public point', data.hex())
        points[label] = data
    payloads.ensure(points['production'] == APPLE_PRODUCTION_P384, 'Production pin mismatch')
    payloads.ensure(points['development'] != points['production'], 'Expected distinct verification keys')
    return points


def system_image(manifest, state):
    os_name = payloads.validate_manifest(manifest, state)
    matches = {row['Manifest']['Cryptex1,SystemOS']['Info']['Path']
               for row in manifest['BuildIdentities']
               if row['Info']['DeviceClass'].lower() == state.hardware.lower()
               and row.get('Ap,ProductType', state.product) == state.product
               and row.get('Manifest', {}).get('OS', {}).get('Info', {}).get('Path') == os_name
               and 'Cryptex1,SystemOS' in row['Manifest']}
    payloads.ensure(len(matches) == 1, 'Expected one matching SystemOS')
    name = matches.pop()
    payloads.ensure(re.fullmatch(r'[A-Za-z0-9_-]+[.]dmg[.]aea', name), 'Unexpected SystemOS name')
    return name


def inspect(request, root):
    state = SimpleNamespace(**request)
    work = Path(tempfile.mkdtemp(prefix='carrier-keys-', dir=root))
    tool = payloads.ensure_firmware_tools(root)
    print(state.build, request['firmware_url'])
    with RemoteFirmware(payloads.apple_url(request['firmware_url'])) as archive:
        raw = archive.manifest()
        digest = hashlib.sha256(raw).hexdigest()
        print('BuildManifest SHA256', digest)
        if state.build == REFERENCE['build']:
            payloads.ensure(digest == REFERENCE_MANIFEST, 'Archived release manifest mismatch')
        name = system_image(plistlib.loads(raw), state)
        encrypted = work / name
        print('SystemOS', name, archive.download_image(name, encrypted))
    payloads.command([tool, 'fw', 'aea', encrypted, '--output', work])
    image = encrypted.with_suffix('')
    mount = work / 'mount'
    mount.mkdir()
    payloads.command(['/usr/bin/hdiutil', 'attach', '-readonly', '-nobrowse', '-plist',
                      '-mountpoint', mount, image], capture=True, timeout=120)
    try:
        # DriverKit contains an unrelated cache with the very same basename.
        folder = mount / 'System/Library/Caches/com.apple.dyld'
        caches = [p for p in folder.glob('dyld_shared_cache_arm64e*')
                  if '.' not in p.name and p.is_file() and not p.is_symlink()
                  and p.resolve().is_relative_to(mount.resolve())]
        print('Caches', [str(p.relative_to(mount)) for p in caches])
        payloads.ensure(len(caches) == 1, 'Expected one arm64e system cache')
        return get_keys(tool, caches[0], work)
    finally:
        payloads.command(['/usr/bin/hdiutil', 'detach', mount], capture=True, timeout=120)
        shutil.rmtree(work)


if __name__ == '__main__':
    root = Path(sys.argv[1])
    payloads.ensure_firmware_tools(root)
    # Use larger bounded reads on the disposable runner for the two images.
    carrier_remote.CHUNK = 12 * 1024 * 1024
    with ThreadPoolExecutor(max_workers=2) as pool:
        release, beta = pool.map(lambda item: inspect(item, root), (REFERENCE, REQUEST))
    payloads.ensure(release == beta, 'Release and beta verification keys differ')
    print('Both named public keys agree. Production matches the existing pin.')
    print('Development public P-384 point:', release['development'].hex())
