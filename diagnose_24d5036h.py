"""Host-only reproduction of #4. Does not change the CLI or its trust anchor."""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

import build_carrier_pack
import carrier_payloads as payloads
import carrier_signature_audit as audit
import carrier_store as store

REQUEST = {
    'product': 'iPhone19,3', 'hardware': 'V64AP', 'version': '27.4', 'build': '24D5036h',
    'firmware_url': 'https://updates.cdn-apple.com/2026WinterSeed/5238183c-6037-4da8-948e-894a8e067385/iPhone19,2,iPhone19,3,iPhone19,7_27.4_24D5036h_Restore.ipsw',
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
        # This extra observation cannot grant a passing outcome. The unmodified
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


def firmware(directory):
    # Observe both bundles at read time, before the first failure can stop
    # validation. Return the original bytes. Never write an unverified pack.
    read_package = payloads.read_package

    def observe(path):
        name, files = read_package(path)
        inspect_bundle(name, files)
        return name, files

    with patch.object(payloads, 'read_package', observe):
        build_carrier_pack.build_pack(REQUEST, directory / 'verified-24D5036h')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--control', action='store_true')
    mode.add_argument('--firmware', type=Path)
    args = parser.parse_args()
    if args.control:
        control()
    else:
        firmware(args.firmware)
