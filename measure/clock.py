#!/usr/bin/env python3
"""clock.py <dir> [--debug]
Reads the Smash match clock (top right, m:ss.cc) from 1920x1080 screenshots s1.png, s2.png, ... in <dir> and their timestamps
in <dir>/ts.txt (one line per screenshot: index, seconds before the capture, seconds after it, optional tag).
Prints each reading and the game speed = clock seconds elapsed / real seconds elapsed (clock counts down)."""
import sys, re, subprocess, os, glob
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

def read_clock(path, debug=False):
    im = np.asarray(Image.open(path).convert('RGB').crop((1640, 34, 1900, 108))).astype(int)
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    white = (r > 228) & (g > 228) & (b > 228)
    grey = (abs(r - g) < 22) & (abs(g - b) < 22) & (r > 50) & (r < 150)
    greyd = ndi.binary_dilation(grey, iterations=2)
    lab, n = ndi.label(white)
    keep = np.zeros_like(white)
    for i in range(1, n + 1):
        comp = lab == i
        if comp.sum() < 12: continue
        ring = ndi.binary_dilation(comp, iterations=2) & ~comp
        if ring.sum() and (ring & greyd).sum() / ring.sum() > 0.8: keep |= comp
    out = Image.fromarray(np.where(keep, 0, 255).astype('uint8'))
    def ocr(img, wl):
        img = img.resize((img.width * 4, img.height * 4), Image.LANCZOS)
        t = path + '.clk.png'; img.save(t)
        s = subprocess.run(['tesseract', t, '-', '--psm', '7', '-c', 'tessedit_char_whitelist=' + wl], capture_output=True, text=True).stdout.strip()
        if not debug: os.remove(t)
        return s
    cols = np.where(keep.any(axis=0))[0]
    if len(cols) == 0: return None, ''
    # split main digits from the small hundredths: small glyphs are shorter (start lower)
    lab2, n2 = ndi.label(keep); objs = ndi.find_objects(lab2)
    hs = [(o[1].start, o[0].stop - o[0].start, o) for o in objs]
    big = max(h for _, h, _ in hs)
    bigx = [o[1].stop for x, h, o in hs if h > 0.8 * big]
    split = max(bigx) + 1 if bigx else keep.shape[1]
    main = out.crop((max(cols[0] - 4, 0), 0, split + 3, out.height))
    right = min(cols[-1] + 5, out.width)
    tm = ocr(main, '0123456789:'); ts = ocr(out.crop((split + 1, 0, right, out.height)), '0123456789.') if right - split > 13 else ''
    m = re.match(r'^(\d)[:.]?(\d\d)$', tm.replace(' ', ''))
    if not m: return None, tm + '|' + ts
    sec = int(m.group(1)) * 60 + int(m.group(2))
    c = re.sub(r'\D', '', ts)
    frac = int(c[-2:]) / 100 if len(c) >= 2 else None
    return (sec + (frac if frac is not None else 0.5)), tm + '|' + ts + ('' if frac is not None else ' (no hundredths)')

def main():
    d = sys.argv[1]; debug = '--debug' in sys.argv
    ts = {}
    for l in open(os.path.join(d, 'ts.txt')):
        i, a, b = l.split()[:3]; ts[int(i)] = (float(a) + float(b)) / 2
    pts = []
    for i in sorted(ts):
        v, raw = read_clock(os.path.join(d, f's{i}.png'), debug)
        print(f's{i}: t={ts[i] - ts[min(ts)]:7.2f}s clock={v} raw={raw!r}')
        if v is not None: pts.append((ts[i], v))
    if '--pairs' in sys.argv:
        tags = {int(l.split()[0]): l.split()[3] for l in open(os.path.join(d, 'ts.txt')) if len(l.split()) > 3}
        pd = dict((round(t, 3), v) for t, v in pts)
        ks = sorted(ts)
        for a, b in zip(ks[0::2], ks[1::2]):
            va, vb = pd.get(round(ts[a], 3)), pd.get(round(ts[b], 3))
            sp = (va - vb) / (ts[b] - ts[a]) if va is not None and vb is not None else float('nan')
            print(f'pair s{a}-s{b} [{tags.get(a, "")}]: speed {sp:.3f} over {ts[b] - ts[a]:.1f}s')
        return
    # split into runs where the clock decreases (a new match resets it); use the longest run
    runs, cur = [], []
    for p in pts:
        if cur and p[1] >= cur[-1][1]: runs.append(cur); cur = []
        cur.append(p)
    if cur: runs.append(cur)
    runs = [r for r in runs if len(r) >= 2]
    if not runs: print('speed: ? (no usable run)'); return
    tot_c = sum(r[0][1] - r[-1][1] for r in runs); tot_t = sum(r[-1][0] - r[0][0] for r in runs)
    best = max(runs, key=lambda r: r[-1][0] - r[0][0])
    x = np.array([p[0] for p in best]); y = np.array([p[1] for p in best])
    slope = -np.polyfit(x, y, 1)[0] if len(best) >= 3 else (y[0] - y[-1]) / (x[-1] - x[0])
    print(f'speed: {tot_c / tot_t:.3f} (end points, {tot_t:.0f}s real, {len(runs)} run(s)); fit {slope:.3f} over {len(best)} points')
main()
