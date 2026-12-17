"""Recheck the production control and the exact 24D5036h pair without a phone."""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

import carrier_remote
import build_carrier_pack
import zipapp_main
import carrier_payloads as payloads
import carrier_signature_audit as audit
import carrier_store as store

REQUESTS = {
    'v54ap': {
        'product': 'iPhone18,2', 'hardware': 'V54AP', 'version': '27.4', 'build': '24D5036h',
        'firmware_url': 'https://updates.cdn-apple.com/2026WinterSeed/4d8cc9f4-3115-429b-a105-5f1b6bbeb7d7/iPhone18,2_27.4_24D5036h_Restore.ipsw',
    },
    'v64ap': {
        'product': 'iPhone19,3', 'hardware': 'V64AP', 'version': '27.4', 'build': '24D5036h',
        'firmware_url': 'https://updates.cdn-apple.com/2026WinterSeed/5238183c-6037-4da8-948e-894a8e067385/iPhone19,2,iPhone19,3,iPhone19,7_27.4_24D5036h_Restore.ipsw',
    },
}
CONTROL = Path('packs/24C5049f/LightSpeedSwap-iPhone19-3-v64ap-27.3-24C5049f.carrierpack')


def inspect_bundle(target, files):
    # Compare independent signatures on raw PRI bytes. No plist normalization
    # or shared group digest is involved in these auxiliary checks.
    key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP384R1(), audit.APPLE_PRODUCTION_P384)
    pri_results = {}
    for name, data in files.items():
        if not name.endswith('.der.pri'):
            continue
        document = plistlib.loads(files['signatures/' + name[:-8] + '.plist'])
        signature = document.get(name + '3')
        if not isinstance(signature, bytes):
            pri_results[name] = None
            continue
        try:
            key.verify(signature, data, ec.ECDSA(hashes.SHA384()))
            pri_results[name] = True
        except InvalidSignature:
            pri_results[name] = False

    groups = audit.check_signatures(files)
    report = {
        'target': target,
        'version': plistlib.loads(files['Info.plist'])['CFBundleVersion'],
        'files_sha256': {n: hashlib.sha256(v).hexdigest() for n, v in sorted(files.items())},
        'groups': groups,
        'standalone_pri3': pri_results,
    }
    if sys.platform == 'darwin':
        xml = {}
        for name, raw in files.items():
            if name.endswith('.plist') and not name.startswith('signatures/'):
                xml[name] = subprocess.run(
                    ['/usr/bin/plutil', '-convert', 'xml1', '-o', '-', '-'],
                    input=raw, capture_output=True, check=True, timeout=20).stdout
        report['xml_differences'] = [n for n, v in xml.items() if v != audit.canonical_file(n, files[n])]
        # This extra observation cannot grant a passing outcome. The
        # builder performs its own strict checks after this context exits.
        with patch.object(audit, 'canonical_file', lambda name, data: xml.get(name, data)):
            report['native_groups'] = audit.check_signatures(files)
    print(json.dumps(report, indent=2, sort_keys=True))
    return all(g['signature_valid'] for g in groups.values())


def control():
    entries, objects = store.read(CONTROL)
    state = SimpleNamespace(product='iPhone19,3', hardware='V64AP', version='27.3', build='24C5049f')
    entry = entries[store.entry_key(payloads.identity(state))]
    _, bundles = payloads.validate_entry(state, entry, objects)
    for target, files in bundles.items():
        payloads.ensure(inspect_bundle(target, files), 'Control failed.')


def firmware(directory, board):
    # Reduce request count on the runner within the reader’s bounded limit.
    carrier_remote.CHUNK = 12 * 1024 * 1024
    output = directory / 'verified-24D5036h'
    report = build_carrier_pack.build_pack(REQUESTS[board], output)
    pack = output / report['pack']['file']
    entries, objects = store.read(pack)
    state = SimpleNamespace(**report['device'])
    entry = entries[store.entry_key(payloads.identity(state))]
    raw, bundles = payloads.validate_entry(state, entry, objects)
    payloads.ensure((store.digest(raw), payloads.pair_digest(bundles)) == payloads.seed_pins(state),
                    'Manifest or carrier pair differs from the verified firmware for this device')
    for target, files in bundles.items():
        old = audit.check_signatures(files)
        new = payloads.validate_pair(state, raw, bundles)[target][1]
        print(target, 'production only:', {k: g['signature_valid'] for k, g in old.items()})
        print(target, 'exact-build validation:', {k: g['signature_valid'] for k, g in new.items()})
        payloads.ensure(not any(g['signature_valid'] for g in old.values()), 'Unexpected signer')
    # Import the verified artifact with the actual zipapp modules in isolation.
    # No connection, installation or real SIM data. Exercise both package paths.
    with tempfile.TemporaryDirectory() as tmp:
        unpacked = Path(tmp)
        zipapp_main.unpack(Path('dist/LightSpeedSwap.pyz'), unpacked)
        subprocess.run([sys.executable, '-c', """
from pathlib import Path
import io, json, sys, zipfile
import carrier_payloads as p, carrier_switch as cli
st = cli.State(**json.loads(sys.argv[2]),
               rows=[{'CFBundleIdentifier': cli.TARGETS['wholesale'], 'CFBundleVersion': '74.0'}],
               imsi='310240123456789', iccid='8901260000000000000', gid1='6910')
p.setup_device(cli.ROOT, st, bundle_pack=Path(sys.argv[1]))
targets = p.update_status(cli.ROOT, st)['targets']
p.ensure(targets['wholesale']['action'] == 'refresh_available', 'Expected refresh')
p.ensure(targets['mvno']['action'] == 'switch_available', 'Expected switch')
for target in p.NAMES:
    original = p.read_cached(cli.ROOT, st, target)
    with zipfile.ZipFile(io.BytesIO(cli.make_package(st, target))) as z:
        recovered = {n.split('/', 2)[2]: z.read(n) for n in z.namelist() if not n.endswith('/')}
    p.ensure(recovered == original, 'Package bytes changed')
    print(target, targets[target], 'IPCC contents unchanged')
""", str(pack.resolve()), json.dumps(report['device'])], cwd=unpacked, check=True, timeout=90)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--control', action='store_true')
    mode.add_argument('--firmware', type=Path)
    parser.add_argument('--board', choices=sorted(REQUESTS), default='v64ap', help='Board for --firmware')
    args = parser.parse_args()
    if args.control:
        control()
    else:
        firmware(args.firmware, args.board)
