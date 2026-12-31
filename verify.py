from local import *
import copy

ranges = json.loads((base / "scene_ranges.ann5.json").read_text("utf8"))


def clean(nodes):
    a = copy.deepcopy(nodes)
    for e in walk(a):
        e["Id"] = 0
    return a


def expand(nodes, answers, initial=None):
    result = []
    select = initial

    def run(ops):
        nonlocal select
        i = 0
        while i < len(ops):
            e = ops[i]
            if (
                e["Name"] == "flag_set"
                and i + 1 < len(ops)
                and ops[i + 1]["Name"] == "choices"
                and ops[i + 1]["Contents"][0].startswith("$KA_PC22_")
            ):
                assert [t["Name"] for t in ops[i : i + 4]] == [
                    "flag_set",
                    "choices",
                    "flag_number",
                    "flag_set",
                ]
                select = next(answers)
                i += 4
                continue
            if e["Name"] == "==" and e["Contents"][0] == "select" and len(e["Elements"]) == 1:
                if str(select) == e["Contents"][1] and run(e["Elements"][0]["Elements"]):
                    return True
            else:
                result.append(e)
                if e["Name"] == "file_change" or (
                    e["Name"] == "=="
                    and e["Contents"][0] == "select"
                    and len([t for t in walk([e]) if t["Name"] == "file_change"]) == 2
                ):
                    return True
            i += 1

    run(nodes)
    assert next(answers, None) is None
    return result


def msg(ops):
    return [t["Contents"][0] for t in walk(ops) if t["Name"] == "maintxt_print"]


def split(address):
    q, n = address.split(" /")
    return q, int(n.split("#")[-1])


def check_replay(nodes, answers=()):
    keys = [
        e["Contents"][0]
        for e in walk(nodes)
        if e["Name"] == "rp_flag_set" and e["Contents"][0].startswith("RP_pc22_")
    ]
    if not config.get("gallery", True):
        assert not keys
        return
    (key,) = keys
    (fn,) = msgpack.unpackb(steam_data(pack / (key + ".bundle")))["Functions"]
    assert fn["Name"] == key
    ops = expand(fn["Elements"], iter(answers))
    assert ops[0]["Name"] == "flag_set" and ops[0]["Contents"] == ["200", "1"]
    assert clean(ops[-4:]) == clean(es("rp_toya_12_end"))
    assert msg(ops) == [k for k in msg(nodes) if k.startswith(("$KA_PC22_", "$KA_ANN5_"))]


def check(folder):
    count = 0
    for i in sorted(set(r[0] for r in ranges)):
        rr = [r for r in ranges if r[0] == i]
        q = split(rr[0][3])[0]
        f = folder / ("pc22_v5_" + q + ".bundle")
        ops = msgpack.unpackb(steam_data(f))["Functions"][0]["Elements"]
        native = es(q)
        assert clean(expand(ops, iter([0] * len(rr)))) == clean(native), q
        count += 1
        for j, r in enumerate(rr):
            insertion = r[4] == "纯插入"
            for mode in ([0] if insertion else [0, 1]):
                result = expand(
                    ops,
                    iter([0] * j + [1] + ([] if insertion else [mode]) + [0] * (len(rr) - j - 1)),
                )
                check_replay(result)
                pc = [k for k in msg(result) if k.startswith("$KA_PC22_")]
                assert len(pc) == r[5] and len(set(pc)) == len(pc)
                steamkeys = [k for k in msg(result) if k not in pc]
                if not mode:
                    assert steamkeys == msg(native), r
                else:
                    _, start = split(r[3])
                    end, n = split(r[4])
                    if q != end:
                        assert (
                            result[-1]["Name"] == "file_change" and result[-1]["Contents"][1] == end
                        )
                        f = folder / ("pc22_v5_" + end + ".bundle")
                        join = msgpack.unpackb(steam_data(f))["Functions"][0]["Elements"]
                        assert join[0]["Contents"] == ["select", "select"]
                        assert clean(expand(join[1:], iter([]), 0)) == clean(es(end))
                        assert msg(join) == msg(es(end))
                        result += expand(join[1:], iter([]), 1)
                        steamkeys = [k for k in msg(result) if k not in pc]
                    assert steamkeys == msg(native)[: start - 1] + msg(es(end))[n:], r
                    if q != end:
                        b = es(end)
                        pos = [idx for idx, t in enumerate(b) if t["Name"] == "maintxt_print"][
                            n - 1
                        ] + 2
                        assert clean(result[-len(b[pos:]) :]) == clean(b[pos:]), r
                count += 1
    print(f"初代  {count} 条路径通过")


folder = pack
check(folder)
report = json.loads((base / "ann5_report.json").read_text("utf8")) if ann else []
count = 0
for r in report:
    q = r["q"]
    native = es(q)
    ops = msgpack.unpackb(steam_data(folder / ("pc22_v5_" + q + ".bundle")))["Functions"][0][
        "Elements"
    ]
    assert clean(expand(ops, iter([0]))) == clean(native), q
    count += 1
    for inner in ([[0], [1]] if r["i"] == 174 else [[]]):
        for opt in ([[0], [1]] if r["lo"] != r["hi"] else [[]]):
            result = expand(ops, iter([1] + inner + opt))
            check_replay(result, inner)
            official = [t for t in msg(result) if not t.startswith("$KA_ANN5_")]
            assert official == msg(
                native if opt != [1] else native[: r["lo"]] + native[r["hi"] :]
            ), q
            assert len(msg(result)) > len(official)

            def flags(nodes):
                return [
                    (e["Name"], e["Contents"])
                    for e in walk(nodes)
                    if e["Name"]
                    in ["rp_flag_set", "spflag_set", "adv_flag_change", "game_end", "file_change"]
                ]

            expected = (
                [("rp_flag_set", ["RP_pc22_ann" + str(r["i"])])]
                if config.get("gallery", True)
                else []
            )
            actions = flags(result)
            assert [a for a in actions if a in expected] == expected
            assert [a for a in actions if a not in expected] == flags(native), q
            if inner:
                assert ("$KA_ANN5_174_0041" in msg(result)) == (inner == [0])
                assert ("$KA_ANN5_174_0051" in msg(result)) == (inner == [1])
            count += 1
if ann:
    print(f"五周年  {count} 条路径通过")
