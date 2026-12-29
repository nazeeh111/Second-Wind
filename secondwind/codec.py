"""Small reversible experiments. Bytes on the wire, including a four-byte header."""
from itertools import product
from struct import pack, unpack
from zlib import compress, decompress

TRANSFORMS = ("raw", "delta", "linear", "day", "xor", "anchor")
CODERS = ("words", "deflate", "planes", "blocks", "rice")
PAIRS = tuple(product(TRANSFORMS[1:], CODERS[1:]))
SINGLES = tuple((p, "words") for p in TRANSFORMS) + tuple(("raw", c) for c in CODERS[1:])
LABELS = dict(raw="Original", delta="First difference", linear="Linear predictor",
              day="24-sample lag", xor="Previous XOR", anchor="First as origin",
              words="16-bit words", deflate="DEFLATE", planes="Bit planes + DEFLATE",
              blocks="Block packing", rice="Rice coding")


def label(pair):
    p, c = pair
    if p == "raw":
        return "Original words" if c == "words" else LABELS[c]
    if c == "words":
        return LABELS[p]
    return LABELS[p] + " → " + LABELS[c]


def signed(x):
    return ((x + 32768) & 65535) - 32768


def residuals(x, mode):
    if mode == "raw":
        return list(x)
    if mode == "delta":
        return [x[0]] + [signed(b - a) for a, b in zip(x, x[1:])]
    if mode == "linear":
        return list(x[:2]) + [signed(c - 2*b + a) for a, b, c in zip(x, x[1:], x[2:])]
    if mode == "day":
        return list(x[:24]) + [signed(b - a) for a, b in zip(x, x[24:])]
    if mode == "xor":
        return [x[0]] + [b ^ a for a, b in zip(x, x[1:])]
    if mode == "anchor":
        return [x[0]] + [signed(v - x[0]) for v in x[1:]]
    raise ValueError(mode)


def restore(data, mode):
    if mode == "raw":
        return list(data)
    out = []
    for i, d in enumerate(data):
        if mode == "delta" and i:
            d += out[-1]
        elif mode == "linear" and i >= 2:
            d += 2 * out[-1] - out[-2]
        elif mode == "day" and i >= 24:
            d += out[-24]
        elif mode == "xor" and i:
            d ^= out[-1]
        elif mode == "anchor" and i:
            d += out[0]
        out.append(signed(d))
    return out


def planes(raw, n, inverse=False):
    # One 16-by-n bit matrix. Transpose without a third-party extension.
    src = int.from_bytes(raw, "little")
    result = 0
    for i in range(16):
        for j in range(n):
            a, b = i + 16*j, j + n*i
            if inverse:
                a, b = b, a
            result |= ((src >> a) & 1) << b
    return result.to_bytes(2*n, "little")


def encode_body(v, coder):
    n = len(v)
    if coder in ("words", "deflate", "planes"):
        body = pack(f"<{n}h", *v)
        if coder == "words":
            return body
        if coder == "planes":
            body = planes(body, n)
        return compress(body, 9)
    unsigned = [(x << 1) ^ (x >> 15) for x in v]
    if coder == "blocks":
        out = bytearray()
        for base in range(0, n, 16):
            b = unsigned[base:base+16]
            width = max(b).bit_length()
            out.append(width)
            bits = sum(x << (i*width) for i, x in enumerate(b))
            out.extend(bits.to_bytes(width * 2, "little"))
        return bytes(out)
    if coder != "rice":
        raise ValueError(coder)
    # Exact best Rice parameter for this frame, charged as one byte.
    k = min(range(16), key=lambda s: n*(s+1) + sum(a >> s for a in unsigned))
    bits = used = 0
    mask = (1 << k) - 1
    for a in unsigned:
        used += a >> k
        bits |= (1 | ((a & mask) << 1)) << used
        used += 1 + k
    return bytes([k]) + bits.to_bytes((used+7)//8, "little")


def decode_body(data, coder, n):
    if coder in ("words", "deflate", "planes"):
        if coder != "words":
            data = decompress(data)
        if coder == "planes":
            data = planes(data, n, True)
        return unpack(f"<{n}h", data)
    out = []
    if coder == "blocks":
        pos = 0
        for _ in range(n//16):
            w = data[pos]
            if w > 16 or pos+1+2*w > len(data):
                raise ValueError("Malformed block")
            x = int.from_bytes(data[pos+1:pos+1+2*w], "little")
            out.extend((x >> (w*i)) & ((1 << w)-1) for i in range(16))
            pos += 1 + 2*w
        if pos != len(data):
            raise ValueError("Trailing bytes")
    elif coder == "rice":
        k = data[0]
        x = int.from_bytes(data[1:], "little")
        if k > 15:
            raise ValueError("Invalid Rice parameter")
        for _ in range(n):
            if not x:
                raise ValueError("Missing Rice terminator")
            q = (x & -x).bit_length() - 1
            x >>= q+1
            out.append((q << k) | (x & ((1 << k) - 1)))
            x >>= k
    else:
        raise ValueError(coder)
    return [(x >> 1) ^ -(x & 1) for x in out]


def encode(words, pair):
    p, c = pair
    if len(words) not in (32, 128):
        raise ValueError("Expect 32 prefix or 128 complete readings")
    header = bytes([1, TRANSFORMS.index(p), CODERS.index(c), len(words)])
    return header + encode_body(residuals(words, p), c)


def decode(packet):
    """Decode locally generated experimental packets only."""
    version, pi, ci, n = packet[:4]
    if version != 1 or n not in (32, 128):
        raise ValueError("Unsupported packet")
    data = decode_body(packet[4:], CODERS[ci], n)
    return tuple(restore(data, TRANSFORMS[pi]))


def measured(words, pair):
    wire = encode(words, pair)
    if decode(wire) != tuple(words):
        raise RuntimeError(f"Lossy round trip for {pair}")
    return len(wire)


def validate_packet(seq):
    if (not isinstance(seq, (list, tuple)) or len(seq) != 128
            or any(type(x) is not int or not -32768 <= x <= 32767 for x in seq)):
        raise ValueError("Supply exactly 128 signed 16-bit integers, one per reading.")
    return tuple(seq)
