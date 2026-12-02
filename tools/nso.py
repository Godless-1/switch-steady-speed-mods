#!/usr/bin/env python3
"""nso.py <nso> [out.bin]  -> prints build id + segment layout; writes the decompressed memory image (text|rodata|data at their memory offsets)."""
import sys, struct, lz4.block
def load(path):
    d = open(path, 'rb').read()
    assert d[:4] == b'NSO0'
    flags = struct.unpack_from('<I', d, 0xC)[0]
    segs = []
    for i in range(3):
        fo, mo, sz = struct.unpack_from('<III', d, 0x10 + i*0x10)
        csz = struct.unpack_from('<I', d, 0x60 + i*4)[0]
        raw = d[fo:fo+csz]
        if flags & (1 << i): raw = lz4.block.decompress(raw, uncompressed_size=sz)
        segs.append((mo, sz, raw))
    bss = struct.unpack_from('<I', d, 0x3C)[0]
    bid = d[0x40:0x60].hex().upper()
    end = max(mo+sz for mo, sz, _ in segs)
    img = bytearray(end)
    for mo, sz, raw in segs: img[mo:mo+sz] = raw
    return bid, segs, bss, bytes(img)
if __name__ == '__main__':
    bid, segs, bss, img = load(sys.argv[1])
    print('build id', bid)
    for n, (mo, sz, _) in zip(('text', 'rodata', 'data'), segs): print(f'{n:6s} mem 0x{mo:08x} size 0x{sz:08x} end 0x{mo+sz:08x}')
    print(f'bss size 0x{bss:x}')
    if len(sys.argv) > 2: open(sys.argv[2], 'wb').write(img)
