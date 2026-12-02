#!/usr/bin/env python3
"""steady.py: one command for everything in this repo. Run it with no arguments for a guided setup.

  steady.py                 guided: check tools, pick games, check your game version, install, optionally verify
  steady.py doctor          what is installed on this computer and what each missing piece is needed for
  steady.py list            games, versions, state
  steady.py check [FILE]    read the build id of your own game dump (NSP, XCI, an exefs folder or the file `main`) and say which mod fits
  steady.py build [GAME..]  regenerate the patch files from source (needs the aarch64 assembler); --check fails if they differ
  steady.py install [GAME..] [--adb SERIAL] [--emu PACKAGE] [--dir PATH] [--experimental]
  steady.py uninstall [GAME..] (same target options)
  steady.py verify GAME [--adb SERIAL] [--emu PACKAGE] [--seconds N] [--slow]
                            Android + root + native-code CPU mode: reads the game's own counters while you play
  steady.py package         dist/<game>-SteadySpeed.zip, ready to unpack into an emulator's `load` folder

Anything the tool needs and cannot find (your game file, the emulator's folder) it asks for. To open a game package it also
asks for two things only you can supply: the `nstool` program and your own keys file. The tool never searches for a keys
file, never reads or prints its contents (the path is only handed to nstool), and ships no keys and no game data.
Answers are remembered in ~/.config/steady-speed-mods/config.json (paths only). Standard library only."""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, time, zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(os.environ.get('XDG_CONFIG_HOME', os.path.expanduser('~/.config')), 'steady-speed-mods', 'config.json')
TICKS = 19200000.0

# state: 'verified' = measured to hold real-time speed; 'experimental' = installs only with --experimental
GAMES = {
    'smash': dict(tid='01006A800016E000', name='Super Smash Bros. Ultimate', ver='13.0.5',
                  bid='21450C647B8C5940ED5B68218EA128FD3C5D597D', state='verified',
                  pch='steady-speed-13.0.5.pchtxt', build=['01006A800016E000/SteadySpeed/src/build.py'],
                  sig=(8, '30444f4d', '0529e740'),
                  probe=dict(kind='steps', frames=0x593B4CC, steps=0x52C5184, per_second=60.0)),
    'za': dict(tid='0100F43008C44000', name='Pokemon Legends Z-A', ver='2.0.2',
               bid='B1F12FD919EAE86AB8A978317677E64BCE443D1F', state='verified',
               pch='za-2.0.2.pchtxt', build=['tools/zaspeed.py'],
               sig=(0, '00000001', '03164048'),
               probe=dict(kind='ticks', frames=0x617A900, time=0x617A908)),
    'arceus': dict(tid='01001F5010DFA000', name='Pokemon Legends: Arceus', ver='1.1.1',
                   bid='AEE8F150DDA1B5A838806E1A5EA6827AD9F3C51E', state='verified',
                   pch='steady-speed-1.1.1.pchtxt', build=['tools/gfspeed.py', 'arceus'],
                   sig=(8, '30444f4d', '042706e0'),
                   probe=dict(kind='ticks', frames=0x428D840, time=0x428D848)),
    'letsgo': dict(tid='010003F003A34000', name="Pokemon Let's Go, Pikachu!", ver='1.0.2',
                   bid='C208DB6A4EF4361F28B8402BE0F7CD9A', state='experimental',
                   pch='steady-speed-1.0.2.pchtxt', build=['tools/gfspeed.py', 'letsgo'],
                   sig=(8, '30444f4d', '015f8f50'),
                   probe=dict(kind='ticks', frames=0x160C840, time=0x160C848)),
}
EMU_RE = re.compile(r'(?:^|[._])(yuzu|eden|lichii)(?:[._]|$)', re.I)     # a whole name part, not a substring
DESKTOP_DIRS = ['~/.local/share/%s/load', '~/.var/app/%s/data/load', '~/AppData/Roaming/%s/load', '~/Library/Application Support/%s/load']
DESKTOP_NAMES = ['eden', 'yuzu']


# ---------- small helpers ----------
def say(*a): print(*a, flush=True)
def cfg_load():
    try: return json.load(open(CFG))
    except Exception: return {}
def cfg_save(c):
    os.makedirs(os.path.dirname(CFG), exist_ok=True); json.dump(c, open(CFG, 'w'), indent=1)
def interactive(): return sys.stdin.isatty() and not ARGS.yes
def ask(question, default=None):
    """Ask on the terminal. With --yes or without a terminal the default is used (None = cannot answer)."""
    if not interactive(): return default
    try: a = input(f"{question}{' [' + str(default) + ']' if default else ''}: ").strip()
    except EOFError: return default
    return a or default
def ask_path(key, question, must_exist=True, candidates=()):
    """A remembered path, else the first existing candidate (confirmed), else ask until a usable path or blank."""
    c = cfg_load(); p = c.get(key)
    if p and os.path.exists(os.path.expanduser(p)): return os.path.expanduser(p)
    found = next((os.path.expanduser(x) for x in candidates if os.path.exists(os.path.expanduser(x))), None)
    while True:
        a = ask(question + ' (blank to skip)', found)
        if not a: return None
        a = os.path.expanduser(a.strip('\'"'))
        if os.path.exists(a) or not must_exist:
            c[key] = a; cfg_save(c); return a
        say('  not found:', a)
def run(cmd, **kw):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=kw.pop('timeout', 300), **kw)
    except subprocess.TimeoutExpired: return subprocess.CompletedProcess(cmd, 124, '', 'timed out')
def pick_games(names, allow_experimental):
    if names:
        bad = [n for n in names if n not in GAMES]
        if bad: sys.exit(f"unknown game: {', '.join(bad)} (known: {', '.join(GAMES)})")
        keys = list(names)
    else: keys = [k for k, g in GAMES.items() if g['state'] == 'verified' or allow_experimental]
    out = []
    for k in keys:
        if GAMES[k]['state'] != 'verified' and not allow_experimental:
            say(f"skipping {k}: experimental (add --experimental to include it)"); continue
        out.append(k)
    return out
def pch_path(k): g = GAMES[k]; return os.path.join(ROOT, g['tid'], 'SteadySpeed', 'exefs', g['pch'])


# ---------- doctor / list ----------
def have_as(): return all(shutil.which('aarch64-linux-gnu-' + t) for t in ('as', 'ld', 'objcopy'))
def cmd_doctor(_=None):
    rows = [('python %d.%d' % sys.version_info[:2], True, 'everything'),
            ('aarch64-linux-gnu-as/ld/objcopy', have_as(), 'only to rebuild patches from source (prebuilt ones are in the repo); package: binutils-aarch64-linux-gnu'),
            ('adb', bool(shutil.which('adb')), 'install to / verify on an Android device; package: android-tools'),
            ('nstool', bool(shutil.which('nstool') or cfg_load().get('nstool')), 'optional: only to read the build id out of a game package (you are asked for its path)'),
            ('git', bool(shutil.which('git')), 'only for `build --check`')]
    for name, ok, why in rows: say(f"  {'ok     ' if ok else 'MISSING'}  {name:34s} {why}")
    return 0
def cmd_list(_=None):
    for k, g in GAMES.items():
        say(f"  {k:7s} {g['name']} {g['ver']}  [{g['tid']}]  build id {g['bid'][:16]}...  {g['state']}  {'patch present' if os.path.exists(pch_path(k)) else 'PATCH FILE MISSING'}")
    return 0


# ---------- check: build id of the user's game ----------
def nso_build_id(path):
    d = open(path, 'rb').read(0x60)
    return d[0x40:0x54].hex().upper() if d[:4] == b'NSO0' else None      # 20 bytes; shorter ids are zero-padded
def extract_main(src, nstool, keys, out):
    """Program content = largest .nca in the package; its partition 0 is the exefs. Returns the path of `main` or None."""
    tree = run([nstool, '-k', keys, '--fstree', src]).stdout
    files = [l.strip() for l in tree.splitlines() if re.search(r'\.(nca|tik)$', l.strip())]
    ncas = [f for f in files if f.endswith('.nca') and 'cnmt' not in f]; tik = next((f for f in files if f.endswith('.tik')), None)
    prefixes = ['/secure/', '/'] if src.lower().endswith('.xci') else ['/', '/secure/']
    best, size = None, 0
    for f in ncas:
        for pre in prefixes:
            t = os.path.join(out, 'tmp.nca'); run([nstool, '-k', keys, '-x', pre + f, t, src])
            if os.path.exists(t):
                n = os.path.getsize(t)
                if n > size: size = n; best = os.path.join(out, 'prog.nca'); os.replace(t, best)
                else: os.remove(t)
                break
    if not best: return None
    extra = []
    if tik:
        t = os.path.join(out, 't.tik'); run([nstool, '-k', keys, '-x', '/' + tik, t, src])
        if os.path.exists(t): extra = ['--tik', t]
    run([nstool, '-k', keys] + extra + ['--part0', os.path.join(out, 'exefs'), best])
    m = os.path.join(out, 'exefs', 'main'); return m if os.path.exists(m) else None
def cmd_check(a):
    src = a.file or ask_path('game_file', 'Path to your own dump of the game: the update package if you have one, else the base NSP/XCI, an exefs folder, or the file `main`')
    if not src: say('no file given; skipping the version check (a patch does nothing on a game version it is not made for)'); return 0
    src = os.path.expanduser(src); bid = None
    if os.path.isdir(src): src = os.path.join(src, 'main')
    if not os.path.isfile(src): say('  not found:', src); return 1
    if open(src, 'rb').read(4) == b'NSO0': bid = nso_build_id(src)
    else:           # a package: needs nstool and the user's own keys file, both supplied by the user
        c = cfg_load(); nstool = (c.get('nstool') if c.get('nstool') and os.path.exists(c['nstool']) else None) or shutil.which('nstool') \
            or ask_path('nstool', 'Opening a package needs the nstool program. Path to nstool')
        if not nstool: say('  no nstool: give the extracted `main` file or exefs folder instead.'); return 1
        keys = ask_path('keys', 'Path to your own keys file, dumped from your own console (only its path is used; it is handed to nstool)')
        if not keys: say('  no keys file given: give the extracted `main` file or exefs folder instead.'); return 1
        with tempfile.TemporaryDirectory(prefix='steady-') as tmp:
            m = extract_main(src, nstool, keys, tmp); bid = nso_build_id(m) if m else None
        if not bid: say('  could not read `main` from this file (keys do not fit, a compressed package, or not a game package).'); return 1
    say('  build id:', bid)
    hit = [k for k, g in GAMES.items() if bid == g['bid'].ljust(40, '0')]
    if hit: g = GAMES[hit[0]]; say(f"  matches: {g['name']} {g['ver']} -> mod `{hit[0]}` ({g['state']})")
    else: say('  no mod in this repo is made for this build. Mods are tied to: ' + ', '.join(f"{g['name']} {g['ver']}" for g in GAMES.values()))
    return 0 if hit else 2


# ---------- build ----------
def cmd_build(a):
    if not have_as():
        say('aarch64 assembler not found: the prebuilt patch files in the repo are used as they are.'); return 1 if a.check else 0
    done = set()
    for k in (a.games or list(GAMES)):
        g = GAMES[k]; key = tuple(g['build'])
        if key in done: continue
        done.add(key); r = run([sys.executable, os.path.join(ROOT, g['build'][0])] + g['build'][1:])
        say(f"  {k}: {(r.stdout.strip().splitlines() or ['built'])[-1] if r.returncode == 0 else 'FAILED: ' + r.stderr.strip()[-300:]}")
        if r.returncode: return 1
    if a.check:
        r = run(['git', '-C', ROOT, 'status', '--porcelain', '--', '*.pchtxt', '*.s'])
        if r.stdout.strip(): say('patch files differ from what the sources generate:\n' + r.stdout); return 1
        say('  patch files match their sources')
    return 0


# ---------- targets ----------
def adb(serial, *args, **kw): return run(['adb'] + (['-s', serial] if serial else []) + list(args), **kw)
def adb_devices():
    if not shutil.which('adb'): return []
    return [l.split()[0] for l in run(['adb', 'devices']).stdout.splitlines()[1:] if l.strip().endswith('device')]
def sh(serial, command, root=False):
    return adb(serial, 'shell', "su -c '%s'" % command.replace("'", "'\\''") if root else command)
def choose(title, options, key=None):
    """Pick one of several; remembers the choice under `key`."""
    if not options: return None
    c = cfg_load()
    if key and c.get(key) in options: return c[key]
    if len(options) == 1: pick = options[0]
    else:
        say(title); [say(f"  {i + 1}. {o}") for i, o in enumerate(options)]
        a = ask('number', '1'); pick = options[int(a) - 1] if a and a.isdigit() and 0 < int(a) <= len(options) else options[0]
    if key: c[key] = pick; cfg_save(c)
    return pick
def targets(a):
    """List of (description, kind, value): load folders on this computer and emulator packages on Android devices."""
    out = []
    if a.dir: return [('folder ' + a.dir, 'dir', os.path.expanduser(a.dir))]
    serials = [a.adb] if a.adb else adb_devices()
    for s in serials:
        pk = [l.split(':', 1)[1].strip() for l in sh(s, 'pm list packages').stdout.splitlines() if ':' in l]
        for p in ([a.emu] if a.emu else [p for p in pk if EMU_RE.search(p)]): out.append((f"Android {s}: {p}", 'adb', (s, p)))
    if not a.adb:
        for n in DESKTOP_NAMES:
            for d in DESKTOP_DIRS:
                p = os.path.expanduser(d % n)
                if os.path.isdir(os.path.dirname(p)): out.append((f"this computer: {p}", 'dir', p))
    return out
def pick_targets(a):
    t = targets(a)
    if not t:
        p = ask_path('load_dir', "No emulator found. Path to your emulator's `load` folder (in the emulator: File > Open mod data location, one level up)", must_exist=False)
        return [('folder ' + p, 'dir', p)] if p else []
    if a.all_targets or len(t) == 1 or a.dir or a.emu: return t
    say('Where to install?'); [say(f"  {i + 1}. {d}") for i, (d, _, _) in enumerate(t)]; say(f"  {len(t) + 1}. all of them")
    n = ask('number', str(len(t) + 1))
    return t if not n or not n.isdigit() or int(n) > len(t) or int(n) < 1 else [t[int(n) - 1]]
def android_put(serial, pkg, tid, src_file, remove=False):
    dest = f"/storage/emulated/0/Android/data/{pkg}/files/load/{tid}/SteadySpeed"
    tmp = '/data/local/tmp/steady-speed-mods'
    if not remove and 'yes' not in sh(serial, f"[ -d /storage/emulated/0/Android/data/{pkg}/files ] && echo yes").stdout + sh(serial, f"[ -d /storage/emulated/0/Android/data/{pkg}/files ] && echo yes", root=True).stdout:
        return False, 'this app has no data folder on the device: start it once, or check the package name'
    if not remove:
        sh(serial, f"rm -rf {tmp}; mkdir -p {tmp}"); r = adb(serial, 'push', src_file, tmp + '/')
        if r.returncode: return False, r.stderr.strip()[-200:]
    action = f"rm -rf {dest}" if remove else f"mkdir -p {dest}/exefs && cp {tmp}/{os.path.basename(src_file)} {dest}/exefs/ && ls {dest}/exefs"
    for root in (False, True):          # the shell user may write there; if not, try root
        r = sh(serial, action, root=root)
        ok = r.returncode == 0 and 'denied' not in (r.stdout + r.stderr).lower() and 'No such' not in (r.stdout + r.stderr)
        if ok: return True, ('root' if root else 'shell')
    return False, (r.stdout + r.stderr).strip()[-200:]
def cmd_install(a, remove=False):
    games = pick_games(a.games, a.experimental or remove); tg = pick_targets(a); rc = 0
    if not games or not tg: say('nothing to do'); return 1
    for desc, kind, val in tg:
        for k in games:
            g = GAMES[k]; src = pch_path(k)
            if not os.path.exists(src): say(f"  {k}: patch file missing, run `steady.py build`"); rc = 1; continue
            if kind == 'dir':
                d = os.path.join(val, g['tid'], 'SteadySpeed')
                if remove: shutil.rmtree(d, ignore_errors=True); ok, how = True, ''
                else: os.makedirs(d + '/exefs', exist_ok=True); shutil.copy2(src, d + '/exefs/'); ok, how = True, ''
            else: ok, how = android_put(val[0], val[1], g['tid'], src, remove)
            say(f"  {'removed' if remove else 'installed'} {k} -> {desc}" if ok else f"  FAILED {k} -> {desc}: {how}"); rc |= 0 if ok else 1
    if not remove and not rc: say('Restart the game. The patch only applies to the exact game version listed by `steady.py list`.')
    return rc


# ---------- verify (Android, root, native-code CPU mode) ----------
def mem_words(serial, pid, addr, n):
    r = sh(serial, f"xxd -s {addr} -l {4 * n} -g4 -e /proc/{pid}/mem", root=True)
    w = []
    for l in r.stdout.splitlines(): w += [int(x, 16) for x in l.split(':', 1)[1].split()[:4] if re.fullmatch(r'[0-9a-f]{8}', x)] if ':' in l else []
    return w[:n]
def find_base(serial, pid, sig):
    off, w0, w1 = sig
    for l in sh(serial, f"grep ' r-xs ' /proc/{pid}/maps", root=True).stdout.splitlines():
        base = int(l.split('-')[0], 16)
        if mem_words(serial, pid, base + off, 2) == [int(w0, 16), int(w1, 16)]: return base
    return None
def cmd_verify(a):
    g = GAMES[a.game]; pr = g['probe']; t = [x for x in targets(a) if x[1] == 'adb']
    if not t: say('verify needs an Android device over adb with a supported emulator installed'); return 1
    serial, pkg = (t[0][2] if len(t) == 1 else next(x[2] for x in t if x[0] == choose('Which emulator is running the game?', [x[0] for x in t])))
    if 'uid=0' not in sh(serial, 'id', root=True).stdout: say('verify needs root access on the device to read the game\'s counters from the emulator\'s memory'); return 1
    if interactive(): ask(f"Start {g['name']} in {pkg}, get into normal gameplay (a match, walking around), then press Enter")
    pid = sh(serial, f"pidof {pkg}").stdout.strip().split(' ')[0]
    if not pid: say(f"{pkg} is not running"); return 1
    base = find_base(serial, pid, g['sig'])
    if base is None: say("game code not found in the emulator's memory: wrong game/version running, or the emulator is not in native-code (NCE) CPU mode"); return 1
    def sample():
        f = mem_words(serial, pid, base + pr['frames'], 1); v = mem_words(serial, pid, base + (pr['steps'] if pr['kind'] == 'steps' else pr['time']), 2)
        now = float(sh(serial, 'date +%s.%N').stdout.strip())
        if not f or len(v) < 2: return None
        return now, f[0], (v[0] / pr['per_second'] if pr['kind'] == 'steps' else (v[0] | v[1] << 32) / TICKS)
    slow = None
    if a.slow:      # freeze the emulator 30 ms out of every 60 ms so that it really cannot keep up; the loop ends by itself
        loop = (f"E=$(( $(date +%s) + {a.seconds + 60} )); while [ $(date +%s) -lt $E ] && [ ! -e /data/local/tmp/steady-slow.stop ]; do "
                f"kill -STOP {pid}; usleep 30000; kill -CONT {pid}; usleep 30000; done; kill -CONT {pid}; rm -f /data/local/tmp/steady-slow.stop /data/local/tmp/steady-slow.sh\n")
        with tempfile.NamedTemporaryFile('w', suffix='.sh', delete=False) as f: f.write(loop)
        adb(serial, 'push', f.name, '/data/local/tmp/steady-slow.sh'); os.unlink(f.name)
        sh(serial, "rm -f /data/local/tmp/steady-slow.stop; nohup sh /data/local/tmp/steady-slow.sh </dev/null >/dev/null 2>&1 &", root=True); slow = True
    try:
        rows = []; n = max(2, a.seconds // 10 + 1)
        for i in range(n):
            s = sample()
            if s: rows.append(s); say(f"  sample {i + 1}/{n}")
            if i < n - 1: time.sleep(10)
    finally:
        if slow: sh(serial, f"touch /data/local/tmp/steady-slow.stop; sleep 1; kill -CONT {pid}", root=True)
    if len(rows) < 2 or rows[-1][1] == rows[0][1]:
        say('no counter movement: is the SteadySpeed patch installed and the game in gameplay? (Smash counts without the patch too.)'); return 1
    dt = rows[-1][0] - rows[0][0]; fps = ((rows[-1][1] - rows[0][1]) & 0xFFFFFFFF) / dt; speed = (rows[-1][2] - rows[0][2]) / dt
    ok = abs(speed - 1) <= 0.03
    say(f"  {g['name']}: {fps:.1f} frames/s, game time {speed:.3f} of real time over {dt:.0f} s{' (slowed)' if a.slow else ''} -> {'PASS' if ok else 'outside 3%'}")
    return 0 if ok else 2


# ---------- package / guided ----------
def cmd_package(a):
    os.makedirs(os.path.join(ROOT, 'dist'), exist_ok=True)
    for k, g in GAMES.items():
        if not os.path.exists(pch_path(k)): continue
        z = os.path.join(ROOT, 'dist', f"{k}-{g['ver']}-SteadySpeed{'' if g['state'] == 'verified' else '-experimental'}.zip")
        with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as f:
            f.write(pch_path(k), f"{g['tid']}/SteadySpeed/exefs/{g['pch']}")
            for readme in (os.path.join(ROOT, g['tid'], 'SteadySpeed', 'README.md'), os.path.join(ROOT, g['tid'], 'README.md')):
                if os.path.exists(readme): f.write(readme, f"{g['tid']}/SteadySpeed/README.md"); break
        say('  ' + os.path.relpath(z, ROOT))
    return 0
def cmd_guided(a):
    say('1/4 Tools on this computer'); cmd_doctor()
    say('\n2/4 Games'); cmd_list()
    exp = (ask('Include experimental mods (not proven to help)? y/n', 'n') or 'n').lower().startswith('y')
    say('\n3/4 Your game version (optional: confirms the mod fits your copy)'); a.file = None; cmd_check(a)
    say('\n4/4 Install'); a.games = []; a.experimental = exp; rc = cmd_install(a)
    if rc == 0 and adb_devices() and (ask('Measure game speed now on the Android device (needs root)? y/n', 'n') or 'n').lower().startswith('y'):
        a.game = choose('Which game?', pick_games([], exp)); a.seconds = 60; a.slow = False; rc = cmd_verify(a)
    return rc


def main():
    global ARGS
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--yes', action='store_true', help='never ask: use remembered answers and defaults')
    sub = p.add_subparsers(dest='cmd')
    def target_opts(s):
        s.add_argument('--adb', help='Android device serial'); s.add_argument('--emu', help='emulator package name'); s.add_argument('--dir', help="an emulator's load folder")
        s.add_argument('--all-targets', action='store_true', help='every emulator found, without asking')
    sub.add_parser('doctor'); sub.add_parser('list'); sub.add_parser('package')
    s = sub.add_parser('check'); s.add_argument('file', nargs='?')
    s = sub.add_parser('build'); s.add_argument('games', nargs='*'); s.add_argument('--check', action='store_true')
    for name in ('install', 'uninstall'):
        s = sub.add_parser(name); s.add_argument('games', nargs='*'); s.add_argument('--experimental', action='store_true'); target_opts(s)
    s = sub.add_parser('verify'); s.add_argument('game', choices=list(GAMES)); s.add_argument('--seconds', type=int, default=60); s.add_argument('--slow', action='store_true'); target_opts(s)
    ARGS = p.parse_args()
    for k, v in dict(adb=None, emu=None, dir=None, all_targets=False, experimental=False, games=[], file=None).items():
        if not hasattr(ARGS, k): setattr(ARGS, k, v)
    f = dict(doctor=cmd_doctor, list=cmd_list, check=cmd_check, build=cmd_build, install=cmd_install, verify=cmd_verify, package=cmd_package,
             uninstall=lambda a: cmd_install(a, remove=True)).get(ARGS.cmd, cmd_guided)
    sys.exit(f(ARGS) or 0)

if __name__ == '__main__': main()
