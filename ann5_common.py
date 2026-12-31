from dual_catalog import *
import copy, hashlib, shutil

master = next(v for k, v in orig.items() if k.startswith("defaultlocal"))
raw = next(
    o.read().m_Script
    for o in UnityPy.load(str(master)).objects
    if o.type.name == "TextAsset" and o.byte_size > 100000
).encode("utf8", "surrogateescape")
from master_data import Master

database = Master(raw)
table = database.read("advLocal")
tags = database.read("characterNameTag")
names = {r["Ja"]: "$" + r["SerialId"] for r in tags}
for enabled, index in [(pc, "asset_index.json"), (ann, "ann5_assets.json")]:
    if enabled:
        for spec in json.loads((base / index).read_text("utf8")):
            register(*spec)
from functools import lru_cache

es = lru_cache(None)(es)


def bundle(p, buf, ismaster=False, q=None):
    env = UnityPy.load(p.read_bytes())
    obj = next(
        o.read()
        for o in env.objects
        if o.type.name == "TextAsset" and (not ismaster or o.byte_size > 100000)
    )
    obj.m_Script = buf.decode("utf8", "surrogateescape")
    if q:
        obj.m_Name = "pc22・#" + q
        ab = next(o.read() for o in env.objects if o.type.name == "AssetBundle")
        path = "Assets/App/AddressableAssets/AdvScripts/Benihana/" + obj.m_Name + ".bytes"
        ab.m_Container = [(path, ab.m_Container[0][1])]
        h = hashlib.md5(q.encode()).hexdigest()
        ab.m_Name = ab.m_AssetBundleName = h + ".bundle"
        ab.save()
        sf = next(iter(env.file.files.values()))
        sf.name = "CAB-" + h
        env.file.files = {sf.name: sf}
        f = q + ".bundle"
    else:
        f = "pc22_v5_" + p.name.split("#")[-1].split("_assets")[0] + ".bundle"
        redirect(p, f)
    obj.save()
    dest = pack / f
    dest.write_bytes(env.file.save(packer="lz4"))
    if q:
        register(f, h, {"AdvScripts/Benihana/#" + q: path})
    return dest


def ren(nodes, it):
    for x in nodes or []:
        x["Id"] = next(it)
        ren(x["Elements"], it)


scripts = {}


def emit(q, ops):
    assert q not in scripts
    custom = q.startswith(("pc22_", "RP_pc22_"))
    source = "toya12" if custom else q
    d = load(source)
    fn = d["Functions"][0]
    fn["Name"] = q
    fn["Elements"] = copy.deepcopy(ops)
    ren(d["Functions"], iter(range(1, 1000000)))
    b = msgpack.packb(d)
    parts = [b[i : i + 32768] for i in range(0, len(b), 32768)]
    buf = msgpack.packb(
        [msgpack.ExtType(98, b"".join(msgpack.packb(len(t)) for t in parts))]
        + [lz4.block.compress(t, store_size=False) for t in parts]
    )
    dest = bundle(files[source], buf, False, q if custom else None)
    assert steam_data(dest) == b
    scripts[q] = ops


def cmd(op, *a):
    return dict(Id=0, Type=11, Name=op, Contents=list(map(str, a)) or [""], Elements=None)


def jump(q):
    return cmd("file_change", "#" + q, q)


def add(k, ja, ch):
    table.append(dict(SerialId=k, Ja=ja, Ch=ch, En=ja, Tw=ch))
    return k


def labels(code, a, b):
    return [add("$KA_PC22_" + code + "-SEL" + str(i), *t) for i, t in enumerate([a, b], 1)]


enter = labels(
    "IN",
    ("Steam版を読む", "阅读 Steam 原剧情"),
    ("PC初代版を読む（18歳以上）", "阅读 PC 初代剧情（18 岁以上）"),
)
reset = cmd("flag_set", 777, 0)
batch = cmd("batch")
clear = [cmd("bgm_stop", 300), batch, cmd("change_background", "BLACK", 300), batch]
addresses = {k.lower(): k.split("/", 1)[1] for k in ids if k and "/" in k}


def clean(s):
    return s.replace(r"\c", "").replace(r"\r\n", r"\R").strip()


def make_lines(x, i):
    blocks = [[]]
    last = None
    for j, r in enumerate(x["lines"], 1):
        ops = []
        blocks.append(ops)
        if not r["zh"]:
            continue
        prev = x["lines"][j - 2] if j > 1 else None
        if (
            prev
            and any(z.startswith("name_") and z.endswith("b") for z in prev["params"])
            and any(z.startswith("name_") and z.endswith("c") for z in r["params"])
            and r["speaker"] == prev["speaker"]
        ):
            continue
        for z in r["params"]:
            if "bgm/" + z.lower() in addresses:
                ops.extend([cmd("bgm_play", addresses["bgm/" + z.lower()], 300), batch])
        for t, v in r["screen"][-1:]:
            ev = t == "MAC.EV"
            addr = ("adveventimage/pc22_" if ev else "advbackground/") + v.lower()
            if addr in addresses and addr != last:
                ops.extend(
                    [
                        cmd(
                            "change_background_ev" if ev else "change_background",
                            addresses[addr],
                            250,
                        ),
                        batch,
                    ]
                )
                last = addr
        ja = clean(r["ja"])
        zh = clean(r["zh"])
        if not ja or not zh:
            continue
        for v in r["voice"]:
            ops.append(cmd("voice_play", addresses["voice/pc22_" + v.lower()]))
        if r["speaker"]:
            ops.append(cmd("speaker_change", names[r["speaker"]]))
            if zh.startswith(
                next(t["Ch"] for t in tags if t["SerialId"] == "KA_NAME_0000") + "「"
            ) and zh.endswith("」"):
                zh = zh[2:]
            if not ja.startswith(("（", "「")):
                ja = "「" + ja + "」"
            if not zh.startswith(("（", "「", "“")):
                zh = "“" + zh + "”"
        if config.get("jp_only"):
            zh = ja
        ops.extend([cmd("maintxt_print", add(f"$KA_PC22_{i:02}_{j:04}", ja, zh)), batch])
    return blocks
