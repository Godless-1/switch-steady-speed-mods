#!/usr/bin/env python3
"""warp.py <reference.mp4> <test.mp4> [t0 t1]  -> speed of the test run relative to the reference run, same inputs from the same spot.
For each test frame between t0 and t1 the most similar reference frame is found; the slope of (reference time) against (test time)
is the speed ratio (1.0 = same speed, 0.67 = two thirds). Independent of drawn fps."""
import sys, subprocess, numpy as np
def load(f):
    pts = [float(x) for x in subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'frame=pts_time', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.split()]
    W, H = 96, 54
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-fps_mode', 'passthrough', '-vf', f'scale={W}:{H},format=gray', '-f', 'rawvideo', '-'], capture_output=True).stdout
    fr = np.frombuffer(raw, dtype=np.uint8).reshape(-1, H * W).astype(np.float32); n = min(len(fr), len(pts)); fr = fr[:n]
    fr = fr - fr.mean(axis=1, keepdims=True); fr /= np.linalg.norm(fr, axis=1, keepdims=True) + 1e-6
    return np.array(pts[:n]), fr
tr, fr = load(sys.argv[1]); tt, ft = load(sys.argv[2]); t0 = float(sys.argv[3]) if len(sys.argv) > 3 else 2.2; t1 = float(sys.argv[4]) if len(sys.argv) > 4 else 4.3
S = ft @ fr.T
# monotone best path (dynamic programming) so that one bad frame cannot jump around
n, m = S.shape; C = np.full((n, m), -1e9); C[0] = S[0]
for i in range(1, n): C[i] = S[i] + np.maximum.accumulate(C[i-1])
j = np.zeros(n, int); j[-1] = int(np.argmax(C[-1]))
for i in range(n - 2, -1, -1): j[i] = int(np.argmax(C[i][:j[i+1] + 1]))
rt = tr[j]; sel = (rt > t0) & (rt < t1) & (tt > 1.0)   # t0..t1 = part of the REFERENCE run where it is moving
x = tt[sel]; y = rt[sel]; q = S[np.arange(n), j][sel]
k, b = np.polyfit(x, y, 1)
print(f'speed ratio {k:.3f} over reference {t0}-{t1}s ({sel.sum()} frames, mean similarity {q.mean():.2f}; reference time {y[0]:.2f}->{y[-1]:.2f}s)')
