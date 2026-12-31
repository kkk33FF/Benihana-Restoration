"""Read and replace selected LZ4 MessagePack tables in the Steam master."""

import struct

import lz4.block
import msgpack


class Master:
    def __init__(self, raw):
        stream = msgpack.Unpacker()
        stream.feed(raw)
        self.index = next(stream)
        self.header = raw[: stream.tell()]
        self.data = raw[stream.tell() :]

    def read(self, key):
        start, size = self.index[key]
        ext = msgpack.unpackb(self.data[start : start + size])
        assert ext.code == 99 and ext.data[0] == 0xD2
        length = int.from_bytes(ext.data[1:5], "big")
        return msgpack.unpackb(lz4.block.decompress(ext.data[5:], uncompressed_size=length))

    def replace(self, **changes):
        assert changes.keys() <= self.index.keys()
        data = bytearray(self.data)
        index = {}
        delta = 0
        for key, (start, size) in sorted(self.index.items(), key=lambda item: item[1][0]):
            pos = start + delta
            if key in changes:
                raw = msgpack.packb(changes[key])
                payload = struct.pack(">BI", 0xD2, len(raw)) + lz4.block.compress(
                    raw, store_size=False
                )
                block = msgpack.packb(msgpack.ExtType(99, payload))
                data[pos : pos + size] = block
                delta += len(block) - size
                size = len(block)
            index[key] = pos, size

        # Preserve the engine's fixed-width signed Int32 fields.
        header = bytearray(self.header)
        cursor = 0
        for key, pair in self.index.items():
            cursor = header.index(key.encode(), cursor) + len(key) + 1
            fmt = ">xixi"
            assert struct.unpack_from(fmt, header, cursor) == tuple(pair)
            assert header[cursor : cursor + 10 : 5] == b"\xd2\xd2"
            struct.pack_into(">BiBi", header, cursor, 210, index[key][0], 210, index[key][1])
        result = bytes(header + data)
        check = Master(result)
        for key, (start, size) in self.index.items():
            if key in changes:
                assert check.read(key) == changes[key]
            else:
                pos, length = check.index[key]
                assert check.data[pos : pos + length] == self.data[start : start + size]
        return result
