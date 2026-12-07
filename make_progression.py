"""Derive the standalone plugin's progression table from the local GU 1.4.0 data."""
import argparse
from collections import defaultdict
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'support'))
from arc_tool import read_entries, unpack_one
from quest_unlock import trace_unlock

# The original rotation table (main + 0x162cde4) includes first-clear variants.
ROTATING = {
    308, 309, 319, 320, 324, 325, 329, 330, 618, 619, 633, 634, 635, 730, 915, 937,
    1005, 1009, 1011, 1020, 1021, 1022, 1045, 1053, 10329, 10330, 10331, 10332, 10333,
    10641, 10642, 10643, 10756, 10757, 10758, 10759, 10760, 10761, 11316, 11317, 11318,
    11401, 11412, 11413, 11414, 11415, 11416, 11417, 11458, 11459, 11460,
}
VILLAGE_ADVANCED = set(range(622, 642)) | {
    1009, 1011, 1012, 1013, 1027, 1028, 1029, 1030, 1040, 1041, 1042, 1044, 1045, 1051, 1052, 1055,
}
EXCLUDED_HUB_COMBINED = {
    10434, 10543, 10544, 10545, 10546, 10670, 10671, 10768, 10770, 10771, 10772, 10773, 10774,
}
STORY_MOVIES = {504, 508, 510, 601, 620, 1005, 1053, 10722, 11432}


def archive_member(path, name):
    data, _, rows = read_entries(path)
    row = next(row for row in rows if row['name'].replace('\\', '/') == name)
    return unpack_one(data, row)[0]


def unlock_dependencies(data):
    commands, markers, ids = [], defaultdict(list), set()
    pos = 8
    for index in range(struct.unpack_from('<I', data, 4)[0]):
        start, op = pos, data[pos + 4]
        pos += 5
        args = []
        for _ in range(2):
            end = data.index(0, pos)
            args.append(data[pos:end].decode())
            pos = end + 1
        commands.append((index, start, op, *args))
        if op in (0x23, 0x24, 0x26):
            markers[op].append(index)
        if op == 0x0e and args[0] == '[WORK0]' and args[1]:
            ids.add(int(args[1]))
    dependencies = set()
    for quest in sorted(ids):
        for _, _, result, checks in trace_unlock(commands, markers, quest):
            if result == 1:
                for terms, _, _, _ in checks:
                    dependencies.update(q for kind, q, _ in terms if kind == 'quest_clear_flag')
    return dependencies


def npc_dependencies(romfs):
    """Read the active clear conditions in every stock conversation block."""
    files = sorted((romfs / 'table/npc/script').glob('npc_*_td.ntd'))
    if len(files) != 171:
        raise ValueError('Expected 171 GU 1.4.0 NPC talk tables')
    quest_offset = {10002: 10000, 10003: 100000, 10004: 40000}
    dependencies = set()
    for file in files:
        data = file.read_bytes()
        version, count = struct.unpack_from('<II', data)
        if version != 0x3f800000 or len(data) != 8 + 37 * count:
            raise ValueError(f'Unexpected NPC talk format: {file}')
        reading = True
        for offset in range(8, len(data), 37):
            for condition in range(offset + 9, offset + 27, 6):
                op, a, b = struct.unpack_from('<HHh', data, condition)
                if not op:
                    reading = False
                if not reading:
                    break
                if op in (11, 12, 18, 19):
                    dependencies.add(b + quest_offset.get(a, 0))
            if data[offset + 4] in (2, 7, 8, 10, 14, 15):
                reading = True
    return dependencies


def quest_sets(quest, group, board):
    if quest >= 1_000_000 or 47 <= group <= 86 and group % 2 == 0:
        return []
    kind, rank = (quest // 10000) % 10, (quest // 100) % 100
    prowler = quest >= 100000
    if kind == 0:
        if rank <= 6:
            if prowler:
                return [rank + 12, 38]
            sets = [rank - 1, rank + 12]
            if 1 <= board <= 8:
                sets.append({1: 42, 2: 43, 3: 44, 4: 41}[(board - 1) % 4 + 1])
            if quest not in VILLAGE_ADVANCED:
                sets.append(48)
            return sets
        sets = [rank + 51]
        sets += [70] if prowler else [rank + 47]
        if not prowler and quest not in VILLAGE_ADVANCED:
            sets.append(99)
        return sets
    if kind == 1:
        if rank <= 7:
            if prowler:
                return [rank + 18, 39 if rank <= 3 else 40]
            sets = [rank + 5]
            if quest not in EXCLUDED_HUB_COMBINED:
                sets.append(rank + 18)
            return sets
        return [rank + 55, 71 if prowler else rank + 51]
    if kind == 2:
        # Low-rank Arena entries are the first seven hunter and three Prowler IDs.
        return [45, 98] if quest % 100 <= (3 if prowler else 7) else [98]
    if kind == 4:
        if quest % 100 == 16:
            return [79 + rank]
        return [25 + rank if rank <= 12 else 59 + rank]
    return []


def build_profile(romfs):
    romfs = romfs / 'nativeNX'
    common = romfs / 'loc/arc/village/common.arc'
    qdata = archive_member(common, 'quest/quest_group')
    assert struct.unpack_from('<II', qdata) == (0x40800000, 1509)
    assert len(qdata) == 8 + 1509 * 7
    directory = list(struct.iter_unpack('<IBBB', qdata[8:]))
    prereqs = unlock_dependencies(archive_member(common, 'script/check_quest_unlocked'))
    prereqs.update(npc_dependencies(romfs))
    requests = (romfs / 'table/activityData.atd').read_bytes()
    assert struct.unpack_from('<II', requests) == (0x40a00000, 184)
    assert len(requests) == 8 + 184 * 55
    request_quests = set()
    for off in range(8, len(requests), 55):
        q, prior = struct.unpack_from('<II', requests, off + 0x16)
        if requests[off + 4] == 0:
            request_quests.add(q)
        if prior:
            prereqs.add(prior)

    profile, seen = [], set()
    for index, (quest, group, _, _) in enumerate(directory):
        if not quest or quest in seen:
            continue
        seen.add(quest)
        kind = quest // 10000 % 10
        board = 0
        if kind == 0 and quest < 1000:
            board = (romfs / f'loc/quest/questData/questData_{quest:07d}.ext').read_bytes()[0x11]
        sets = sorted(quest_sets(quest, group, board))
        if quest in STORY_MOVIES or 0 < group <= 86:
            reason = 'story'
        elif quest in request_quests or board in (5, 6, 7, 8, 12):
            reason = 'request'
        elif quest in prereqs or quest in VILLAGE_ADVANCED or quest in ROTATING:
            reason = 'unlock'
        elif quest >= 1_000_000 or kind not in (0, 1):
            reason = 'special'
        else:
            reason = 'ordinary'
        profile.append((index, quest, sets, reason))
    return profile


def emit(profile):
    reasons = {'ordinary': 0, 'story': 1, 'request': 2, 'unlock': 3, 'special': 4}
    lines = ['/* Generated by make_progression.py from GU 1.4.0. */',
             'static const QuestProgress progression[1509] = {']
    for index, quest, sets, reason in profile:
        groups = ','.join(map(str, sets + [255] * (4 - len(sets))))
        lines.append(f'    [{index}] = {{{quest}, {{{groups}}}, {reasons[reason]}}},')
    return '\n'.join(lines + ['};', ''])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('romfs', type=Path)
    arguments = parser.parse_args()
    (HERE / 'progression.inc').write_text(emit(build_profile(arguments.romfs)), encoding='ascii', newline='\n')
