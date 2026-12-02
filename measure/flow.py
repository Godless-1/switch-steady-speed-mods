#!/usr/bin/env python3
"""flow.py <video.mp4> [t0 t1]  -> how far the picture scrolled (phase correlation between consecutive frames), per real second.
Used to compare game speed between runs that send the same inputs from the same spot: scroll px per second is proportional to game speed.
Output: total |dx|,|dy| path length (in 320x180 px), duration, px/s, and frames/s that actually changed."""
import sys, subprocess, json, numpy as np
f = sys.argv[1]; t0 = float(sys.argv[2]) if len(sys.argv) > 2 else 0; t1 = float(sys.argv[3]) if len(sys.argv) > 3 else 1e9
pts = [float(x) for x in subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'frame=pts_time', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.split()]
W, H = 320, 180
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-fps_mode', 'passthrough', '-vf', f'scale={W}:{H},format=gray', '-f', 'rawvideo', '-'], capture_output=True).stdout
fr = np.frombuffer(raw, dtype=np.uint8).reshape(-1, H, W).astype(np.float32); n = min(len(fr), len(pts))
win = np.outer(np.hanning(H), np.hanning(W))
path = 0.0; moved = 0; used = 0; tprev = None; dur = 0.0; steps = []
for i in range(1, n):
    if not (t0 <= pts[i] <= t1): continue
    a, b = fr[i-1] * win, fr[i] * win
    A, B = np.fft.rfft2(a), np.fft.rfft2(b); R = A * np.conj(B); R /= np.abs(R) + 1e-6
    c = np.fft.irfft2(R, s=(H, W)); y, x = np.unravel_index(np.argmax(c), c.shape)
    dy = y if y < H // 2 else y - H; dx = x if x < W // 2 else x - W
    peak = c[y, x]; d = (dx * dx + dy * dy) ** 0.5
    dt = pts[i] - pts[i-1]; dur += dt; used += 1
    if peak > 0.05 and 0 < d < 60: path += d; moved += 1; steps.append(d / dt)
print(f'frames {used} over {dur:.2f}s ({used / max(dur, 1e-9):.1f} fps recorded), moving frames {moved}; scroll path {path:.0f} px; {path / max(dur, 1e-9):.1f} px/s; median speed while moving {np.median(steps) if steps else 0:.1f} px/s')
