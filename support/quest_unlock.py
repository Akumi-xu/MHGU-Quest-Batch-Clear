"""Decode the branches of GU 1.4.0's stock check_quest_unlocked script."""
from bisect import bisect_right
from collections import defaultdict
import json


# Terms retain the member offsets of the instructions that read each value.
READS = {
    0x41: "progress_flag",
    0x76: "quest_clear_flag",
    0x7E: "progress_tier_994",
    0x9E: "quest_category_all_cleared",
    0xA8: "save_counter_13954",
}
RETURNS = {0x01: None, 0x02: -1, 0x03: 1, 0x04: 0}


def rank_span(gates):
    lower = None
    upper = None
    other = []
    for gate in gates:
        terms, comparison, value, _ = gate
        if len(terms) == 1 and terms[0][0] == "hunter_rank" and comparison in (">=", "<"):
            if comparison == ">=" and (lower is None or value > lower[2]):
                lower = gate
            elif comparison == "<" and (upper is None or value < upper[2]):
                upper = gate
        else:
            other.append(gate)
    return lower, upper, other


def merge_rank_routes(routes):
    """Merge adjacent HR intervals that end at the same command with the same remaining tests."""
    groups = {}
    for match, ret, result, gates in routes:
        lower, upper, other = rank_span(gates)
        start = lower[2] if lower else 0
        stop = upper[2] if upper else 65536
        if start < stop:
            key = match, ret, result, json.dumps(other,separators=(",",":"))
            groups.setdefault(key, []).append((start, stop, lower, upper))
    for (match, ret, result, other), spans in groups.items():
        spans.sort(key=lambda span: span[:2])
        _, stop, lower, upper = spans[0]
        for next_start, next_stop, next_lower, next_upper in spans[1:]:
            if next_start > stop:
                yield match, ret, result, [gate for gate in (lower, upper) if gate] + json.loads(other)
                stop, lower, upper = next_stop, next_lower, next_upper
            elif next_stop > stop:
                stop, upper = next_stop, next_upper
        yield match, ret, result, [gate for gate in (lower, upper) if gate] + json.loads(other)


def trace_unlock(commands, markers, quest_no):
    pending = [(0, {}, [], None)]
    while pending:
        pc, work, gates, match = pending.pop()
        while pc < len(commands):
            slot, offset, op, p1, p2 = commands[pc]
            pc += 1

            def after(marker):
                return markers[marker][bisect_right(markers[marker], slot)] + 1

            if op == 0x20 and p1 == "[WORK0]" and quest_no >= int(p2):
                pc = after(0x24)
            elif op == 0x0E and p1 == "[WORK0]" and quest_no == int(p2 or "0"):
                match = slot
                pc = after(0x26)
            elif op == 0x27:
                pc = after(0x23)
            elif op in (0x13, 0x16):
                if p1 != "[HR]":
                    raise ValueError(f"Unsupported quest-branch input {p1}")
                terms = [("hunter_rank", None, offset)]
                alternate = gates + [(terms, "<", int(p2), offset)]
                pending.append((after(0x23 if op == 0x13 else 0x26), work.copy(), alternate, match))
                gates.append((terms, ">=", int(p2), offset))
            elif op in READS:
                target = p1 if op == 0xA8 else "[WORK1]"
                argument = int(p1) if op in (0x41, 0x76, 0x9E) else None
                work[target] = [(READS[op], argument, offset)]
            elif op == 0x52 and p2 == "0":
                work[p1] = []
            elif op == 0x07 and p1 == "0":
                work["[WORK2]"] = []
            elif op == 0x50:
                work[p1] = work.get(p1, []) + work[p2]
            elif op in (0xA1, 0xA7):
                if p1 == "[HR]":
                    terms = [("hunter_rank", None, offset)]
                elif p1 == "[FESTA_HR]":
                    terms = [("festa_rank", None, offset)]
                else:
                    terms = work[p1]
                test = "==" if op == 0xA1 else ">="
                fail = "!=" if op == 0xA1 else "<"
                yield match, slot, 0, gates + [(terms, fail, int(p2), offset)]
                gates.append((terms, test, int(p2), offset))
            elif op in RETURNS:
                yield match, slot, RETURNS[op], gates
                break
            elif op not in (0x0E, 0x20, 0x23, 0x24, 0x25, 0x26):
                raise ValueError(f"Unsupported quest unlock opcode {op:#04x} at {slot}")


def build_quest_unlock(db):
    db.executescript("""
        CREATE TABLE quest_unlock_routes(
          quest_no INTEGER,route_no INTEGER,compare_slot INTEGER,compare_offset INTEGER,
          return_slot INTEGER,return_offset INTEGER,
          result INTEGER,conditions_json TEXT NOT NULL,PRIMARY KEY(quest_no,route_no)) WITHOUT ROWID;
        CREATE VIEW quest_unlock_requirements AS
          SELECT r.quest_no,q.quest_name,r.route_no,r.compare_slot,r.compare_offset,r.return_slot,r.return_offset,
            json_extract(g.value,'$[1]') AS comparator,
            json_extract(g.value,'$[2]') AS threshold,
            json_extract(g.value,'$[3]') AS check_offset,g.key AS check_no,
            t.key AS term_no,json_extract(t.value,'$[0]') AS source_kind,
            json_extract(t.value,'$[1]') AS source_id,
            json_extract(t.value,'$[2]') AS source_offset
          FROM quest_unlock_routes r
          LEFT JOIN quest_overview q ON q.quest_key=printf('%07d',r.quest_no)
          LEFT JOIN json_each(r.conditions_json) g
          LEFT JOIN json_each(json_extract(g.value,'$[0]')) t
          WHERE r.result=1;
    """)
    commands = db.execute("""
        SELECT slot,member_offset,mCommand,mParam1,mParam2
        FROM common_script_commands
        WHERE archive='nativeNX/loc/arc/result.arc' AND member='script/check_quest_unlocked'
        ORDER BY slot
    """).fetchall()
    if not commands:
        return
    markers = defaultdict(list)
    quest_ids = set()
    for index, (slot, _, op, p1, p2) in enumerate(commands):
        if slot != index:
            raise ValueError(f"Missing quest unlock instruction at {index}")
        if op in (0x23, 0x24, 0x26):
            markers[op].append(slot)
        if op == 0x0E and p1 == "[WORK0]" and p2:
            quest_ids.add(int(p2))
    for quest_no in sorted(quest_ids):
        routes = merge_rank_routes(trace_unlock(commands, markers, quest_no))
        for route_no, (match, ret, result, gates) in enumerate(routes):
            compare_offset = commands[match][1] if match is not None else None
            db.execute("INSERT INTO quest_unlock_routes VALUES(?,?,?,?,?,?,?,?)",
                       (quest_no,route_no,match,compare_offset,ret,commands[ret][1],
                        result,json.dumps(gates,separators=(",",":"))))
