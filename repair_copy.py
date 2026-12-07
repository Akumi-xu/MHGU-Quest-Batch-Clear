"""Audit missing GU quest-set markers and optionally write a new save copy."""
import argparse
from collections import defaultdict
from pathlib import Path
import re
import struct

SYSTEM_KEYS = {'system': 0x36B2EE74, 'system_backup': 0xD0819B92}
ORDINARY_SETS = set(range(26)) | set(range(38, 45)) | set(range(54, 72))
PROFILE = Path(__file__).with_name('progression.inc')


def membership():
    groups = defaultdict(set)
    for index, sets in re.findall(r'^\s*\[(\d+)\] = \{\d+, \{([\d,]+)\}, \d+\},$',
                                  PROFILE.read_text(encoding='ascii'), re.MULTILINE):
        for group in map(int, sets.split(',')):
            if group in ORDINARY_SETS:
                groups[group].add(int(index))
    if set(groups) != ORDINARY_SETS:
        raise ValueError('Incomplete progression table')
    return groups


def character_base(data, slot, key):
    if len(data) != 5159100 or struct.unpack_from('<IIIIIIIQ', data) != (
            0, 0, 4, 0, 20, key, 12, 5159100 - 36):
        raise ValueError('Expected a western MHGU Switch/Recomp save')
    base = 36 + struct.unpack_from('<I', data, 0x34 + (slot - 1) * 4)[0]
    if base != (0x18cc9c, 0x2ac560, 0x3cbe24)[slot - 1] or not data[base]:
        raise ValueError('Unexpected or empty character slot')
    return base


def repair(data, base, groups):
    clear_bits, set_bits = base + 0x2c77, base + 0x3187
    def bit(offset, index):
        return data[offset + index // 8] & (1 << (index % 8))

    missing = [g for g in sorted(groups) if not bit(set_bits, g)
               and all(bit(clear_bits, i) for i in groups[g])]
    result = bytearray(data)
    for g in missing:
        result[set_bits + g // 8] |= 1 << (g % 8)
    return missing, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Directory containing system and system_backup')
    parser.add_argument('--slot', type=int, choices=(1, 2, 3), default=1)
    parser.add_argument('--output', type=Path, help='New directory for repaired copies. Omit to audit only.')
    args = parser.parse_args()
    try:
        originals = {name: (args.source / name).read_bytes() for name in SYSTEM_KEYS}
        bases = {name: character_base(data, args.slot, SYSTEM_KEYS[name]) for name, data in originals.items()}
        if originals['system'][36:] != originals['system_backup'][36:]:
            raise ValueError('The primary and backup bodies differ. Audit a matching snapshot first.')
        groups = membership()
        repaired = {name: repair(data, bases[name], groups) for name, data in originals.items()}
        missing = repaired['system'][0]
        print(f'Missing ordinary quest sets: {len(missing)} ({", ".join(map(str, missing))})')
        if args.output is not None:
            args.output.mkdir(exist_ok=False)
            for name, (_, data) in repaired.items():
                with (args.output / name).open('xb') as out:
                    out.write(data)
            print(f'Wrote a new save copy to {args.output.resolve()}')
    except (ValueError, OSError) as ex:
        parser.exit(1, f'{ex}\n')


if __name__ == '__main__':
    main()
