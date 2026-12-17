"""24D5036h firmware regression and isolated signing-policy tests."""
import copy
from pathlib import Path
import plistlib
import tempfile
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils

import carrier_payloads as p
import carrier_signature_audit as audit
import carrier_store as store
import carrier_switch as cli
from test_carrier_payloads import manifest
from test_carrier_switch import state


class ReportedFirmware(unittest.TestCase):
    def test_issue_4_wholesale_refresh_from_original_apple_files(self):
        device = state('wholesale', product='iPhone19,3', hardware='V64AP', version='27.4', build='24D5036h')
        device.line['CFBundleVersion'] = '74.0'
        pack = Path(__file__).parent / 'packs/24D5036h/LightSpeedSwap-iPhone19-3-v64ap-27.4-24D5036h.carrierpack'
        self.assertEqual(store.digest(pack.read_bytes()),
                         '77eba745e2aadcb261d2e21fb56b91ac5464aedbc34e9cafb28247581138d1cb')
        with tempfile.TemporaryDirectory() as root:
            p.import_pack(root, device, pack)
            targets = p.update_status(root, device)['targets']
            self.assertEqual(targets['wholesale'], {'prepared_version': '74.5.1', 'action': 'refresh_available'})
            self.assertEqual(targets['mvno'], {'prepared_version': '74.5.1', 'action': 'switch_available'})
            for target in p.NAMES:
                files = p.read_cached(root, device, target)
                # The same files without verified firmware context must still fail.
                with self.assertRaisesRegex(ValueError, 'signature failed'):
                    p.validate_files(target, files)
            device.line['CFBundleVersion'] = '74.5.1'
            self.assertEqual(p.update_status(root, device)['targets']['wholesale']['action'],
                             'matches_prepared_version')

    def test_issue_5_prepares_both_bundles_and_compares_only_selected_slot(self):
        device = state(product='iPhone18,2', hardware='V54AP', version='27.4', build='24D5036h',
                       imsi='', iccid='', gid1='', rows=[
                           {'Slot': 'kOne', 'CFBundleIdentifier': 'com.apple.Verizon_LTE_US',
                            'CFBundleVersion': '74.6'},
                           {'Slot': 'kTwo', 'CFBundleIdentifier': cli.TARGETS['wholesale'],
                            'CFBundleVersion': '74.0'}])
        pack = Path(__file__).parent / 'packs/24D5036h/LightSpeedSwap-iPhone18-2-v54ap-27.4-24D5036h.carrierpack'
        self.assertEqual(store.digest(pack.read_bytes()),
                         '4f7df05d0c7dd1d49e5c1efa0aec698769e6fc24073e5af2782f3d769618b71a')
        with tempfile.TemporaryDirectory() as root:
            p.import_pack(root, device, pack)
            for slot, expected in [('', 'select_one_line'), ('kOne', 'unsupported_line')]:
                device.selected_slot = slot
                targets = p.update_status(root, device)['targets']
                self.assertEqual({row['action'] for row in targets.values()}, {expected})
            device.selected_slot = 'kTwo'
            targets = p.update_status(root, device)['targets']
            self.assertEqual(targets['wholesale'], {'prepared_version': '74.5.1', 'action': 'refresh_available'})
            self.assertEqual(targets['mvno'], {'prepared_version': '74.5.1', 'action': 'switch_available'})
            for target in p.NAMES:
                files = p.read_cached(root, device, target)
                with self.assertRaisesRegex(ValueError, 'signature failed'):
                    p.validate_files(target, files)

    def test_24d5036h_devices_cannot_share_manifests_or_carrier_files(self):
        pairs = []
        for path in ('packs/24D5036h/LightSpeedSwap-iPhone19-3-v64ap-27.4-24D5036h.carrierpack',
                     'packs/24D5036h/LightSpeedSwap-iPhone18-2-v54ap-27.4-24D5036h.carrierpack'):
            entries, objects = store.read(Path(__file__).parent / path)
            entry = next(iter(entries.values()))
            device = state(**entry['device'])
            raw, bundles = p.validate_entry(device, entry, objects)
            pairs.append((device, raw, bundles))
        for (device, raw, bundles), (_, other_raw, other_bundles) in (pairs, reversed(pairs)):
            mixed = dict(bundles, wholesale=other_bundles['wholesale'])
            for data, files in [(other_raw, bundles), (raw, other_bundles), (raw, mixed),
                                (other_raw, other_bundles)]:
                with self.subTest(product=device.product), self.assertRaisesRegex(ValueError, 'signature failed'):
                    p.validate_pair(device, data, files)


class DevelopmentTrust(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.st = state(product='iPhone19,3', hardware='V64AP', version='27.4', build='24D5036h')
        self.manifest = plistlib.dumps(manifest(self.st))
        self.production = {t: cli.load_files(t) for t in p.NAMES}
        self.pair = copy.deepcopy(self.production)
        key = ec.generate_private_key(ec.SECP384R1())
        point = key.public_key().public_bytes(serialization.Encoding.X962,
                                               serialization.PublicFormat.UncompressedPoint)
        for files in self.pair.values():
            info = plistlib.loads(files['Info.plist'])
            info['CFBundleVersion'] = '74.5.1'
            files['Info.plist'] = plistlib.dumps(info)
            for group, result in audit.check_signatures(files).items():
                name = 'common' if group == 'common' else 'overrides_' + group
                signature = key.sign(bytes.fromhex(result['sha384']), ec.ECDSA(utils.Prehashed(hashes.SHA384())))
                files['signatures/' + name + '.plist'] = plistlib.dumps({'CBSignature3': signature})
        self.profile = ('iPhone19,3', 'v64ap', '27.4', '24D5036h')
        for change in (patch.object(audit, 'APPLE_DEVELOPMENT_P384', point),
                       self.pins(self.manifest, self.pair)):
            change.start()
            self.addCleanup(change.stop)

    def pins(self, raw, pair):
        return patch.dict(p.SEED_PINS, {self.profile: (store.digest(raw), p.pair_digest(pair))})

    def save(self, pair):
        return p.save_payload(self.root, self.st, self.manifest, 'fixture', pair)

    def test_accepted_pair_survives_cache_and_import_but_default_audit_stays_production(self):
        self.save(self.pair)
        pack = self.root / 'test.carrierpack'
        p.export_pack(self.root, self.st, pack)
        p.import_pack(self.root, self.st, pack)
        for target, files in self.pair.items():
            self.assertEqual(p.read_cached(self.root, self.st, target), files)
            with self.assertRaisesRegex(ValueError, 'signature failed'):
                p.validate_files(target, files)

    def test_mac_and_native_extraction_use_the_same_policy(self):
        for system in ('Darwin', 'Linux'):
            with self.subTest(system=system), patch.object(p.platform, 'system', return_value=system), \
                 patch.object(p, 'extract_macos', return_value=self.pair), \
                 patch('carrier_native.prepare_tool'), patch('carrier_native.extract', return_value=self.pair):
                self.assertEqual(p.extract_files(None, self.root, self.root, state=self.st,
                                                 manifest_bytes=self.manifest), self.pair)
                with self.assertRaisesRegex(ValueError, 'signature failed'):
                    p.extract_files(None, self.root, self.root)

    def test_pins_do_not_replace_cryptographic_verification(self):
        for filename in ('signatures/common.plist', 'signatures/overrides_V64.plist'):
            broken = copy.deepcopy(self.pair)
            broken['mvno'][filename] = self.production['mvno'][filename]
            with self.subTest(filename=filename), self.pins(self.manifest, broken):
                with self.assertRaisesRegex(ValueError, 'signature failed'):
                    self.save(broken)
                self.assertFalse(p.cache_path(self.root).exists())

    def test_unsigned_addition_mixed_signers_and_changed_manifest_rejected(self):
        changed = copy.deepcopy(self.pair)
        changed['wholesale']['version.plist'] = plistlib.dumps({'unsigned': True})
        mixed = dict(self.pair, wholesale=self.production['wholesale'])
        altered_manifest = plistlib.dumps(dict(manifest(self.st), Extra=True))
        self.save(self.pair)
        before = p.cache_path(self.root).read_bytes()
        for pair, raw in [(changed, self.manifest), (mixed, self.manifest), (self.pair, altered_manifest)]:
            with self.assertRaisesRegex(ValueError, 'signature failed'):
                p.save_payload(self.root, self.st, raw, 'fixture', pair)
            self.assertEqual(p.cache_path(self.root).read_bytes(), before)

    def test_same_bytes_cannot_be_relabelled_for_another_board_model_version_or_build(self):
        for field, value in [('hardware', 'V63AP'), ('product', 'iPhone19,2'),
                             ('version', '27.5'), ('build', '24D5036i')]:
            other = copy.copy(self.st)
            setattr(other, field, value)
            raw = plistlib.dumps(manifest(other))
            with self.subTest(field=field), self.pins(raw, self.pair):
                with self.assertRaisesRegex(ValueError, 'signature failed'):
                    p.save_payload(self.root, other, raw, 'fixture', self.pair)

    def test_repacked_modified_entry_cannot_shadow_a_verified_pair(self):
        self.save(self.pair)
        path = p.cache_path(self.root)
        before = path.read_bytes()
        entries, objects = store.read(path)
        entry = next(iter(entries.values()))
        extra = plistlib.dumps({'unsigned': True})
        digest = store.digest(extra)
        objects[digest] = extra
        entry['bundles']['mvno']['files']['version.plist'] = digest
        forged = self.root / 'modified.carrierpack'
        forged.write_bytes(store.encode(entries, objects))
        with self.assertRaisesRegex(ValueError, 'signature failed'):
            p.import_pack(self.root, self.st, forged)
        self.assertEqual(path.read_bytes(), before)

    def test_regular_production_signatures_still_work_on_beta(self):
        self.save(self.production)
        self.assertEqual(p.read_cached(self.root, self.st, 'mvno'), self.production['mvno'])
