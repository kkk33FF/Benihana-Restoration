from local import *
import shutil, hashlib

aa = base / "Game/Benihana_Data/StreamingAssets/aa"
dest = aa / "PCExtra"
dest.mkdir(exist_ok=True, parents=True)


def digest(p):
    return hashlib.sha256(p.read_bytes()).digest()


from dual_catalog import num, K, B, E, buckets, p, c, runtime, ids, entry, getkey, cat

assert num(K) == num(B) == len(buckets) and p == len(B) and len(E) == 4 + 28 * num(E)
paths = c["m_InternalIds"]
redirected = {s.split(chr(92))[-1] for s in paths if runtime in s}
assert redirected <= {p.name for p in pack.glob("*.bundle")}, len(redirected)
links = {}
for k, i in ids.items():
    if not k or "pc22_" not in k or "/" not in k:
        continue
    for j in buckets[i]:
        row = entry(j)
        f = getkey(row[2])
        assert f in redirected and row[5] == i
        links.setdefault(f, set()).add(paths[row[0]])

for f in sorted(redirected):
    src = pack / f
    outpath = dest / f
    env = UnityPy.load(src.read_bytes())
    ab = next(o.read() for o in env.objects if o.type.name == "AssetBundle")
    if f in links:
        assert links[f] == {x for x, _ in ab.m_Container}, f
    expected = digest(src)
    if not outpath.exists():
        src.rename(outpath)
    assert expected == digest(outpath)
# One master, plus media and route scripts from each source.
expected_count = 1 + (74 if pc else 0) + (30 if ann else 0)
if config.get("gallery", True):
    expected_count += 1 + (24 if pc else 0) + (12 if ann else 0)
assert len(redirected) == expected_count, (len(redirected), expected_count)
assert aa.resolve().is_relative_to(base / "Game") and aa.resolve() != steam / "aa"
shutil.copyfile(cat, aa / "catalog.json")
print(f"已核对 {len(redirected)} 个资源包")
