def load(k):
    return msgpack.unpackb(steam_data(files[k]), strict_map_key=False)


def es(k):
    return load(k)["Functions"][0]["Elements"]


def walk(nodes):
    for x in nodes or []:
        yield x
        yield from walk(x["Elements"])


from formats import *
from compat import routes, steamfiles

base = Path.cwd()
pack = base / "PCExtra"
pack.mkdir(exist_ok=True)
config = json.loads((base / "settings.json").read_text("utf8"))
pc = Path(config["pc"]) if config["pc"] else None
ann = Path(config["ann"]) if config["ann"] else None
steam = Path(config["steam"]) / "Benihana_Data/StreamingAssets"
aa = steam / "aa"
orig = {k: aa / k if k == "catalog.json" else aa / "StandaloneWindows64" / k for k in steamfiles}
if (aa / "PCExtra").is_dir():
    import hashlib

    orig["catalog.json"] = aa / "RedFlower.original.json"
    assert (
        hashlib.sha256(orig["catalog.json"].read_bytes()).hexdigest() == steamfiles["catalog.json"]
    )
files = {
    p.name.split("#")[-1].split("_assets")[0]: p
    for p in (aa / "StandaloneWindows64").glob("advscripts*#*_assets*")
}
nums = [134, 136, 137, *range(138, 145), 174, 175, 204]


def loadrows(tag, key):
    return json.loads((base / (tag + "_json") / (key + ".json")).read_text("utf-8-sig"))


def desc(tag):
    result = {}
    for row in (base / (tag + ".params")).read_text("utf-8-sig").splitlines():
        key, *values = row.split()
        offsets = [int(t) for t in values if ":" not in t]
        groups = [[] for _ in range(len(offsets) + 1)]
        for t in values:
            if ":" in t:
                offset, value = t.split(":", 1)
                groups[bisect.bisect_right(offsets, int(offset))].append(value)
        result[key] = (offsets, groups)
    return result


def create():
    original = desc("org")
    chinese = None if config.get("jp_only") else desc("pc")
    G = []
    D = []
    voices = {name[:-4].decode("ascii", "replace") for name, *_ in directory(pc / "voice.ypf")}
    for index, (ids, route) in enumerate(routes, 1):
        rows = []
        for num in ids:
            key = f"yst{num:05}"
            jp = loadrows("org", key)
            offsets, groups = original[key]
            assert len(offsets) == len(jp), key
            if chinese is None:
                paired = dict(zip(offsets, jp))
            else:
                cn = loadrows("cn", key)
                cn_off = chinese[key][0]
                assert len(cn_off) == len(cn), key
                same = (base / "pc" / (key + ".ybn")).read_bytes()[8:20] == (
                    base / "org" / (key + ".ybn")
                ).read_bytes()[8:20]
                assert same or len(cn) == len(jp)
                paired = dict(zip(cn_off if same else offsets, cn))
            for j, (row, addr) in enumerate(zip(jp, offsets)):
                h = groups[j]
                screens = [(t, h[n + 1]) for n, t in enumerate(h[:-1]) if t in ("MAC.EV", "MAC.BG")]
                rows.append(
                    dict(
                        id=key + "#" + str(j + 1),
                        ja=row["message"],
                        zh=paired.get(addr, {}).get("message", ""),
                        speaker=row.get("name", ""),
                        params=h,
                        screen=screens,
                        voice=[t.lower() for t in h if t.lower() in voices],
                    )
                )
        G.append(dict(title=str(index), role=route[0], route=route, lines=rows))
        A = [[r["id"]] for r in rows if re.sub(r"[\s「」『』]|\\[rRcC]", "", r["ja"])]
        B = [
            [q + " / 0#" + str(n + 1)]
            for q in route
            for n in range(sum(e["Name"] == "maintxt_print" for e in es(q)))
        ]
        D.append(dict(a=A, b=B))
    return G, D


G, D = [], []
if pc and (base / "org.params").exists():
    G, D = create()
if ann and (base / "anniversary.params").exists():
    ann_params = desc("anniversary")
    lines = {
        i: [(r.get("name", ""), r["message"]) for r in loadrows("anniversary", f"yst{i:05}")]
        for i in nums
    }

    def params(i):
        offsets, groups = ann_params[f"yst{i:05}"]
        assert len(lines[i]) == len(offsets)
        return groups
