#!/usr/bin/env python3
"""Combine explicitly selected, verified single-device packs for one iOS build."""
import argparse
from pathlib import Path
from types import SimpleNamespace
import zipfile

import carrier_payloads as p
import carrier_store as store


def combine(paths, output):
    entries, objects = {}, {}
    firmware = None
    for path in paths:
        p.ensure(len(entries) < store.MAX_PORTABLE_ENTRIES, 'Too many devices for a portable pack.')
        records, files = store.read(path)
        p.ensure(len(records) == 1, f'{path} must contain exactly one device.')
        key, entry = next(iter(records.items()))
        # Validate exactly what travels, independent of host-local proof and cache order.
        entry.pop('firmware_proof', None)
        entry['sequence'] = 0
        state = SimpleNamespace(**entry['device'])
        p.validate_entry(state, entry, files)
        p.ensure(key not in entries, f'Duplicate device in {path}.')
        if firmware is None:
            firmware = (state.version, state.build)
        p.ensure((state.version, state.build) == firmware, 'All inputs must match the same iOS version and build.')
        p.ensure(isinstance(entry.get('source_url'), str), f'Missing source URL in {path}.')
        entries[key] = entry
        objects.update(files)
        p.ensure(sum(map(len, objects.values())) <= store.MAX_UNPACKED_BYTES, 'Combined pack is too large.')

    p.ensure(entries, 'Provide at least one input pack.')
    data = store.encode(entries, objects, reproducible=True)
    store.decode(data, portable=True)
    with Path(output).open('xb') as target:
        target.write(data)
    return len(entries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('inputs', nargs='+', type=Path)
    args = parser.parse_args()
    try:
        count = combine(args.inputs, args.output)
    except (ValueError, KeyError, OSError, zipfile.BadZipFile) as error:
        parser.error(str(error))
    print(f'Wrote {count} verified device entries to {args.output}')


if __name__ == '__main__':
    main()
