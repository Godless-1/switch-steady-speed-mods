#!/usr/bin/env python3
"""deadcode.py <image.bin> <text size hex> [min bytes]
Lists functions in the text section that nothing refers to: no bl/b/conditional branch from outside,
no adr/adrp+add address, no relocation (vtable, function pointer). Candidates for injected routines."""
import sys, struct, numpy as np
sys.path.insert(0, __import__('os').path.dirname(__file__))
from relocs import parse
img = open(sys.argv[1], 'rb').read(); tsz = int(sys.argv[2], 16) & ~3; minb = int(sys.argv[3]) if len(sys.argv) > 3 else 0x100
w = np.frombuffer(img[:tsz], dtype='<u4').astype(np.int64); n = len(w); pc = np.arange(n, dtype=np.int64) * 4
def sx(v, bits): return np.where(v & (1 << (bits - 1)), v - (1 << bits), v)
ref = np.zeros(n + 1, dtype=bool)          # referenced from anywhere (any kind)
src_of = {}                                # for branches: keep arrays to test "from outside"
def mark(mask, tgt):
    t = tgt[mask]; ok = (t >= 0) & (t < tsz) & (t % 4 == 0); return pc[mask][ok], t[ok]
bsrc = []; btgt = []
m = (w & 0x7c000000) == 0x14000000          # b / bl
s, t = mark(m, pc + sx(w & 0x3ffffff, 26) * 4); bsrc.append(s); btgt.append(t)
m = ((w & 0xff000010) == 0x54000000) | ((w & 0x7e000000) == 0x34000000)   # b.cond, cbz/cbnz
s, t = mark(m, pc + sx((w >> 5) & 0x7ffff, 19) * 4); bsrc.append(s); btgt.append(t)
m = (w & 0x7e000000) == 0x36000000          # tbz/tbnz
s, t = mark(m, pc + sx((w >> 5) & 0x3fff, 14) * 4); bsrc.append(s); btgt.append(t)
bsrc = np.concatenate(bsrc); btgt = np.concatenate(btgt)
addr_refs = set()
m = (w & 0x9f000000) == 0x10000000          # adr
imm = sx((((w >> 5) & 0x7ffff) << 2) | ((w >> 29) & 3), 21)
for t in (pc + imm)[m]:
    if 0 <= t < tsz: addr_refs.add(int(t) & ~3)
m = np.where((w & 0x9f000000) == 0x90000000)[0]   # adrp + add within 4 instructions
pages = (pc[m] & ~0xfff) + (imm[m] << 12)
inner = (pages >= 0) & (pages < tsz)
for i, pg in zip(m[inner], pages[inner]):
    rd = int(w[i]) & 31
    for j in range(i + 1, min(i + 5, n)):
        x = int(w[j])
        if (x & 0xffc00000) == 0x91000000 and ((x >> 5) & 31) == rd:
            addr_refs.add((int(pg) + ((x >> 10) & 0xfff)) & ~3)
    addr_refs.add(int(pg))  # page itself (conservative)
rel, _ = parse(img)
for off, add in rel:
    if 0 <= add < tsz: addr_refs.add(add & ~3)
# exported symbols are entry points for other modules (Smash loads script modules that import them)
_, dyn = parse(img)
if 6 in dyn and 5 in dyn:
    for i in range((dyn[5] - dyn[6]) // 24):
        name, info, other, shndx, val, size = struct.unpack_from('<IBBHQQ', img, dyn[6] + i*24)
        if shndx and 0 <= val < tsz: addr_refs.add(val & ~3)
hard = np.zeros(n + 1, dtype=bool)
for a in addr_refs: hard[a // 4] = True
is_bl = (w & 0xfc000000) == 0x94000000
for t in (pc + sx(w & 0x3ffffff, 26) * 4)[is_bl]:
    if 0 <= t < tsz: hard[t // 4] = True
# function starts: after ret / b / br / padding, with a prologue
ret = (w == 0xd65f03c0); ub = (w & 0xfc000000) == 0x14000000; br = (w & 0xfffffc1f) == 0xd61f0000; pad = (w == 0) | (w == 0xd503201f)
ender = ret | ub | br | pad
prolog = ((w & 0xffc07fff) == 0xa9807bfd) | ((w & 0xff8003ff) == 0xd10003ff) | ((w & 0xffe00c00) == 0xf8000c00) & (((w >> 5) & 31) == 31) | ((w & 0xffc003e0) == 0xa98003e0) | ((w & 0xffe00fe0) == 0xfc000fe0)
starts = np.where(prolog[1:] & ender[:-1])[0] + 1
order = np.argsort(btgt); bt_sorted = btgt[order]; bs_sorted = bsrc[order]
out = []
entries = np.where(hard[:n])[0]
for si in starts:
    if hard[si]: continue
    a = si * 4
    k = np.searchsorted(entries, si)            # next hard entry after start
    endi = entries[k] if k < len(entries) else n
    # end at the last 'ender' before the next hard entry
    j = endi
    while j > si and not ender[j - 1]: j -= 1
    b = j * 4
    if b - a < minb: continue
    lo = np.searchsorted(bt_sorted, a); hi = np.searchsorted(bt_sorted, b)
    srcs = bs_sorted[lo:hi]
    if np.any((srcs < a) | (srcs >= b)): continue   # branched into from outside
    out.append((b - a, a, b))
out.sort(reverse=True)
print(len(out), 'unreferenced functions >=', minb, 'bytes')
for sz, a, b in out[:25]: print(f'{a:08x}-{b:08x} {sz:#x}')
