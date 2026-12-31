from local import *
import copy, hashlib, io
from UnityPy.streams import EndianBinaryReader
from PIL import Image


def viewport(t, s):
    w, h = t.m_Width, t.m_Height
    assert (w, h, t.m_TextureFormat) == (800, 600, 4)
    side = round((h * 16 / 9 - w) / 2)
    W = w + side * 2
    bar = bytes((0, 0, 0, 255)) * side
    source = bytes(t.image_data)
    assert len(source) == w * h * 4
    t.image_data = b"".join(bar + source[i : i + 4 * w] + bar for i in range(0, len(source), 4 * w))
    t.m_Width = W
    t.m_CompleteImageSize = len(t.image_data)
    for r in (s.m_Rect, s.m_RD.textureRect):
        r.width = float(W)
        r.height = float(h)
    s.m_PixelsToUnits = W / 24
    u = s.m_RD.uvTransform
    u.x = u.z = W / 24
    u.y = W / 2
    u.w = h / 2
    v = s.m_RD.m_VertexData
    data = bytearray(v.m_DataSize)
    assert v.m_VertexCount == 4
    for i in range(4):
        x, y, z = struct.unpack_from("<fff", data, 12 * i)
        assert abs(x) == 12 and abs(y) == 9
        struct.pack_into("<f", data, 12 * i + 4, (1 if y > 0 else -1) * 12 * h / W)
    v.m_DataSize = bytes(data)
    return source


def clone(o, id):
    q = copy.copy(o)
    q.path_id = id
    o.assets_file.objects[id] = q
    x = o.read()
    x.object_reader = q
    return x


def ptr(p, id):
    x = copy.copy(p)
    x.m_PathID = id
    return x


def put(ab, path, info, id, start):
    x = copy.copy(info)
    x.asset = ptr(info.asset, id)
    x.preloadIndex = start
    ab.m_Container.append((path, x))


def prepare(prefix, code):
    p = next(p for k, p in orig.items() if k.startswith(prefix))
    e = UnityPy.load(p.read_bytes())
    sf = next(iter(e.file.files.values()))
    objects = list(e.objects)
    ab = next(o.read() for o in objects if o.type.name == "AssetBundle")
    f = hashlib.md5(("pc22_" + code).encode()).hexdigest()
    ab.m_Name = ab.m_AssetBundleName = f + ".bundle"
    sf.name = "CAB-" + f
    sf.objects = {1: sf.objects[1]}
    e.file.files = {sf.name: sf}
    entries = ab.m_Container
    ab.m_Container = []
    ab.m_PreloadTable = []
    return e, sf, objects, ab, entries


resources = []


def finish(code, e, sf, ab, addresses):
    ab.m_Container.sort(key=lambda y: y[0])
    ab.save()
    name = "pc22_" + code + ".bundle"
    file = pack / name
    file.write_bytes(e.file.save(packer="lz4"))
    env = UnityPy.load(file.read_bytes())
    chk = next(o.read() for o in env.objects if o.type.name == "AssetBundle")
    assert len(chk.m_Container) == len(ab.m_Container) and chk.m_Name == ab.m_Name
    assert all(x.asset.m_PathID in sf.objects for _, x in chk.m_Container)
    resources.append([name, ab.m_Name[:-7], addresses])
    return env


def audio(code, vs, samples):
    e, sf, objects, ab, entries = prepare("voice_c", code)
    template = next(o for o in objects if o.type.name == "AudioClip")
    data = bytearray()
    addr = {}
    res = sf.name + ".resource"
    for i, (v, buf) in enumerate(zip(vs, samples, strict=True), 10):
        data.extend(bytes(-len(data) % 32))
        x = clone(template, i)
        x.m_Name = "pc22_" + v
        x.m_Resource.m_Source = "archive:/" + sf.name + "/" + res
        x.m_Resource.m_Offset = len(data)
        x.m_Resource.m_Size = len(buf)
        x.m_Length = (len(buf) - 68) / 88200
        x.m_CompressionFormat = 0
        x.save()
        data.extend(buf)
        path = "Assets/App/AddressableAssets/Sound/Voice/PC22/" + x.m_Name + ".ogg"
        addr["Voice/" + x.m_Name] = path
        put(ab, path, entries[0][1], i, len(ab.m_PreloadTable))
        ab.m_PreloadTable.append(ptr(entries[0][1].asset, i))
    e.file.files[res] = EndianBinaryReader(bytes(data))
    e.file.files[res].flags = 0
    env = finish(code, e, sf, ab, addr)
    raw = env.file.files[res].bytes
    assert raw == data
    for o in env.objects:
        if o.type.name == "AudioClip":
            x = o.read()
            a = x.m_Resource.m_Offset
            b = x.m_Resource.m_Size
            assert raw[a : a + 4] == b"FSB5" and a + b <= len(raw) and b > 68


def images(code, vs):
    e, sf, objects, ab, entries = prepare("adveventimage-54kata", code)
    tex = next(o for o in objects if o.type.name == "Texture2D")
    spr = next(o for o in objects if o.type.name == "Sprite")
    templates = [next(v for _, v in entries if v.asset.m_PathID == o.path_id) for o in (tex, spr)]
    addr = {}
    pixels = {}
    for j, key in enumerate(vs):
        i = 10 + j * 2
        x = clone(tex, i)
        s = clone(spr, i + 1)
        x.m_Name = s.m_Name = "pc22_" + key
        im = Image.open(io.BytesIO(imagesrc[key]))
        x.set_image(im, target_format=4)
        viewport(x, s)
        x.save()
        s.m_RD.texture = ptr(s.m_RD.texture, i)
        s.save()
        path = "Assets/App/AddressableAssets/AdvEventImage/" + x.m_Name + ".png"
        addr["AdvEventImage/" + x.m_Name] = path
        for a in [0, 1]:
            put(ab, path, templates[a], i + a, len(ab.m_PreloadTable))
        ab.m_PreloadTable.extend([ptr(templates[1].asset, i + 1), ptr(templates[0].asset, i)])
        pixels[i] = hashlib.sha256(im.convert("RGBA").tobytes()).digest()
    env = finish(code, e, sf, ab, addr)
    for o in env.objects:
        if o.type.name == "Texture2D":
            assert hashlib.sha256(
                o.read().image.convert("RGBA").crop((133, 0, 933, 600)).tobytes()
            ).digest() == pixels.pop(o.path_id)
    assert not pixels
