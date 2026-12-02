#!/usr/bin/env python3
"""period.py <video.mp4> [tref]  -> while the camera is held turning, find when the picture returns to the reference frame
(one full turn). Prints similarity (normalised correlation with the frame at tref) every 0.25 s and the recurrence peaks.
Turn time in real seconds is independent of how many frames were drawn."""
import sys, subprocess, numpy as np
f = sys.argv[1]; tref = float(sys.argv[2]) if len(sys.argv) > 2 else 2.5
pts = [float(x) for x in subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'frame=pts_time', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.split()]
W, H = 160, 90
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-fps_mode', 'passthrough', '-vf', f'scale={W}:{H},format=gray', '-f', 'rawvideo', '-'], capture_output=True).stdout
fr = np.frombuffer(raw, dtype=np.uint8).reshape(-1, H, W).astype(np.float32)[:, 10:60, :]  # skip HUD rows at the bottom
n = min(len(fr), len(pts)); pts = np.array(pts[:n]); fr = fr[:n]
fr = fr - fr.mean(axis=(1, 2), keepdims=True); fr /= np.sqrt((fr ** 2).sum(axis=(1, 2), keepdims=True)) + 1e-6
i0 = int(np.argmin(np.abs(pts - tref))); s = (fr * fr[i0]).sum(axis=(1, 2))
line = ' '.join(f'{pts[i]:.1f}:{s[i]:.2f}' for i in range(i0, n, max(1, n // 40)))
peaks = [(pts[i] - pts[i0], s[i]) for i in range(i0 + 5, n - 1) if s[i] > 0.6 and s[i] >= s[i-1] and s[i] >= s[i+1] and pts[i] - pts[i0] > 1.0]
best = max(peaks, key=lambda p: p[1]) if peaks else None
print(line); print('turn time', f'{best[0]:.2f}s sim {best[1]:.2f}' if best else 'none', '| recording', f'{pts[-1]:.1f}s')
