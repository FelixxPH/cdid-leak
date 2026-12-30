"""Pure-Python minimal QR Code encoder (Versions 1-6, Byte mode, EC Level L)."""

from __future__ import annotations

# (data_codewords, ec_codewords, alignment_centers)
_VERSION_SPEC: dict[int, tuple[int, int, tuple[int, ...]]] = {
    1: (19, 7, ()),
    2: (34, 10, (6, 18)),
    3: (55, 15, (6, 22)),
    4: (80, 20, (6, 26)),
    5: (108, 26, (6, 30)),
    6: (136, 18, (6, 34)),  # 2 blocks of (68 data, 18 ec)
}

_VERSION_BLOCKS: dict[int, tuple[tuple[int, int], ...]] = {
    1: ((19, 7),),
    2: ((34, 10),),
    3: ((55, 15),),
    4: ((80, 20),),
    5: ((108, 26),),
    6: ((68, 18), (68, 18)),
}

# Precomputed format info for EC Level L (01) and Mask 0 (000) -> 0x77C4.
_FORMAT_BITS_L_M0 = 0x77C4


def _gf_init() -> tuple[list[int], list[int]]:
    exp = [0] * 512
    log = [0] * 256
    val = 1
    for i in range(255):
        exp[i] = val
        log[val] = i
        val <<= 1
        if val & 0x100:
            val ^= 0x11D
    for i in range(255, 512):
        exp[i] = exp[i - 255]
    return exp, log


_GF_EXP, _GF_LOG = _gf_init()


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator(degree: int) -> list[int]:
    poly = [1]
    for i in range(degree):
        nxt = [0] * (len(poly) + 1)
        factor = _GF_EXP[i]
        for j, coef in enumerate(poly):
            nxt[j] ^= coef
            nxt[j + 1] ^= _gf_mul(coef, factor)
        poly = nxt
    return poly


def _rs_remainder(data: list[int], ec_count: int) -> list[int]:
    gen = _rs_generator(ec_count)
    rem = list(data) + [0] * ec_count
    for i in range(len(data)):
        lead = rem[i]
        if lead != 0:
            for j in range(1, len(gen)):
                rem[i + j] ^= _gf_mul(gen[j], lead)
    return rem[len(data) :]


def _select_version(byte_len: int) -> int:
    for version in range(1, 7):
        total_data = sum(d for d, _ in _VERSION_BLOCKS[version])
        # Byte mode indicator (4 bits) + length (8 bits for V1-V9) + terminator (up to 4 bits).
        capacity = total_data - 2
        if byte_len <= capacity:
            return version
    raise ValueError(f"QR payload too long ({byte_len} bytes, max 134)")


def _build_codewords(payload: bytes, version: int) -> list[int]:
    bits: list[int] = []

    def push(value: int, count: int) -> None:
        for i in range(count - 1, -1, -1):
            bits.append((value >> i) & 1)

    push(0b0100, 4)  # Byte mode
    push(len(payload), 8)
    for b in payload:
        push(b, 8)

    blocks = _VERSION_BLOCKS[version]
    total_data_bytes = sum(d for d, _ in blocks)
    total_data_bits = total_data_bytes * 8

    terminator = min(4, total_data_bits - len(bits))
    push(0, terminator)
    while len(bits) % 8 != 0:
        bits.append(0)

    data_bytes = [0] * (len(bits) // 8)
    for i in range(len(data_bytes)):
        byte_val = 0
        for b in range(8):
            byte_val = (byte_val << 1) | bits[i * 8 + b]
        data_bytes[i] = byte_val

    pad_bytes = (0xEC, 0x11)
    pad_idx = 0
    while len(data_bytes) < total_data_bytes:
        data_bytes.append(pad_bytes[pad_idx & 1])
        pad_idx += 1

    data_blocks: list[list[int]] = []
    ec_blocks: list[list[int]] = []
    offset = 0
    for d_len, ec_len in blocks:
        chunk = data_bytes[offset : offset + d_len]
        offset += d_len
        data_blocks.append(chunk)
        ec_blocks.append(_rs_remainder(chunk, ec_len))

    interleaved: list[int] = []
    max_data = max(len(b) for b in data_blocks)
    for i in range(max_data):
        for b in data_blocks:
            if i < len(b):
                interleaved.append(b[i])
    max_ec = max(len(b) for b in ec_blocks)
    for i in range(max_ec):
        for b in ec_blocks:
            if i < len(b):
                interleaved.append(b[i])
    return interleaved


def _place_finder(modules: list[list[bool]], reserved: list[list[bool]], top: int, left: int) -> None:
    size = len(modules)
    for r in range(-1, 8):
        for c in range(-1, 8):
            rr, cc = top + r, left + c
            if 0 <= rr < size and 0 <= cc < size:
                if 0 <= r <= 6 and 0 <= c <= 6:
                    dark = r in (0, 6) or c in (0, 6) or (2 <= r <= 4 and 2 <= c <= 4)
                else:
                    dark = False
                modules[rr][cc] = dark
                reserved[rr][cc] = True


def _place_alignment(modules: list[list[bool]], reserved: list[list[bool]], center_r: int, center_c: int) -> None:
    for r in range(-2, 3):
        for c in range(-2, 3):
            rr, cc = center_r + r, center_c + c
            dark = max(abs(r), abs(c)) in (0, 2)
            modules[rr][cc] = dark
            reserved[rr][cc] = True


def _write_format_bits(modules: list[list[bool]], reserved: list[list[bool]]) -> None:
    size = len(modules)
    bits = _FORMAT_BITS_L_M0
    for i in range(15):
        dark = bool((bits >> i) & 1)
        if i < 6:
            r1, c1 = i, 8
        elif i < 8:
            r1, c1 = i + 1, 8
        else:
            r1, c1 = size - 15 + i, 8
        modules[r1][c1] = dark
        reserved[r1][c1] = True

        if i < 8:
            r2, c2 = 8, size - i - 1
        elif i < 9:
            r2, c2 = 8, 7
        else:
            r2, c2 = 8, 14 - i
        modules[r2][c2] = dark
        reserved[r2][c2] = True

    modules[size - 8][8] = True
    reserved[size - 8][8] = True


def encode_qr(text: str) -> list[list[bool]]:
    """Encode UTF-8 text into a square boolean QR matrix (True = dark module)."""
    payload = text.encode("utf-8")
    version = _select_version(len(payload))
    size = 17 + 4 * version
    modules = [[False] * size for _ in range(size)]
    reserved = [[False] * size for _ in range(size)]

    _place_finder(modules, reserved, 0, 0)
    _place_finder(modules, reserved, 0, size - 7)
    _place_finder(modules, reserved, size - 7, 0)

    centers = _VERSION_SPEC[version][2]
    for r in centers:
        for c in centers:
            if (r == 6 and c == 6) or (r == 6 and c == size - 7) or (r == size - 7 and c == 6):
                continue
            _place_alignment(modules, reserved, r, c)

    for i in range(8, size - 8):
        dark = (i % 2) == 0
        modules[6][i] = dark
        reserved[6][i] = True
        modules[i][6] = dark
        reserved[i][6] = True

    # Reserve format info cells before placing data bits.
    _write_format_bits(modules, reserved)

    codewords = _build_codewords(payload, version)
    bit_stream: list[int] = []
    for cw in codewords:
        for i in range(7, -1, -1):
            bit_stream.append((cw >> i) & 1)

    bit_idx = 0
    col = size - 1
    upward = True
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for dx in (0, 1):
                c = col - dx
                if not reserved[r][c]:
                    dark = bool(bit_stream[bit_idx]) if bit_idx < len(bit_stream) else False
                    bit_idx += 1
                    # Mask 0: invert when (row + col) is even.
                    if (r + c) % 2 == 0:
                        dark = not dark
                    modules[r][c] = dark
        col -= 2
        upward = not upward

    _write_format_bits(modules, reserved)
    return modules
