"""Exercise unseen developer builds with real signatures and simulated firmware I/O."""
import contextlib
import hashlib
import io
import os
from pathlib import Path
import plistlib
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

import carrier_payloads as p
import carrier_store as store
import carrier_switch as cli
import test_carrier_remote
from test_carrier_switch import state


class DynamicFirmware(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        env = patch.dict(os.environ, {'CARRIER_SELECTOR_HOME': ''})
        env.start()
        self.addCleanup(env.stop)
        pack = Path(__file__).parent / 'packs/24D5036h/LightSpeedSwap-iPhone19-3-v64ap-27.4-24D5036h.carrierpack'
        entries, objects = store.read(pack)
        entry = next(iter(entries.values()))
        raw, self.pair = p.validate_entry(state(**entry['device']), entry, objects)
        # V63AP shares this Apple image with V64AP. Only the build label is synthetic.
        self.device = state('wholesale', product='iPhone19,2', hardware='V63AP', version='27.4', build='24D5987e')
        self.device.line['CFBundleVersion'] = '74.0'
        self.url = entry['source_url'].replace('24D5036h', self.device.build)
        self.image = entry['filesystem_image']
        self.manifest = plistlib.loads(raw)
        self.manifest['ProductBuildVersion'] = self.device.build
        for candidate in self.manifest['BuildIdentities']:
            candidate['Info']['BuildNumber'] = self.device.build
            if candidate['Info']['Variant'].startswith('Developer '):
                candidate['Manifest']['OS']['Digest'] = hashlib.sha384(b'decrypted fixture').digest()

    def prepare(self, pair, refresh=False):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, 'w') as z:
            z.writestr('BuildManifest.plist', plistlib.dumps(self.manifest, fmt=plistlib.FMT_BINARY))
            z.writestr(self.image, b'encrypted fixture')

        def decrypt(args):
            self.assertEqual(args[1:3], ['fw', 'aea'])
            Path(args[3]).with_suffix('').write_bytes(b'decrypted fixture')

        with test_carrier_remote.RangeDownloadContracts().serve(archive.getvalue()), \
             patch.object(p, 'firmware_url', return_value=self.url), \
             patch.object(p.platform, 'system', return_value='Darwin'), \
             patch.object(p.shutil, 'disk_usage', return_value=SimpleNamespace(free=30 * 1024**3)), \
             patch.object(p, 'ensure_firmware_tools', return_value=Path('/fixture/ipsw')), \
             patch.object(p, 'command', side_effect=decrypt), \
             patch.object(p, 'extract_macos', return_value=pair), contextlib.redirect_stdout(io.StringIO()):
            p.setup_device(self.root, self.device, refresh=refresh)

    def test_live_setup_allows_offline_reuse_only_on_the_verifying_host(self):
        self.prepare(self.pair)
        pack = self.root / 'export.carrierpack'
        other = self.root / 'other-host'
        with patch('urllib.request.urlopen', side_effect=AssertionError('offline')):
            targets = p.update_status(self.root, self.device)['targets']
            self.assertEqual(targets['wholesale'], {'prepared_version': '74.5.1', 'action': 'refresh_available'})
            p.export_pack(self.root, self.device, pack)
            p.cache_path(self.root).unlink()
            p.import_pack(self.root, self.device, pack)
            for target in p.NAMES:
                self.assertEqual(p.read_cached(self.root, self.device, target), self.pair[target])
                with self.assertRaises(ValueError):
                    p.validate_files(target, self.pair[target])
            with self.assertRaises(ValueError):
                p.import_pack(other, self.device, pack)
            self.assertFalse(p.cache_path(other).exists())

    def test_lost_local_key_requires_fresh_verification_of_the_same_files(self):
        self.prepare(self.pair)
        path = p.cache_path(self.root)
        (path.parent / 'firmware.key').unlink()
        with self.assertRaisesRegex(p.UnverifiedCache, '--refresh'):
            p.read_cached(self.root, self.device, 'wholesale')
        self.prepare(self.pair, refresh=True)
        self.assertEqual(p.read_cached(self.root, self.device, 'wholesale'), self.pair['wholesale'])

    def test_wrong_board_and_ambiguous_developer_identities_cannot_enroll(self):
        self.device.hardware = 'V68AP'
        with self.assertRaises(ValueError):
            self.prepare(self.pair)
        self.device.hardware = 'V63AP'
        for candidate in self.manifest['BuildIdentities']:
            if candidate['Info']['Variant'].startswith('Developer Upgrade'):
                candidate['Manifest']['OS']['Digest'] = bytes(48)
        with self.assertRaises(ValueError):
            self.prepare(self.pair)
        self.assertFalse(p.cache_path(self.root).exists())
        self.assertFalse((p.cache_path(self.root).parent / 'firmware.key').exists())

    def test_unlisted_product_with_matching_board_and_verified_developer_os(self):
        # Synthetic product name, real V63 board group. No product allowlist.
        self.manifest['SupportedProductTypes'] = ['iPhone99,1']
        for row in self.manifest['BuildIdentities']:
            if row.get('Ap,ProductType') == self.device.product:
                row['Ap,ProductType'] = 'iPhone99,1'
        self.url = self.url.replace('iPhone19,2,iPhone19,3,iPhone19,7', 'iPhone99,1')
        self.device.product = 'iPhone99,1'
        self.prepare(self.pair)
        self.assertEqual(p.read_cached(self.root, self.device, 'mvno'), self.pair['mvno'])

    def test_wrong_system_image_is_rejected_before_mounting(self):
        for row in self.manifest['BuildIdentities']:
            if row['Info']['Variant'].startswith('Developer '):
                row['Manifest']['OS']['Digest'] = hashlib.sha384(b'different image').digest()
        with patch.object(p, '_read_image', side_effect=AssertionError('mount')), \
             self.assertRaisesRegex(ValueError, 'SHA-384'):
            self.prepare(self.pair)
        self.assertFalse(p.cache_path(self.root).exists())

    def test_developer_manifest_and_apple_url_cannot_grant_trust(self):
        raw = plistlib.dumps(self.manifest, fmt=plistlib.FMT_BINARY)
        with self.assertRaises(ValueError):
            p.validate_pair(self.device, raw, self.pair)
        with self.assertRaises(ValueError):
            p.save_payload(self.root, self.device, raw, self.url, self.pair)
        self.assertFalse(p.cache_path(self.root).exists())

    def test_repacked_bytes_and_unsigned_additions_cannot_reuse_verification(self):
        self.prepare(self.pair)
        cache = p.cache_path(self.root)
        original = cache.read_bytes()
        forged = self.root / 'changed.carrierpack'
        # Both edits preserve the canonical signature inputs but change the raw inventory.
        xml = plistlib.dumps(plistlib.loads(self.pair['mvno']['carrier.plist']))
        self.assertNotEqual(xml, self.pair['mvno']['carrier.plist'])
        for name, data in [('version.plist', plistlib.dumps({'extra': True})), ('carrier.plist', xml)]:
            entries, objects = store.decode(original)
            entry = next(iter(entries.values()))
            objects[store.digest(data)] = data
            entry['bundles']['mvno']['files'][name] = store.digest(data)
            forged.write_bytes(store.encode(entries, objects))
            with self.subTest(name=name), self.assertRaises(ValueError):
                p.import_pack(self.root, self.device, forged)
            self.assertEqual(cache.read_bytes(), original)

    def test_live_setup_rejects_mixed_signers_and_development_files_on_customer_images(self):
        broken = dict(self.pair['wholesale'])
        broken['carrier.plist'] = plistlib.dumps({'changed': True})
        for files in (broken, cli.load_files('wholesale')):
            with self.assertRaises(ValueError):
                self.prepare(dict(self.pair, wholesale=files))
            self.assertFalse(p.cache_path(self.root).exists())
        for candidate in self.manifest['BuildIdentities']:
            info = candidate['Info']
            if info['Variant'].startswith('Developer '):
                info['Variant'] = info['Variant'].replace('Developer ', 'Customer ')
                info['VariantContents']['OS'] = 'Production'
        with self.assertRaises(ValueError):
            self.prepare(self.pair)
        self.assertFalse(p.cache_path(self.root).exists())

    def test_production_signed_bundles_remain_portable_on_developer_builds(self):
        production = {t: cli.load_files(t) for t in p.NAMES}
        self.prepare(production)
        pack = self.root / 'production.carrierpack'
        p.export_pack(self.root, self.device, pack)
        other = self.root / 'other-host'
        p.import_pack(other, self.device, pack)
        for target in p.NAMES:
            self.assertEqual(p.read_cached(other, self.device, target), production[target])
