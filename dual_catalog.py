from local import *

cat = (
    base / "catalog.ann5.json"
    if __name__ == "dual_catalog" and Path(sys.argv[0]).name == "stage.py"
    else orig["catalog.json"]
)
c = json.loads(cat.read_bytes())


def decode(n):
    return bytearray(base64.b64decode(c["m_" + n + "DataString"]))


K, B, E = map(decode, ["Key", "Bucket", "Entry"])


def num(b, i=0):
    return struct.unpack_from("<i", b, i)[0]


def getkey(i):
    a = offsets[i]
    t = K[a]
    if t in (0, 1):
        return K[a + 5 : a + 5 + num(K, a + 1)].decode("utf8" if t == 0 else "utf-16-le")


def entry(i):
    return struct.unpack_from("<7i", E, 4 + i * 28)


offsets = []
buckets = []
p = 4
for i in range(num(B)):
    a, n = struct.unpack_from("<ii", B, p)
    offsets.append(a)
    buckets.append(struct.unpack_from("<%di" % n, B, p + 8))
    p += 8 + n * 4

X = decode("Extra")
ids = {getkey(i): i for i in range(num(B))}
runtime = c["m_InternalIds"][411].split("StandaloneWindows64")[0] + "PCExtra" + chr(92)


def insert(key, path, rows):
    assert key not in ids
    idx = num(K)
    eid = num(E)
    ki = len(c["m_InternalIds"])
    rawkey = key.encode("ascii")
    B.extend(
        struct.pack("<ii", len(K), len(rows))
        + b"".join(struct.pack("<i", eid + j) for j in range(len(rows)))
    )
    K.extend(bytes([0]) + struct.pack("<i", len(rawkey)) + rawkey)
    for row in rows:
        row[0] = ki
        row[5] = idx
        E.extend(struct.pack("<7i", *row))
    c["m_InternalIds"].append(path)
    for buf, count in [(K, 1), (B, 1), (E, len(rows))]:
        struct.pack_into("<i", buf, 0, num(buf) + count)
    ids[key] = idx
    return idx


def register(f, h, assets):
    row = list(entry(411))
    a = row[4]
    p = a + 2 + X[a + 1]
    p += 1 + X[p]
    opts = json.loads(X[p + 4 : p + 4 + num(X, p)].decode("utf-16le"))
    opts.update(
        m_Hash=hashlib.md5((pack / f).read_bytes()).hexdigest(),
        m_BundleName=h,
        m_BundleSize=(pack / f).stat().st_size,
        m_Crc=0,
    )
    new = json.dumps(opts, separators=(",", ":")).encode("utf-16le")
    row[4] = len(X)
    X.extend(X[a:p] + struct.pack("<i", len(new)) + new)
    dep = insert(f, runtime + f, [row])
    for key, path in assets.items():
        tpl = {
            "Voice": "Voice/uru_01_naara_001",
            "AdvEventImage": "AdvEventImage/54kata",
            "AdvScripts": "AdvScripts/Benihana/#toya12",
        }[key.split("/")[0]]
        rows = [list(entry(j)) for j in buckets[ids[tpl]]]
        for row in rows:
            row[2] = dep
            row[3] = 70000000 + dep
        insert(key, path, rows)


def redirect(p, f):
    i = entry(buckets[ids[p.name]][0])[0]
    assert c["m_InternalIds"][i].endswith(p.name)
    c["m_InternalIds"][i] = runtime + f


import hashlib
