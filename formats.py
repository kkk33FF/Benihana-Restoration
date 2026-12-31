from pathlib import Path
import sys, struct, zlib, re, collections, os, base64, csv, json, bisect
import types

# UnityPy imports an optional playback module. This program only writes PCM.
sys.modules["fmod_toolkit"] = types.ModuleType("fmod_toolkit")
import UnityPy, lz4.block, msgpack
from UnityPy.export import Texture2DConverter


def directory(p):
    with p.open("rb") as f:
        _, v, n, end = struct.unpack("<4sIII", f.read(16))
        assert v == 461
        f.seek(32)
        for i in range(n):
            f.read(5)
            name = bytearray()
            while len(name) < 255:
                x = f.read(1)[0] ^ 255
                name.append(x)
                if x == 46:
                    break
            name.extend(x ^ 255 for x in f.read(3))
            _, flag, a, b, c, _ = struct.unpack("<BBIIII", f.read(18))
            assert c >= end and c + b <= p.stat().st_size
            yield bytes(name).split(b"\\")[-1].lower(), flag, a, b, c
        assert f.tell() == end


def steam_data(p):
    d = next(
        o.read().m_Script for o in UnityPy.load(str(p)).objects if o.type.name == "TextAsset"
    ).encode("utf8", "surrogateescape")
    if d[0] == 129:
        return d
    blocks = msgpack.unpackb(d, strict_map_key=False)
    assert blocks[0].code == 98
    sizes = msgpack.Unpacker()
    sizes.feed(blocks[0].data)
    return b"".join(
        lz4.block.decompress(b, uncompressed_size=n) for b, n in zip(blocks[1:], sizes, strict=True)
    )
