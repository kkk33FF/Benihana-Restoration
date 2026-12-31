from local import *
import bundles as da
from audio import pcm
from concurrent.futures import ThreadPoolExecutor
import io
from PIL import Image


def process(folder, extra):
    prefix = "ann5_" if extra else ""

    def records(kind):
        p = folder / (kind + ".ypf")
        with p.open("rb") as f:
            for name, flag, a, b, c in sorted(directory(p), key=lambda t: t[4]):
                k = name[:-4].decode("ascii", "replace")
                yield k, flag, a, b, c, f

    def read(f, flag, a, b, c):
        f.seek(c)
        v = f.read(b)
        v = zlib.decompress(v) if flag else v
        assert len(v) == a
        return v

    if extra:
        groups = [row for i in nums for row in params(i)]
        pics = {
            row[n + 1].lower() for row in groups for n, t in enumerate(row[:-1]) if t == "MAC.EV"
        }
        vs = {v.lower() for row in groups for v in row} & {
            name[:-4].decode("ascii", "replace") for name, *_ in directory(folder / "voice.ypf")
        }
    else:
        pics = {v.lower() for x in G for r in x["lines"] for t, v in r["screen"] if t == "MAC.EV"}
        vs = {v for x in G for r in x["lines"] for v in r["voice"]}
    pics = {v for v in pics if not v.startswith("endroll")}
    assert len(pics) == (47 if extra else 245) and len(vs) == (1958 if extra else 4030)
    voices = {}
    for k, flag, a, b, c, _ in records("voice"):
        if k in vs:
            voices.setdefault(prefix + k, (flag, a, b, c))
    assert len(voices) == len(vs)
    da.imagesrc = {}
    for k, flag, a, b, c, f in records("cg"):
        if k in pics:
            v = read(f, flag, a, b, c)
            if Image.open(io.BytesIO(v)).size == (800, 600):
                da.imagesrc[prefix + k] = v
    assert len(da.imagesrc) == len(pics)
    da.resources.clear()
    label = "五周年" if extra else "初代"

    def batches(kind, items, size):
        keys = sorted(items)
        for j in range(0, len(keys), size):
            yield prefix + kind + str(j // size).zfill(1 if extra else 2), keys[j : j + size]
            print(
                label,
                "语音" if kind == "voice" else "画面",
                min(j + size, len(keys)),
                "/",
                len(keys),
                flush=True,
            )

    for code, keys in batches("cg", da.imagesrc, 12):
        da.images(code, keys)
    da.imagesrc.clear()
    with (folder / "voice.ypf").open("rb") as stream, ThreadPoolExecutor(6) as ex:
        for code, keys in batches("voice", voices, 150):
            compressed = (read(stream, *voices[key]) for key in keys)
            da.audio(code, keys, ex.map(pcm, compressed))
    (base / ("ann5_assets.json" if extra else "asset_index.json")).write_text(
        json.dumps(da.resources), "utf8"
    )


if pc:
    process(pc, False)
if ann:
    process(ann, True)
