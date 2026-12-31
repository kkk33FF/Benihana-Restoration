"""Expand the player's own Event scene. Object offsets apply only to the pinned scene."""

from copy import copy
from hashlib import sha256
import struct

import UnityPy

DIGEST = "9e5e431df0d4e5a9a0921b9a314fa7ba72a0a5ef7a10adba7e6f78014426140a"
CAPACITY = 28
POINTER = struct.Struct("<iq")


def objects(env):
    return next(
        f.objects
        for f in env.file.files.values()
        if hasattr(f, "objects") and not f.name.endswith(".sharedAssets")
    )


def item_ids(root):
    transform = root.read()
    game_object = transform.m_GameObject
    yield game_object.path_id
    for part in game_object.read().m_Component:
        yield part.component.path_id
    for child in transform.m_Children:
        yield from item_ids(child.deref())


def clone(nodes, index):
    # Clone one complete row, including its TMP label and localized font binding.
    source = list(item_ids(nodes[199]))
    assert len(source) == 10
    start = max(nodes) + 1
    mapping = {old: start + n for n, old in enumerate(source)}
    for old, new in mapping.items():
        obj = copy(nodes[old])
        obj.path_id = new
        data = bytearray(obj.get_raw_data())
        for pos in range(0, len(data) - 11, 4):
            file_id, target = POINTER.unpack_from(data, pos)
            if file_id == 0 and target in mapping:
                POINTER.pack_into(data, pos, 0, mapping[target])
        if old == 10:
            name = f"EventListItem ({index})".encode()
            data[56:76] = struct.pack("<I", len(name)) + name + bytes(-len(name) % 4)
        obj.set_raw_data(bytes(data))
        nodes[new] = obj
    return mapping[199], mapping[311]


def extend_array(obj, offset, additions):
    data = bytearray(obj.get_raw_data())
    assert struct.unpack_from("<i", data, offset)[0] == 20
    struct.pack_into("<i", data, offset, CAPACITY)
    end = offset + 4 + 20 * POINTER.size
    data[end:end] = b"".join(POINTER.pack(0, n) for n in additions)
    obj.set_raw_data(bytes(data))


def validate(buf):
    nodes = objects(UnityPy.load(buf))
    roots = nodes[196].read().m_Children
    view = nodes[307].get_raw_data()
    assert len(roots) == struct.unpack_from("<i", view, 32)[0] == CAPACITY
    seen = set()
    for i, root in enumerate(roots):
        ids = list(item_ids(root.deref()))
        assert len(set(ids)) == 10 and not seen.intersection(ids)
        seen.update(ids)
        assert root.read().m_Father.path_id == 196
        assert POINTER.unpack_from(view, 36 + i * 12) == (0, ids[4])
        assert POINTER.unpack_from(nodes[ids[4]].get_raw_data(), 80) == (0, ids[8])
        assert POINTER.unpack_from(nodes[ids[9]].get_raw_data(), 100) == (0, ids[8])
        assert nodes[ids[6]].read().m_Father.path_id == ids[1]
    assert POINTER.unpack_from(view, len(view) - 12) == (0, 319)
    assert struct.unpack_from("<4f", nodes[305].get_raw_data(), 60) == (640, 50, 20, 8)


def expand_scene(path, dest):
    original = path.read_bytes()
    if sha256(original).hexdigest() != DIGEST:
        raise ValueError("回想界面版本不匹配，请关闭回想扩展或选择原版目录。")
    env = UnityPy.load(original)
    nodes = objects(env)
    roots, items = zip(*(clone(nodes, i) for i in range(20, CAPACITY)))
    extend_array(nodes[196], 52, roots)
    extend_array(nodes[307], 32, items)
    # Two vertical columns. 20 px top padding + 14 rows + 13 gaps = 824 px.
    grid = bytearray(nodes[305].get_raw_data())
    struct.pack_into("<4f", grid, 60, 640, 50, 20, 8)
    nodes[305].set_raw_data(bytes(grid))
    result = env.file.save(packer="lz4")
    validate(result)
    dest.write_bytes(result)
