"""Isolated, phone-free reproduction on the Apple restore image from issue #5."""
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import sys
import tempfile
from types import SimpleNamespace
import zipfile

import carrier_native
import carrier_payloads as p
from carrier_remote import RangeReader, READ_LIMIT
import carrier_store as store
import carrier_signature_audit as audit

STATE = SimpleNamespace(product='iPhone18,2', hardware='V54AP', version='27.4', build='24D5036h')
URL = 'https://updates.cdn-apple.com/2026WinterSeed/4d8cc9f4-3115-429b-a105-5f1b6bbeb7d7/iPhone18,2_27.4_24D5036h_Restore.ipsw'
SIZE = 13363084829
SHA256 = '6e42e37f57053595a4065e6b554e28773481976967e2ea7231999b630df26d1f'
OS = '143-26123-015.dmg.aea'


def fetch(root):
    path = root / 'apple.ipsw'
    sha = hashlib.sha256()
    with RangeReader(p.apple_url(URL)) as remote, path.open('xb') as out:
        p.ensure(remote.size == SIZE, 'Wrong IPSW size')
        for pos in range(0, SIZE, READ_LIMIT):
            data = remote.read(min(READ_LIMIT, SIZE - pos))
            sha.update(data)
            out.write(data)
            if pos % (READ_LIMIT * 32) == 0:
                print(f'Apple IPSW {pos / SIZE:.0%}')
    print('IPSW SHA256', sha.hexdigest())
    p.ensure(sha.hexdigest() == SHA256, 'Wrong IPSW checksum')
    with zipfile.ZipFile(path) as z:
        raw = z.read('BuildManifest.plist')
        p.ensure(p.validate_manifest(plistlib.loads(raw), STATE) == OS, 'Wrong model, board, build or image')
        encrypted = root / OS
        with z.open(OS) as src, encrypted.open('xb') as dest:
            shutil.copyfileobj(src, dest, 4 * 1024**2)
    path.unlink()
    tool = p.ensure_firmware_tools(root)
    p.command([tool, 'fw', 'aea', encrypted, '--output', root])
    image = encrypted.with_suffix('')
    p.ensure(image.is_file(), 'Missing decrypted image')
    encrypted.unlink()
    if sys.platform == 'darwin':
        bundles = p.extract_macos(image, root)
    else:
        reader = carrier_native.prepare_tool(root, p.get_bytes, '7zip')
        bundles = carrier_native.extract(image, root, reader, p.NAMES)
    return raw, bundles


def verify_and_record(raw, bundles, target):
    print('Manifest SHA256', store.digest(raw))
    print('Carrier pair SHA256', p.pair_digest(bundles))
    try:
        p.validate_pair(STATE, raw, bundles)
    except ValueError as exc:
        print('0.7.5 reproduction:', exc)
        p.ensure('TMobile_MVNO_US (2/2 groups)' in str(exc), 'Different error than issue #5')
    else:
        raise ValueError('Expected 0.7.5 to reproduce issue #5')
    # This runner creates an offline test fixture only. Neither the CLI nor
    # any installed copy accepts the development key outside its pinned scope.
    entry = dict(device=p.identity(STATE), source_url=URL, filesystem_image=OS, origin='firmware',
                 manifest=store.digest(raw), sequence=0, bundles={})
    objects = {store.digest(raw): raw}
    for name in p.NAMES:
        files = bundles[name]
        old = audit.check_signatures(files)
        info, groups = p._validate_files(name, files, development=True)
        print(name, info['CFBundleVersion'], 'production', {g: v['signature_valid'] for g, v in old.items()})
        print(name, 'independently pinned development key', {g: v['signature_valid'] for g, v in groups.items()})
        p.ensure(any('v54' in g.lower().split('_') for g in groups), 'Missing V54 overrides')
        p.ensure(info['CFBundleVersion'] == '74.5.1', 'Unexpected version')
        p.ensure('MinimumOSVersion' not in info or
                 p.version_tuple(info['MinimumOSVersion']) <= p.version_tuple(STATE.version), 'Wrong minimum iOS')
        entry['bundles'][name] = dict(version=info['CFBundleVersion'], signature_groups=sorted(groups),
                                      files={n: store.digest(b) for n, b in files.items()})
        objects.update({store.digest(b): b for b in files.values()})
    data = store.encode({store.entry_key(entry['device']): entry}, objects)
    store.decode(data)
    print('Verified fixture', len(data), store.digest(data))
    target.mkdir()
    (target / 'LightSpeedSwap-iPhone18-2-v54ap-27.4-24D5036h.carrierpack').write_bytes(data)


if __name__ == '__main__':
    parent = Path(sys.argv[1])
    p.ensure(shutil.disk_usage(parent).free >= 25 * 1024**3, 'Insufficient runner space')
    work = Path(tempfile.mkdtemp(dir=parent))
    try:
        raw, files = fetch(work)
        verify_and_record(raw, files, parent / 'verified-v54ap')
    finally:
        if not (work / 'mount-state-uncertain.txt').exists():
            shutil.rmtree(work)
