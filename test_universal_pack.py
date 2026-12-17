"""Offline checks for portable multi-device packs."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from build_universal_pack import combine
import carrier_payloads as p
import carrier_store as store


PACKS = Path(__file__).parent / 'packs'
V54 = PACKS / '24D5036h/LightSpeedSwap-iPhone18-2-v54ap-27.4-24D5036h.carrierpack'
V64 = PACKS / '24D5036h/LightSpeedSwap-iPhone19-3-v64ap-27.4-24D5036h.carrierpack'
OLDER = PACKS / '24C5049f/LightSpeedSwap-iPhone19-3-v64ap-27.3-24C5049f.carrierpack'


class UniversalPackTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.output = self.root / 'both.carrierpack'

    def test_reproducible_verified_pairs_share_objects_and_drop_local_state(self):
        self.assertEqual(combine([V54, V64], self.output), 2)
        records, files = store.read(V54)
        next(iter(records.values())).update(sequence=42, firmware_proof='local')
        local = self.root / 'local.carrierpack'
        local.write_bytes(store.encode(records, files))
        other = self.root / 'reversed.carrierpack'
        combine([V64, local], other)
        self.assertEqual(self.output.read_bytes(), other.read_bytes())
        entries, objects = store.read(self.output, portable=True)
        self.assertEqual(len(entries), 2)
        self.assertLess(len(objects), sum(len(store.referenced(e)) for e in entries.values()))
        for entry in entries.values():
            self.assertNotIn('firmware_proof', entry)
            state = SimpleNamespace(**entry['device'])
            _, expected = p.validate_entry(state, entry, objects)
            p.import_pack(self.root, state, self.output)
            for target in p.NAMES:
                self.assertEqual(p.read_cached(self.root, state, target), expected[target])
        with self.assertRaises(FileExistsError):
            combine([V54], self.output)
        self.assertEqual(self.output.read_bytes(), other.read_bytes())

    def test_rejects_empty_duplicate_or_mixed_firmware_without_output(self):
        for paths in ([], [V54, V54], [V64, OLDER]):
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                combine(paths, self.output)
            self.assertFalse(self.output.exists())

    def test_rehashed_tampering_in_second_pack_rejects_entire_build(self):
        records, files = store.read(V64)
        entry = next(iter(records.values()))
        changed = b'unsigned addition'
        files[store.digest(changed)] = changed
        entry['bundles']['wholesale']['files']['extra.bin'] = store.digest(changed)
        forged = self.root / 'forged.carrierpack'
        forged.write_bytes(store.encode(records, files))
        with self.assertRaises(ValueError):
            combine([V54, forged], self.output)
        self.assertFalse(self.output.exists())
