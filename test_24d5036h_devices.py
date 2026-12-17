"""Real firmware for every iPhone in the iOS 27.4 24D5036h restore catalog."""
import contextlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import carrier_payloads as p
import carrier_store as store
import carrier_switch as cli
from test_carrier_switch import state


# Independent restore inventory for this regression test only.
MODELS = """
    iPhone12,1/N104AP iPhone12,3/D421AP iPhone12,5/D431AP iPhone12,8/D79AP iPhone13,1/D52gAP
    iPhone13,2/D53gAP iPhone13,3/D53pAP iPhone13,4/D54pAP iPhone14,2/D63AP iPhone14,3/D64AP
    iPhone14,4/D16AP iPhone14,5/D17AP iPhone14,6/D49AP iPhone14,7/D27AP iPhone14,8/D28AP
    iPhone15,2/D73AP iPhone15,3/D74AP iPhone15,4/D37AP iPhone15,5/D38AP iPhone16,1/D83AP
    iPhone16,2/D84AP iPhone17,1/D93AP iPhone17,2/D94AP iPhone17,3/D47AP iPhone17,4/D48AP
    iPhone17,5/V59AP iPhone18,1/V53AP iPhone18,2/V54AP iPhone18,3/V57AP iPhone18,4/D23AP
    iPhone18,5/V159AP iPhone19,2/V63AP iPhone19,3/V64AP iPhone19,4/V68AP iPhone19,7/V64sAP
""".split()


def devices():
    for item in MODELS:
        product, board = item.split('/')
        s = state('wholesale', product=product, hardware=board, version='27.4', build='24D5036h')
        s.line['CFBundleVersion'] = '74.0'
        yield s


class AllIPhones(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries, cls.objects = p.load_bundled(cli.ROOT)

    def test_exact_manifest_and_offline_setup_for_all_models(self):
        expected = {store.entry_key(p.identity(device)) for device in devices()}
        included = {k for k, entry in self.entries.items() if entry['device']['build'] == '24D5036h'}
        self.assertEqual(len(expected), 35)
        self.assertEqual(included, expected)
        self.assertEqual(len({self.entries[k]['manifest'] for k in included}), 31)
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'CARRIER_SELECTOR_HOME': tmp}), \
             patch.object(p, 'firmware_url', side_effect=AssertionError('network')), \
             patch.object(p, 'ensure_firmware_tools', side_effect=AssertionError('firmware tools')), \
             contextlib.redirect_stdout(io.StringIO()):
            for device in devices():
                with self.subTest(product=device.product):
                    self.assertEqual(p.setup_device(cli.ROOT, device), cli.ROOT / 'bundled.carrierpack')
                    targets = p.update_status(cli.ROOT, device)['targets']
                    self.assertEqual(targets['wholesale'], {'prepared_version': '74.5.1', 'action': 'refresh_available'})
                    self.assertEqual(targets['mvno'], {'prepared_version': '74.5.1', 'action': 'switch_available'})
            self.assertFalse(p.cache_path(cli.ROOT).exists())

    def test_both_ipcc_packages_preserve_original_bytes_for_every_model(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'CARRIER_SELECTOR_HOME': tmp}):
            for device in devices():
                entry = self.entries[store.entry_key(p.identity(device))]
                for target in p.NAMES:
                    with self.subTest(product=device.product, target=target):
                        payload = cli.make_package(device, target)
                        with zipfile.ZipFile(io.BytesIO(payload)) as z:
                            actual = {n.split('/', 2)[2]: store.digest(z.read(n))
                                      for n in z.namelist() if not n.endswith('/')}
                        self.assertEqual(actual, entry['bundles'][target]['files'])

    def test_collection_import_keeps_only_the_selected_device_and_preserves_cache_limits(self):
        path = cli.ROOT / 'bundled.carrierpack'
        with self.assertRaisesRegex(ValueError, 'number of bundle pack entries'):
            store.read(path)
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'CARRIER_SELECTOR_HOME': tmp}):
            device = next(devices())
            dest = p.import_pack(Path(tmp), device, path)
            records, files = store.read(dest)
            key = store.entry_key(p.identity(device))
            self.assertEqual(set(records), {key})
            self.assertEqual(set(files), store.referenced(records[key]))
            before = dest.read_bytes()
            device.hardware = 'V64AP'
            with self.assertRaisesRegex(ValueError, 'exact model'):
                p.import_pack(Path(tmp), device, path)
            self.assertEqual(dest.read_bytes(), before)
