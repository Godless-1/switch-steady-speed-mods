# Switch steady-speed mods

Patches that keep a Switch game's speed tied to real time when an emulator cannot hold the game's frame rate:
frames are dropped, the game does not go into slow motion (or, in one case, fast-forward).
Built and measured on an Android device with two yuzu-family emulators (Lichii and Eden), CPU in native-code mode.

Each mod is an `exefs` text patch (`.pchtxt`). It carries the game's build id, so it does nothing on any other
game version. No game code or data is included here, only the bytes the patch adds.

## Status

| Game | Version (build id) | Folder | State |
|---|---|---|---|
| Super Smash Bros. Ultimate | 13.0.5 (`21450C64...`) | `01006A800016E000/SteadySpeed` | Verified on both emulators |
| Pokemon Legends Z-A | 2.0.2 (`B1F12FD9...`) | `0100F43008C44000/SteadySpeed` | Verified on both emulators |
| Pokemon Legends: Arceus | 1.1.1 (`AEE8F150...`) | `01001F5010DFA000/SteadySpeed` | Verified on both emulators for movement; camera turning stays per frame (see results) |
| Pokemon Let's Go, Pikachu! | 1.0.2 (`C208DB6A...`) | `010003F003A34000/SteadySpeed` | Experimental: no measurable effect so far |

Folders named `Measure`, `SteadySpeedCoarse`, `SteadySpeedOff-measure-only` and `Test2x-not-for-play` are test
builds used for measuring. Do not play with them.

Measured numbers and method: `docs/RESULTS.md`. Technical notes: `docs/NOTES.md`.

## Install

One command does everything and asks for whatever it cannot find:

```
python3 steady.py
```

It checks the tools on your computer, lists the games, optionally reads the build id from your own dump of
the game to confirm the mod fits (an extracted `main` file, or a package, for which it asks you for the `nstool`
program and your own keys file; it never searches for keys and ships none), finds emulators on this computer and on Android devices connected over adb, installs the mods, and
can then measure the game's speed on an Android device (this step needs root access to read the emulator's memory). Answers (paths only) are remembered.

Single steps: `steady.py doctor | list | check [file] | build [--check] | install | uninstall | verify <game> [--slow] | package`.
`--yes` never asks and uses remembered answers and defaults (for scripts). Experimental mods install only with `--experimental`.

By hand: copy the mod folder (only its `exefs/` is needed) to `<emulator files>/load/<title id>/SteadySpeed/` and
restart the game. Remove the folder to uninstall. Use one frame-rate or speed mod per game at a time.

Every push to this repo rebuilds the patches from source on GitHub and fails if they differ from the committed
files; a tag `v*` publishes ready-to-unpack zips as a release (`.github/workflows/build.yml`).

## How they work

A game advances its world by a fixed amount per frame. Each patch adds a small routine that runs once per frame
(or once per main-loop pass), reads the console clock (`nn::os::GetSystemTick`), and sets how much game time that
frame advances, carrying the remainder so the long-run average is exact. The routine sits in the unused padding
after the game's code and keeps its few variables in unused writable memory, so nothing is written into code
(needed for the emulators' native-code mode, where code is read-only). Details per game are in each mod's README.

## Layout

- `<title id>/<mod name>/exefs/*.pchtxt`: the patch. `src/`: the routine in assembly (hand-written for Smash, where it is the input of `build.py`; generated elsewhere).
- `steady.py`: the one-command tool described above (Python standard library only).
- `tools/`: `nso.py` (unpack a game's `main` to a memory image), `xref.py`, `disasm.py`, `relocs.py`, `pltfind.py`,
  `deadcode.py` (analysis helpers), `gfspeed.py` and `zaspeed.py` (patch generators for the Pokemon titles).
  The Smash generator is `01006A800016E000/SteadySpeed/src/build.py`.
  The generators need `aarch64-linux-gnu-as/ld/objcopy`; the analysis helpers need `capstone`, `lz4` and `numpy`.
  The generators read nothing from the game; the analysis tools need your own dump of the game's `main`.
- `measure/`: `clock.py` (match clock by OCR), `period.py` (camera turn time from a screen recording),
  `warp.py` (speed of one recording relative to another), `flow.py` (scroll speed). They need `numpy`, `ffmpeg`,
  and for `clock.py` also `Pillow` and `tesseract`. Time windows and crop boxes in them are example values.

## Limits

Emulator use only, offline play only. A patch for one game version does not apply to another.
