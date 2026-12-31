"""Native replay entries. Keep official IDs stable and unlock only on clip completion."""

from collections import Counter

from ann5_common import batch, cmd, emit, es, walk

from event_grid import CAPACITY


def parent_label(route):
    labels = {e["Contents"][0] for q in route for e in walk(es(q)) if e["Name"] == "rp_flag_set"}
    assert len(labels) == 1, (route, labels)
    return labels.pop()


class Replays:
    def __init__(self, rows):
        self.rows = rows
        self.parents = {row["JumpLabel"]: row for row in rows}
        self.order = Counter()
        for row in rows:
            category = row["CategoryId"]
            self.order[category] = max(self.order[category], row["SortingOrder"])
        self.last_id = max(row["Id"] for row in rows)
        self.entries = set()

    def finish(self):
        assert max(self.order.values()) <= CAPACITY
        assert len({(r["CategoryId"], r["SortingOrder"]) for r in self.rows}) == len(self.rows)
        return self.rows

    def add(self, parent, code, clip, state, suffix=""):
        key = "RP_pc22_" + code
        assert key not in self.entries and key not in self.parents
        row = self.parents[parent].copy()
        category = row["CategoryId"]
        self.order[category] += 1
        self.last_id += 1
        row.update(
            Id=self.last_id,
            SortingOrder=self.order[category],
            JumpLabel=key,
            StartFile=key + ".txt",
        )
        edition = "5th" if code.startswith("ann") else "PC"
        for field in ("Name_Ja", "Name_En", "Name_Zc", "Name_Zt"):
            row[field] = f"18+ {row[field]} {edition}{suffix}"
        self.rows.append(row)
        self.entries.add(key)

        # Restore only ambience that the clip does not set before its first line.
        initial = set()
        for e in clip:
            if e["Name"] == "maintxt_print":
                break
            initial.add(e["Name"].split("_")[0])
        ops = [cmd("flag_set", 200, 1)]
        for e in state:
            kind = e["Name"].split("_")[0]
            if kind in {"change", "bgm"} and kind not in initial:
                ops.extend([e, batch])
        assert not any(
            e["Name"] in {"file_change", "game_end", "rp_flag_set", "adv_flag_change", "spflag_set"}
            for e in walk(clip)
        )
        emit(key, ops + clip + es("rp_toya_12_end"))
        return cmd("rp_flag_set", key)
