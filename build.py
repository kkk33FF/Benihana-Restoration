from ann5_common import *
from local import D, config
from replays import Replays, parent_label

gallery = Replays(database.read("Event")) if config.get("gallery", True) else None

# Coordinates are half-open, on normalized JP rows. Menu targets never change route flags.
ranges = {
    1: [(251, 258, 245, 245)],
    2: [(229, 475, 234, 358)],
    3: [(343, 539, 301, 436)],
    4: [(60, 159, 57, 61), (165, 174, 67, 67)],
    5: [(38, 145, 81, 284)],
    6: [(337, 568, 457, 557)],
    7: [(154, 360, 150, 154)],
    8: [(189, 236, 187, 188)],
    9: [(354, 584, 336, 416)],
    10: [(66, 397, 141, 218)],
    11: [(267, 476, 262, 363)],
    12: [(21, 344, 21, 105)],
    13: [(47, 224, 47, 258)],
    16: [(30, 51, 145, 152)],
    17: [(101, 355, 100, 178)],
    18: [(192, 347, 281, 320)],
    19: [(204, 402, 202, 354)],
    20: [(99, 292, 100, 218)],
    21: [(141, 149, 139, 139), (157, 350, 147, 238)],
    22: [(87, 93, 165, 170), (127, 133, 204, 206), (154, 273, 228, 287)],
}
report = []
review = []
tests = []
joins = {}


def prompt(keys):
    nodes = copy.deepcopy(es("name_t2_3c")[-4:-1])
    nodes[1]["Contents"] = keys
    return nodes + [reset]


def when(v, body):
    cond = copy.deepcopy(es("name_t2_3c")[-1])
    cond["Contents"][1] = str(v)
    cond["Elements"] = cond["Elements"][:1]
    cond["Elements"][0]["Elements"] = body
    return cond


localout = labels(
    "SCENE",
    ("この場面をSteam版で読む", "阅读这段对应的 Steam 剧情"),
    ("合流地点へ進む", "直接继续后续剧情"),
)
insertkeys = labels(
    "ONLY",
    ("そのまま進む", "继续 Steam 剧情"),
    ("PC版の追加場面を見る（18歳以上）", "阅读初代追加片段（18 岁以上）"),
)


def point(y, index, after):
    q, pos = y["b"][index][0].split(" /")
    n = int(pos.split("#")[1])
    ops = es(q)
    lines = [j for j, e in enumerate(ops) if e["Name"] == "maintxt_print"]
    assert len(lines) == sum(r[0].split(" /")[0] == q for r in y["b"]), (q, len(lines))
    if not after and n == 1:
        k = 0
        while k < len(ops) and ops[k]["Name"] in ("wait", "batch", "flag_set"):
            k += 1
    else:
        k = lines[n - 1 if after else n - 2] + 1
        assert ops[k]["Name"] == "batch", (q, k, ops[k])
        k += 1
    return q, k


def restore(a):
    saved = {}
    for e in a:
        name = e["Name"]
        if name in ("change_background", "change_background_ev"):
            saved["bg"] = e
            saved.pop("chara", None)
        if name in ("bgm_play", "bgm_stop"):
            saved["music"] = e
        if name == "chara_app_all":
            saved["chara"] = e
        if name in ("chara_off_all", "chara_del_all"):
            saved.pop("chara", None)
    return [t for e in saved.values() for t in (e, batch)]


def textkeys(ops):
    return [e["Contents"][0] for e in walk(ops) if e["Name"] == "maintxt_print"]


def make(i, x, y):
    if i not in ranges:
        report.append([i, x["role"], x["title"], x["route"][0], "保留官方 · 待核", 0])
        return
    blocks = make_lines(x, i)
    indices = {r["id"]: j for j, r in enumerate(x["lines"], 1)}
    total = 0
    edits = []
    for l, r, u, v in ranges[i]:
        lo = indices[y["a"][l][0]]
        hi = indices[y["a"][r - 1][0]]
        pc = [e for b in blocks[lo : hi + 1] for e in b]
        assert all(t["zh"] for t in x["lines"][lo - 1 : hi])
        q, k = point(y, u, False)
        end, z = point(y, v - 1, True) if v != u else (q, k)
        a = es(q)
        b = es(end)
        cross = q != end
        stop = len(a) if cross else z
        cut = a[k:stop]
        assert not any(
            e["Name"] in ("choices", "spflag_set", "adv_flag_change", "rp_flag_set", "game_end")
            for e in walk(cut)
        ), (i, q)

        def history(script, offset):
            route = x["route"]
            prior = [e for key in route[: route.index(script)] for e in es(key)]
            return restore(prior + es(script)[:offset])

        touched = {e["Name"] for e in pc}

        def filtered(state):
            return [
                v
                for j in range(0, len(state), 2)
                if (
                    ("bgm_play" in touched)
                    if state[j]["Name"].startswith("bgm")
                    else bool(touched & {"change_background_ev", "change_background"})
                )
                for v in state[j : j + 2]
            ]

        before = filtered(history(q, k))
        after = history(end, z)
        if i == 3:
            before = [
                cmd("change_background", "toya_yoru", 300),
                batch,
                cmd("bgm_play", "shizuka", 0),
                batch,
                a[148],
                batch,
            ]
            after = []
        if (
            not cross
            and z < len(b)
            and b[z]["Name"] in ("bgm_stop", "change_background", "change_background_ev")
        ):
            after = []
        if i == 8:
            pc = [cmd("change_background_ev", "pc22_13c", 250), batch] + pc
            before = history(q, k)

        if gallery:
            part = len(edits) + 1
            suffix = f"·{part}" if len(ranges[i]) > 1 else ""
            unlock = gallery.add(
                parent_label(x["route"]), f"pc{i:02}_{part}", pc, history(q, k), suffix
            )
            pc = pc + [unlock]
        if i == 3:
            assert (k, z, lo, hi) == (154, 686, 345, 540), (k, z, lo, hi)
        if u == v:
            node = prompt(insertkeys) + [when(1, pc + before)]
        else:
            if cross:
                route = x["route"]
                middle = route[route.index(q) + 1 : route.index(end)]
                for sub in [es(t) for t in middle] + [b[:z]]:
                    assert not any(
                        e["Name"]
                        in ("spflag_set", "rp_flag_set", "adv_flag_change", "choices", "game_end")
                        for e in walk(sub)
                    ), (i, middle)
                # Read the engine's last choice, never set a new persistent story flag.
                assert not any(
                    e["Name"] == "choices" or "select" in (e["Contents"] or [])
                    for ops in [cut] + [es(t) for t in middle] + [b[:z]]
                    for e in walk(ops)
                )
                assert end not in joins
                joins[end] = (z, b)
                emit(end, [cmd("flag_number", "select", "select"), when(0, b[:z])] + b[z:])
                join = after + [jump(end)]
                node = (
                    prompt(enter)
                    + [when(1, pc + prompt(localout) + [when(0, before or [reset]), when(1, join)])]
                    + cut
                )
            else:
                node = prompt(enter) + [
                    when(
                        1,
                        pc
                        + prompt(localout)
                        + [when(0, before or [reset]), when(1, after or [reset])],
                    ),
                    when(0, cut),
                ]
        edits.append((k, stop, node))
        total += len(textkeys(pc))
        review.append(
            [
                i,
                y["a"][l][0],
                y["a"][r - 1][0],
                y["b"][u][0],
                y["b"][v - 1][0] if u < v else "纯插入",
                len(textkeys(pc)),
                0,
            ]
        )
        tests.append((q, k, stop, node, pc, cut, cross, b[z:], u == v))

    assert len({row[3].split(" /")[0] for row in review if row[0] == i}) == 1
    modified = list(a)
    prev = len(a)
    for k, stop, node in reversed(edits):
        assert stop <= prev
        modified[k:stop] = node
        prev = k
    emit(q, modified)
    report.append([i, x["role"], x["title"], q, end, total])


for i, x in enumerate(G, 1):
    make(i, x, D[i - 1])


# Simulate local menus; native branches are checked structurally without forcing a choice.
def simulate(nodes, answers):
    ans = iter(answers)
    state = None
    out = []

    def run(nodes):
        nonlocal state
        for e in nodes:
            if e["Name"] == "choices" and e["Contents"][0].startswith("$KA_PC22_"):
                state = next(ans)
                continue
            if e["Name"] == "==" and e["Contents"][0] == "select" and len(e["Elements"]) == 1:
                if state == int(e["Contents"][1]):
                    run(e["Elements"][0]["Elements"])
            elif e["Name"] == "maintxt_print":
                out.append(e["Contents"][0])

    run(nodes)
    assert next(ans, None) is None
    return out


for q, k, z, node, pc, cut, cross, tail, insert in tests:
    assert simulate(node, [0]) == textkeys(cut), q
    if insert:
        assert simulate(node, [1]) == textkeys(pc)
    else:
        assert simulate(node, [1, 0]) == textkeys(pc) + textkeys(cut), q
        check = node[:5] if cross else node
        assert simulate(check, [1, 1]) == textkeys(pc), q
        if cross:
            assert (
                check[-1]["Elements"][0]["Elements"][-1]["Elements"][0]["Elements"][-1]["Name"]
                == "file_change"
            )
for q, ops in scripts.items():
    if gallery and q in gallery.entries:
        continue
    if q in joins:
        assert textkeys(ops) == textkeys(es(q))
        continue
    count = sum(t[0] == q for t in tests)
    assert simulate(ops, [0] * count) == textkeys(es(q)), q
if ann:
    import runpy

    runpy.run_module("insert", init_globals=globals())
used = {
    v
    for ops in scripts.values()
    for e in walk(ops)
    if e["Name"] in ("maintxt_print", "choices")
    for v in e["Contents"]
}
table[:] = [r for r in table if not r["SerialId"].startswith("$KA_PC22_") or r["SerialId"] in used]
print(f"初代剧情  {len(tests)} 个片段")
(base / "scene_ranges.ann5.json").write_text(
    json.dumps(review, ensure_ascii=False, indent=1), "utf8"
)
assert len(set(x["SerialId"] for x in table)) == len(table)
table.sort(key=lambda x: x["SerialId"])
lookup = {row["SerialId"] for row in table}
changes = {"advLocal": table}
if gallery:
    from event_grid import expand_scene

    changes["Event"] = gallery.finish()
    scene = next((aa / "StandaloneWindows64").glob("scenes-event_scenes_all_*.bundle"))
    expanded = pack / "pc22_event_grid.bundle"
    expand_scene(scene, expanded)
    redirect(scene, expanded.name)
    assert len(gallery.entries) == len(tests) + (12 if ann else 0)
    assert gallery.entries == {
        e["Contents"][0]
        for ops in scripts.values()
        for e in walk(ops)
        if e["Name"] == "rp_flag_set" and e["Contents"][0].startswith("RP_pc22_")
    }
    assert all("AdvScripts/Benihana/#" + key in ids for key in gallery.entries)
    print(f"新增回想  {len(gallery.entries)} 格")
bundle(master, database.replace(**changes), True)
refs = set()
for q, ops in scripts.items():
    for e in walk(ops):
        op = e["Name"]
        v = e["Contents"]
        if op == "file_change":
            target = v[1].lower()
            if target.startswith("pc22_"):
                assert target in scripts and "AdvScripts/Benihana/#" + target in ids
                refs.add(target)
            else:
                assert target in files, (q, target)
        if op in ["choices", "maintxt_print"]:
            assert all(k in lookup for k in v), (q, v)
        if op in ["voice_play", "change_background_ev"] and v[0].startswith("pc22_"):
            assert ("Voice/" if op == "voice_play" else "AdvEventImage/") + v[0] in ids
assert not {q for q in scripts if q.startswith("pc22_")} - refs
for suffix, buf in zip(["Key", "Bucket", "Entry", "Extra"], [K, B, E, X]):
    c["m_" + suffix + "DataString"] = base64.b64encode(buf).decode()
(base / "catalog.ann5.json").write_text(json.dumps(c, separators=(",", ":")), "utf8")
(base / "chapters.ann5.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), "utf8")
