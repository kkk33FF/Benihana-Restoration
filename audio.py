import hashlib
import struct


def pcm(buf):
    import miniaudio

    raw = miniaudio.decode(
        buf, output_format=miniaudio.SampleFormat.SIGNED16, nchannels=1, sample_rate=44100
    ).samples.tobytes()
    n = len(raw) // 2
    assert n > 0
    return (
        struct.pack("<4s7I", b"FSB5", 1, 1, 8, 0, len(raw), 2, 1)
        + bytes(4)
        + hashlib.md5(raw).digest()
        + bytes(8)
        + struct.pack("<Q", (n << 34) | 16)
        + raw
    )
