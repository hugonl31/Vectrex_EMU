#!/usr/bin/env python3
r"""Vectrex_EMU - a Vectrex emulator that looks and sounds like a real Vectrex.

    Vectrex_EMU.exe [ROM] [options]     (or: pythonw src\frontend\vectrex_emu.py ...; --help: cmdline.py)

Without a ROM the Vectrex starts the cartridge used last (or, without one, its built-in game Mine Storm).

The emulator core (core\vectrex_core.exe, built from src\core: the vecx core, GPL) runs the BIOS and
the cartridge and sends every frame's vectors with their timing; this window draws the beam as a
soft round spot whose brightness and width follow the time it spent per pixel, with phosphor
afterglow and bloom, the mains hum wobble, the brightness bending of the high voltage, the
Vectrex buzz and the small built-in speaker. The analog model (zero-reference drift, the shift
register timing, the BIOS text offset, the beam look) was fitted to photos, a video and a sound
recording of a real Vectrex (2026-10-08).

Keys (only what full screen needs; everything else is in the menu bar, the keyboard is the players')
  F11 full screen, Esc (ROM browser: close; full screen: back to the window; window: quit),
  L ROM browser, O overlay on / off, P pause, Ctrl+E eject (Mine Storm), Ctrl+R RESET button,
  Page Up / Page Down the volume knob, which is also the power switch, as on the Vectrex: down to
  0 % = off, up from 0 % = on (a dirty potentiometer while turning), + / - / 0 size
Controls (Controls > Keyboard and controllers): each player's controller (the connected ones, by name) and keys - both
  work at once; each controller keeps its own axes, buttons and dead zone; a test field per player.
  Defaults: player 1 arrows + A W S D (buttons 1-4), Shift half stick, and the first controller found
  (its X / Y axes, buttons 1-4; an Xbox pad: the left stick, X Y A B); player 2 keyboard, no keys.
Settings are kept in system/settings.json next to the exe (or in %APPDATA%\Vectrex_EMU if that folder
is read-only). The screen is shown at a fixed 60 Hz whatever the game's frame rate: every line lights
the phosphor at the moment the beam drew it and the spot fades from there to black, so afterglow and
trails move smoothly (vsync on a 60 / 120 / 240 Hz monitor, else paced to 60 Hz - G-Sync shows it as is).
"""
import argparse, ctypes, ctypes.wintypes as W, json, math, os, queue, random, shutil, struct, subprocess
import sys, threading, time, datetime, collections, re, gc, platform
import tkinter as tk
import palette
import library
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
APP_LOG = collections.deque(maxlen=3000)                # (the program's own messages and errors: the debug report's
T_START = time.time()                                   #  app_log.txt - the exe has no console, they went nowhere)
class _Tee:
    def __init__(self, f):
        self.f = f
    def write(self, s):
        if s:
            APP_LOG.append(s)
        if self.f is not None:
            try: return self.f.write(s)
            except Exception: pass   # noqa
        return len(s or '')
    def flush(self):
        if self.f is not None:
            try: self.f.flush()
            except Exception: pass   # noqa
    def __getattr__(self, k):
        return getattr(self.f, k)
sys.stdout, sys.stderr = _Tee(sys.stdout), _Tee(sys.stderr)
import vecrender
import vart
import deck
import darkmenu
deck.V = sys.modules[__name__]                  # (the control deck reads this module's tables)
import getter
getter.V = sys.modules[__name__]                # (Get games & extras: the folders)
import pctest
pctest.V = sys.modules[__name__]                # (Test this PC: the Quality profile that suits it)
import v4e
import fatimg
import uvp
import links
import perfcheck
import recorder

IS_WIN, IS_MAC = sys.platform == 'win32', sys.platform == 'darwin'
# Steam Deck Game Mode (gamescope): one window is shown - a second one (the first-run setup) stays out of
# sight, and there is no mouse for the volume knob: there the setup is skipped and the Vectrex starts on
IN_GAMESCOPE = bool(os.environ.get('GAMESCOPE_WAYLAND_DISPLAY')) or os.environ.get('XDG_CURRENT_DESKTOP', '').lower() == 'gamescope'
def _raspberry_pi():
    """a Raspberry Pi (its device tree names the board): its V3D graphics want the Low quality profile"""
    for f in ('/proc/device-tree/model', '/sys/firmware/devicetree/base/model'):
        try:
            with open(f, 'rb') as fh:
                if b'Raspberry Pi' in fh.read():
                    return True
        except OSError:
            pass
    return False
IS_PI = sys.platform.startswith('linux') and _raspberry_pi()
if not IS_WIN:                                          # macOS / Linux: the window, keys, controllers, sound
    import osdep
if getattr(sys, 'frozen', False):                       # Vectrex_EMU.exe (PyInstaller; macOS: next to Vectrex_EMU.app)
    ROOT = os.path.dirname(os.path.abspath(sys.executable)) if IS_WIN else osdep.app_root(sys.executable)
else:                                                   # src\frontend\vectrex_emu.py
    ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
# the core and the power sounds travel inside the program (Vectrex_EMU.exe: unpacked to its temp folder at
# start); from the sources they come from the project folders. Next to the program, the same on every system:
# bios (bios.bin, the speech ROM), roms (the user's ROMs) and overlays (Mine Storm (built in).art and the user's)
RES = getattr(sys, '_MEIPASS', ROOT)
CORE = os.path.join(RES, 'core', 'vectrex_core.exe' if IS_WIN else 'vectrex_core')
if os.environ.get('VECTREX_CORE'):                       # (tests: another build of the core, e.g. one tuned for this CPU)
    CORE = os.environ['VECTREX_CORE']
# the folder 'system' next to the program: the BIOS, the speech ROM, the settings (it was called 'bios' before:
# renamed once, when it can be)
if os.path.isdir(os.path.join(ROOT, 'bios')) and not os.path.exists(os.path.join(ROOT, 'system')):
    try:
        os.replace(os.path.join(ROOT, 'bios'), os.path.join(ROOT, 'system'))
    except OSError:
        pass
SYS_DIRS = [os.path.join(ROOT, 'system'), os.path.join(ROOT, 'bios'), os.path.join(RES, 'system'), os.path.join(RES, 'bios')]
BIOS = next((os.path.join(d, 'bios.bin') for d in SYS_DIRS if os.path.exists(os.path.join(d, 'bios.bin'))),
            os.path.join(ROOT, 'system', 'bios.bin'))
# the VecVoice's speech ROM (SP0256-AL2, (c) Microchip Technology Inc.): not shipped - the user downloads
# it from Joe Zbiciak's page (Microchip let him distribute it) into the system folder next to the program
SP_ROM_URL = 'http://spatula-city.org/~im14u2c/sp0256-al2/'
def sp_rom():
    for d in SYS_DIRS:
        for n in ('sp0256-al2.bin', 'al2.bin'):
            if os.path.exists(os.path.join(d, n)):
                return os.path.join(d, n)
    return None
def dark_title(win):
    """the window's title bar and border dark, as the menus: DWM attributes (Windows only)"""
    if not IS_WIN:
        return
    try:
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        for a, v in ((20, 1), (35, 0x000e0f0b), (34, 0x00252a1d), (36, 0x00cfd6c8)):   # dark mode, caption, border, text
            val = ctypes.c_int(palette.bgr(v) if a != 20 else v)   # (the colour scheme: blue or green)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, a, ctypes.byref(val), 4)
    except Exception:   # noqa
        pass
if IS_WIN:                      # (Windows' own dialogs - Open, Save, folders - dark too: the app's preferred mode,
    try:                        #  uxtheme ordinal 135 SetPreferredAppMode(ForceDark), 136 FlushMenuThemes; Windows 10
        _ux = ctypes.windll.uxtheme  #  1903+ and 11 - older ones ignore it)
        _ux[135](2); _ux[136]()
    except Exception:   # noqa
        pass
DARK_MENU = not IS_MAC          # (the menu bar drawn by the emulator, dark; macOS keeps its own at the top)
def _writable(d):
    try:
        t = os.path.join(d, '.write_test'); open(t, 'w').close(); os.remove(t); return True
    except OSError:
        return False
# The settings (JSON, SETTINGS_F) live next to the exe (portable: copy the folder and the settings come along); a
# folder that cannot be written (e.g. Program Files) falls back to %APPDATA%\Vectrex_EMU
APPDATA_DIR = os.path.join(os.environ.get('APPDATA', ROOT), 'Vectrex_EMU') if IS_WIN else osdep.settings_dir()
SETTINGS_DIR = ROOT if _writable(ROOT) else APPDATA_DIR
# the settings file: system/settings.json next to the program (with the BIOS: the folders next to it are for the
# ROMs, overlays and cards), else settings.json in the fallback folder; the earlier names are moved there once
SETTINGS_F = os.path.join(ROOT, 'system', 'settings.json') if SETTINGS_DIR == ROOT else os.path.join(APPDATA_DIR, 'settings.json')
def _move_old_settings():
    if os.path.exists(SETTINGS_F):
        return
    for old in (os.path.join(ROOT, 'bios', 'settings.json'), os.path.join(SETTINGS_DIR, 'Vectrex_EMU.conf'),
                os.path.join(SETTINGS_DIR, 'settings.json')):
        if os.path.abspath(old) != os.path.abspath(SETTINGS_F) and os.path.exists(old):
            try:
                os.makedirs(os.path.dirname(SETTINGS_F), exist_ok=True)
                os.replace(old, SETTINGS_F)
            except OSError:
                pass
            return
_move_old_settings()
# the command line (cmdline.py): read here, before the settings are - what it changes goes into a copy of them for this run
SETTINGS_EPOCH = 2                                      # (see _settings_epoch)
ARGS = None
def read_args():
    global ARGS, SETTINGS_F
    import cmdline
    try: _ver = open(next(p for p in (os.path.join(d, 'VERSION') for d in (RES, ROOT)) if os.path.isfile(p))).read().strip()
    except (OSError, StopIteration): _ver = ''
    ARGS = cmdline.start(SETTINGS_F, ROOT, SETTINGS_DIR, _ver, epoch=SETTINGS_EPOCH)
    SETTINGS_F = ARGS.settings_f
if __name__ == '__main__':
    read_args()
# 2026-11-22, the beam on the phosphor: the picture's and the unit's settings back to their defaults once, as a clean install (the
# owner) - the sound, the controls, the games' overlays and everything about the PC stay
SOUND_KEYS = ('buzz_on', 'buzz_vol', 'speaker_on', 'volume', 'voice_vol', 'voice_full', 'jack_mode', 'jack_vol', 'motor_on', 'motor_vol')
def _settings_epoch():
    try:
        d = json.load(open(SETTINGS_F))
    except Exception:           # noqa: first run
        return
    if not isinstance(d, dict) or d.get('settings_epoch', 0) >= SETTINGS_EPOCH:
        return
    if isinstance(d.get('display'), dict):
        d['display'] = {k: v for k, v in d['display'].items() if k in SOUND_KEYS}
    if isinstance(d.get('defaults'), dict):
        d['defaults'].pop('unit', None)
        if isinstance(d['defaults'].get('display'), dict):
            d['defaults']['display'] = {k: v for k, v in d['defaults']['display'].items() if k in SOUND_KEYS}
    d.pop('unit', None); d['unit_name'] = 'owner'
    for g in (d.get('per_game') or {}).values():
        if isinstance(g, dict) and isinstance(g.get('look'), dict):
            g['look'] = {k: v for k, v in g['look'].items() if k in SOUND_KEYS}
    d['settings_epoch'] = SETTINGS_EPOCH
    try:
        tmp = SETTINGS_F + '.tmp'
        json.dump(d, open(tmp, 'w'), indent=1); os.replace(tmp, SETTINGS_F)
    except OSError:
        pass
_settings_epoch()
try:                            # (the colour scheme, before the first window: Display > Colours)
    palette.NAME = 'green' if json.load(open(SETTINGS_F)).get('palette') == 'green' else 'blue'
except Exception:   # noqa: no settings yet
    palette.NAME = 'blue'
PALETTE_SET = palette.NAME      # (the one chosen - in use after a restart)
# The included game's earlier names (Robot Arena until v1.3.1, Steel Siege until v1.4.2): kept only to move a
# player's files and settings over to the current name - the owner, 2026-11-01: no trace of the old names
GAME_NAME = 'Last Human'
GAME_OLD_NAMES = ('Steel Siege', 'Robot Arena')
def _rename_included_game():
    """once the current game's ROM is in roms (an update put it there): the old names' ROM and overlay removed, save
    files named after them renamed, and every setting kept under an old name (per game: look, controls, overlay, its
    place and size; recent games, the last cartridge) moved to the new one. Each start; nothing to do once moved"""
    roms, arts = os.path.join(ROOT, 'roms'), os.path.join(ROOT, 'overlays')
    if not os.path.isfile(os.path.join(roms, GAME_NAME + '.bin')):
        return
    new_art = os.path.isfile(os.path.join(arts, GAME_NAME + '.png'))
    for old in GAME_OLD_NAMES:
        for d in (roms, arts, os.path.join(SETTINGS_DIR, 'v4e')):   # (saves: e.g. "<name>.bin.ds2431", "<name>.sav")
            try:
                names = os.listdir(d)
            except OSError:
                continue
            for f in names:
                if not f.startswith(old + '.'):
                    continue
                p, low = os.path.join(d, f), f.lower()
                try:
                    if d == roms and low == old.lower() + '.bin':
                        os.remove(p)                            # the old ROM
                    elif d == arts and low == old.lower() + '.png':
                        if new_art:                             # the old overlay (once the new one is there)
                            os.remove(p)
                    elif not os.path.exists(os.path.join(d, GAME_NAME + f[len(old):])):
                        os.replace(p, os.path.join(d, GAME_NAME + f[len(old):]))   # a save: renamed
                except OSError:
                    pass
    try:
        txt = open(SETTINGS_F, encoding='utf-8').read()
    except OSError:
        return
    if not any(o in txt for o in GAME_OLD_NAMES):
        return
    def path(s):                                    # (a path to an old-named file: the new-named one, if it is there)
        b = os.path.basename(s)
        for old in GAME_OLD_NAMES:
            if b.startswith(old + '.'):
                n = s[:len(s) - len(b)] + GAME_NAME + b[len(old):]
                return n if os.path.isfile(n) else s
        return s
    def fix(v):
        if isinstance(v, dict):
            out = {}
            for k, x in v.items():
                if k in GAME_OLD_NAMES:                 # (a game's own settings, keyed by its name)
                    if GAME_NAME in v or any(o in v for o in GAME_OLD_NAMES[:GAME_OLD_NAMES.index(k)]):
                        continue                        # (the newest name's own win)
                    k = GAME_NAME
                elif isinstance(k, str):
                    k = path(k)
                out[k] = fix(x)
            return out
        if isinstance(v, list):
            return [fix(x) for x in v]
        return path(v) if isinstance(v, str) else v
    try:
        st = json.loads(txt)
        new = fix(st)
        if new != st:
            json.dump(new, open(SETTINGS_F, 'w', encoding='utf-8'), indent=1)
    except Exception:   # noqa
        pass
_rename_included_game()
# The included game's UVMC2 edition (v1.4.3 to v1.4.5) is out until its text is fixed (the owner, 2026-11-01): the file
# those versions put in roms is removed once - only that exact file (its checksum), never a player's other copy or
# its saves (uvmc2/lasthuman/ stays). Likewise the small UVMC2 program v1.0.2 - v1.8.1 shipped beside it (the owner,
# 2026-11-23: no longer part of the emulator) - only the file those versions put there
RETIRED_ROMS = {'Last Human (UVMC2).um2': 'cfac241a619e0436cf8a9de054429773',
                'UVMC2 Demo.um2': 'a5a8fddb38477db65497449b040beb78'}
def _retire_roms():
    import hashlib
    for f, md5 in RETIRED_ROMS.items():
        p = os.path.join(ROOT, 'roms', f)
        try:
            if os.path.isfile(p) and hashlib.md5(open(p, 'rb').read()).hexdigest() == md5:
                os.remove(p)
        except OSError:
            pass
_retire_roms()
# Next to the program, every folder you put things in is one level down: roms, overlays, system (BIOS, speech ROM,
# settings), uvmc2 (the UVMC2's SD card) and pitrex (the PiTrex's). 'cache' only holds working files: the SD card
# images a UVMC2 or PiTrex game runs from, built from those folders at its start and copied back at its end.
CACHE_DIR = os.path.join(SETTINGS_DIR, 'cache')
CARD_CACHE = os.path.join(CACHE_DIR, 'card_md5.json')     # (online play: the SD cards' file checksums, kept)
SD_DEFAULT = os.path.join(ROOT if SETTINGS_DIR == ROOT else SETTINGS_DIR, 'uvmc2')
PX_DEFAULT = os.path.join(ROOT, 'pitrex')
# (earlier places: sd, disks/sd and disks/pitrex - moved once; a setting that still names one follows the card)
OLD_CARDS = {SD_DEFAULT: [os.path.join(SETTINGS_DIR, 'sd'), os.path.join(SETTINGS_DIR, 'disks', 'sd')],
             PX_DEFAULT: [os.path.join(ROOT, 'disks', 'pitrex')]}
def _move_old_cards():
    for new, olds in OLD_CARDS.items():
        for old in olds:
            if os.path.isdir(old) and not os.path.exists(new):
                try:
                    os.replace(old, new)
                except OSError:
                    pass
    old = os.path.join(SETTINGS_DIR, 'disks')                 # (its images: into the cache; the folder gone if empty)
    if os.path.isdir(old):
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            for f in os.listdir(old):
                if f.lower().endswith('.img') and not os.path.exists(os.path.join(CACHE_DIR, f)):
                    os.replace(os.path.join(old, f), os.path.join(CACHE_DIR, f))
            if not os.listdir(old):
                os.rmdir(old)
        except OSError:
            pass
_move_old_cards()
def _card_dir(d, default):
    """a card folder from the settings: the default when unset, or when it names an old place that has moved"""
    if not d:
        return default
    if str(d).startswith('/Users/runner/'):                # (the build machine's folder: Mac zips until v1.4.3
        return default                                     #  shipped its test run's settings by mistake)
    if not os.path.isdir(d) and os.path.isdir(default) and \
            os.path.abspath(d) in [os.path.abspath(o) for o in OLD_CARDS.get(default, [])] + [os.path.abspath(os.path.join(ROOT, 'sd'))]:
        return default
    return d
NUL = 'NUL' if IS_WIN else os.devnull      # the core's input recording and an empty cartridge slot: nothing is written or kept
ALG_MAX_X, ALG_MAX_Y = 35000, 41000      # (the core's canvas, vecx.h)
LIVE_OFS = 8000                          # (the lines' coordinates come + this: the core draws 6000 past the canvas, live.c)
OSD_KMIN = 1.5      # the window OSD's smallest text: 6 x this px high (9 px)
MONO, SANS = ('Consolas', 'Segoe UI') if IS_WIN else ('Menlo', 'Helvetica') if IS_MAC else ('DejaVu Sans Mono', 'DejaVu Sans')
RCLICK = '<Button-2>' if IS_MAC else '<Button-3>'    # (the right mouse button: Tk on macOS numbers it 2)
RATE = 44100                      # 16-bit mono from the emulator's AY model (tools/vtest/psg.c)

# ------------------------------------------------------------------ input
class XINPUT_GAMEPAD(ctypes.Structure):
    _fields_ = [('wButtons', W.WORD), ('bLeftTrigger', ctypes.c_ubyte), ('bRightTrigger', ctypes.c_ubyte),
                ('sThumbLX', ctypes.c_short), ('sThumbLY', ctypes.c_short),
                ('sThumbRX', ctypes.c_short), ('sThumbRY', ctypes.c_short)]
class XINPUT_STATE(ctypes.Structure):
    _fields_ = [('dwPacketNumber', W.DWORD), ('Gamepad', XINPUT_GAMEPAD)]
class JOYINFOEX(ctypes.Structure):
    _fields_ = [(n, W.DWORD) for n in ('dwSize', 'dwFlags', 'dwXpos', 'dwYpos', 'dwZpos', 'dwRpos', 'dwUpos',
                                       'dwVpos', 'dwButtons', 'dwButtonNumber', 'dwPOV', 'dwReserved1',
                                       'dwReserved2')]

XI_UP, XI_DOWN, XI_LEFT, XI_RIGHT, XI_START = 0x1, 0x2, 0x4, 0x8, 0x10
XI_A, XI_B, XI_X, XI_Y = 0x1000, 0x2000, 0x4000, 0x8000
# the XInput pad buttons that can be mapped (name -> bit; LT / RT are the triggers)
XI_BUTTONS = dict(A=0x1000, B=0x2000, X=0x4000, Y=0x8000, START=0x10, BACK=0x20, LB=0x100, RB=0x200,
                  LS=0x40, RS=0x80, LT=-1, RT=-2)
XI_AXES = ['LX', 'LY', 'RX', 'RY']
XI_AXIS_NAMES = dict(LX='left stick X', LY='left stick Y', RX='right stick X', RY='right stick Y')
# a WinMM joystick's axes (X and Y always, the others when its caps say so)
JOY_AXES = ['X', 'Y', 'Z', 'R', 'U', 'V']
JOY_AXIS_CAP = dict(Z=0x1, R=0x2, U=0x4, V=0x8)
JOY_HASPOV = 0x10
# where Windows keeps a USB joystick's own name (WinMM itself calls them all "Microsoft PC-joystick driver")
REG_OEM = r'System\CurrentControlSet\Control\MediaProperties\PrivateProperties\Joystick\OEM\VID_%04X&PID_%04X'
# fire direction (0 = right, counter-clockwise in 45 degree steps) -> button mask
DIR_MASK = [8, 8 | 2, 2, 1 | 2, 1, 1 | 4, 4, 8 | 4]
# the Vectrex's inputs per player: the stick (four directions), buttons 1-4, and a key held for half
# the stick (keyboard only: a controller's stick is analog)
CTRL_INPUTS = ['up', 'down', 'left', 'right', 'b1', 'b2', 'b3', 'b4', 'half']
CTRL_NAMES = dict(up='Up', down='Down', left='Left', right='Right', b1='Button 1', b2='Button 2',
                  b3='Button 3', b4='Button 4', half='Half stick')
# defaults (the owner, 2026-10-19): player 1 on the arrows and A W S D (buttons 1-4: left, top, bottom, right
# - the WASD cross under the left hand), Shift for half the stick;
# player 2 has no keys (a controller, or keys of your own)
DEFAULT_KEYS = {'p1': dict(up=[(0x26, 'Up')], down=[(0x28, 'Down')], left=[(0x25, 'Left')], right=[(0x27, 'Right')],
                           b1=[(0x41, 'A')], b2=[(0x53, 'S')], b3=[(0x44, 'D')], b4=[(0x46, 'F')],   # (a row, as on the controller)
                           half=[(0x10, 'Shift')]),
                'p2': {k: [] for k in CTRL_INPUTS}}
DEFAULT_DEADZONE = 0.2
# keys the emulator keeps for itself (a player can not have them): F11, F9 / F12 (Record), Esc, Page Up / Down, + - 0 9 (the
# window size, the real size), P L O C (pause, the ROM browser, the overlay, the case) and everything with Ctrl
RESERVED_VK = {0x7A: 'F11', 0x78: 'F9', 0x7B: 'F12', 0x1B: 'Esc', 0x21: 'Page Up', 0x22: 'Page Down', 0x11: 'Ctrl', 0xA2: 'Ctrl', 0xA3: 'Ctrl',
               0xBB: '+', 0xBD: '-', 0x30: '0', 0x39: '9', 0x6B: 'Numpad +', 0x6D: 'Numpad -', 0x60: 'Numpad 0',
               0x69: 'Numpad 9', 0x50: 'P', 0x4C: 'L', 0x4F: 'O', 0x43: 'C'}
FAST_FORWARD = 4        # Space held: the game this many times as fast (sound off, every 4th frame shown - the picture as bright
FF_VK = 0x20            #  as at normal speed); not online, linked or recording - a user's wish, 2026-11-16. A player who
                        #  has Space as a control keeps it (no fast forward then)

# the real Vectrex picture's height (the tube's window behind the overlay), for Display > Real size
REAL_PIC_MM = 207.0     # (the overlay sheet: 162 x 207 mm, the owner measured; the picture is as tall as the sheet)

def default_map(dev):
    """a controller's mapping when it is first chosen (2026-10-11): its X / Y axes the stick, its buttons
    1-4 the Vectrex buttons 1-4 (an Xbox pad: the left stick, X Y A B); remapped in the Controls window.
    mode 'analog': the axes, each with a dead zone (dzx / dzy) and an endpoint (epx / epy: the stick
    position that is already full deflection, for sticks with a long travel), link = X and Y set together;
    mode 'buttons': controller buttons for up / down / left / right (full deflection) and half"""
    m = dict(mode='analog', dzx=DEFAULT_DEADZONE, dzy=DEFAULT_DEADZONE, epx=1.0, epy=1.0, link=True,
             up=[], down=[], left=[], right=[], half=[])
    if dev.startswith('xi'):
        m.update(x='LX', xflip=False, y='LY', yflip=False, b1=['X'], b2=['Y'], b3=['A'], b4=['B', 'START'])
    else:
        m.update(x='X', xflip=False, y='Y', yflip=False, b1=['J1'], b2=['J2'], b3=['J3'], b4=['J4'])
    return m

def shape(v, dz, ep):
    """an axis through its dead zone and endpoint: 0 inside the dead zone, then straight up to full
    deflection at the endpoint (and beyond it)"""
    a = abs(v)
    if a <= dz:
        return 0.0
    return math.copysign(min(1.0, (a - dz) / max(0.01, ep - dz)), v)

class JOYCAPSW(ctypes.Structure):
    _fields_ = [('wMid', W.WORD), ('wPid', W.WORD), ('szPname', W.WCHAR * 32),
                ('wXmin', W.UINT), ('wXmax', W.UINT), ('wYmin', W.UINT), ('wYmax', W.UINT),
                ('wZmin', W.UINT), ('wZmax', W.UINT), ('wNumButtons', W.UINT), ('wPeriodMin', W.UINT),
                ('wPeriodMax', W.UINT), ('wRmin', W.UINT), ('wRmax', W.UINT), ('wUmin', W.UINT),
                ('wUmax', W.UINT), ('wVmin', W.UINT), ('wVmax', W.UINT), ('wCaps', W.UINT),
                ('wMaxAxes', W.UINT), ('wNumAxes', W.UINT), ('wMaxButtons', W.UINT),
                ('szRegKey', W.WCHAR * 32), ('szOEMVxD', W.WCHAR * 260)]

class Input:
    """both players' controls: the keyboard (Windows virtual-key codes) and a controller each (an XInput
    pad or a WinMM / DirectInput joystick / gamepad), both at once. Each controller keeps its own mapping
    (axes, buttons, dead zone), so a player can switch controllers without mapping again. Mapped in the
    Controls window and kept in the settings (system/settings.json)."""
    def __init__(self, conf=None):
        self.xi = None
        self.pads = None
        if not IS_WIN:
            self.pads = osdep.Pads()                    # (SDL2: macOS / Linux)
        for dll in (('xinput1_4', 'xinput1_3', 'xinput9_1_0') if IS_WIN else ()):
            try:
                self.xi = getattr(ctypes.windll, dll); break
            except OSError:
                pass
        if IS_WIN:
            self.winmm = ctypes.windll.winmm
            self.user32 = ctypes.windll.user32
            self._u32 = ctypes.WinDLL('user32')          # (its own prototypes: 64-bit window handles)
            self._u32.GetForegroundWindow.restype = W.HWND
            self._u32.GetWindowThreadProcessId.argtypes = [W.HWND, ctypes.POINTER(W.DWORD)]
        self.focused = True
        self.block = False             # (the ROM browser is open: the game runs on without input)
        self.pad_needs_focus = False   # (VecLink: controllers too only for the window in front)
        self.hold = None               # (player 1's buttons (mask) and stick kept from the game until let go: App.hold_until_released)
        self.held = None               # (player 1's buttons held for the player until a moment: (mask, perf_counter) - a UVMC2 calibration)
        self.mouse = None              # (jx, jy, buttons) from the mouse / touchpad when it steers player 1 (App)
        self.device = 'keyboard'
        self._names = {}
        self._devs = []
        self.load(conf or {})
        self.refresh_devices()

    # ---- the settings
    def load(self, c):
        self.keys = {p: {k: [tuple(x) for x in c.get('keys', {}).get(p, {}).get(k, DEFAULT_KEYS[p][k])
                             if x[0] not in RESERVED_VK]        # (a key that became a shortcut: dropped)
                         for k in CTRL_INPUTS} for p in ('p1', 'p2')}
        self.maps = {}
        for d, m in c.get('pads', {}).items():
            m = dict(m)
            if 'deadzone' in m:                         # (2026-10-11: one dead zone, before the endpoints)
                m.setdefault('dzx', m['deadzone']); m.setdefault('dzy', m.pop('deadzone'))
            self.maps[d] = dict(default_map(d), **m)
        # the controller each player has: 'keyboard' (keyboard only), a device id ('xi0'..'xi3',
        # 'joy:VVVV:PPPP[:n]'), or 'auto' (player 1 at first: the first controller that shows up). The
        # settings before 2026-10-11 kept a Windows joystick number ('joy5'): such a number changes when
        # controllers are plugged in / out, so those start again from 'auto'.
        dev = c.get('dev', {})
        self.dev = {}
        for p in ('p1', 'p2'):
            d = dev.get(p, 'auto' if p == 'p1' else 'keyboard')
            if d not in ('auto', 'keyboard') and not re.match(r'(xi\d|joy:[0-9a-f]{4}:[0-9a-f]{4}(:\d+)?)$', d):
                d = 'auto' if p == 'p1' else 'keyboard'
            self.dev[p] = d
        if self.dev['p2'] == 'auto':
            self.dev['p2'] = 'keyboard'
    def save(self):
        return dict(keys={p: {k: [list(x) for x in v] for k, v in d.items()} for p, d in self.keys.items()},
                    pads=self.maps, dev=self.dev)
    def reset(self):
        self.load({})
        self.refresh_devices()
    def map(self, dev):
        """a controller's mapping (made on first use: the defaults)"""
        if dev not in self.maps:
            self.maps[dev] = default_map(dev)
        return self.maps[dev]

    # ---- the controllers
    def oem_name(self, vid, pid):
        if (vid, pid) not in self._names:
            import winreg
            name = ''
            for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                try:
                    with winreg.OpenKey(root, REG_OEM % (vid, pid)) as k:
                        name = str(winreg.QueryValueEx(k, 'OEMName')[0]).strip()
                    if name: break
                except OSError:
                    pass
            self._names[(vid, pid)] = name or 'USB controller %04X:%04X' % (vid, pid)
        return self._names[(vid, pid)]
    def devices(self):
        """the connected controllers, [dict(id, name, kind, index, axes, ranges)]: the XInput (Xbox) pads,
        then the other joysticks / gamepads. A device id stays the same when controllers are plugged in /
        out (Windows' joystick numbers do not): 'joy:' + USB vendor:product (+ ':2' for a second one)."""
        if not IS_WIN:
            return self.pads.devices()
        out = []
        st = XINPUT_STATE()
        if self.xi:
            for i in range(4):
                if self.xi.XInputGetState(i, ctypes.byref(st)) == 0:
                    out.append(dict(id='xi%d' % i, name='Xbox controller %d' % (i + 1), kind='xi', index=i,
                                    axes=XI_AXES))
        xi = bool(out)
        seen = collections.Counter()
        ji = JOYINFOEX(); ji.dwSize = ctypes.sizeof(JOYINFOEX); ji.dwFlags = 0xFF
        for i in range(16):
            if self.winmm.joyGetPosEx(i, ctypes.byref(ji)) != 0:
                continue
            caps = JOYCAPSW()
            if self.winmm.joyGetDevCapsW(i, ctypes.byref(caps), ctypes.sizeof(caps)) != 0:
                continue
            name = self.oem_name(caps.wMid, caps.wPid)
            if xi and (caps.wMid == 0x045E or any(s in name.upper() for s in ('XBOX', 'XINPUT'))):
                continue                                # (an Xbox pad shows up here too)
            seen[(caps.wMid, caps.wPid)] += 1
            n = seen[(caps.wMid, caps.wPid)]
            did = 'joy:%04x:%04x' % (caps.wMid, caps.wPid) + ('' if n == 1 else ':%d' % n)
            axes = [a for a in JOY_AXES if a in 'XY' or caps.wCaps & JOY_AXIS_CAP[a]]
            ranges = {a: (getattr(caps, 'w%smin' % a), getattr(caps, 'w%smax' % a)) for a in JOY_AXES}
            out.append(dict(id=did, name=name + ('' if n == 1 else ' (%d)' % n), kind='joy', index=i, axes=axes,
                            ranges=ranges, buttons=caps.wNumButtons, pov=bool(caps.wCaps & JOY_HASPOV)))
        return out
    def refresh_devices(self):
        self._devs = devs = self.devices()
        self._devs_t = time.perf_counter()
        for d in devs:                                  # (the name, for when it is not connected)
            self.map(d['id'])['name'] = d['name']
        for p in ('p1', 'p2'):                          # 'auto': the first free controller, from then on
            if self.dev[p] == 'auto':
                d = self.resolve(p)
                if d: self.dev[p] = d['id']
    def other(self, p):
        return 'p2' if p == 'p1' else 'p1'
    def resolve(self, p):
        """the connected controller a player has now (a dict from devices()), or None: keyboard only"""
        want = self.dev[p]
        if want == 'keyboard':
            return None
        if want == 'auto':
            taken = self.dev[self.other(p)]
            return next((d for d in self._devs if d['id'] != taken), None)
        return next((d for d in self._devs if d['id'] == want), None)
    def set_dev(self, p, dev):
        """a player takes a controller (or 'keyboard'); a controller is one player's: the other player
        who had it is left with the keyboard"""
        self.dev[p] = dev
        o = self.other(p)
        if dev != 'keyboard' and self.dev[o] == dev:
            self.dev[o] = 'keyboard'
        if dev != 'keyboard':
            self.map(dev)
    def pad_state(self, d):
        """a controller's state: dict(axes={name: -1..1}, buttons={pressed names}, pov=(x, y) or None),
        or None (unplugged)"""
        if not d:
            return None
        if not IS_WIN:
            return self.pads.pad_state(d)
        if d['kind'] == 'xi':
            st = XINPUT_STATE()
            if not self.xi or self.xi.XInputGetState(d['index'], ctypes.byref(st)) != 0:
                return None
            g = st.Gamepad
            b = {n for n, bit in XI_BUTTONS.items() if bit > 0 and g.wButtons & bit}
            if g.bLeftTrigger > 128: b.add('LT')
            if g.bRightTrigger > 128: b.add('RT')
            pov = None
            if g.wButtons & (XI_LEFT | XI_RIGHT | XI_UP | XI_DOWN):     # (the d-pad: the stick too)
                pov = ((1.0 if g.wButtons & XI_RIGHT else 0.0) - (1.0 if g.wButtons & XI_LEFT else 0.0),
                       (1.0 if g.wButtons & XI_UP else 0.0) - (1.0 if g.wButtons & XI_DOWN else 0.0))
            return dict(axes=dict(LX=g.sThumbLX / 32767.0, LY=g.sThumbLY / 32767.0,
                                  RX=g.sThumbRX / 32767.0, RY=g.sThumbRY / 32767.0), buttons=b, pov=pov)
        ji = JOYINFOEX(); ji.dwSize = ctypes.sizeof(JOYINFOEX); ji.dwFlags = 0xFF
        if self.winmm.joyGetPosEx(d['index'], ctypes.byref(ji)) != 0:
            return None
        axes = {}
        for a in d['axes']:
            lo, hi = d['ranges'][a]
            v = getattr(ji, 'dw%spos' % a)
            axes[a] = max(-1.0, min(1.0, 2.0 * (v - lo) / max(1, hi - lo) - 1.0))
        pov = None
        if d.get('pov') and ji.dwPOV != 0xFFFF:             # (the hat: the stick too)
            a = math.radians(ji.dwPOV / 100.0)
            pov = (float(round(math.sin(a))), float(round(math.cos(a))))
        return dict(axes=axes, buttons={'J%d' % (i + 1) for i in range(32) if ji.dwButtons & (1 << i)}, pov=pov)
    @staticmethod
    def natural(d, axis_of):
        """-1 where a raw axis runs the other way than the Vectrex stick: a joystick's Y (and Z, R...)
        axis grows downwards (HID), an Xbox pad's grows upwards"""
        return -1.0 if axis_of == 'y' and d['kind'] == 'joy' else 1.0
    def stick(self, d, st):
        """a controller's stick as the Vectrex sees it before the dead zone: (x, y), y positive = up"""
        m = self.map(d['id'])
        x = st['axes'].get(m['x'], 0.0) * (-1.0 if m['xflip'] else 1.0)
        y = st['axes'].get(m['y'], 0.0) * self.natural(d, 'y') * (-1.0 if m['yflip'] else 1.0)
        if st['pov']:
            x, y = st['pov']
        return x, y

    # ---- reading
    def update_focus(self):
        """the keys count only while one of this program's windows is in front (not while typing elsewhere)"""
        if not IS_WIN:                                  # (macOS / Linux: Tk's focus events set it)
            if not self.focused: osdep.KEYS.clear()
            return
        pid = W.DWORD()
        self._u32.GetWindowThreadProcessId(self._u32.GetForegroundWindow(), ctypes.byref(pid))
        self.focused = pid.value == os.getpid()
    kbd_off = False                     # (typing on a UVMC2's USB keyboard: the keyboard is not the controller)
    def keydown(self, vk):
        if self.kbd_off:
            return False
        if not IS_WIN:
            return self.focused and osdep.KEYS.held(vk)
        return self.focused and bool(self.user32.GetAsyncKeyState(vk) & 0x8000)
    def read_player(self, p, kbd_dirs=True):
        """(jx, jy, buttons, the controller's stick before the dead zone or None). The keyboard and the
        controller work at once: the buttons add up, a direction key overrides the stick on its axis
        (kbd_dirs False: not the keyboard's directions - the ROM browser has the arrow keys itself)."""
        if time.perf_counter() - getattr(self, '_devs_t', -9) > 3.0:   # (controllers plugged in / out)
            self.refresh_devices()
        jx = jy = 0.0; btn = 0; raw = None
        d = self.resolve(p)
        st = self.pad_state(d) if (self.focused or not self.pad_needs_focus or self.split_pads()) else None
        #  (VecLink: two windows, a console each - one controller steers the one in front, as the keys do; two
        #  controllers: each window its own, in front or not - two players at once, the owner 2026-11-13)
        if st:
            m = self.map(d['id'])
            if m['mode'] == 'buttons':                  # (the stick on buttons: full deflection, or half)
                on = lambda k: bool(st['buttons'] & set(m[k]))
                x = (1.0 if on('right') else 0.0) - (1.0 if on('left') else 0.0)
                y = (1.0 if on('up') else 0.0) - (1.0 if on('down') else 0.0)
                if on('half'): x, y = x / 2, y / 2
                if st['pov']: x, y = st['pov']
                raw = jx, jy = x, y
            else:
                raw = self.stick(d, st)
                jx, jy = shape(raw[0], m['dzx'], m['epx']), shape(raw[1], m['dzy'], m['epy'])
            for i, k in enumerate(('b1', 'b2', 'b3', 'b4')):
                if st['buttons'] & set(m[k]): btn |= 1 << i
            if d['kind'] == 'xi' and not {m['x'], m['y']} & {'RX', 'RY'}:     # (the right stick: the fire directions)
                rs = st['axes']['RX'], st['axes']['RY']
                if math.hypot(*rs) > 0.5:
                    btn |= DIR_MASK[int(round(math.atan2(rs[1], rs[0]) / (math.pi / 4))) % 8]
        km = self.keys[p]
        down = lambda k: any(self.keydown(vk) for vk, _ in km[k])
        kx = (1.0 if down('right') else 0.0) - (1.0 if down('left') else 0.0) if kbd_dirs else 0.0
        ky = (1.0 if down('up') else 0.0) - (1.0 if down('down') else 0.0) if kbd_dirs else 0.0
        h = 0.5 if (kx or ky) and down('half') else 1.0
        if kx: jx = kx * h
        if ky: jy = ky * h
        for i, k in enumerate(('b1', 'b2', 'b3', 'b4')):
            if down(k): btn |= 1 << i
        c = lambda v: max(-128, min(127, int(round(v * 127))))
        return c(jx), c(jy), btn, raw
    def split_pads(self):
        """player 1 and player 2 each have a controller of their own, both connected"""
        d1, d2 = self.resolve('p1'), self.resolve('p2')
        return bool(d1 and d2 and d1['id'] != d2['id'])
    def read(self):
        """(jx, jy, buttons) of player 1 and of player 2"""
        if self.block:
            return (0, 0, 0), (0, 0, 0)
        self.update_focus()
        a = self.read_player('p1')
        b = (0, 0, 0, None) if self.pad_needs_focus else self.read_player('p2')   # (VecLink: port 2 is the cable -
        if self.hold:                                                              #  player 2 plays in the other window)                                           # (the button that loaded a game, held: not the game's yet;
            mask, still = self.hold                             #  the other buttons are - 2 + 3 held at a load)
            a = (0 if still else a[0], 0 if still else a[1], a[2] & ~mask, a[3])
        if self.held:                                           # (the library's Calibration (2 + 3 held): held a while)
            if time.perf_counter() < self.held[1]:
                a = (a[0], a[1], a[2] | self.held[0], a[3])
            else:
                self.held = None
        self.device = 'pad' if a[3] else 'keyboard'
        ms = self.mouse                                         # (the mouse / touchpad as player 1's stick)
        if ms:
            jx, jy, btn = a[:3]
            if abs(ms[0]) > abs(jx): jx = ms[0]
            if abs(ms[1]) > abs(jy): jy = ms[1]
            a = (jx, jy, btn | ms[2])
        return a[:3], b[:3]

# ------------------------------------------------------------------ audio (winmm waveOut)
class WAVEFORMATEX(ctypes.Structure):
    _fields_ = [('wFormatTag', W.WORD), ('nChannels', W.WORD), ('nSamplesPerSec', W.DWORD),
                ('nAvgBytesPerSec', W.DWORD), ('nBlockAlign', W.WORD), ('wBitsPerSample', W.WORD),
                ('cbSize', W.WORD)]
class WAVEHDR(ctypes.Structure):
    pass
WAVEHDR._fields_ = [('lpData', ctypes.c_void_p), ('dwBufferLength', W.DWORD), ('dwBytesRecorded', W.DWORD),
                    ('dwUser', ctypes.c_void_p), ('dwFlags', W.DWORD), ('dwLoops', W.DWORD),
                    ('lpNext', ctypes.c_void_p), ('reserved', ctypes.c_void_p)]
WHDR_DONE = 1

class Biquad:
    """RBJ audio-cookbook biquad (lowpass, highpass, peak, low shelf)"""
    def __init__(self, kind, f0, q, gain_db=0.0):
        w = 2 * math.pi * f0 / RATE; cw, sw = math.cos(w), math.sin(w); al = sw / (2 * q)
        if kind == 'lp':
            b = [(1 - cw) / 2, 1 - cw, (1 - cw) / 2]; a = [1 + al, -2 * cw, 1 - al]
        elif kind == 'hp':
            b = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2]; a = [1 + al, -2 * cw, 1 - al]
        elif kind == 'ls':
            A = 10 ** (gain_db / 40.0); sa = 2 * math.sqrt(A) * al
            b = [A * ((A + 1) - (A - 1) * cw + sa), 2 * A * ((A - 1) - (A + 1) * cw), A * ((A + 1) - (A - 1) * cw - sa)]
            a = [(A + 1) + (A - 1) * cw + sa, -2 * ((A - 1) + (A + 1) * cw), (A + 1) + (A - 1) * cw - sa]
        else:
            A = 10 ** (gain_db / 40.0)
            b = [1 + al * A, -2 * cw, 1 - al * A]; a = [1 + al / A, -2 * cw, 1 - al / A]
        self.b = [x / a[0] for x in b]; self.a = [x / a[0] for x in a]
        self.z1 = self.z2 = 0.0
    @classmethod
    def raw(cls, b, a):
        """a biquad with these coefficients (a[0] = 1)"""
        f = cls('lp', 1000, 0.7); f.b = list(b); f.a = list(a); return f
    def run(self, xs):
        b0, b1, b2 = self.b; _, a1, a2 = self.a; z1, z2 = self.z1, self.z2
        out = []
        for x in xs:
            y = b0 * x + z1
            z1 = b1 * x - a1 * y + z2
            z2 = b2 * x - a2 * y
            out.append(y)
        self.z1, self.z2 = z1, z2
        return out

class BiquadChain:
    """biquads in a row, run a block of samples at a time with numpy: the same output as running them one after the
    other sample by sample (to ~1e-9 of a sample), ~10 times faster - the sound took 8 % of a fast processor in
    pure Python, under the lock the drawing thread needs too. The chain is one linear system - its state s (two
    values a biquad), each sample y = C s + D x, s' = M s + N x: a block's output is its input convolved with the
    chain's impulse response (one FFT pair; exact - the first n outputs use only the first n of it) plus the carried
    state's own response, and the state after the block two small matrix products"""
    NB = 1024                                           # (longer blocks: in pieces)
    def __init__(self, fs):
        np = _np
        fs = list(fs); m = 2 * len(fs)
        def step(s, x):                                 # (one sample through the chain: the new state, the output)
            s2 = [0.0] * m; u = x
            for j, f in enumerate(fs):
                b0, b1, b2 = f.b; _, a1, a2 = f.a
                y = b0 * u + s[2 * j]
                s2[2 * j] = b1 * u - a1 * y + s[2 * j + 1]
                s2[2 * j + 1] = b2 * u - a2 * y
                u = y
            return s2, u
        M = np.zeros((m, m)); C = np.zeros(m)
        for j in range(m):
            e = [0.0] * m; e[j] = 1.0
            M[:, j], C[j] = step(e, 0.0)
        N, D = step([0.0] * m, 1.0); N = np.array(N)
        h = np.empty(self.NB); R = np.empty((m, self.NB)); G = np.empty((m, self.NB))
        cp, gn = C.copy(), N.copy()
        for t in range(self.NB):                        # (R: each state's output response, G: the state from an
            R[:, t] = cp; G[:, t] = gn                  #  input sample t samples back, h: the impulse response)
            h[t] = D if t == 0 else C @ G[:, t - 1]
            cp = cp @ M; gn = M @ gn
        self.M, self.R, self.G, self.L = M, R, G, 2 * self.NB
        self.H = np.fft.rfft(h, self.L)
        self.s = np.array([v for f in fs for v in (f.z1, f.z2)], dtype=float)
        self.phi = {}
    def run(self, x):
        np = _np
        x = np.asarray(x, dtype=float)
        if len(x) > self.NB:
            return np.concatenate([self.run(x[i:i + self.NB]) for i in range(0, len(x), self.NB)])
        n = len(x)
        if not n:
            return x
        y = np.fft.irfft(np.fft.rfft(x, self.L) * self.H, self.L)[:n] + self.s @ self.R[:, :n]
        P = self.phi.get(n)
        if P is None:
            P = self.phi[n] = np.linalg.matrix_power(self.M, n)
        self.s = P @ self.s + self.G[:, n - 1::-1] @ x
        return y

BUZZ_GAIN = 47.5       # default volume 0.0655: empty-screen buzz ~34 dB below the game sound, +40 % (owner)

LOUDEST = 9000.0        # the volume knob's scratch at its loudest (the owner's reference, 2026-10-08)
POWER_SND_GAIN = 1.6    # the power on / off recordings, 60 % louder (owner, 2026-10-08)

def load_wav(name):
    """a 16-bit mono 44.1 kHz WAV from the sounds folder or the folder above (power on / off)"""
    import wave
    from array import array
    for d in (os.path.join(RES, 'sounds'), os.path.join(ROOT, 'sounds'), ROOT):
        fn = os.path.join(d, name)
        if os.path.exists(fn):
            try:
                w = wave.open(fn)
                if w.getsampwidth() == 2 and w.getnchannels() == 1:
                    a = array('h'); a.frombytes(w.readframes(w.getnframes()))
                    pk = max(abs(x) for x in a) or 1                # skip the silence before the sound
                    k = next(i for i, x in enumerate(a) if abs(x) > pk * 0.05)
                    return list(a[max(0, k - 88):])
            except Exception:       # noqa
                pass
    return []

# the speech module's level: the MiSTer core's Normal (x1.5) and 50 % more (the owner, 2026-10-19)
VOICE_BOOST = 1.5

# the sliders: the default in the middle, this much below and above it (the owner, 2026-10-19)
SLIDER_SPAN = 1.0                   # (0 .. twice the default)
SLIDER_LOW = {'trail': 0.05}        # (a slider's left end where less changes nothing: the renderer's floor)
# sliders with the core's own steps (RetroArch and the phone apps: libretro_vx.c vectrex_emu_afterglow / _trail_bright - the
# owner, 2026-11-26: the same everywhere): a notch each, the Afterglow check the core's "off"
SLIDER_STEPS = {'trail':   (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2),
                'trail_k': (0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0)}
def step_index(steps, v):
    """the notch nearest to v"""
    return min(range(len(steps)), key=lambda i: abs(steps[i] - v))

class CrtSound:
    """the Vectrex's own noise mixed into the game sound: the BUZZ (the beam and deflection
    currents leak into the audio amplifier, so it follows what is drawn: louder and harsher with
    more and brighter vectors, repeating at the frame rate), then all of it through the small
    built-in speaker."""
    def __init__(self):
        self.buzz_on = True; self.buzz_vol = 0.0912     # (the owner's choice: 0.152 (2026-10-19) - 40 % (2026-10-22); x 0.75 from 2026-12-21 to 2026-12-24; the buzz does not follow the volume knob)
        self.speaker_on = True                           # the Vectrex's small speaker (see below)
        self.volume = 1.0                                # the volume knob (Page Up / Page Down)
        # the speech module (VecVoice / VecVox): its own amplifier and audio out - its own volume (Ctrl+Page
        # Up / Down) and the speakers owners plug into it: full range (as it comes) or a small speaker
        self.voice_vol = 1.0                             # (100 % = the MiSTer core's Normal level)
        self.voice_full = True
        self.voice_spk = [Biquad('hp', 140, 0.7), Biquad('pk', 1800, 1.0, 2.0), Biquad('lp', 7500, 0.7)]
        # full-range speakers: an arcade cabinet's warm bass (+6 dB below ~150 Hz; no rumble under 40 Hz)
        self.voice_bass = [Biquad('hp', 40, 0.7), Biquad('ls', 150, 0.7, 6.0)]
        # an Ultimate Vectrex Multicart 2 game: the second channel is the cartridge's headphone jack (its
        # PT8211 DAC) - clean and full range beside the Vectrex, through the Vectrex's speaker, or off
        self.jack = False                                # (a .um2 game is running: set by the App)
        self.jack_mode = 'clean'                         # 'clean' / 'speaker' / 'off'
        self.jack_vol = 1.0
        # the 3D Imager's motor (the core's second channel while the goggles are in port 2): beside the Vectrex,
        # clean - not through its knob or speaker (the motor is on the player's head)
        self.motor = False                               # (the 3D Imager is in port 2: set by the App)
        self.motor_on = True
        self.motor_vol = 0.5
        self.scruff_until = 0.0                         # turning the knob: a dirty potentiometer crackles
        self.overlay = []                                # power on / off sound, mixed in after the speaker
        self.snd_on = load_wav('on.wav'); self.snd_off = load_wav('off.wav')
        import random; self.rnd = random.Random(); self.drop = 0; self.crk = 0.0   # (fresh every session)
        self.g_env = 0.0; self.g_tgt = 0.0; self.g_cnt = 0; self.dead = False
        self.new_turn(); self.scruff_until = 0.0; self.dead = False   # (the knob starts with contact)
        self.ph = 0.0; self.xp = 0.0; self.yp = 0.0
        # the buzz as recorded on the owner's Vectrex (buzz.wav, 2026-10-08): a comb of frame-rate
        # harmonics, nearly all between 1.2 and 4.8 kHz, with resonances near 1.45, 2.75 and 3.5 kHz,
        # ~34 dB below the game sound
        self.buzz_lp = [Biquad('hp', 1300, 0.7), Biquad('hp', 1300, 0.7),
                        Biquad('pk', 1450, 4.0, 6.0), Biquad('pk', 2750, 5.0, 5.0), Biquad('pk', 3800, 3.0, 7.0),
                        Biquad('lp', 4700, 0.8), Biquad('lp', 4700, 0.8)]
        # the built-in speaker (the same recording, game sound): little below ~250 Hz, fairly even
        # up to ~5 kHz, down above ~6.5 kHz
        self.spk = [Biquad('hp', 220, 0.9), Biquad('hp', 175, 0.7), Biquad('pk', 270, 1.3, 2.0),   # (cabinet: a little port bass)
                    Biquad('pk', 900, 1.0, 4.0),
                    Biquad('lp', 6200, 0.7), Biquad('lp', 8000, 0.7)]
    def _chain(self, fs):
        """the BiquadChain of a filter list (made at its first use; a new list, a new chain)"""
        cs = self.__dict__.setdefault('_chains', {})
        c = cs.get(id(fs))
        if c is None or c[0] is not fs:
            c = cs[id(fs)] = (fs, BiquadChain(fs))
        return c[1]
    def process(self, pcm, lines, speech=None, arr=None):
        """a game frame's sound (pcm: 16-bit; speech: the second channel) through the Vectrex: the knob, the buzz, the
        speaker, then the accessories beside it - numpy (process_py: the same, sample by sample, without it)"""
        if _np is None:
            return self.process_py(pcm, lines, speech, arr)
        np = _np
        if speech is None and not ((self.buzz_on and self.buzz_vol > 0) or self.speaker_on or self.overlay or self.dead
                or self.volume != 1.0 or time.perf_counter() < self.scruff_until):
            return pcm
        a = np.frombuffer(pcm, dtype=np.int16)
        n = len(a)
        if not n:
            return pcm
        out = a.astype(np.float64)
        jack = None
        if speech and self.motor:                               # (the 3D Imager's motor, not a speech module)
            g = 2.0 * self.motor_vol if self.motor_on else 0.0  # (the core sends it at half scale)
            if g > 0:
                jack = np.frombuffer(speech, dtype=np.int16) * g
            speech = None
        if speech and self.jack:                                # (the UVMC2's jack, not a speech module)
            if self.jack_mode != 'off':
                jack = np.frombuffer(speech, dtype=np.int16) * (2.0 * self.jack_vol)
            speech = None
            if jack is not None and self.jack_mode == 'speaker':   # (plugged into the Vectrex: its knob, its speaker)
                m = min(n, len(jack)); out[:m] += jack[:m]
                jack = None
        if time.perf_counter() < self.scruff_until or self.dead:   # (the knob turning, or on a dead spot: its
            lst = out.tolist(); self.knob(lst); out = np.array(lst, dtype=np.float64)   #  crackle, sample by sample)
        elif self.volume != 1.0:
            out *= self.volume
        if self.buzz_on and self.buzz_vol > 0:
            k = RATE / 1.5e6                                    # samples per CPU cycle
            if arr is not None and len(arr) == len(lines):
                ev = arr['e'] / 8.0
                e = ev * ((arr['c'] & 127) / 127.0)
                i0 = (arr['t'] * k).astype(np.int64); i1 = ((arr['t'] + ev) * k).astype(np.int64)
                ok = i0 < n
                i0, i1, e = i0[ok], np.minimum(n - 1, np.maximum(i0[ok], i1[ok])), e[ok]
                w = e / (i1 - i0 + 1)
                d = np.zeros(n + 1); np.add.at(d, i0, w); np.add.at(d, i1 + 1, -w)
                act = np.cumsum(d)[:n]
            else:
                act = np.zeros(n)
                for ln in lines:
                    if len(ln) < 7: continue
                    e = ln[5] / 8.0 * ((ln[4] & 127) / 127.0)
                    i0 = int(ln[6] * k); i1 = int((ln[6] + ln[5] / 8.0) * k)
                    if i0 >= n: continue
                    i1 = min(n - 1, max(i0, i1)); act[i0:i1 + 1] += e / (i1 - i0 + 1)
            m = min(n, 8)                                       # (the frame's start: a sharp pulse, 0.2 ms)
            act[:m] += 300.0 * (1.0 - np.arange(m) / 8.0)
            if not hasattr(self, 'buzz_hp1'):                   # (the high pass ~300 Hz: a buzz, not a thump - one
                self.buzz_hp1 = [Biquad.raw((0.957, -0.957, 0.0), (1.0, -0.957, 0.0))] + self.buzz_lp   #  pole, as before)
            out += self._chain(self.buzz_hp1).run(act * (self.buzz_vol * BUZZ_GAIN))
        if self.speaker_on:
            out = self._chain(self.spk).run(out)
            out = 32767.0 * np.tanh(out / 26000.0)              # (the driver's limited excursion: a soft limit)
        def soft(v):                                            # (a soft limit above 24000: no hard clipping)
            return np.where(v > 24000, 24000 + 8767 * np.tanh((v - 24000) / 8767),
                            np.where(v < -24000, -24000 - 8767 * np.tanh((-v - 24000) / 8767), v))
        if speech:                                              # (the speech module: not through the
            s = np.frombuffer(speech, dtype=np.int16) * (self.voice_vol * 2.0 * VOICE_BOOST)   # Vectrex's knob, buzz
            s = self._chain(self.voice_bass if self.voice_full else self.voice_spk).run(s)       # or speaker)
            m = min(n, len(s)); out[:m] = soft(out[:m] + s[:m])
        if jack is not None:                                    # (the jack, clean: a line out beside the Vectrex)
            m = min(n, len(jack)); out[:m] = soft(out[:m] + jack[:m])
        if self.overlay:                                        # (the power switch's sound: not through the knob)
            m = min(n, len(self.overlay))
            out[:m] += np.array(self.overlay[:m], dtype=np.float64) * POWER_SND_GAIN
            del self.overlay[:m]
        return np.clip(out, -32768, 32767).astype(np.int16).tobytes()
    def process_py(self, pcm, lines, speech=None, arr=None):
        if speech is None and not ((self.buzz_on and self.buzz_vol > 0) or self.speaker_on or self.overlay or self.dead
                or self.volume != 1.0 or time.perf_counter() < self.scruff_until):
            return pcm
        from array import array
        a = array('h'); a.frombytes(pcm)
        n = len(a)
        if not n:
            return pcm
        out = [float(v) for v in a]
        jack = None
        if speech and self.motor:                               # (the 3D Imager's motor, not a speech module)
            g = 2.0 * self.motor_vol if self.motor_on else 0.0  # (the core sends it at half scale)
            if g > 0:
                sp = array('h'); sp.frombytes(speech)
                jack = [v * g for v in sp]
            speech = None
        if speech and self.jack:                                # (the UVMC2's jack, not a speech module)
            if self.jack_mode != 'off':
                sp = array('h'); sp.frombytes(speech)
                jack = [v * 2.0 * self.jack_vol for v in sp]     # (the core sends it at half scale)
            speech = None
            if jack and self.jack_mode == 'speaker':            # (plugged into the Vectrex: its knob, its speaker)
                for i in range(min(n, len(jack))): out[i] += jack[i]
                jack = None
        self.knob(out)                                          # the volume knob: the game sound only (the
        if self.buzz_on and self.buzz_vol > 0:                  # buzz goes on, even on a dead spot)
            k = RATE / 1.5e6                                    # samples per CPU cycle
            if arr is not None and len(arr) == len(lines):      # (numpy: each line's share added at its first sample,
                ev = arr['e'] / 8.0                             #  taken off after its last, summed up - the same)
                e = ev * ((arr['c'] & 127) / 127.0)
                i0 = (arr['t'] * k).astype(_np.int64); i1 = ((arr['t'] + ev) * k).astype(_np.int64)
                ok = i0 < n
                i0, i1, e = i0[ok], _np.minimum(n - 1, _np.maximum(i0[ok], i1[ok])), e[ok]
                w = e / (i1 - i0 + 1)
                d = _np.zeros(n + 1); _np.add.at(d, i0, w); _np.add.at(d, i1 + 1, -w)
                act = _np.cumsum(d)[:n].tolist()
            else:
                act = [0.0] * n
                for ln in lines:
                    if len(ln) < 7: continue
                    e = ln[5] / 8.0 * ((ln[4] & 127) / 127.0)
                    i0 = int(ln[6] * k); i1 = int((ln[6] + ln[5] / 8.0) * k)
                    if i0 >= n: continue
                    i1 = min(n - 1, max(i0, i1)); w = e / (i1 - i0 + 1)
                    for i in range(i0, i1 + 1): act[i] += w
            # the frame's start: the BIOS zeroes the integrators and recalibrates every frame, even
            # with nothing on screen, so the buzz never stops (its pitch is the frame rate)
            for i in range(min(n, 8)):                          # (a sharp pulse: 0.2 ms)
                act[i] += 300.0 * (1.0 - i / 8.0)
            g = self.buzz_vol * BUZZ_GAIN
            xp, yp = self.xp, self.yp
            hp = []
            for i in range(n):                                  # high pass (~300 Hz): a buzz, not a thump
                x = act[i] * g
                yp = 0.957 * (yp + x - xp); xp = x
                hp.append(yp)
            self.xp, self.yp = xp, yp
            for f in self.buzz_lp:
                hp = f.run(hp)
            for i in range(n):
                out[i] += hp[i]
        if self.speaker_on:
            for f in self.spk:
                out = f.run(out)
            # the driver's limited excursion: a soft limit instead of clean peaks
            out = [32767.0 * math.tanh(v / 26000.0) for v in out]
        if speech:                                              # (the speech module: not through the
            sp = array('h'); sp.frombytes(speech)               #  Vectrex's knob, buzz or speaker)
            s = [v * self.voice_vol * 2.0 * VOICE_BOOST for v in sp]   # (the core sends it at half scale
            for f in (self.voice_bass if self.voice_full else self.voice_spk):   #  for the headroom)
                s = f.run(s)
            for i in range(min(n, len(s))):
                v = out[i] + s[i]
                if v > 24000: v = 24000 + 8767 * math.tanh((v - 24000) / 8767)      # (a soft limit above
                elif v < -24000: v = -24000 - 8767 * math.tanh((-v - 24000) / 8767) #  24000: no hard clipping)
                out[i] = v
        if jack:                                                # (the jack, clean: a line out beside the Vectrex)
            for i in range(min(n, len(jack))):
                v = out[i] + jack[i]
                if v > 24000: v = 24000 + 8767 * math.tanh((v - 24000) / 8767)
                elif v < -24000: v = -24000 - 8767 * math.tanh((-v - 24000) / 8767)
                out[i] = v
        self.mix_overlay(out)
        return array('h', [max(-32768, min(32767, int(v))) for v in out]).tobytes()
    def new_turn(self):
        """a press of Page Up / Page Down: every turn of the worn knob sounds different (never louder
        than LOUDEST): its loudness, the pitch and grain of the scratch, crackle, how long it lasts,
        and whether the wiper loses contact - briefly, for a longer stretch, or (now and then) it stops
        on a dead spot where the sound stays cut until the knob is turned again"""
        r = self.rnd
        self.t_loud = 0.3 + 0.7 * r.random() ** 0.7          # 0.3 .. 1.0 of the loudest
        lo = r.uniform(550, 1300); hi = r.uniform(2400, 4600)
        self.scr_f = [Biquad('hp', lo, 0.7), Biquad('lp', hi, 0.7)]
        self.t_grain = (r.randint(40, 120), r.randint(200, 500))   # grain length range (samples)
        self.t_sharp = r.uniform(1.0, 2.5)                    # grain loudness spread
        self.t_crk = r.uniform(0.0003, 0.003)                 # crackle rate
        self.t_drop = r.uniform(0.0002, 0.0015)               # short contact loss rate
        span = r.uniform(0.3, 0.7)
        self.t_span = span; self.scruff_until = time.perf_counter() + span
        self.cut = []                                         # longer cutouts (start, end) in the turn
        for _ in range(r.choice((0, 0, 0, 1, 1, 2))):
            a = r.uniform(0.0, span * 0.8); self.cut.append((a, a + r.uniform(0.03, 0.25)))
        self.dead = r.random() < 0.08                         # stops on a dead spot
    def knob(self, out):
        """the volume knob on the signal (see new_turn)"""
        v = self.volume
        now = time.perf_counter()
        n = len(out)
        if now >= self.scruff_until:
            if self.dead:                                     # resting on a dead spot: silent, but the
                r = self.rnd; crk = self.crk                  # contact now and then nearly closes
                for i in range(n):
                    if r.random() < 0.0004: crk += (r.random() - 0.5) * 2500.0 * self.t_loud
                    crk *= 0.8
                    out[i] = crk
                self.crk = crk
                return
            if v != 1.0:
                for i in range(n): out[i] *= v
            return
        r = self.rnd
        span = self.t_span; t0 = span - (self.scruff_until - now)
        noise = [r.random() * 2.0 - 1.0 for _ in range(n)]
        for f in self.scr_f:
            noise = f.run(noise)
        g_env = self.g_env; g_tgt = self.g_tgt; g_cnt = self.g_cnt; drop = self.drop; crk = self.crk
        glo, ghi = self.t_grain; sharp = self.t_sharp; pc = self.t_crk; pd = self.t_drop
        amp = LOUDEST * self.t_loud * (0.35 + 0.65 * v)
        cuts = self.cut
        for i in range(n):
            t = t0 + i / RATE
            fade = max(0.0, min(1.0, t / 0.06, (span - t) / 0.12))
            if g_cnt <= 0:                                    # a new grain, its own loudness
                g_cnt = r.randint(glo, ghi)
                g_tgt = r.random() ** sharp
            g_cnt -= 1
            g_env += (g_tgt - g_env) * 0.05
            if drop > 0:
                drop -= 1; gain = 0.0
            else:
                gain = v * (1.0 + 0.18 * (r.random() - 0.5))  # the wiper's contact resistance jitters
                if r.random() < pd: drop = r.randint(15, 120)
            if r.random() < pc: crk += (r.random() - 0.5) * 3500.0 * self.t_loud
            crk *= 0.8
            if cuts and any(a <= t < b for a, b in cuts):     # no contact at all: silence
                out[i] = 0.0; continue
            out[i] = out[i] * gain + fade * (noise[i] * g_env * amp + crk)
        self.g_env = g_env; self.g_tgt = g_tgt; self.g_cnt = g_cnt; self.drop = drop; self.crk = crk
    def mix_overlay(self, out):
        if not self.overlay:
            return
        # the power switch's sound does not go through the volume knob: off.wav plays at 0 %, on.wav at 5 %
        n = min(len(out), len(self.overlay)); v = POWER_SND_GAIN
        for i in range(n): out[i] += self.overlay[i] * v
        del self.overlay[:n]
    def idle(self, n):
        """n samples while the Vectrex is switched off: only the power-off sound (and the knob)"""
        from array import array
        out = [0.0] * n
        if time.perf_counter() < self.scruff_until or self.dead: self.knob(out)
        self.mix_overlay(out)
        return array('h', [max(-32768, min(32767, int(v))) for v in out]).tobytes()

class Mute:
    """--mute: the sound card with silence (its queue is the clock, so it runs as ever)"""
    def __init__(self, a): self.a = a
    def __getattr__(self, k): return getattr(self.a, k)
    def play(self, data): self.a.play(bytes(len(data)) if data else data)
class Audio:
    def __init__(self):
        self.w = ctypes.windll.winmm
        self.h = W.HANDLE()
        fmt = WAVEFORMATEX(1, 1, RATE, RATE * 2, 2, 16, 0)
        self.ok = self.w.waveOutOpen(ctypes.byref(self.h), 0xFFFFFFFF, ctypes.byref(fmt), 0, 0, 0) == 0
        self.pending = []
        self.last = bytes(2)
        self.underruns = 0
        if self.ok:
            self._write(bytes(2 * RATE * 40 // 1000))     # 40 ms head start: the queue never runs dry
    def queued_samples(self):
        self.reap()
        return sum(len(b) for _, b in self.pending) // 2
    def reap(self):
        keep = []
        for hdr, buf in self.pending:
            if hdr.dwFlags & WHDR_DONE:
                self.w.waveOutUnprepareHeader(self.h, ctypes.byref(hdr), ctypes.sizeof(WAVEHDR))
            else:
                keep.append((hdr, buf))
        self.pending = keep
    def play(self, data):
        if not self.ok or not data:
            return
        self.reap()
        if not self.pending:                # ran dry: bridge with 8 ms of the last level (no click)
            self.underruns += 1
            self._write(self.last * (RATE // 125))
        self.last = data[-2:]
        self._write(data)
    def _write(self, data):
        buf = ctypes.create_string_buffer(data, len(data))
        hdr = WAVEHDR(); hdr.lpData = ctypes.cast(buf, ctypes.c_void_p); hdr.dwBufferLength = len(data)
        self.w.waveOutPrepareHeader(self.h, ctypes.byref(hdr), ctypes.sizeof(WAVEHDR))
        self.w.waveOutWrite(self.h, ctypes.byref(hdr), ctypes.sizeof(WAVEHDR))
        self.pending.append((hdr, buf))
    def flush(self):
        """drop what is queued (power on: the click must not wait behind buffered silence)"""
        if self.ok:
            self.w.waveOutReset(self.h)
            self.reap(); self.pending = []
            self._write(bytes(2 * RATE * 10 // 1000))       # 10 ms head start
    def close(self):
        if self.ok:
            self.w.waveOutReset(self.h)
            self.reap()
            self.w.waveOutClose(self.h)

# the cartridge boards (Vectrex > Cartridge hardware): conf value -> menu label
UVM2_MODES = {'exact': 'Exact (as the cartridge)', 'fast': 'Fast (slower PCs)', 'dev': 'Dev (clean lines)'}   # (Config > Ports: set_uvm2_mode)
CART_HW = {'auto': "Auto (by the ROM's size)", 'off': 'Off - bone stock, 32 KB',
           'pb6': '64 KB, PB6 bank switching', 'vb': 'Vectorblade / MiSTer flash, 4 x 48 KB',
           'hb512': '512 KB flash with bank latch (HB v2 board)', 'multi': '1 MB multi-cart (4 KB pages, latch at $7FFF)',
           'ram': 'ROM + 8 KB RAM at $2000 (AnimAction)'}

# ------------------------------------------------------------------ overlays
# The screen overlays: MiSTer .art files (or PNGs) named like the ROM, in the overlays folder next to the
# program (roms/overlays still works; the ROM browser does not list that folder). Rotated packages (_90CW / _90CCW) are not needed:
# the emulator turns the whole screen, the overlay with it.
def overlay_dirs():
    """the overlays folder next to the program (and roms/overlays, where they were before 2026-10-22)"""
    return [os.path.join(ROOT, 'overlays'), os.path.join(ROOT, 'roms', 'overlays')]

BUILTIN_ART = 'Mine Storm (built in).art'
def builtin_overlay():
    """the one overlay that comes with the emulator: Mine Storm's, for the console's own game - a plain file in
    the overlays folder, so it can be swapped (a 'Mine Storm.art' of your own is chosen before it)"""
    for p in [os.path.join(d, BUILTIN_ART) for d in overlay_dirs()] + [os.path.join(d, s, 'bios.art') for d in (ROOT, RES) for s in ('system', 'bios')]:
        if os.path.exists(p):
            return p
    return None

def moved_overlay(path):
    """an overlay chosen by hand whose file has moved (roms/overlays -> overlays): the same name in an overlay
    folder"""
    for d in overlay_dirs():
        p = os.path.join(d, os.path.basename(path))
        if os.path.exists(p):
            return p
    return None

def _art_base(s):
    """a name without its trailing (...) / [...] parts and version: 'Berzerk (Hack - Speed, 2016)' -> 'Berzerk',
    'Thrust v1.2 (Hack - Spinner, 2019)' -> 'Thrust'; MiSTer's 'Dark Tower Proto', 'VectorbladeV1.13' -> 'Dark Tower',
    'Vectorblade'"""
    while True:
        t = re.sub(r'\s*[\(\[][^\)\]]*[\)\]]\s*$|\s+v\d+(\.\d+)*[a-z]?$|\s+proto$|(?<=[a-z])v\d+(\.\d+)+$', '', s, flags=re.I)
        if t == s:
            return s.strip()
        s = t

def find_overlay(name, card=False):
    """the overlay for a ROM name: the same name, else the same base name (without (...) parts), else the
    same letters and digits ('Heads-Up' = 'Heads Up') - .art (MiSTer) or .png files; an underscore in the
    file's name counts as a space (MiSTer's names: Armor_Attack.art). card: a UVMC2 program (.um2) - a Vectrex
    game's overlay only for its UVMC2 edition ('Last Human (UVMC2)'), else only an overlay named for the UVMC2
    ('Armor Attack (UVMC2).png'): the card's arcade games renamed to the Vectrex game's name got the cartridge's
    overlay, made for another screen (Tony on Facebook, 2026-11-25)"""
    files = []
    for d in overlay_dirs():
        if os.path.isdir(d):
            files += [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.lower().endswith(('.art', '.png'))
                      and not re.search(r'_90c?cw$', os.path.splitext(f)[0], re.I)]
    if card and '(uvmc2)' not in name.lower():
        files = [f for f in files if '(uvmc2)' in os.path.basename(f).lower()]
    # (several with one base name: the plain one first - no hack, no variant suffix - then the shortest)
    files.sort(key=lambda f: (bool(re.search(r'hack|_\(', os.path.basename(f), re.I)), len(os.path.basename(f)),
                              os.path.basename(f).lower()))
    stem = lambda f: re.sub(r'\s+', ' ', os.path.splitext(os.path.basename(f))[0].replace('_', ' ')).strip()
    norm = lambda s: re.sub(r'[^a-z0-9]', '', s.lower())
    name = ART_ALIAS.get(_art_base(name).lower(), name)          # (the European names)
    for test in (lambda f: stem(f).lower() == name.lower(),
                 lambda f: stem(f).lower() == _art_base(name).lower(),
                 lambda f: _art_base(stem(f)).lower() == _art_base(name).lower(),
                 lambda f: norm(_art_base(stem(f))) == norm(_art_base(name))):
        hit = [f for f in files if test(f)]
        if hit:
            return hit[0]
    return None

# the same game under its European (MB) name
ART_ALIAS = {'mr. boston clean sweep': 'Clean Sweep'}

# the overlay's position / size (per overlay, Overlay > Position and size): their defaults
ART_ADJ_DEFAULT = {'art_dx': 0.0, 'art_dy': 0.0, 'art_scale': 1.0}

# controller port 2 (Vectrex > Controller port 2): conf value -> menu label
P2_HOLD_MS = 350          # (the port 2 pictogram held this long: its menu - shorter: a click, the next device)
PORT2 = {'off': 'Joystick', 'vecvoice': 'VecVoice speech (SP0256)', 'vecvox': 'VecVox speech (SpeakJet)',
         'imager': '3D Imager (colour goggles)', 'lightpen': 'Light pen (the mouse)'}


# the games that talk (README: Games that talk), by the title in their header or, for the demos without one, the file's
# name: VecVox (SpeakJet) or VecVoice (SP0256) - port2_needed
SPEECH_TITLES = ((b'BERZERK ULTIMATE', 'vecvox'), (b'SPACE FRENZY', 'vecvox'), (b'VECFAHREN', 'vecvox'),
                 (b'VECTORBLADE', 'vecvox'), (b'VECVOX XMAS', 'vecvox'), (b'VECTALK', 'vecvox'),
                 (b'VERZERK', 'vecvoice'), (b'PYTHAGORIAN THEOREM', 'vecvoice'), (b'PYTHAGOREAN THEOREM', 'vecvoice'),
                 (b'PROTECTOR/YASI', 'vecvoice'))
SPEECH_FILES = (('brecher', 'vecvox'), ('color clash', 'vecvox'), ('debris', 'vecvox'), ('rushhour', 'vecvox'),
                ('rush hour', 'vecvox'), ('shifted', 'vecvox'), ("spike's circus", 'vecvox'), ('spikes circus', 'vecvox'),
                ('vectoblox', 'vecvox'), ('v-hockey', 'vecvox'), ('vhockey', 'vecvox'), ('vecvox demo', 'vecvox'),
                ('vecvox driver demo', 'vecvox'), ('vectalk', 'vecvox'), ('b.e.t.h', 'vecvoice'), ('deathchase', 'vecvoice'),
                ('vecvoice demo', 'vecvoice'), ('yasi', 'vecvoice'))


def gce_titles(h):
    """the title lines of a cartridge header ('g GCE yyyy', 0x80, the music's address, then lines of height, width, y,
    x and text up to 0x80, until a zero byte) - the title alone, not other text in the first bytes (Vectrex C Demo 2
    lists its tunes there: "CRAZY COASTER")"""
    if not h.startswith(b'g GCE'):
        return []
    i = h.find(b'\x80')
    if i < 0:
        return []
    i += 3                                                      # (0x80, the music's two bytes)
    out = []
    while i + 4 < len(h) and h[i] != 0 and len(out) < 4:
        j = h.find(b'\x80', i + 4)
        if j < 0:
            out.append(h[i + 4:]); break
        out.append(h[i + 4:j]); i = j + 1
    return out


UPDATE_API = 'https://api.github.com/repos/hugonl31/Vectrex_EMU/releases/latest'   # (the update check: the newest
UPDATE_PAGE = 'https://github.com/hugonl31/Vectrex_EMU/releases/latest'           #  release's name, and its page)


def app_version():
    """this program's version (VERSION: next to it, inside the program, or the source's own), or ''"""
    for d in (RES, ROOT, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')):
        try:
            with open(os.path.join(d, 'VERSION')) as f:
                return f.read().strip()
        except OSError:
            pass
    return ''


def build_info():
    """where this program was built (BUILD_INFO, written by the build scripts): 'GitHub <commit>' or 'local build'"""
    if not getattr(sys, 'frozen', False):
        return 'from source'
    try:
        with open(os.path.join(RES, 'BUILD_INFO')) as f:
            return f.read().strip()
    except OSError:
        return 'unknown (before v1.2.9)'


def restore_after_update():
    """an update by v1.2.6 or older wrote fresh settings (only the overlay places, player name, SD folders and recent
    games) and kept the old file as settings_before_<this version>.json: the first start brings the rest back from it.
    A fresh file has no 'display' (the program writes it at every save)"""
    try:
        cur = json.load(open(SETTINGS_F, encoding='utf-8'))
        if 'display' in cur:
            return
        old = json.load(open(os.path.join(os.path.dirname(SETTINGS_F), 'settings_before_%s.json' % app_version()),
                             encoding='utf-8'))
        if not isinstance(old, dict) or 'display' not in old:
            return
        old.update(cur)                                 # (what the update kept: the same values, or newer)
        json.dump(old, open(SETTINGS_F, 'w', encoding='utf-8'))
    except Exception:   # noqa: no file, no backup, unreadable: as it is
        pass
restore_after_update()


def new_defaults(saved, old_def, new_def):
    """saved settings, without the ones the player never changed whose default is new in this version: those take
    the new default (the owner, 2026-10-30: updates keep your own settings, the new defaults still reach everybody).
    old_def: the defaults the settings were saved with (the file's 'defaults', since v1.2.7; none before: all stay)"""
    if not isinstance(saved, dict) or not isinstance(old_def, dict):
        return saved
    return {k: v for k, v in saved.items()
            if not (k in old_def and k in new_def and v == old_def[k] and old_def[k] != new_def[k])}


def ver_key(s):
    """'v1.0.10' -> (1, 0, 10); None when it is not a version"""
    n = re.findall(r'\d+', s or '')
    return tuple(int(x) for x in n[:4]) if n else None


CHAT_ME, CHAT_THEM = '#d4dad7', '#e8a15a'      # (the chat: your lines muted white, the other player's orange; the
                                               #  emulator's own lines in the green of the rest)
MSG_Y = 0.50                # (the emulator's messages: in the middle of the picture, where the player looks - the owner,
                            #  2026-10-29. Each goes after a few seconds while the game can be played on: see WAIT_MSG_S)
WAIT_MSG_S = 8.0            # (hosting: the code / game room / waiting message, then the game is the player's again - the
                            #  Online window keeps the code; a click on a port shows the message again)
OSD_CHARS = 20             # (the OSD's width in characters, always: its widest row - ONLINE: RELAY 120 MS)
ROOM_LIVE_S = 3.0          # (Find players: the game room's list asked again this often while the window is open - a
                           #  full room is 13 pages, the meeting point answers 6 a second per PC)
ONE_PLAYER_TITLES = ((b'POLE POSITION',), (b'DARK', b'TOWER'))   # (the original games for one player, by the words of
                           #  the title in their header - their manuals: "a one-player game"; the 3D Imager's and the light
                           #  pen's games have their own note, port2_needed)


TURN_TITLES = {'B E D L A M', 'BERZERK', 'CLEAN SWEEP', 'MR. BOSTON', 'COSMIC CHASM', 'FORTRESS OF NARZOD', 'HYPERCHASE',
               'MINE STORM II', 'POLAR RESCUE', 'SCRAMBLE', 'SOLAR QUEST', 'SPIKE', 'SPINBALL', 'WEB WARS'}
# (the original games for two who take turns on the built-in controller - their manuals: "only the built-in control
#  panel is used, and the players take turns"; Mine Storm's cartridge has no title: by its file name. Online they
#  get a note: Take port 1 on your turn, see Runner.port_inputs)


TWO_PAD_TITLES = {'ARMOR ATTACK', 'BLITZ!', 'HEADS UP', 'RIP-OFF 0', 'RIP-OFF', 'SPACE WARS'}
# (the original games where player 2 plays at the same time on the second controller - their manuals)


def game_title_key(rom):
    """the title in a cartridge's header as one string (upper case), '' for none"""
    try:
        if not rom or not rom.lower().endswith(('.bin', '.vec', '.gam')):
            return ''
        with open(rom, 'rb') as f:
            h = f.read(96)
    except OSError:
        return ''
    return ' '.join(t for t in (x.decode('latin-1').strip().upper() for x in gce_titles(h)) if t)


def game_two_pads(rom):
    """True for an original game for two players at once, player 2 on controller 2 (TWO_PAD_TITLES)"""
    return game_title_key(rom) in TWO_PAD_TITLES


def game_turns(rom):
    """True for an original game where two players take turns on controller 1 (TURN_TITLES)"""
    try:
        if not rom or not rom.lower().endswith(('.bin', '.vec', '.gam')):
            return False
        with open(rom, 'rb') as f:
            h = f.read(96)
    except OSError:
        return False
    titles = [t.decode('latin-1').strip().upper() for t in gce_titles(h)]
    if not titles:
        return os.path.splitext(os.path.basename(rom))[0].strip().lower() == 'mine storm'
    return ' '.join(t for t in titles if t) in TURN_TITLES


def game_players(rom):
    """1 for a game known to be for one player only (an original cartridge, by the title in its header), else None"""
    try:
        if not rom or not rom.lower().endswith(('.bin', '.vec', '.gam')):
            return None
        with open(rom, 'rb') as f:
            h = f.read(96)
    except OSError:
        return None
    titles = gce_titles(h)
    for words in ONE_PLAYER_TITLES:
        if all(any(w in t for t in titles) for w in words):
            return 1
    return None


_CHIME = []


def chime_samples():
    """the chat's chime: two soft bell notes (E6, then A6), 0.35 s, mixed into the game's sound like the power switch's"""
    if not _CHIME:
        n, out = int(RATE * 0.35), []
        for i in range(n):
            t = i / float(RATE)
            v = 0.0
            for f0, t0 in ((1318.5, 0.0), (1760.0, 0.09)):
                if t >= t0:
                    u = t - t0
                    v += math.sin(2 * math.pi * f0 * u) * math.exp(-u / 0.07) * min(1.0, u / 0.004)
            out.append(int(1500 * v))
        _CHIME.extend(out)
    return _CHIME


def netplay_name(s):
    """a player name as shown (the game room's rules), or ''"""
    import netplay
    return netplay.gamer_name(s) or ''


def port2_needed(rom):
    """what belongs in controller port 2 for a game, by the title in its header: the 3D Imager's games wait for the
    disc (a dark screen for ever without it - Rocket Sledge too, an unreleased 3D game); the light pen's need the
    pen; the games that talk get their speech module (SPEECH_TITLES / SPEECH_FILES - they run without it, silent,
    so only when the speech ROM is there: sp_rom). None for every other game"""
    try:
        if not rom or not rom.lower().endswith(('.bin', '.vec', '.gam')):
            return None
        with open(rom, 'rb') as f:
            h = f.read(96)
    except OSError:
        return None
    gce = h.startswith(b'g GCE')
    titles = gce_titles(h)
    name = os.path.basename(rom).lower()
    flat = name.replace('_', ' ')
    if any(t in (b'3D MINE STORM', b'NARROW', b'CRAZY COASTER', b'ROCKET SLEDGE', b'3D IMAGER TEST') for t in titles) \
            and not re.search(r'\b2d\b', flat):                 # (the 2D hacks keep the 3D game's header)
        return 'imager'
    if (b'ART' in titles and b'MASTER' in titles) or b'MELODY' in titles or b'ANIMACTION' in titles:
        return 'lightpen'
    if b'SPINNER' in h:                                         # (a hack for a spinner in port 2: it stays a controller)
        return None
    talk = next((dev for t, dev in SPEECH_TITLES if any(t in x for x in titles)), None)
    if not talk:
        talk = next((dev for t, dev in SPEECH_FILES if t in name), None)
        if not talk and re.search(r'\bnox\b', name):
            talk = 'vecvoice'
    if talk and sp_rom():
        return talk
    return None


def imager_disc(rom):
    """the 3D Imager's disc for a game (core imager.c, VT_IMAGER): 3D Mine Storm's has its own colours; Narrow
    Escape's and Crazy Coaster's - and any other game's - are about thirds"""
    n = os.path.basename(rom or '').lower()
    return 'mine' if 'mine' in n and '3d' in n else 'coaster' if 'coaster' in n else 'narrow'

# ------------------------------------------------------------------ emulator link
# VecFever .v4e files (v4e.py): unpacked into the folder 'v4e' next to the settings, where the game's save (the
# flash's .sav, a DS2431's memory) is kept too; the core runs the plain image
V4E_ENV = {}                            # the unpacked image -> extra settings for the core (the DS2431)

def last_human_rom(rom):
    """Last Human (the 6809 cartridge: its title lines LAST / HUMAN) - it keeps its saves in a DS2431 on PB6"""
    if not rom.lower().endswith(('.bin', '.vec', '.gam')):
        return False
    try:
        with open(rom, 'rb') as f:
            h = f.read(96)
    except OSError:
        return False
    return h[:5] == b'g GCE' and b'LAST\x80' in h and b'HUMAN\x80' in h
_v4e_done = {}                          # the .v4e file -> ((size, mtime), the unpacked image)
def v4e_rom(path):
    """a .v4e file -> the unpacked ROM image's path; ValueError (a message) when it cannot run here"""
    st = os.stat(path); key = (st.st_size, st.st_mtime)
    hit = _v4e_done.get(path)
    if hit and hit[0] == key:
        return hit[1]
    with open(path, 'rb') as fh:
        ctype, img = v4e.unpack(fh.read())
    d = os.path.join(SETTINGS_DIR, 'v4e')
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, os.path.splitext(os.path.basename(path))[0] + '.bin')
    try:
        same = open(out, 'rb').read() == img
    except OSError:
        same = False
    if not same:
        with open(out, 'wb') as fh:
            fh.write(img)
    V4E_ENV[out] = {'VT_DS2431': out + '.ds2431'} if ctype == 4 else {}
    _v4e_done[path] = (key, out)
    return out

def uvp_rom(path):
    """a Universal Vectrex Package (.uvp, uvp.py) -> installed on the UVMC2's card folder (the one in the settings),
    the installed .um2's path: what runs. ValueError (a message) when it cannot be played here"""
    try:
        card = _card_dir(json.load(open(SETTINGS_F)).get('uvm2_sd_dir'), SD_DEFAULT)
    except Exception:   # noqa
        card = SD_DEFAULT
    os.makedirs(card, exist_ok=True)
    return uvp.install(path, card)

RECENT_MARK = '\u2197'                                           # (Recent games: a game from outside the roms folder)
PITREX_UI = True                                                # the PiTrex add-on in the menus (core support stays)


try:                                                            # (numpy, if there: the frame's lines in one go)
    import numpy as _np
    LINE_DT = _np.dtype([('x0', '<u2'), ('y0', '<u2'), ('x1', '<u2'), ('y1', '<u2'), ('c', 'u1'), ('e', '<u2'), ('t', '<u2')])
    LINE_DTS = _np.dtype([('x0', '<i4'), ('y0', '<i4'), ('x1', '<i4'), ('y1', '<i4'), ('c', 'u1'), ('e', '<u2'), ('t', '<u2')])
except Exception:   # noqa
    _np = None


# the Vectrex unit (control deck): how one real Vectrex's analog parts differ from another's, as in VIDE's
# analog settings - live in the core (vt_set_analog id), saved, exported and imported as a .vxunit file.
# (key, core id, label, low, high, format, environment variable at the core's start). The stop delay (line gaps)
# is the renderer's line_gap, id 0.
# the brightness knob at the back: 0..1 as the knob turns (0 = a black screen, 1 = the brightest a real Vectrex goes),
# the tube's bias on the intensity drive KNOB_LO .. KNOB_HI (vecrender knob_bright; the core's VT_BRIGHT / analog 8).
# KNOB_DEFAULT = a well-set Vectrex (no bias). The owner's Vectrex side by side, 2026-10-25
KNOB_LO, KNOB_HI = -0.80, 0.32
KNOB_DEFAULT = round(-KNOB_LO / (KNOB_HI - KNOB_LO), 4)
def knob_bias(v):
    """the knob's position 0..1 -> the bias on the intensity drive"""
    b = KNOB_LO + (KNOB_HI - KNOB_LO) * min(1.0, max(0.0, v))
    return 0.0 if abs(b) < 1e-3 else b                  # (the default: exactly no bias)
# The trim pots (the service manual's adjustments, sections VII-IX; the parts lists' "semi-fixed resistors"): on the
# logic board R302 DAC offset, R333 Y / R335 X rate offset (the integrators' drift: +-5 V through 3.3M into the
# integrator, +-15 mV against the 10K input = +-0.585 DAC steps); on the power board R401 X / R408 Y size, R509 the
# brightness knob, R525 / R526 the high voltage's 555 (charge time: the voltage; discharge time: the flyback's
# ringing). No focus pot, no position pot: the picture is centred with the yoke's ring magnets (and the yoke turned on
# the neck tilts it) - those are here too. The core's ones are in UNIT_PARAMS, the picture's (the deflection after
# the integrators, the tube's voltage) in UNIT_PICTURE.
UNIT_PARAMS = (('zhold', 1, 'Zero hold (how well the zero reference charges)', 0.10, 1.00, '%.2f', 'VT_ZREFK'),
               ('zcal', 2, 'Zero calibration shift', 0.0, 6.0, '%.1f', 'VT_CALSHIFT'),
               ('drift_x', 3, 'R335 X rate offset (the X integrator\'s drift)', -0.585, 0.585, '%+.3f', None),
               ('drift_y', 4, 'R333 Y rate offset (the Y integrator\'s drift)', -0.585, 0.585, '%+.3f', None),
               ('dacofs', 23, 'R302 DAC offset', -74.0, 128.0, '%+.1f steps', 'VT_DACOFS'),
               ('zofs', 7, 'Zero offset (the reference against the integrators)', -2.0, 2.0, '%+.2f', 'VT_ZOFS'),
               ('ysettle', 5, 'Y hold settling (1 = instant)', 0.20, 1.00, '%.2f', 'VT_YSHK'),
               ('beamoff', 6, 'Beam switch-off delay', 0.0, 3.0, '%.1f cycles', 'VT_BEAMOFF'),
               ('knob', 8, 'R509 Brightness (the knob at the back)', 0.0, 1.0, '%.2f', 'VT_BRIGHT'),
               # measured with testcart/beam_test (2026-10-26, see vecx.c OFS_K, ZERO_TX, dacv)
               ('zerotx', 12, 'Zeroing time X (ZERO is an RC)', 0.0, 30.0, '%.1f cycles', None),
               ('zeroty', 13, 'Zeroing time Y (ZERO is an RC)', 0.0, 30.0, '%.1f cycles', None),
               ('ofsk', 14, 'Offset shift (zero reference)', 0.0, 300.0, '%.0f', 'VT_OFSK'),
               ('lagx', 9, 'Deflection lag X', 0.0, 20.0, '%.1f cycles', 'VT_DEFLAG'),
               ('lagy', 15, 'Deflection lag Y', 0.0, 20.0, '%.1f cycles', 'VT_DEFLAGY'),
               ('dac0', 16, 'DAC bit 0 error', -0.03, 0.03, '%+.4f', None),
               ('dac1', 17, 'DAC bit 1 error', -0.03, 0.03, '%+.4f', None),
               ('dac2', 18, 'DAC bit 2 error', -0.03, 0.03, '%+.4f', None),
               ('dac3', 19, 'DAC bit 3 error', -0.03, 0.03, '%+.4f', None),
               # the integrators' rate one way against the other, in % (vecx.c rate_by: one way 1 + d / 200, the other 1 - d / 200)
               ('xrate', 29, 'X rate right vs left (right faster than left: +)', -3.0, 3.0, '%+.1f %%', 'VT_XRATE'),
               ('yrate', 28, 'Y down-speed limit (full speed: comes down short by)', -3.0, 3.0, '%+.1f %%', 'VT_YRATE'))
UNIT_BEAM = dict(zerotx=4.5, zeroty=3.3, ofsk=166.0, lagx=13.3, lagy=13.3)           # (the owner's, measured; lag 6: testcart/gap_test)
UNIT_DAC_OWNER = dict(dac0=0.0170, dac1=0.0069, dac2=-0.0089, dac3=-0.0014)       # (the owner's: half the slant pattern)
# (the owner's, the Full Grid Test 50 fps photo 2026-11-23: Y up 1.16 % faster than down - beta 0.0058 = 1.16 / 200, from
#  the column start dots' slant and the two-dot gaps; X not measured)
UNIT_RATE_OWNER = dict(xrate=0.0, yrate=1.1)   # (Y: the down-speed limit at full speed, vecx.c ysl_on - the owner's Updown Test photos, 2026-11-26; 2.1 / 1.5 / 1.16 were the old rate model's)
UNIT_ZERO_CENTRED = ('dac0', 'dac1', 'dac2', 'dac3', 'xrate', 'yrate')   # (random / cranky: about none - the owner's are one unit's)
# the picture's pots and the yoke (the frontend's: they act after the integrators, see unit_picture): R401 / R408 the
# deflection amplifiers' input dividers (2K pot over 1.5K: 0.43..1 of the signal; 100 % = the pot's middle, 60..140 %),
# R525 the high voltage (5.8 kV at the factory), R526 the flyback's tuning (0 = minimum ringing), the ring magnets
# (centring, % of the picture's height) and the yoke turned on the neck (degrees)
HV_FACTORY = 5.8
def _ring_fmt(v):
    return 'minimum' if abs(v) < 0.005 else '%+.2f' % v
UNIT_PICTURE = (('sizex', None, 'R401 X size (the X deflection amplifier\'s input)', 60.0, 140.0, '%.0f %%', None),
                ('sizey', None, 'R408 Y size (the Y deflection amplifier\'s input)', 60.0, 140.0, '%.0f %%', None),
                ('hv', None, 'R525 High voltage', 4.6, 7.0, '%.2f kV', None),
                ('ring', None, 'R526 HV ringing', -1.0, 1.0, _ring_fmt, None),
                ('cenx', None, 'Centering X (the yoke\'s magnets)', -10.0, 10.0, '%+.1f %%', None),
                ('ceny', None, 'Centering Y (the yoke\'s magnets)', -10.0, 10.0, '%+.1f %%', None),
                ('rot', None, 'Yoke rotation', -5.0, 5.0, '%+.1f deg', None),
                # the picture's shape (2026-11-01): what makes one Vectrex's picture differ from the next one's - no pots,
                # the parts as they came. 0 = as the owner's (the tube map is his tube's shape); see unit_warp
                ('skew', None, 'Yoke skew (the coils not quite at right angles)', -3.0, 3.0, '%+.2f deg', None),
                ('keyx', None, 'Keystone X (bottom wider than the top: +)', -5.0, 5.0, '%+.1f %%', None),
                ('keyy', None, 'Keystone Y (right taller than the left: +)', -5.0, 5.0, '%+.1f %%', None),
                ('pinx', None, 'Pincushion X (the sides bowed in: +, out: -)', -3.0, 3.0, '%+.1f %%', None),
                ('piny', None, 'Pincushion Y (top and bottom bowed in: +, out: -)', -3.0, 3.0, '%+.1f %%', None),
                ('linx', None, 'Linearity X (the right side stretched: +)', -6.0, 6.0, '%+.1f %%', None),
                ('liny', None, 'Linearity Y (the bottom stretched: +)', -6.0, 6.0, '%+.1f %%', None))
UNIT_PICTURE_KEYS = tuple(p[0] for p in UNIT_PICTURE)
UNIT_SHAPE_KEYS = ('skew', 'keyx', 'keyy', 'pinx', 'piny', 'linx', 'liny')     # (Config > Unit: THE PICTURE'S SHAPE)
UNIT_FACTORY_PICTURE = dict(sizex=100.0, sizey=100.0, hv=HV_FACTORY, ring=0.0, cenx=0.0, ceny=0.0, rot=0.0,
                            skew=0.0, keyx=0.0, keyy=0.0, pinx=0.0, piny=0.0, linx=0.0, liny=0.0)
# Config's two tabs: Unit (what an owner turns: the knob, the size, the voltage, the yoke) and Circuit (the rest)
UNIT_TAB_KEYS = ('knob', 'sizex', 'sizey', 'hv', 'cenx', 'ceny', 'rot')
UNIT_PRESETS = {
    # (zofs / drift_x: 0, a typical Vectrex. v1.5.6-v1.5.8 had 0.13 / +0.13, fitted to the owner's own console's BIOS text,
    #  but long moves then land off on other consoles - a player's homebrew (DW2000) put its figures into the platform.
    #  The owner, 2026-11-04: typical console as the default; he trims his own Vectrex to match)
    'owner':  dict(zhold=0.38, zcal=2.9, drift_x=0.0, drift_y=0.0, dacofs=0.0, zofs=0.0, ysettle=0.70, beamoff=0.0, gap=7.0, knob=KNOB_DEFAULT,
                   **UNIT_BEAM, **UNIT_DAC_OWNER, **UNIT_RATE_OWNER, **UNIT_FACTORY_PICTURE),  # (measured; the pots as the factory set them)
    'ideal':  dict(zhold=1.00, zcal=0.0, drift_x=0.0, drift_y=0.0, dacofs=0.0, zofs=0.0, ysettle=1.00, beamoff=0.0, gap=7.0, knob=KNOB_DEFAULT,
                   zerotx=3.3, zeroty=3.3, ofsk=166.0, lagx=13.3, lagy=13.3, dac0=0.0, dac1=0.0, dac2=0.0, dac3=0.0,   # (ZERO as drawn: 220 ohm x 0.01 uF)
                   xrate=0.0, yrate=0.0,
                   **UNIT_FACTORY_PICTURE)}       # (Random and Cranky: made new each time, random_unit / UNIT_SPREAD)
def unit_picture(unit):
    """the picture's pots and the yoke -> (the lines' transform or None, the light's share, the spot's width share).
    The transform (canvas units, about the canvas's middle - the undeflected beam): sx, sy (the size: R401 / R408 times
    the high voltage's stiffness), the yoke's angle (+: clockwise on the screen), tx, ty (the magnets). The high voltage (R525; R526 off the minimum ringing loses some
    of it): the deflection goes as 1 / sqrt(HV) (a magnetic yoke), the light as the beam's power above the phosphor's
    dead voltage (~0.8 kV), the spot as the deflection (a stiffer beam, a smaller spot)"""
    u = dict(UNIT_FACTORY_PICTURE, **{k: v for k, v in (unit or {}).items() if k in UNIT_PICTURE_KEYS})
    hv = float(u['hv']) * (1.0 - 0.08 * float(u['ring']) ** 2)
    stiff = math.sqrt(HV_FACTORY / max(1.0, hv))
    sx, sy = float(u['sizex']) / 100.0 * stiff, float(u['sizey']) / 100.0 * stiff
    a = math.radians(float(u['rot']))
    tx, ty = float(u['cenx']) / 100.0 * ALG_MAX_Y, -float(u['ceny']) / 100.0 * ALG_MAX_Y   # (+: right, up - the canvas's y runs down)
    sk = math.tan(math.radians(float(u['skew'])))       # (the Y coils turned against the X coils: up and down lean)
    light = (hv - 0.8) / (HV_FACTORY - 0.8)
    xf = None if (abs(sx - 1.0) < 1e-9 and abs(sy - 1.0) < 1e-9 and a == 0.0 and tx == 0.0 and ty == 0.0 and sk == 0.0)         else (sx, sy, a, tx, ty, sk)
    return xf, light, stiff
def unit_warp(unit):
    """the picture's shape beyond the straight pots (Config > Unit, 2026-11-01) - for the renderer's tube map
    (vecrender._unit_warp), on the picture before the tube's own shape: (keyx, keyy, pinx, piny, linx, liny) as
    fractions, or None. Where it comes from on a real Vectrex (no geometry correction anywhere in it):
      keystone - the yoke not pushed fully onto the tube's bell, or set a little cocked; unequal coil halves
      pincushion - the tube and yoke's own (the tube map has the owner's): each unit a little more or less, its
                   yoke further from the bell, the yoke's corner magnets moved or lost
      linearity - the yoke off-centre on the neck, the field not even across it: one side stretched, one squeezed
    (skew - the coils not at right angles, and the X / Y crosstalk that looks the same - is in unit_picture)"""
    u = dict(UNIT_FACTORY_PICTURE, **{k: v for k, v in (unit or {}).items() if k in UNIT_PICTURE_KEYS})
    w = tuple(float(u[k]) / 100.0 for k in ('keyx', 'keyy', 'pinx', 'piny', 'linx', 'liny'))
    return w if any(w) else None
def picture_apply(xf, x, y):
    """the picture's pots on canvas points (numpy arrays or floats)"""
    sx, sy, a, tx, ty = xf[:5]
    sk = xf[5] if len(xf) > 5 else 0.0
    cx, cy = ALG_MAX_X / 2.0, ALG_MAX_Y / 2.0
    u, v = (x - cx) * sx, (y - cy) * sy
    u = u - sk * v                                      # (skew: the top leans right for +)
    c, s = math.cos(a), math.sin(a)
    return cx + c * u - s * v + tx, cy + s * u + c * v + ty
def picture_undo(xf, x, y):
    """picture_apply's inverse (the light pen: where on the canvas the spot it sees came from)"""
    sx, sy, a, tx, ty = xf[:5]
    sk = xf[5] if len(xf) > 5 else 0.0
    cx, cy = ALG_MAX_X / 2.0, ALG_MAX_Y / 2.0
    u, v = x - cx - tx, y - cy - ty
    c, s = math.cos(a), math.sin(a)
    u, v = c * u + s * v, -s * u + c * v
    return cx + (u + sk * v) / sx, cy + v / sy
UNIT_NAMES = {'owner': "Owner's Vectrex (measured)", 'ideal': 'Ideal', 'cranky': 'Cranky', 'random': 'Random unit', 'custom': 'Custom'}
def old_gap(look):
    """a look saved before 2026-10-25 with the old default line gap (12.3 cycles): the new default (7; the stop delay
    refitted with the spot's lag, see vecx.c LAG_TAU) - a value someone chose stays"""
    if isinstance(look, dict) and 'glass_k' in look and 'glass_curve' not in look:   # (before v1.2.0: the amount of the
        try: look['glass_curve'] = max(0.0, min(1.0, 1.0 - float(look.pop('glass_k'))))   #  curve undone - now the curve
        except (TypeError, ValueError): look.pop('glass_k', None)   #  itself, 1 as on a Vectrex)
    for k_, lo_, hi_ in (('glass_curve', 0.0, 1.0), ('trail', 0.05, 1.2), ('trail_k', 0.5, 3.0)):   # (the sliders' ranges since 2026-11-23 - the
                                                    #  afterglow's the core's since 2026-11-26, a longer one as x1.2: an older
        try:                                            #  value outside them gave the same picture as the end - stored as the end)
            if isinstance(look, dict) and k_ in look:
                v_ = max(lo_, float(look[k_])); look[k_] = min(hi_, v_) if hi_ is not None else v_
        except (TypeError, ValueError): look.pop(k_, None)
    if isinstance(look, dict) and abs(float(look.get('line_gap', 0)) - 12.3) < 1e-6:
        look['line_gap'] = 7.0
    if isinstance(look, dict):
        look.pop('white_k', None)                       # (the White balance slider, gone since 2026-11-26 - the owner: one vector
                                                        #  colour, the default; a saved temperature is not used)


# how far real Vectrexes differ (the owner, 2026-10-28: as real pots are set - nobody turns one so far that the screen
# is unusable; the BIOS text stays readable and the games playable). Per part: ('r', lo, hi) a range, or ('s', a, b) a
# deviation either way from the centre (the owner's measured unit, the pots as the factory set them) of size a..b.
# RANDOM: a unit slightly off, CRANKY: the same parts further off - every press a new one. R302 (dacofs) stays 0:
# it moves the joystick comparator, so it would change the game itself and break online sync
UNIT_SPREAD = dict(
    #          random                   cranky
    zhold=   (('r', 0.30, 0.60),       ('r', 0.20, 0.32)),
    zcal=    (('r', 2.0, 3.6),         ('r', 3.4, 4.6)),
    drift_x= (('s', 0.0, 0.012),       ('s', 0.015, 0.04)),
    drift_y= (('s', 0.0, 0.012),       ('s', 0.015, 0.04)),
    zofs=    (('s', 0.0, 0.04),        ('s', 0.05, 0.10)),   # (the most sensitive: +-0.25 flattens the BIOS's small text)
    ysettle= (('r', 0.60, 0.90),       ('r', 0.45, 0.62)),
    beamoff= (('r', 0.0, 0.4),         ('r', 0.4, 1.0)),
    gap=     (('r', 6.3, 7.7),         ('r', 7.7, 9.3)),
    zerotx=  (('r', 3.8, 5.2),         ('r', 5.2, 6.2)),
    zeroty=  (('r', 2.9, 3.8),         ('r', 3.8, 4.6)),
    ofsk=    (('r', 158.0, 174.0),     ('r', 150.0, 182.0)),
    lagx=    (('r', 12.5, 13.8),       ('r', 13.8, 15.0)),
    lagy=    (('r', 12.5, 13.8),       ('r', 13.8, 15.0)),
    dac0=    (('s', 0.0, 0.012),       ('s', 0.012, 0.025)),
    dac1=    (('s', 0.0, 0.008),       ('s', 0.008, 0.015)),
    dac2=    (('s', 0.0, 0.008),       ('s', 0.008, 0.012)),
    dac3=    (('s', 0.0, 0.004),       ('s', 0.004, 0.006)),
    xrate=   (('s', 0.0, 1.2),         ('s', 1.2, 2.5)),     # (in %, about 0: the owner's Y 1.16 is one unit's)
    yrate=   (('s', 0.0, 1.2),         ('s', 1.2, 2.5)),
    sizex=   (('s', 0.0, 2.5),         ('s', 2.5, 6.0)),
    sizey=   (('s', 0.0, 2.5),         ('s', 2.5, 6.0)),
    hv=      (('s', 0.0, 0.12),        ('s', 0.12, 0.35)),
    ring=    (('s', 0.0, 0.15),        ('s', 0.15, 0.45)),
    cenx=    (('s', 0.0, 1.0),         ('s', 1.0, 2.5)),
    ceny=    (('s', 0.0, 1.0),         ('s', 1.0, 2.5)),
    rot=     (('s', 0.0, 0.5),         ('s', 0.5, 1.3)),
    # the picture's shape (2026-11-01; no Vectrex measurements published - from the service manual's circuit, comparable
    # tubes' specs (yoke orthogonality +-0.5 deg, keystone < 0.65 %, linearity < 5 %) and the physics; see unit_warp)
    skew=    (('s', 0.0, 0.4),         ('s', 0.4, 1.2)),
    keyx=    (('s', 0.0, 0.6),         ('s', 0.6, 2.5)),
    keyy=    (('s', 0.0, 0.6),         ('s', 0.6, 2.5)),
    pinx=    (('s', 0.0, 0.4),         ('s', 0.4, 1.2)),
    piny=    (('s', 0.0, 0.4),         ('s', 0.4, 1.2)),
    linx=    (('s', 0.0, 1.0),         ('s', 1.0, 3.0)),
    liny=    (('s', 0.0, 1.0),         ('s', 1.0, 3.0)))
UNIT_RANGE = dict({p[0]: (p[3], p[4]) for p in UNIT_PARAMS + UNIT_PICTURE}, gap=(4.0, 10.0))   # (the sliders' ends)
def random_unit(cranky=False):
    """a believable other Vectrex (UNIT_SPREAD): slightly off, or cranky - further off, still usable. The brightness
    knob is left where it is set: it is the owner's knob, not a part"""
    own = UNIT_PRESETS['owner']
    u = {}
    for k, spec in UNIT_SPREAD.items():
        kind, a, b = spec[1 if cranky else 0]
        if kind == 'r':
            v = random.uniform(a, b)
        else:
            c = 0.0 if k in UNIT_ZERO_CENTRED else own[k]                   # (the DAC's bit errors, the rates: about none -
            v = c + random.choice((-1.0, 1.0)) * random.uniform(a, b)       #  the owner's are one unit's)
        lo, hi = UNIT_RANGE.get(k, (v, v))
        u[k] = round(min(hi, max(lo, v)), 4)
    u['dacofs'] = 0.0   # (R302 stays at the factory setting: see above)
    return u
ADDON_ROM = ('.um2', '.img', '.pit')


SD_README = """This folder is the SD card of the Ultimate Vectrex Multicart 2 (UVMC2) in Vectrex_EMU.

Put UVMC2 games (.um2 files) in the roms folder, next to your other games: the ROM browser lists them.
Some UVMC2 games read their own data from the SD card - put that here, as on the real card. For example:
  VecDoom:  a folder doom with DOOM.WAD in it        (uvmc2 / doom / DOOM.WAD)
  Quake:    a folder quake with pak0.pak and pak1.pak (uvmc2 / quake / ...)
  Movies:   a folder movies with the vector movies   (uvmc2 / movies / ...)
The game sees this folder as its card while it runs; what it writes (saves, settings) is kept here.
Another folder can be chosen in Config (Tab), the Ports tab: SD card folder.
"""
CACHE_README = """Working files only - nothing to put here.
When a UVMC2 game starts, the emulator builds an SD card image of the uvmc2 folder here (uvmc2_sd.img),
runs the game from it and copies what the game wrote back into the folder. It is made again at every
start: this folder can be deleted at any time.
"""
# UVMC2 games that need files of their own on the SD card (the data of the PC game they port: not shipped with them).
# (a word in the .um2's file name, the folder on the card, the files - any one of them will do -, what to tell the user)
UM2_DATA = (
    ('doom', 'doom', ('*.wad',), 'a DOOM WAD file (DOOM.WAD, DOOM2.WAD, or DOOM1.WAD - the free shareware episode)'),
    ('quake', 'quake', ('pak0.pak',), 'pak0.pak from Quake (the free shareware one will do), and pak1.pak if you have the full game'),
    ('movie', 'movies', ('*.bin',), 'vector movies (.bin files). Bad Apple comes with the emulator; more are in Malban\'s '
                                    'free PiTrex SD card download (vide.malban.de): copy its vectrex/movies folder'),
)
def um2_missing(rom, sd):
    """what a UVMC2 game in UM2_DATA lacks on the SD card folder sd: (folder, what) or None"""
    import fnmatch
    name = os.path.basename(rom or '').lower()
    if not name.endswith('.um2'):
        return None
    for word, folder, pats, what in UM2_DATA:
        if word in name:
            d = os.path.join(sd, folder)
            files = [f.lower() for f in os.listdir(d)] if os.path.isdir(d) else []
            if not any(fnmatch.fnmatch(f, pat) for f in files for pat in pats):
                return folder, what
    return None
def open_folder(d):
    """the folder in the system's file browser (made first if it is not there)"""
    try:
        os.makedirs(d, exist_ok=True)
        if IS_WIN:
            os.startfile(d)
        else:
            subprocess.Popen(['open' if IS_MAC else 'xdg-open', d])
    except OSError:
        pass


def netplay_card_time():
    import netplay
    return netplay.CARD_TIME


def pid_alive(pid):
    """is the process pid still running (VecLink: Vectrex B watches Vectrex A)"""
    if not pid:
        return False
    if IS_WIN:
        h = ctypes.windll.kernel32.OpenProcess(0x00100000, False, int(pid))   # (SYNCHRONIZE)
        if not h:
            return False
        try:
            return ctypes.windll.kernel32.WaitForSingleObject(h, 0) == 0x102     # (WAIT_TIMEOUT: still running)
        finally:
            ctypes.windll.kernel32.CloseHandle(h)
    try:
        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


def ensure_sd_dir(d):
    """the UVMC2's SD card folder: made, with a short README, if it is not there yet (a new install: plug and play)"""
    try:
        if not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, 'README.txt'), 'w', encoding='utf8') as f:
                f.write(SD_README)
    except OSError:
        pass


# the UVMC2's calibration as it comes with the emulator (package/uvmc2/.conf/uvm2.cfg and config/uvm2.cfg, the same
# bytes: the owner's, made on this emulator, 2026-11-23) - Config > Ports > Reset UVMC2 calibration writes it back to
# the card. The SDK's file: its lines, padded with spaces to 512 bytes (the last a newline). Where: the SDK's games
# from v1.4.17 read .conf/uvm2.cfg, the older ones config/uvm2.cfg (still read by the newer ones without a .conf)
UVM2_CFG_DEFAULT = ('scale 150\nt1_tail_q8 1016\nzero 3\nbright 100\nhold_y_min 4\nhold_y_max 15\nneg_rate_x 0\n'
                    'neg_rate_y 0\ndrift_x 0\ndrift_y 0\naspect_q8 278\nwin_x 13250\nwin_y 16750\n').encode().ljust(511, b' ') + b'\n'
UVM2_CFG_FILES = (('.conf', 'uvm2.cfg'), ('config', 'uvm2.cfg'))
# the calibration's version: every card gets UVM2_CFG_DEFAULT once (uvm2_cfg_force), whatever it had - v1.8.1 and
# earlier shipped a wrong one. The card's marker file (UVM2_CFG_MARK) holds the version it got; a new calibration
# shipped later: a new version here (and libretro/make_uvm2_cfg.py run: the core has the same) - every card again.
# Never in a release's uvmc2 folder: the updater adds missing files - the marker first would skip the step
UVM2_CFG_VERSION = '2026-11-23'
UVM2_CFG_MARK = ('.conf', 'vectrex_emu_cal')


# the PiTrex's calibration for the emulator (as uvm2_cfg_force; the same in the core, libretro_vx.c px_cal_force): the
# owner's calibrated card's values - the keys both card versions have; a newer card's per-scale calibration values 0 -
# written into the card folder's vectrexInterface.ini once per PX_CAL_VERSION, only keys the file has, each value in its
# place; the file before kept as vectrexInterface.ini.before_vxcal<version>; the marker vectrex_emu_cal beside it (the
# player's later calibrations stay). The owner, 2026-11-25: the PiTrex's and the UVMC2's calibration shipped on all systems
PX_CAL_VERSION = '1'
PX_CAL = [('DELAY_ZERO_VALUE', '25'),
           ('CRANKY_FLAG', '22'),
           ('DELAY_AFTER_T1_END_VALUE', '10'),
           ('MAX_USED_STRENGTH', '90'),
           ('RESET_TO_ZERO_DIF_MAX', '2009'),
           ('CYCLE_EQUIVALENT', '666'),
           ('KEEP_DOTS_ORDERED', '0'),
           ('MINSCALE', '2'),
           ('DELAY_AFTER_XSH_VALUE', '2'),
           ('DELAY_AFTER_YSH_VALUE', '1'),
           ('CRANKY_DELAY_Y_TO_NULL_VALUE', '1'),
           ('CALIBRATION_VALUE', '0'),
           ('CALIBRATION_VALUE5', '0'),
           ('CALIBRATION_VALUE10', '0'),
           ('CALIBRATION_VALUE15', '0'),
           ('CALIBRATION_VALUE20', '0'),
           ('CALIBRATION_VALUE50', '0'),
           ('CALIBRATION_VALUE100', '0'),
           ('XCAL_VALUE', '0.000000'),
           ('YCAL_VALUE', '0.000000'),
           ('RASTER_RETURN_DELAY_LEFT', '9'),
           ('RASTER_RETURN_DELAY_RIGHT', '9'),
           ('RASTER_DOWN_BASE', '13')]


def px_cal_force(d):
    if not d:
        return False
    mk, p = os.path.join(d, 'vectrex_emu_cal'), os.path.join(d, 'vectrexInterface.ini')
    try:
        if open(mk).read().strip() == PX_CAL_VERSION:
            return False
    except OSError:
        pass
    try:
        raw = open(p, 'rb').read()
    except OSError:
        return False
    bk = p + '.before_vxcal' + PX_CAL_VERSION
    if not os.path.exists(bk):
        try:
            open(bk, 'wb').write(raw)
        except OSError:
            pass
    cal, out, changed = dict(PX_CAL), [], 0
    for ln in raw.decode('latin-1').splitlines(keepends=True):
        m = re.match(r'(\s*([A-Z0-9_]+)\s*=\s*)([^;\s]*)([^\r\n]*)(\r?\n?)$', ln)
        if m and not ln.lstrip().startswith(';') and m.group(2) in cal:
            v = cal[m.group(2)]
            changed += m.group(3).strip() != v
            ln = m.group(1) + v + m.group(4) + m.group(5)
        out.append(ln)
    try:
        if changed:
            open(p, 'wb').write(''.join(out).encode('latin-1'))
        open(mk, 'w').write(PX_CAL_VERSION + '\n')
    except OSError as e:
        print('PiTrex calibration: %s' % e)
        return False
    print('PiTrex calibration %s on the card %s: %d values set' % (PX_CAL_VERSION, d, changed))
    return True

def uvm2_cfg_force(d):
    """the SD card folder d gets the emulator's calibration (UVM2_CFG_DEFAULT, both UVM2_CFG_FILES) once per
    UVM2_CFG_VERSION, whatever it has - a player's own file too, or none; a different file is kept beside it as
    uvm2.cfg.before_<version> (the first one only). The marker (UVM2_CFG_MARK) written last: the player's later
    calibrations stay. No folder d: nothing. Returns whether it wrote"""
    if not d or not os.path.isdir(d):
        return False
    mark = os.path.join(d, *UVM2_CFG_MARK)
    try:
        with open(mark, 'rb') as f:
            if f.read(64).decode('ascii', 'replace').strip() == UVM2_CFG_VERSION:
                return False
    except OSError:
        pass
    bak = 'uvm2.cfg.before_' + UVM2_CFG_VERSION.replace('-', '')
    try:
        for f in UVM2_CFG_FILES:
            p = os.path.join(d, *f)
            try:
                with open(p, 'rb') as g:
                    b = g.read(len(UVM2_CFG_DEFAULT) + 1)
            except FileNotFoundError:
                b = None
            if b == UVM2_CFG_DEFAULT:
                continue
            os.makedirs(os.path.dirname(p), exist_ok=True)
            if b is not None and not os.path.exists(os.path.join(os.path.dirname(p), bak)):
                shutil.copy2(p, os.path.join(os.path.dirname(p), bak))
            with open(p + '.tmp', 'wb') as g:
                g.write(UVM2_CFG_DEFAULT)
            os.replace(p + '.tmp', p)
        os.makedirs(os.path.dirname(mark), exist_ok=True)
        with open(mark, 'w', encoding='ascii') as f:
            f.write(UVM2_CFG_VERSION + '\n')
        return True
    except OSError:
        return False


def c1_setup_done(fn):
    try:
        return bool(json.load(open(fn)).get('setup_done'))
    except Exception:   # noqa
        return False


class Lines(list):
    """a frame's lines as tuples, with the same lines as a float array (.np, 7 columns) for the renderer: made from the
    core's records in one go, so the picture is not converted back from the tuples (~1 ms a dense frame).
    Lines.lazy(records): the tuples only made when something reads them as a list - the renderer and the sound use the
    arrays, so most frames never need them (0.3-0.8 ms a heavy frame saved). Every list operation fills it first."""
    np = None
    _rec = None                                         # (the core's records, not yet turned into tuples)
    _fill_lock = threading.Lock()

    @classmethod
    def lazy(cls, rec):
        o = cls(); o._rec = rec
        return o

    def _fill(self):
        if self._rec is not None:
            with Lines._fill_lock:                      # (two threads may read one frame: filled once)
                rec = self._rec
                if rec is not None:
                    list.extend(self, rec.tolist()); self._rec = None

    def __len__(self):
        rec = self._rec
        return len(rec) if rec is not None else list.__len__(self)

    def __bool__(self):
        return self.__len__() > 0

    def __radd__(self, other):                          # ([...] + lines: a subclass's own __radd__ comes first)
        self._fill()
        return list(other) + list(list.__iter__(self))


def _lines_filled(name):
    f = getattr(list, name)
    def g(self, *a, **k):
        self._fill()
        return f(self, *a, **k)
    g.__name__ = name
    return g
for _n in ('__iter__', '__getitem__', '__contains__', '__reversed__', '__eq__', '__ne__', '__lt__', '__le__', '__gt__', '__ge__',
           '__add__', '__mul__', '__rmul__', '__iadd__', '__imul__', '__setitem__', '__delitem__', '__repr__', '__reduce_ex__',
           'append', 'extend', 'insert', 'pop', 'remove', 'index', 'count', 'sort', 'reverse', 'clear', 'copy'):
    setattr(Lines, _n, _lines_filled(_n))
Lines.__hash__ = None


class Core:
    uvm2_mode = 'exact'                                 # (a UVMC2 game: 'exact' as the cartridge, 'fast' - the SDK's list
                                                        #  replayed natively, for slower PCs, or 'dev' - fast plus an ideal
                                                        #  beam drawing clean lines; set_uvm2_mode. Online: exact)
    force_seed = None                                   # (online play, netplay.py: the power-on seed both sides use)
    net_save = None                                     # (online: the host's saves - the package, netplay.save_blob - this start only)
    veclink = None                                      # (the VecLink cable: (file, 'A' / 'B') - veclink.c; None: unplugged)
    veclink_slice = 0                                   # (online VecLink: both consoles of the PC in 30000-cycle slices)
    headless = False                                    # (online VecLink's other console: no picture sent)
    net_jitfast = False                                 # (online, both PCs the same processor type: the PiTrex JIT fast)
    net_uvm2 = 'exact'                                  # (online: the UVMC2 mode both play in - netplay.uvm2_agree)
    net_card = None                                     # (online play with a UVMC2 / PiTrex: (card folder, the files both
                                                        #  sides have the same) - the card both play from)
    def __init__(self, rom, ideal=False, cart_hw='auto', speech='off', sd_dir=None, px_dir=None, unit=None, usb=False):
        env = dict(os.environ)
        env.update({'VT_ZIDEAL': '1'} if ideal else {'VT_ZREFK': '0.38', 'VT_CALSHIFT': '2.9'})
        if not getattr(Core, 'old_timing', False):                 # (2026-11-22: the timing as the owner's Vectrex measured - the Settle / Timer /
            for k_, v_ in (('VT_SRMODEL', '1'), ('VT_DEFLAGN', '3'), ('VT_RAMPDLY', '0,2,3'), ('VT_ZDELAY', '1'), ('VT_XYZDLY', '3,3,8')):   #  Short / Join / SR Tests; a variable set
                env.setdefault(k_, v_)                             #  already - a test - stands. Online too: netplay.NET_VER 12 - both machines this version)  # perfect / a real Vectrex
        self.picture = unit_picture(unit)[0] if unit and not ideal else None   # (the size / centring pots, the yoke: frame)
        if unit and not ideal:                                     # (the Vectrex unit: the analog parts at the start)
            for key, i, label, lo, hi, fmt, var in UNIT_PARAMS:
                if var in ('VT_DEFLAG', 'VT_DEFLAGY') and 'VT_DEFLAG' in os.environ: continue   # (a test's lag stands: the unit's would replace it)
                if var and key in unit:
                    env[var] = '%.4f' % (knob_bias(unit[key]) if key == 'knob' else unit[key])
            env['VT_HWOFS'] = '%.4f,%.4f' % (unit.get('drift_x', 0.0), unit.get('drift_y', 0.0))
            env['VT_ZEROTAU'] = '%.3f,%.3f' % (unit.get('zerotx', UNIT_BEAM['zerotx']), unit.get('zeroty', UNIT_BEAM['zeroty']))
            env['VT_DACBITS'] = ','.join('%.5f' % unit.get('dac%d' % b, 0.0) for b in range(4))
        # (every cartridge, the UVMC2 and the PiTrex too, with the console's own zero reference - VT_ZREFK as the unit
        # sets it: until 2026-11-13 those two got a faster one (0.597) for their short zero pulses. The zero test
        # cartridge (testcart/zero_test) on the owner's Vectrex drew Last Human's zero and the UVMC2 SDK's sharp at
        # 0-8, best at 3, as this model does; the fast one needed 32-35, which no real console wants)
        # cartridge hardware: auto = the board by the ROM's size (64K PB6, Vectorblade's PB6 + IRQ with its
        # flash, the 512K latch flash, Sean Kelly's Multi-Cart latch), or one board by name; off = a
        # bone-stock Vectrex with a plain 32K cartridge
        env['VT_CARTHW'] = {'auto': '1', 'off': '0'}.get(cart_hw, cart_hw)
        env['VT_POWERSEED'] = str(Core.force_seed if Core.force_seed is not None else random.getrandbits(31))   # (the RAM's random
        #  state at every power-on; online play: the host's, the same on both sides)
        if Core.force_seed is not None:                             # (online: the 512K cartridge's latch powers up the same on
            env['VT_HBLATCH'] = str(Core.force_seed & 7)            #  both sides - otherwise from the clock, vecx.c)
            env['VT_FLASH_CLEAN'] = '1'                             # (a flash cartridge as it came: each player's saves differ)
        if Core.veclink:                                            # (the VecLink cable in port 2: nothing else there)
            env['VT_VECLINK'] = '%s,%s' % Core.veclink
            speech = 'off'
            if Core.veclink_slice:
                env['VT_VECLINK_SLICE'] = str(Core.veclink_slice)
            if Core.headless:
                env['VT_NOLINES'] = '1'
        if speech == 'imager':
            env['VT_IMAGER'] = imager_disc(rom)                     # (the 3D Imager's goggles on port 2, imager.c)
        elif speech == 'lightpen':
            env['VT_LIGHTPEN'] = '1'                                # (the light pen on port 2: the mouse, imager.c)
        if sp_rom():                                                # (the speech ROM loaded whenever it is there: a module
            env['VT_VECVOICE'] = sp_rom()                           #  can be plugged in while the game runs - port2_live)
            env['VT_SPEECHOUT'] = '1'                               # (its sound on a channel of its own)
            self.sp_loaded = True
            if speech in ('vecvoice', 'vecvox'):
                env['VT_SPEECHDEV'] = speech                        # (a speech accessory on port 2 now)
        # no input recording, no log: the core records to NUL, its messages are discarded
        env.update(V4E_ENV.get(rom, {}))                           # (a .v4e cartridge's save chip)
        if Core.force_seed is not None:                             # (online: no save of this player's own - the host's, or none)
            env.pop('VT_DS2431', None)
            import tempfile, netplay
            env.update(netplay.save_env(Core.net_save, rom, tempfile.gettempdir()))
        if 'VT_DS2431' not in env and Core.force_seed is None and last_human_rom(rom):   # (Last Human's save chip: its
            env['VT_DS2431'] = rom + '.ds2431'                     #  calibration and high scores; not online - both start alike)
        # a UVMC2 game: its SD card is the folder sd_dir, as a FAT32 image (fatimg.py), copied back at the end
        # a UVMC2 game: its core 0 on a host thread of its own when that pays (the core decides: both cores busy);
        # only with 4 or more processors (the window and the sound need one too)
        if usb and rom.lower().endswith(('.um2', '.img', '.pit')):
            env['VT_USBHID'] = '1'                                  # (the PC's keyboard and mouse on its USB port: UVMC2, PiTrex)
        if rom.lower().endswith('.um2') and (os.cpu_count() or 1) >= 4:
            env.setdefault('VT_THREADS', '1')
        net = Core.net_card is not None
        if net:                                                     # online: both sides must run the same, to the bit -
            env['VT_THREADS'] = '0'                                 # the UVMC2's two cores in step on one thread,
            if not Core.net_jitfast:                                # the PiTrex JIT exactly as the interpreter (any two PCs)
                env['VT_JIT'] = 'exact'                             #  - or, both the same processor type: at full speed, its
                                                                    #  blocks the same on both (half the speed when exact)
            env.pop('VT_USBHID', None)                              # (no PC keyboard / mouse: not shared)
        mode = Core.net_uvm2 if net else Core.uvm2_mode            # (online: the mode both players agreed on - the
        if rom.lower().endswith('.um2') and mode == 'fast':        #  slower PC's; one thread there, as always online)
            env['VT_UVM2_FAST'] = '1'                               # (Fast: core 1's list replay done natively, rp2350.c)
        if rom.lower().endswith('.um2') and mode == 'dev':
            env['VT_UVM2_DEV'] = '1'                                # (Dev: fast + an ideal beam, clean lines, vecx.c)
        self.sd = None
        if (px_dir and rom.lower().endswith(('.img', '.pit'))) or (sd_dir and rom.lower().endswith('.um2')):
            try:
                os.makedirs(CACHE_DIR, exist_ok=True)
                if not os.path.exists(os.path.join(CACHE_DIR, 'README.txt')):
                    with open(os.path.join(CACHE_DIR, 'README.txt'), 'w', encoding='utf8') as f:
                        f.write(CACHE_README)
            except OSError:
                pass
        if net and rom.lower().endswith(('.um2', '.img', '.pit')):  # online: the card both have, nothing written back
            folder, only = Core.net_card
            img = os.path.join(CACHE_DIR, 'online_sd_%d.img' % os.getpid())   # (two emulators on one PC: a card each)
            for old in [os.path.join(CACHE_DIR, x) for x in (os.listdir(CACHE_DIR) if os.path.isdir(CACHE_DIR) else []) if x.startswith('online_sd_')]:
                try:                                                # (left by a game that did not end cleanly)
                    if time.time() - os.path.getmtime(old) > 12 * 3600:
                        os.remove(old)
                except OSError:
                    pass
            self.net_img = img                                      # (removed when the game ends: close)
            try:                                                    # (a UVMC2 game: its own file at the card's top, as on a
                um = rom.lower().endswith('.um2')                   #  real cartridge - both sides alike)
                fatimg.build(folder, img, only=only, fixed_time=netplay_card_time(), extra={os.path.basename(rom): rom} if um else None)
                env['VT_UVM2_SD' if um else 'VT_PITREX_SD'] = img
            except (OSError, ValueError):
                pass
            px_dir = sd_dir = None
        if px_dir and rom.lower().endswith(('.img', '.pit')):       # a PiTrex program: its SD card is the folder px_dir
            px_cal_force(px_dir)                                    # (this version's calibration on the card, once)
            sd_dir = None
            img = os.path.join(CACHE_DIR, 'pitrex_sd.img')
            try:
                fatimg.build(px_dir, img)
                env['VT_PITREX_SD'] = img
                self.sd = (img, px_dir)
            except (OSError, ValueError):
                pass
        if sd_dir and rom.lower().endswith('.um2'):
            uvm2_cfg_force(sd_dir)                                  # (a card chosen since the start: the calibration, once)
            img = os.path.join(CACHE_DIR, 'uvmc2_sd.img')
            try:                                                    # (the game's own file at the card's top, as on a real
                fatimg.build(sd_dir, img, extra={os.path.basename(rom): rom})   #  cartridge: Tensor Valley reads its own)
                env['VT_UVM2_SD'] = img
                self.sd = (img, sd_dir)
            except (OSError, ValueError):
                pass
        self.rom = rom
        self.p = subprocess.Popen([CORE, BIOS, rom, '--live', NUL], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, env=env, bufsize=0,
                                  creationflags=0x08000000 if IS_WIN else 0)            # CREATE_NO_WINDOW
        if IS_WIN:                                              # (not slowed down as background work: Windows 11 EcoQoS)
            perfcheck.no_throttle(getattr(self.p, '_handle', None))
        self.jit_blocked = None                                 # ('PiTrex' / 'UVMC2': its JIT got no executable memory)
        # the core's messages: a UVMC2 cartridge's problem ("UVMC2: ...") for the window; all of them in
        # cache/core_log.txt (new at every start, at most 4000 lines: what to send when something is wrong)
        self.msgs = []
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            log = open(os.path.join(CACHE_DIR, 'core_log.txt'), 'w', encoding='utf-8', errors='replace')
            log.write('%s  %s  %s\n' % (datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), os.path.basename(rom), platform.platform()))
            log.flush()                                         # (in the file at once: a debug report reads it)
        except OSError:
            log = None
        self.threads = 1                                        # (a UVMC2: host threads in use, from the core)
        self.ra_ok = None                                       # (run-ahead: True / False once the core said, see Runner)
        self.sig = None                                         # (the last frame's picture, as a checksum)
        def drain(f=self.p.stderr, out=self.msgs, log=log):
            n = 0
            try:
                for ln in iter(f.readline, b''):
                    t = ln.decode('utf-8', 'replace').strip()
                    if log and n < 4000:
                        n += 1
                        try: log.write(t + '\n'); log.flush()
                        except (OSError, ValueError): pass
                    if t.startswith(('PITREX: no JIT', 'UVMC2: no JIT')):
                        self.jit_blocked = 'PiTrex' if t.startswith('PITREX') else 'UVMC2'
                    if t.startswith('PITREX: no JIT') and len(out) < 20:     # (the Pi's code interpreted: ~3x slower)
                        out.append("the PiTrex runs without its JIT on this PC (Windows did not give it executable "
                                   "memory - a security tool or Exploit protection?): slower")
                    elif t.startswith('UVMC2: no JIT') and len(out) < 20:      # (the UVMC2's code interpreted: slower)
                        out.append("the UVMC2 runs without its JIT on this PC (Windows did not give it executable "
                                   "memory - a security tool or Exploit protection?): slower")
                    elif t.startswith('UVMC2: JIT'):                    # (information only: in the log)
                        pass
                    elif (t.startswith('UVMC2:') or t.startswith('PITREX: the program stopped')) and len(out) < 20:
                        out.append(t.split(':', 1)[1].strip())          # (a PiTrex's own text, its UART, is not shown)
                    elif t.startswith('STAT: runahead '):              # (run-ahead: 'ready' or 'unsupported' - live.c)
                        self.ra_ok = t.split()[2].startswith('ready')   # ('ready, N bytes a save': the comma)
                        if os.environ.get('VX_STATLOG'): print('CORE', t, flush=True)
                    elif t.startswith('STAT: threads '):               # (the core: its UVMC2 runs on 1 or 2 host threads)
                        try: self.threads = int(t.split()[2])
                        except (ValueError, IndexError): pass
            except (OSError, ValueError):
                pass
        threading.Thread(target=drain, daemon=True).start()
    ft_hi = 0; ft_last = 0; frame_t0 = 0
    def _read(self, n):
        b = bytearray()
        while len(b) < n:
            c = self.p.stdout.read(n - len(b))
            if not c:
                raise EOFError('the emulator core stopped (is %s a Vectrex ROM?)' % os.path.basename(self.rom))
            b += c
        return bytes(b)
    gap = None
    def set_gap(self, cycles):
        """Tube > Line gaps: the stop delay goes to the core with the next frame"""
        self.set_analog(0, cycles)
    def set_analog(self, i, v):
        """a Vectrex unit setting (vt_set_analog: 0 stop delay, 1 zero hold, 2 zero calibration, 3 / 4 drift
        X / Y, 5 Y hold settling, 6 beam off delay, 7 zero offset, 28 / 29 rate up / down, right / left): to the core
        with the next frames, one a frame"""
        q = getattr(self, 'analog_q', None)
        if q is None:
            q = self.analog_q = {}
        q[i] = v
    # a UVMC2's USB keyboard and mouse (usbhost.c): the PC's, as HID reports - set from the window's thread
    usb_keys = None                                     # (modifiers, up to 3 key codes) when changed
    usb_mouse = None                                    # [buttons, dx, dy, wheel] summed since the last frame
    def usb_key_report(self, mods, keys):
        self.usb_keys = bytes([mods & 255] + [k & 255 for k in (list(keys) + [0, 0, 0])[:3]])
    def usb_mouse_move(self, buttons, dx=0, dy=0, wheel=0):
        m = self.usb_mouse or [buttons, 0, 0, 0]
        m[0] = buttons; m[1] += dx; m[2] += dy; m[3] += wheel
        self.usb_mouse = m
    def frame(self, jx, jy, btn, flags, p2=None):
        self.frame_send(jx, jy, btn, flags, p2)
        return self.frame_recv()
    def frame_send(self, jx, jy, btn, flags, p2=None):
        """the frame's command only (online VecLink: both consoles of the PC run their slice at once, then frame_recv)"""
        """one game frame: player 1's stick and buttons, the flags, player 2's (the 2nd port: flags bit 6),
        and settings that changed (flags bit 5: a count, then each an id byte and 4 bytes - a float for the
        Vectrex unit, or a UVMC2 USB keyboard / mouse report)"""
        items = []
        q, self.analog_q = getattr(self, 'analog_q', None), {}
        for i, v in (q or {}).items():
            items.append(bytes([i]) + struct.pack('<f', float(v)))
        k, self.usb_keys = self.usb_keys, None
        if k is not None:
            items.append(bytes([0x80]) + k)
        m, self.usb_mouse = self.usb_mouse, None
        if m is not None:
            c = lambda v: max(-127, min(127, int(v))) & 255
            items.append(bytes([0x81, m[0] & 255, c(m[1]), c(m[2]), c(m[3])]))
            rest = [m[0], m[1] - max(-127, min(127, int(m[1]))), m[2] - max(-127, min(127, int(m[2]))), 0]
            if rest[1] or rest[2]:                      # (a fast flick: the rest next frame)
                self.usb_mouse_move(*rest)
        extra = b''
        if items:
            flags |= 0x20; extra = bytes([len(items)]) + b''.join(items)
        if p2:
            self.p.stdin.write(bytes([jx + 128, jy + 128, btn, flags | 0x40, p2[0] + 128, p2[1] + 128, p2[2]]) + extra)
        else:
            self.p.stdin.write(bytes([jx + 128, jy + 128, btn, flags]) + extra)
    def stream_frame(self, payload):
        """line streaming, player 2: the host's frame (packed by its core) shown - this core runs no game (live.c 0x90)"""
        self.p.stdin.write(bytes([0, 0, 0, 0x90]) + struct.pack('<I', len(payload)) + payload)
        return self.frame_recv()
    def frame_recv(self):
        tw = time.perf_counter()
        h = self._read(14)
        self.wait_s = time.perf_counter() - tw                  # (the core emulating the frame: its own process)
        if h[:2] not in (b'VF', b'VC'):
            raise IOError('bad frame header %r' % h)
        col = h[1:2] == b'C'                                    # ('VC': the 3D Imager - each line's colour follows the lines)
        n, ns, ft, self.state_sum = struct.unpack('<HHII', h[2:])     # (+ the state's checksum: online play compares it)
        if ft < self.ft_last: self.ft_hi += 1 << 32                   # (32-bit cycle counter wraps)
        self.ft_last = ft; self.frame_t0 = self.ft_hi + ft
        two = ns & 0x8000                              # (bit 15: two channels - the console, the speech module)
        self.piece_cut = (ns >> 13) & 3; ns &= 0x1fff  # (bits 13-14: how the piece ended - vtest.c vt_piece_cut; see the frame queue)
        body = self._read(n * 13 + (n + 2 if col else 0) + ns * (4 if two else 2))   # 16-bit samples
        if col:                                                 # (the colours and the disc's speed out of the way: the rest as always)
            cols = body[n * 13:n * 14]
            self.imager_speed = struct.unpack_from('<H', body, n * 14)[0] / 100.0
            body = body[:n * 13] + body[n * 14 + 2:]
        if n:
            self.lines_t = time.perf_counter()                  # (the last frame with something drawn: the spin-up note)
        if _np is not None:                                     # (numpy: the records in one go, the same tuples)
            self.arr = _np.frombuffer(body, dtype=LINE_DT, count=n).astype(LINE_DTS)
            for f in ('x0', 'y0', 'x1', 'y1'):                  # (sent + LIVE_OFS: the beam may go past the canvas, live.c)
                self.arr[f] -= LIVE_OFS
            xf = self.picture
            if xf is not None and n:                            # (the picture's pots and the yoke: after the integrators,
                for a, b in (('x0', 'y0'), ('x1', 'y1')):       #  before the tube's own shape - see unit_picture)
                    px, py = picture_apply(xf, self.arr[a].astype(_np.float64), self.arr[b].astype(_np.float64))
                    self.arr[a] = _np.rint(px); self.arr[b] = _np.rint(py)
            lines = Lines.lazy(self.arr)                        # (the tuples only if something asks for them)
            A = _np.empty((n, 8 if col else 7), dtype=_np.float64)
            for i, f in enumerate(('x0', 'y0', 'x1', 'y1', 'c', 'e', 't')):
                A[:, i] = self.arr[f]
            if col:                                             # (an 8th column: the 3D Imager's filter, vecrender IMAGER_RGB)
                A[:, 7] = _np.frombuffer(cols, dtype=_np.uint8)
            lines.np = A
        else:
            self.arr = None
            lines = [(lambda r: (r[0] - LIVE_OFS, r[1] - LIVE_OFS, r[2] - LIVE_OFS, r[3] - LIVE_OFS) + r[4:])(
                     struct.unpack_from('<HHHHBHH', body, i * 13)) for i in range(n)]  # + energy, start cycle
            if self.picture is not None:                        # (the picture's pots, as above)
                def _p(r, xf=self.picture):
                    x0, y0 = picture_apply(xf, r[0], r[1]); x1, y1 = picture_apply(xf, r[2], r[3])
                    return (int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))) + tuple(r[4:])
                lines = [_p(r) for r in lines]
        self.sig = hash(body[:n * 13])                          # (the picture: a new one, or the last drawn again)
        if getattr(self, 'st_on', False):                       # (line streaming, the host: its packed frame follows)
            vs = self._read(6)
            self.st_payload = self._read(struct.unpack_from('<I', vs, 2)[0]) if vs[:2] == b'VS' else None
        if not two:
            return lines, body[n * 13:], None
        from array import array
        a = array('h'); a.frombytes(body[n * 13:])
        return lines, a[0::2].tobytes(), a[1::2].tobytes()
    def close(self):
        try:
            self.p.stdin.write(bytes([128, 128, 0, 0x80])); self.p.stdin.close()
        except OSError:
            pass
        try:
            self.p.wait(timeout=10)
            if self.sd:                                         # (what the game wrote on its card: into the folder)
                fatimg.sync_back(*self.sd)
        except subprocess.TimeoutExpired:
            self.p.kill()
            try:
                self.p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
        if getattr(self, 'net_img', None):                      # (the online card: only for that game, ~300 MB)
            try:
                os.remove(self.net_img)
            except OSError:
                pass
        return ''

# ------------------------------------------------------------------ the game loop (worker thread)
TEST_LOG = bool(os.environ.get('VECTREX_LOG_SPEED'))                  # (test: print the speed meter)
TEST_LOAD = float(os.environ.get('VECTREX_TEST_LOAD', 0)) / 1000.0   # (test: extra ms per frame)
PAUSE_HZ = 60.0                  # paused: the still picture is redrawn this often (a covered window is painted again, the knob turns smoothly)

class Runner(threading.Thread):
    beam_of = None                                      # (the app: is Tube > Beam trace on)
    ra_of = None                                        # (the app: is Display > Run-ahead on)
    ff_of = None                                        # (the app: fast forward now - Space held, see FAST_FORWARD)
    def __init__(self, core, inp, audio, inf):
        super().__init__(daemon=True)
        self.core, self.inp, self.audio = core, inp, audio
        self.inf = inf; self.paused = False; self.stop = False; self.demo = False
        self.core2 = None                                       # (online VecLink: the other console, run here unseen)
        self.vl_role = 'host'                                   # (which of the two this PC shows: host A, joiner B)
        self.other_in = (0, 0, 0, 0)
        self.ports = None                                       # (online: which port each player's controller is in -
        self.port_req = 0                                       #  {'host': 1|2|0, 'join': ...}; a 'take port' asked here
        self.port_events = collections.deque()                  #  (0x10 / 0x20), and the takes seen, for the chat)
        self.slow = 0
        self.cpu_ms = None                              # (the Python work per game frame, its core's wait not counted)
        self.emu_share = None                           # (the share of a game frame's length this thread and the core take)
        self.latest = None; self.frames = 0; self.error = None
        self.pend = None; self.pend_open = False; self.dframes = 0   # (screen frames: see the queue)
        self.gframes = 0                                # (frames with a new picture: the game's own frame rate)
        self.queue = collections.deque(maxlen=16)
        self.emu_time = 0.0; self.emu_mark = None   # (lines, real start time, start cycle) per frame
        self.crt = CrtSound()
        self.lock = threading.Lock()
        self.flags = 0                      # one-shot: 4 = RESET button, 8 = power on
        self.power = True
        self.net = None                     # online play (netplay.py): the other player's input each frame
        self.net_lost = False
        self.ports_at = {}                  # (rollback: the ports as they were before each frame)
    def demo_input(self):
        import random
        f = self.frames
        if os.environ.get('ARENA_DEMO_IDLE'): return 0, 0, 0    # (screenshots: stay on the title)
        gseq = os.environ.get('VECTREX_DEMO_GUN')              # (tests: the lightgun 'frame:mode,x,y;...' - mode 0 off, 1 steer,
        if gseq:                                                #  2 place; x, y in the lines' units - from that frame on)
            for item in gseq.split(';'):
                fr, v = item.split(':'); g = tuple(float(x) for x in v.split(','))
                if f >= int(fr): self.gun = g if g[0] else None
        seq = os.environ.get('VECTREX_DEMO_SEQ')               # (tests: 'frame:jx,jy,btn;...' from that frame on)
        if seq:
            cur = (0, 0, 0)
            for item in seq.split(';'):
                fr, v = item.split(':'); jx, jy, b = (int(x) for x in v.split(','))
                if f >= int(fr): cur = (jx, jy, b)
            return cur
        if 680 <= f < 684: return 0, 0, 8
        if f < 900: return 0, 0, 0
        if f % 25 == 0:
            self.d = (random.randint(-127, 127), random.randint(-127, 127), random.choice(DIR_MASK))
        return getattr(self, 'd', (0, 0, 0))

    def rb_replay(self):
        """rollback: a guess was wrong - that frame's state back in the core (live.c 0x7D, with the next frame sent), the
        frames since run again with the inputs now (0x7B: unseen, unheard)"""
        import netplay
        g, end = self.net.rb_begin()
        if g in self.ports_at:
            self.ports = dict(self.ports_at[g]) if self.ports_at[g] is not None else None
        self.core.set_analog(0x7D, float(g % netplay.RB_SLOTS))
        while self.net.f < end:
            fno = self.net.f
            r = self.net.rb_next()
            if r is None:                                       # (a game switch's frame: the normal frames take it)
                break
            (a, b), pred, sure = r
            self.ports_at[fno] = dict(self.ports) if self.ports else None
            (jx, jy, btn), p2 = self.port_inputs(a, b)
            if pred:
                self.core.set_analog(0x7C, float(fno % netplay.RB_SLOTS))
            self.core.set_analog(0x7B, 1.0)
            self.core.frame(jx, jy, btn, (1 if self.inf else 0) | ((a[3] | b[3]) & 4), p2)
            self.net.mark_rb(fno, getattr(self.core, 'state_sum', 0), sure)
    def port_inputs(self, a, b):
        """online: the controller in each port this frame from the two players' inputs (a: the host's, b: the joiner's).
        A player's 'take port' (flags 0x10 / 0x20, sent with the input: on the same frame on both sides) puts their
        controller in that port and the other's to the other port (one player a port: a stick at rest still drifts a little);
        a port nobody holds: at rest"""
        if self.ports is None:
            self.ports = {'host': 1, 'join': 2}
        for who, other, inp in (('host', 'join', a), ('join', 'host', b)):
            k = 1 if inp[3] & 0x10 else 2 if inp[3] & 0x20 else 0
            if k:
                self.ports[who] = k
                if self.ports[other] == k:              # (the other player had it: pushed to the other port - all platforms alike)
                    self.ports[other] = 3 - k
                self.port_events.append((who, k))
        out = []
        for k in (1, 2):
            jx = jy = btn = 0
            for who, inp in (('host', a), ('join', b)):
                if self.ports[who] == k:
                    jx += inp[0]; jy += inp[1]; btn |= inp[2]
            out.append((max(-128, min(127, jx)), max(-128, min(127, jy)), btn))
        return out[0], out[1]
    def run(self):
        t_next = time.perf_counter()
        try:
            while not self.stop:
                if not self.power:                      # switched off: the power-off sound, the knob
                    self.audio.play(self.crt.idle(RATE // 50))
                    t_next += 0.02
                    while time.perf_counter() < t_next: time.sleep(0.001)
                    if t_next < time.perf_counter() - 0.1: t_next = time.perf_counter()
                    continue
                if self.paused:
                    if self.net is not None:            # (online: still there for the other side, its packets taken)
                        self.net.idle()
                        if self.net.lost:
                            self.net = None; self.net_lost = True
                    time.sleep(0.02); t_next = time.perf_counter(); continue
                if self.demo:
                    (jx, jy, btn), p2 = self.demo_input(), (0, 0, 0)
                else:
                    (jx, jy, btn), p2 = self.inp.read()                 # (both players)
                g = getattr(self, 'gun', None)          # (the lightgun: the pointer and the mode to the core each frame -
                cs = getattr(self, 'cal_stick', None)   #  core gun.c; never online. Its calibration: the stick held still)
                if cs is not None and self.net is None:
                    jx, jy, g = cs[0], cs[1], None
                if g and self.net is None:
                    self.core.set_analog(31, g[1]); self.core.set_analog(32, g[2]); self.core.set_analog(33, g[0])
                    pf = g[3] if len(g) > 3 else None   # (a position game's profile: sent when it changes)
                    if pf != getattr(self.core, 'gun_pf', None):
                        self.core.set_analog(34, 1.0 if pf else 0.0)
                        for i, v in enumerate(pf or ()):
                            self.core.set_analog(35 + i, v)
                        self.core.gun_pf = pf
                    self.gun_sent = True
                elif getattr(self, 'gun_sent', False):
                    self.core.set_analog(33, 0.0); self.gun_sent = False
                fl, self.flags = self.flags, getattr(self, 'then_flags', 0)
                self.then_flags = 0                     # (a flag for the frame after: App.restart's RESET)
                st_guest = False
                if self.net is not None and getattr(self.net, 'stream', False):   # (line streaming: a card game)
                    req, self.port_req = self.port_req, 0
                    if self.net.lost:
                        self.net = None; self.net_lost = True
                    elif self.net.role == 'host':       # (the host plays: player 2's controller with its own)
                        if not getattr(self.core, 'st_on', False):
                            self.core.set_analog(0x7A, 1.0); self.core.st_on = True
                        mine_, theirs_ = (jx, jy, btn, (fl & 4) | req), self.net.st_input()
                        (jx, jy, btn), p2 = self.port_inputs(mine_, theirs_)
                        fl = (fl & ~4) | ((mine_[3] | theirs_[3]) & 4)   # (a RESET from either player)
                    else:                               # (player 2: its controller to the host, the host's frame shown)
                        self.net.st_send_input(jx, jy, btn, (fl & 4) | req)
                        st_guest = True
                elif self.net is not None:                # online: both players' input for this frame (the RESET button
                    req, self.port_req = self.port_req, 0              #  too: it reaches both machines on one frame;
                    rg, self.rg_flag = getattr(self, 'rg_flag', 0), 0              #  another game: the host's flag 8)
                    rb_pred = rb_sure = False; rb_f = -1
                    if getattr(self.net, 'rb', False):     # (rollback - 6809 games, a core with saved frames: netplay.py)
                        import netplay as _np_
                        if not getattr(self, 'rb_probe', False):           # (the core asked once whether it can: its
                            self.rb_probe = True; self.core.set_analog(0x7C, float(_np_.RB_SLOTS - 1))   #  STAT line)
                        self.net.rb_ok = getattr(self.core, 'ra_ok', None) is True
                        if self.net.rb_from is not None:
                            self.rb_replay()
                        got = self.net.exchange_rb((jx, jy, btn, (fl & 4) | req | rg))
                        if got == 'wait':                  # (not yet: a moment, then again - nothing lost, the buttons kept)
                            time.sleep(0.002); t_next = time.perf_counter(); continue
                        if got is not None:
                            got, rb_pred, rb_sure = got; rb_f = self.net.f - 1
                            self.ports_at[rb_f] = dict(self.ports) if self.ports else None
                            for old in [k for k in self.ports_at if k < rb_f - 64]: del self.ports_at[old]
                            if rb_pred:                        # (on a guess: this frame's state kept first)
                                self.core.set_analog(0x7C, float(rb_f % _np_.RB_SLOTS))
                    else:
                        got = self.pending_got if getattr(self, 'pending_got', None) is not None else self.net.exchange((jx, jy, btn, (fl & 4) | req | rg))
                    self.pending_got = None
                    if got is not None and (got[0][3] & 8) and getattr(self, 'rg_due', None) is not None and not getattr(self, 'rg_switched', False):
                        self.rg_switched = True; self.rg_got = got; self.stop = True; break   # (both: the next game before this frame)
                    if got is None:
                        self.net = None; self.net_lost = True
                    else:
                        a, b = got
                        if self.core2 is not None:      # (online VecLink: a console each - its player's controls in
                            own, other = (a, b) if self.vl_role == 'host' else (b, a)   #  port 1, port 2 is the cable;
                            (jx, jy, btn), p2 = own[:3], None                            #  each player's RESET their own)
                            fl = (fl & ~4) | (own[3] & 4)
                            self.other_in = tuple(other[:3]) + ((other[3] & 4),)
                        else:
                            (jx, jy, btn), p2 = self.port_inputs(a, b)
                            fl = (fl & ~4) | ((a[3] | b[3]) & 4)
                hide = False
                if fl & 8:                              # power on: the click now, the picture a frame later
                    self.audio.flush(); hide = True
                # the speed meter: real and emulated time, both at this frame's start (marking after
                # it counted its whole length at its first moment: a frame rate change read as 99 %)
                self.emu_mark = (time.perf_counter(), self.emu_time)
                bt = bool(self.beam_of()) if self.beam_of else False     # (Tube > Beam trace: the core's mode, see
                if bt != getattr(self.core, 'beam_sent', None):          #  vecx.c bp_step - sent again to a new core)
                    self.core.set_analog(11, 1.0 if bt else 0.0); self.core.beam_sent = bt
                ra = bool(self.ra_of()) if self.ra_of else False         # (Run-ahead: the core runs one frame ahead and
                ra = ra and self.net is None                             #  shows that, live.c; never online - both
                if ra != getattr(self.core, 'ra_sent', False):           #  machines run exactly the same frames)
                    self.core.set_analog(0x7E, 1.0 if ra else 0.0); self.core.ra_sent = ra
                ff = bool(self.ff_of()) if self.ff_of else False         # (fast forward: Space held - never online or
                ff = ff and self.net is None and self.core2 is None and not fl & 8   #  linked: both run in step)
                if ff != getattr(self, 'ff_was', False):
                    self.ff_was = ff
                    if ff: self.audio.flush()           # (its sound: none, the queue emptied at once)
                t_cpu = time.perf_counter()
                feed = None
                if fl & 8 and fl & 16:                  # (power on, the intro skipped: the core runs ~0.8 s for this
                    done = threading.Event()             #  frame - the switch's click and the knob's scratch play on
                    def fill(done=done):                 #  meanwhile, kept ~40 ms ahead)
                        while not done.is_set():
                            if self.audio.queued_samples() < RATE * 0.04:
                                self.audio.play(self.crt.idle(RATE // 100))
                            time.sleep(0.004)
                    feed = threading.Thread(target=fill, daemon=True); feed.start()
                st_payload = None
                if st_guest:
                    st_payload = self.net.st_take(False)
                    if st_payload is None:              # (none came yet: the picture stands a moment)
                        time.sleep(0.002); t_next = time.perf_counter(); continue
                try:
                    c2 = self.core2
                    if c2 is not None:                  # (online VecLink: the other console's slice, at the same time)
                        o = self.other_in
                        c2.frame_send(o[0], o[1], o[2], (fl & ~4) | o[3])
                    if st_payload is not None:
                        lines, pcm, speech = self.core.stream_frame(st_payload)
                    else:
                        lines, pcm, speech = self.core.frame(jx, jy, btn, (1 if self.inf else 0) | fl, p2)
                    sync = getattr(self.core, 'state_sum', 0)
                    if self.net is not None and getattr(self.net, 'stream', False):   # (streamed: no sync check - one game)
                        if self.net.role == 'host' and getattr(self.core, 'st_payload', None):
                            self.net.stream_send(self.core.st_payload)
                        sync = None
                    if c2 is not None:
                        c2.frame_recv()                 # (its picture and sound: nobody's - VT_NOLINES, dropped)
                        s2 = getattr(c2, 'state_sum', 0) & 0xffffffff
                        a_sum, b_sum = (sync, s2) if self.vl_role == 'host' else (s2, sync)   # (the same order on both PCs)
                        sync = (a_sum ^ ((b_sum << 7 | b_sum >> 25) & 0xffffffff)) & 0xffffffff
                    if self.net is not None and sync is not None:   # (online: the sync check - this frame's state against the other's)
                        if getattr(self.net, 'rb', False) and rb_f >= 0:
                            self.net.mark_rb(rb_f, sync, rb_sure)   # (rollback: only frames both are sure of)
                        else:
                            self.net.mark(self.net.f - 1, sync)
                finally:
                    if feed:
                        done.set(); feed.join()
                if TEST_LOAD: time.sleep(TEST_LOAD)                     # (test: a host too slow)
                self.frames += 1
                sig = getattr(self.core, 'sig', None)               # (the game's own frame rate: pictures that changed)
                if sig != getattr(self, 'last_sig', None):
                    self.gframes += 1; self.last_sig = sig
                if self.frames == 1:
                    self.t_first = time.perf_counter()
                with self.lock:
                    self.latest = [] if hide else lines
                    self.latest_t0 = self.core.frame_t0                # the frame's start (cycles)
                    self.latest_len = max(len(pcm) // 2, 1) / RATE     # this frame's emulated length
                    # a screen frame per refresh period: a game that calls Wait_Recal twice in one (Mine
                    # Storm does) would split it into a short and a long piece - pieces shorter than
                    # 15 ms join the next one (its line times shifted to the first piece's start). And a
                    # piece the budget cut while the game ends its own frames (cut 2, vtest.c vt_piece_cut)
                    # joins the rest of that frame - the next piece, if that one ends where the game ends
                    # its frame (cut 0), else it stands alone: the Test Cartridge Rev. 4's screen 1 (42000-
                    # cycle frames by timer 2, cut at 33000) had its 6 ms rest joined to the next frame's
                    # start - the cut moved through the picture, a line twice in one frame and gone from the
                    # next (libretro_vx.c frame_push: the same rule)
                    t0 = self.core.frame_t0
                    cut = getattr(self.core, 'piece_cut', 0)
                    def flush():
                        if ff and self.frames % FAST_FORWARD:           # (fast forward: every 4th frame shown - 4 in
                            self.pend = None                            #  the phosphor at once lit it 4 times as much)
                        else:
                            self.queue.append(tuple(self.pend)); self.pend = None   # (t_next: its start)
                            self.dframes += 1
                    if self.pend is not None and self.pend_open and cut:
                        flush()                                         # (not the rest of its frame: alone)
                    if self.pend is None:
                        rec = getattr(self.latest, '_rec', None)   # (not turned into tuples yet: shares the records)
                        cp = Lines.lazy(rec) if rec is not None else Lines(self.latest); cp.np = getattr(self.latest, 'np', None)
                        self.pend = [cp, t_next, t0, self.latest_len]
                    else:
                        sh = (t0 - self.pend[2]) % (1 << 32)
                        pa, pb = getattr(self.pend[0], 'np', None), getattr(self.latest, 'np', None)
                        self.pend[0] = Lines(list(self.pend[0]) + [ln[:6] + (ln[6] + sh,) if len(ln) > 6 else ln for ln in self.latest])
                        if (pa is not None and pb is not None and pa.shape[1] == pb.shape[1]
                                and len(pa) + len(pb) == len(self.pend[0])):   # (the arrays joined too: the 3D Imager's colours)
                            pb = pb.copy(); pb[:, 6] += sh
                            self.pend[0].np = _np.concatenate([pa, pb])
                        self.pend[3] += self.latest_len
                    self.pend_open = cut == 2
                    if self.pend[3] >= 0.015 and not self.pend_open:
                        flush()
                snd = self.crt.process(pcm, lines, speech, getattr(self.core, 'arr', None))
                if not ff:
                    self.audio.play(snd)
                ms = 1000.0 * (time.perf_counter() - t_cpu - getattr(self.core, 'wait_s', 0.0))   # (this thread's own
                self.cpu_ms = ms if self.cpu_ms is None else 0.9 * self.cpu_ms + 0.1 * ms            #  work for a frame)
                sh = (time.perf_counter() - t_cpu) / (max(len(pcm) // 2, 1) / RATE)       # (the OSD's CPU meter: the share of
                if self.frames > 10 and sh < 3.0:                                             #  the frame's time used - not the
                    self.emu_share = sh if self.emu_share is None else 0.9 * self.emu_share + 0.1 * sh   # first frames (the core
                                                                #  starting, the BIOS, a UVMC2's SD card: 999 %), nor a single
                                                                #  stall; a PC that can not keep up stays above 1 every frame)
                self.emu_time += max(len(pcm) // 2, 1) / RATE           # (the speed meter, see emu_mark)
                # pace by emulated time (this frame's samples = its length in CPU cycles): real time
                # is the clock; the sound queue (40 ms head start) only caps runaway buffering
                t_next += max(len(pcm) // 2, 1) / RATE / (FAST_FORWARD if ff else 1)
                if self.net is not None:                # (online: the PC ahead of the other slows a little - no waits)
                    t_next += self.net.pace_s()
                now = time.perf_counter()
                if now - t_next > 0.03:
                    self.slow += 1
                if t_next < now - 0.1:
                    t_next = now
                while True:
                    now = time.perf_counter()
                    q = self.audio.queued_samples() / RATE if self.audio.ok else 0
                    if now >= t_next - 0.002 and q < 0.15:
                        break
                    time.sleep(0.001)
        except Exception as e:      # noqa: the window reports it
            self.error = str(e)
            p = getattr(self.core, 'p', None)                   # (the core gone: say so, with its exit code - a pipe
            rc = None                                           #  error alone, "[Errno 22] Invalid argument", told nothing)
            for _ in range(20):
                rc = p.poll() if p is not None else None
                if rc is not None: break
                time.sleep(0.05)
            if rc is not None:
                self.error = 'the emulation core stopped (exit code %d, 0x%08X) - details in cache/core_log.txt' % (rc, rc & 0xffffffff)
                try:
                    with open(os.path.join(CACHE_DIR, 'core_log.txt'), 'a', encoding='utf-8') as f:
                        f.write('%s  the core stopped: exit code %d (0x%08X), frame %d; the window: %s\n' % (
                            datetime.datetime.now().strftime('%H:%M:%S'), rc, rc & 0xffffffff, self.frames, e))
                except OSError:
                    pass

# ------------------------------------------------------------------ window
class App:
    def __init__(self, args):
        self.args = args
        if not args.rom and not args.demo:                      # no ROM given: the one used last, if it is
            try:                                                #  still there (else no cartridge: Mine Storm)
                last = json.load(open(SETTINGS_F)).get('last_rom')
                if last and os.path.isfile(last):
                    args.rom = last
            except Exception:   # noqa
                pass
        if args.rom:
            args.rom = os.path.abspath(args.rom)
        if args.rom and args.rom.lower().endswith('.uvp'):     # (a package: installed on the card, its game runs)
            try:
                args.rom = uvp_rom(args.rom)
            except (ValueError, OSError) as e:
                self.v4e_err = '%s:\n%s' % (os.path.basename(args.rom), e)
                args.rom = None
        try:
            rom, self.rom_name = self.cartridge(args.rom)
        except (ValueError, OSError) as e:                     # (a .v4e that cannot run here: Mine Storm)
            self.v4e_err = '%s:\n%s' % (os.path.basename(args.rom), e)
            args.rom = None
            rom, self.rom_name = self.cartridge(None)
        try:                                                    # (the controls: the settings)
            c0 = json.load(open(SETTINGS_F))
        except Exception:   # noqa
            c0 = {}
        ctl = c0.get('controls')
        self.cart_hw = {True: 'auto', False: 'off'}.get(c0.get('cart_hw', 'auto'), c0.get('cart_hw'))   # (older confs: on / off)
        if self.cart_hw not in CART_HW:
            self.cart_hw = 'auto'
        self.show_um2 = bool(c0.get('show_um2', True))          # Add-ons: UVMC2 games (.um2) in the ROM list
        self.start_on = bool(c0.get('start_on', False))         # starts switched off: turn the knob, as on a Vectrex
        self.pad_shortcuts = bool(c0.get('pad_shortcuts', c0.get('pad_browser', True)))   # stick + all four buttons held 1 s
        self.mouse_stick = bool(c0.get('mouse_stick', False))   # Vectrex > Mouse / touchpad steers player 1
        self.gun_on = bool(os.environ.get('VECTREX_GUN_ON'))    # the lightgun (G): the mouse aims the game's own sight - gun.c
                                                                # (off at the start; VECTREX_GUN_ON=1: on - tests)
        self.gun_style = c0.get('gun_style', 'steer') if c0.get('gun_style') in ('steer', 'place') else 'steer'
        gp = c0.get('gun_profiles', {})                         # (Lightgun calibration: md5 -> centre x y, left right up down, dead zone, speed-up)
        self.gun_profiles = {k: v for k, v in gp.items() if isinstance(v, list) and len(v) == 8}   # (older: made before gun.c showed the
                                                                #  game the whole range - not right; dropped) if isinstance(gp, dict) else {}
        self.smooth = bool(c0.get('smooth_motion', True))    # Smooth motion (on by default, 2026-10-28), see smooth_frame
        self.sm_buf = []
        self.sm_st = type('SmoothState', (), {})()     # (the alternate-halves check's memory)
        self.imager_note = bool(c0.get('imager_note', True))    # the 3D Imager: a note while its disc spins up
        self.imager_eye = c0.get('imager_view', 'centre') if c0.get('imager_view') in ('both', 'left', 'right', 'centre') else 'centre'   # its view: both eyes, one or
        # the centre (the default since 2026-11-27, the owner: "set center view to default on all systems" - a key of its own, so it is everyone's once)
        self.usb_hid = bool(c0.get('usb_hid', True))            # a UVMC2 game: the PC's mouse (and keyboard: Ctrl+K) as its USB devices
        self.uvm2_mode = c0.get('uvm2_mode', 'exact') if c0.get('uvm2_mode') in UVM2_MODES else 'exact'
        Core.uvm2_mode = self.uvm2_mode                         # UVMC2 games: Exact (as the cartridge) or Fast (slower PCs)
        self.usb_typing = False; self.usb_btn = 0; self.usb_last = None; self.usb_down = []
        self.skip_boot = bool(c0.get('skip_boot', False))       # power on straight into the cartridge
        self.run_ahead = bool(c0.get('run_ahead', False))       # Display > Run-ahead: one game frame less input lag (live.c)
        self.p2_auto = bool(c0.get('p2_auto', True))            # port 2: the accessory a game needs, plugged in for it (port2_auto)
        self.inp = Input(ctl)
        self.audio = recorder.AudioTap(Mute(Audio() if IS_WIN else osdep.Audio(RATE)) if getattr(args, 'mute', False) else Audio() if IS_WIN else osdep.Audio(RATE))   # (Record: the sound taken here too)
        self.rec_opts = {k: c0.get(k, v) for k, v in recorder.DEFAULTS.items()}   # (Record: the folder, quality, sizes)
        self.rec = None; self.snap_job = None
        self.speech = c0.get('speech', 'vecvoice' if c0.get('vecvoice') else 'off')   # (port 2: a speech accessory)
        if self.speech not in PORT2 or (self.speech in ('vecvoice', 'vecvox') and not sp_rom()):
            self.speech = 'off'
        if self.p2_auto and self.speech in ('imager', 'lightpen'):   # (auto: the Imager and the pen are plugged in for the
            self.speech = 'off'                                 #  games that need them - never everybody's choice; a
                                                                #  settings file from before 2026-10-27 could hold one)
        self.p2_games = dict(c0.get('p2_games', {}) or {})      # (auto: a hand choice per game - ROM file name -> port 2)
        self.speech_user = self.speech                          # (the player's choice; self.speech: this game's - port2_auto)
        self.speech = self.port2_auto(args.rom)
        self.sd_dir = _card_dir(c0.get('uvm2_sd_dir'), SD_DEFAULT)   # the UVMC2's SD card
        ensure_sd_dir(self.sd_dir)                              # (plug and play: there from the first start)
        for d in {SD_DEFAULT, self.sd_dir}:                     # (this version's calibration on the card, once -
            uvm2_cfg_force(d)                                   #  the default card and the chosen one)
        self.px_dir = _card_dir(c0.get('pitrex_sd_dir'), PX_DEFAULT)   # Add-ons: the PiTrex's SD card
        u = c0.get('unit') if isinstance(c0.get('unit'), dict) else {}
        u = new_defaults(u, (c0.get('defaults') or {}).get('unit'), UNIT_PRESETS['owner'])
        self.unit = dict(UNIT_PRESETS['owner'], **{k: float(v) for k, v in u.items() if k in UNIT_PRESETS['owner']})
        if self.unit.get('lagx') == 6.0 and self.unit.get('lagy') == 6.0:      # (2026-11-22: the measured timing - lag 13.3 in three stages)
            self.unit['lagx'] = self.unit['lagy'] = UNIT_BEAM['lagx']
        if self.unit.get('lagx') == 8.0 and self.unit.get('lagy') == 8.0:      # (the lag's first default, a day: now 6 -
            self.unit['lagx'] = self.unit['lagy'] = UNIT_BEAM['lagx']          #  testcart/gap_test; a value chosen stays)
        if self.unit.get('zerotx') == 12.0 and self.unit.get('zeroty') == 8.0:  # (ZERO's first default, a day: too slow -
            self.unit['zerotx'], self.unit['zeroty'] = UNIT_BEAM['zerotx'], UNIT_BEAM['zeroty']   #  Vectorblade broke)
        self.unit_name = c0.get('unit_name', 'owner') if c0.get('unit_name') in UNIT_NAMES else 'owner'
        self.unit_fix = c0.get('unit_fix', 0)
        if self.unit_fix < 1:                                   # (once, for everybody (v1.5.6): zero offset and X drift take the
            for k in ('zofs', 'drift_x'):                       #  defaults, whatever was set; later changes are the player's own.
                self.unit[k] = UNIT_PRESETS['owner'][k]         #  v1.5.6's 0.13 values go back to 0 through new_defaults above)
            self.unit_fix = 1
        if self.unit_fix < 2:                                   # (once (2026-11-23): Beam switch-off delay's fraction acts in the
            self.unit['beamoff'] = float(int(self.unit.get('beamoff', 0.0)))   #  beam engine again - a saved value keeps the
            self.unit_fix = 2                                   #  picture it gave: its whole cycles)
        if self.unit_fix < 3:                                   # (once (2026-11-23): the integrators' rates up / down, right / left
            for k in UNIT_RATE_OWNER:                           #  are new - a unit saved without them: 0 (even), the owner's
                if k not in u:                                  #  Vectrex its measured values)
                    self.unit[k] = UNIT_PRESETS['owner'][k] if self.unit_name == 'owner' else 0.0
            self.unit_fix = 3
        self.core = Core(rom, args.ideal, self.cart_hw, self.speech, self.sd_dir, self.px_dir, self.unit, self.usb_hid)
        self.imager_centre_to_core()                            # (the 3D Imager's centre view, as chosen)
        self.run = Runner(self.core, self.inp, self.audio, False)
        self.run.beam_of = lambda: getattr(self.ren, 'beam_trace', True) if self.ren else False
        self.run.ra_of = lambda: getattr(self, 'run_ahead', False)
        self.run.ff_of = self.ff_wanted
        self.run.crt.jack = bool(args.rom and args.rom.lower().endswith('.um2'))   # (a UVMC2: its headphone jack)
        self.run.crt.motor = self.speech == 'imager'            # (the 3D Imager: its motor's sound)
        self.root = tk.Tk()
        try: self.root.attributes('-alpha', 0.0)        # (seen from the first picture on: shown at once, finished -
        except tk.TclError: pass                         #  not a black window with a light title bar resizing)
        self.root.after(4000, self.root_visible)        # (no picture by then - OpenGL slow or missing: shown anyway)
        for d in (os.path.join(RES, 'icons'), os.path.join(ROOT, 'icons')):    # (the window's icon: a little Vectrex)
            try:
                self.icon_img = tk.PhotoImage(file=os.path.join(d, 'vectrex_emu.png'))
                self.root.iconphoto(True, self.icon_img)
                break
            except Exception:
                pass
        if getattr(self, 'v4e_err', None):
            self.root.after(800, lambda: self.rom_error(self.v4e_err))
        self.root.configure(bg='black')
        if not IS_WIN:
            osdep.KEYS.attach(self.root)
        if IS_MAC:                                              # (Ctrl+click: the right button, one-button mice)
            self.root.bind_class('all', '<Control-Button-1>', lambda e: e.widget.event_generate('<Button-2>', x=e.x, y=e.y))
        # picture size: as tall as the screen allows (or --height-mm on this monitor); the window
        # size you leave it at is remembered in the settings
        sh = self.root.winfo_screenheight()
        try:                                                    # the screen minus the task bar
            wa = W.RECT(); ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(wa), 0)
            sh = wa.bottom - wa.top
        except Exception:   # noqa
            pass
        ui = self.root.winfo_fpixels('1i') / 96.0               # (Windows display scaling: 1.5 at 150 %)
        # leave room for the title bar, the menu bar, the two OSD rows and the borders (+10 px from the top)
        fit = sh - 10 - int(150 * ui)
        if args.height_mm:
            ppmm = vecrender.pixels_per_mm() or self.root.winfo_fpixels('1i') / 25.4
            self.H0 = int(args.height_mm * ppmm)
        else:
            self.H0 = fit
        try:
            conf0 = json.load(open(SETTINGS_F))
        except Exception:   # noqa
            conf0 = {}
        self.knob_on = conf0.get('knob', True)                # the volume knob + RESET button (K)
        self.cart_on = conf0.get('cart', True)                # the cartridge pictogram: the ROM browser (L)
        self.browser = None
        self.fps_on = conf0.get('fps_counter', True)            # the OSD (Ctrl+F)
        self.on_top = conf0.get('on_top', False)                # View > Always on top (the window above every other one)
        self.quality_base = conf0.get('quality_base', 'ultra')   # (the Quality profile chosen last: Custom's starting point;
        self.quality_opt = dict(conf0.get('quality_opt', {}) or {})   #  'optimized': Optimize's result, quality_opt)
        self.osd_meters = conf0.get('osd_meters', True)         # (the OSD's CPU and GPU meters: how much of each frame is used)
        self.net_server_s = conf0.get('net_server', '')         # (Online settings: the meeting point; '' = netplay.SERVER)
        self.gamer = conf0.get('gamer_name', '')                # (this player's name online: the game room, the chat)
        self.report_email = str(conf0.get('report_email', '') or '')[:120]   # (Debug report: the user's email, optional)
        self.gamer_ok = bool(conf0.get('gamer_ok', False))      # (reserved at the meeting point for player_key)
        import netplay as _np
        if self.gamer and _np.gamer_name(self.gamer, own=True) != self.gamer:   # (a name from before: over 10 characters, or
            self.gamer = _np.gamer_name(self.gamer, own=True) or ''    #  with _ or - (A-Z 0-9 only since 1.7.1): without them,
            self.gamer_ok = False                               #  reserved again at the next online game)
        self.player_key = conf0.get('player_key', '')           # (the secret that makes the name this player's)
        self.net_osd = conf0.get('net_osd', True)               # (the online state as an OSD row)
        self.update_check = conf0.get('update_check', True)     # (a new version on GitHub: told at start)
        self.chat_sound = conf0.get('chat_sound', True)         # (a chime when the other player writes)
        self.slow_skip = bool(conf0.get('slow_skip', False))     # (the slow-PC note: 'don't show again')
        self.slow_n, self.slow_told = 0, False                  # (seconds below real time in a row; told this run)
        self.speed_hist = collections.deque(maxlen=120)         # (the last 2 minutes: speed, CPU, GPU - the debug report)
        self.speed_long = collections.deque(maxlen=90)          # (15 minutes before that: 10-second averages)
        self.events = collections.deque(maxlen=300)             # (what happened when: game, G-Sync, full screen ...)
        self.hist_n = 0; self.hist_counts = (0, 0)
        self.events.append((round(time.perf_counter(), 1), 'started: %s' % (os.path.basename(args.rom) if args.rom else '(built-in)')))
        perfcheck.no_throttle()                                 # (Windows 11: not slowed down as background work)
        self.update_skip = conf0.get('update_skip', '')         # (that version: not told again - 'don't remind me')
        self.update_latest = None                               # (the newer version found, or None)
        self.head_hist = {'CPU': [], 'GPU': []}                 # (their last 10 seconds)
        self.fit_h = fit                                        # (the window's screen area at most)
        fit = int(fit / (1.0 + self.knob_reserve()))             # (room for the black above, the strip below)
        self.H0 = min(fit, int(self.H0 * args.scale))
        self.W0 = int(self.H0 * vecrender.VIEW_AW)
        self.H0w = int(self.H0 * (1.0 + self.knob_reserve()))
        self.settings_f = SETTINGS_F
        os.makedirs(os.path.dirname(SETTINGS_F), exist_ok=True)               # (a new folder starts with the defaults: no settings
        geo = None                                              #  are carried over from %APPDATA% - an early test version's
                                                                #  settings.json there gave a fresh download its buzz and volume)
        if not args.height_mm and args.scale == 1.0:
            try:
                geo = json.load(open(self.settings_f)).get('geometry')
            except Exception:       # noqa: first run
                pass
        self.bar = tk.Frame(self.root, bg='black')             # the status lines (hidden in full screen)
        self.bar.pack(side='bottom', fill='x')
        row = tk.Frame(self.bar, bg='black'); row.pack(side='top', fill='x')
        lab = lambda: tk.Label(row, fg='#6a8', bg='black', font=(MONO, 9), anchor='w', padx=0)
        self.num_a = lab(); self.num_a.pack(side='left')
        self.num_speed = lab(); self.num_speed.pack(side='left')      # (emulation speed: green / orange / red)
        self.num_b = lab(); self.num_b.pack(side='left')              # (the volume, unless the knob shows it)
        self.look_lbl = tk.Label(self.bar, fg='#6a8', bg='black', font=(MONO, 9), anchor='w', justify='left')
        self.look_lbl.pack(side='top', fill='x')                     # (the look: wraps to the window's width)
        self.bar.bind('<Configure>', lambda e: self.look_lbl.configure(wraplength=max(200, e.width - 8)))
        self.status = tk.Label(self.bar, fg='#6a8', bg='black', font=(MONO, 9), anchor='w', justify='left')
        # (bg '': Tk never paints the frame's background - OpenGL draws all of it; a black fill over the picture
        #  between two frames flashed on some drivers, e.g. AMD on Windows, GitHub issue 1; until OpenGL's
        #  first picture it is black: unpainted, the start showed a white block for a moment)
        self.screen = tk.Frame(self.root, bg='black', width=self.W0, height=self.H0w, highlightthickness=0)
        self.screen.pack(fill='both', expand=True)
        self.root.update_idletasks()
        if getattr(args, 'place', None):                        # (--monitor: in its middle - full screen goes where the window is)
            mx, my, mw, mh = args.place; m = re.match(r'(\d+)x(\d+)$', args.geometry or '')
            w, h = (int(m[1]), int(m[2])) if m else (min(self.W0, mw - 20), min(self.H0w, mh - 90))
            if not (args.geometry and not m): geo = '%dx%d+%d+%d' % (w, h, mx + (mw - w) // 2, my + max(30, (mh - h) // 2))
        self.root.geometry(geo or '%dx%d+%d+10' % (self.W0, self.H0w,
                                                 (self.root.winfo_screenwidth() - self.W0) // 2))
        self.zoom = 1.0; self.full = False
        self.root.after(500, lambda: self.start_fit(geo))        # (once the frame and the menu bar are on screen)
        if self.veclink_b():                                    # Vectrex B of a VecLink pair: its own controls - player 2's,
            i = self.inp                                        #  when they are set up (two players at one PC), else the
            if i.dev.get('p2', 'keyboard') != 'keyboard' or any(i.keys['p2'][k] for k in i.keys['p2']):   #  same as A's,
                i.keys['p1'], i.keys['p2'] = i.keys['p2'], i.keys['p1']                                   #  for the window
                i.dev['p1'], i.dev['p2'] = i.dev['p2'], i.dev['p1']                                       #  in front
            i.pad_needs_focus = True
            self.root.after(800, lambda: self.vl_place('B'))
            self.root.after(1500, self.veclink_watch)
            self.root.after(500, self.vl_front_poll)
        self.ren = None; self.lines = []
        if not args.tk:
            try:
                self.root.update()
                self.ren = vecrender.make_renderer(self.screen.winfo_id(), self.screen)
                self.ren.reserve = self.knob_reserve()
                self.ren.imager_eye = {'left': 1, 'right': 0, 'centre': 1}.get(self.imager_eye, -1)   # (the 3D Imager's view, as saved; the centre: the left eye's lines, moved by the core)
                self.ren.resize(self.screen.winfo_width(), self.screen.winfo_height())
                self.hdr_mode = c0.get('hdr', 'auto'); self.hdr_frac = float(c0.get('hdr_frac', 1.0))   # (View > HDR)
                self.root.after(400, self.hdr_apply)
            except Exception as e:                              # noqa: fall back to the Tk canvas
                print('renderer unavailable (%s): using the Tk canvas' % e)
                self.gl_error = str(e)                          # (said on screen too: GitHub issue 3)
        # display settings are kept in the settings file; each menu's Reset ... settings to default restores its own
        self.look_keys = [k for k in ('phosphor', 'trail_on', 'trail', 'trail_k', 'wob_on', 'wob_strength',
                                      'mains_hz', 'bend_on', 'bend_strength', 'bend_type', 'curve_on', 'geom_k', 'glass_curve', 'glass_on', 'glass_room', 'light_on', 'light_k', 'light_x', 'light_y', 'light_ov', 'light_ov_k', 'look2', 'line_gap',
                                      'art_on', 'art_tint', 'art_room', 'art_print', 'art_parallax', 'head_on', 'head_tilt', 'head_smooth_x', 'head_smooth_z', 'head_smooth_y', 'head_pic_on', 'head_k', 'head_glass_on', 'head_glass_k', 'head_ov_on', 'head_ov_k',
                                      'art_glow', 'art_glow_k', 'scr_on', 'scr_wear', 'scr_fine', 'scr_medium', 'scr_large', 'scr_glint', 'scr_reach', 'scr_scrib',
                                      'case_on', 'case_refl', 'case_wear', 'dither_on',
                                      'phos_scale', 'half_rate', 'phos_full', 'line_half')
                          if self.ren and hasattr(self.ren, k)]
        self.look_default = {k: getattr(self.ren, k) for k in self.look_keys}
        self.head = None; self.root.after(1000, self.head_sync)   # (head tracking: its receiver, started when switched on)
        self.sound_keys = ['buzz_on', 'buzz_vol', 'speaker_on', 'volume', 'voice_vol', 'voice_full', 'jack_mode', 'jack_vol',
                           'motor_on', 'motor_vol']
        self.sound_default = {k: getattr(self.run.crt, k) for k in self.sound_keys}
        try:
            saved = json.load(open(self.settings_f)).get('display', {})
        except Exception:           # noqa: first run
            saved = {}
        try:
            saved = new_defaults(saved, (json.load(open(self.settings_f)).get('defaults') or {}).get('display'),
                                 dict(self.look_default, **self.sound_default))
        except Exception:           # noqa
            pass
        old_gap(saved)
        if self.ren and getattr(args, 'quality', None):         # (--quality: the profile over the defaults, as its menu does -
            saved = {k: v for k, v in saved.items() if k in self.sound_keys}   #  then what else the command line asks for)
            saved.update(self.profile_values(args.quality)); saved.update(getattr(args, 'over_display', {}))
            self.quality_base = args.quality
        for k in self.look_keys:
            if k in saved:
                setattr(self.ren, k, type(self.look_default[k])(saved[k]))
        q_old = c0.get('quality')                               # (before profiles: 'auto' or '0'..'3')
        if self.ren and q_old in ('0', '1') and 'dither_on' not in saved:   # (Low / Medium chosen before
            for k, v in self.profile_values({'0': 'medium', '1': 'high'}[q_old]).items():   #  profiles: that
                setattr(self.ren, k, v)                                                              #  profile, once)
        self.unit['knob'] = min(1.0, max(0.0, self.unit.get('knob', KNOB_DEFAULT)))   # (see KNOB_LO)
        if self.ren:
            self.ren.knob_bright = knob_bias(self.unit['knob'])   # (the brightness knob at the back)
        self.apply_picture()                                    # (the size / voltage / yoke pots)
        if self.ren and hasattr(self.ren, 'line_gap'):
            self.core.set_gap(self.ren.line_gap)                # (Tube > Line gaps: the core's stop delay)
            self.unit['gap'] = self.ren.line_gap
        try:                                                    # per-game memory (the control deck: Remember for
            self.per_game = json.load(open(self.settings_f)).get('per_game', {}) or {}   #  this game): its look + controls
        except Exception:           # noqa
            self.per_game = {}
        self.game_global = None                                 # (the everyday settings while a game has its own)
        self.game_memory()
        try:
            c1 = json.load(open(self.settings_f))
        except Exception:           # noqa
            c1 = {}
        self.art_auto = bool(c1.get('art_auto', True))          # Overlay > Choose automatically
        self.art_for = dict(c1.get('overlay_for', {}))          # per game: an overlay file, or 'none'
        self.art_adj_all = list(c1.get('overlay_adjust_all', [0.0, 0.0, 1.0]))   # the overlays' position and size for
        self.art_adj_game = dict(c1.get('overlay_adjust_game', {}))   # all games; a game's own (Save for this game) -
        self.art_adj = dict(c1.get('overlay_adjust2', {}))      # (the owner, 2026-10-29); before: per overlay, moved into
                                                                #  the game's own when it loads (2: the picture moves, the sheet
                                                                #  stays on the frame - since 2026-10-28; the old ones dropped)
        self.art_path = None
        self.rot = int(c1.get('rotate', 0)) if c1.get('rotate', 0) in (0, 90, 180, 270) else 0
        self.monitor_inch = float(c1.get('monitor_inch') or 0)   # (Display > Monitor size; 0: as the monitor reports it)
        if self.ren and hasattr(self.ren, 'scr_seed'):            # (Overlay > New random scratches)
            self.ren.scr_seed = int(c1.get('scratch_seed', 1))
        self.real_on = bool(c1.get('real_size', False))           # (Display > Real size: kept until + / - / 0)
        if self.ren and hasattr(self.ren, 'set_art'):
            if self.rot:
                self.ren.rot = self.rot; self.apply_scale()
            self.load_art()
        for k in self.sound_keys:
            if k in saved:
                setattr(self.run.crt, k, type(self.sound_default[k])(saved[k]))
        if self.start_on or args.demo or not self.ren or IN_GAMESCOPE or self.veclink_b():   # (no OpenGL / Game Mode: on
        #  at start; Vectrex B of a VecLink pair: switched on with A)
            self.run.crt.volume = max(0.05, self.run.crt.volume)  # (on at start: the knob turned up)
        else:                                                   # off at start, like a Vectrex: the knob at
            self.run.crt.volume = 0.0                           #  its stop; turning it up switches it on
            self.run.power = False
        if not self.ren:
            self.k = self.H0 / 410
            self.W, self.H = self.W0, self.H0
            self.cv = tk.Canvas(self.screen, width=self.W, height=self.H, bg='black', highlightthickness=0)
            self.cv.pack(fill='both', expand=True)
        self.screen.bind('<Configure>', self.on_resize)
        # the shortcuts (the owner, 2026-10-09): only what full screen needs - F11, Esc, Page Up / Down
        # and Ctrl+...; everything else is in the menu bar, so the keyboard stays free for the players
        for key in ('<Key-plus>', '<Key-equal>', '<KP_Add>'):    # (+ - 0: no Ctrl; the players can not have them)
            self.root.bind(key, lambda e: self.zoom_step(1.1))
        for key in ('<Key-minus>', '<KP_Subtract>'):
            self.root.bind(key, lambda e: self.zoom_step(1 / 1.1))
        for key in ('<Key-0>', '<KP_0>', '<KP_Insert>'):
            self.root.bind(key, lambda e: self.zoom_step(None))
        for key in ('<Key-9>', '<KP_9>'):                     # (9: the real size)
            self.root.bind(key, lambda e: self.real_size())
        try:                                                    # the picture size in full screen
            conf = json.load(open(self.settings_f))
        except Exception:           # noqa
            conf = {}
        self.full_scale = conf.get('full_scale')
        self.recent = [g for g in conf.get('recent', []) if isinstance(g, str)][:10]
        self.lib_on = bool(conf.get('lib_on', True)); self.lib = None   # (Display > Game list: the library, or the simple list)
        self.lib_keep = {k_: conf[k_] for k_ in ('lib_look', 'lib_cols', 'lib_cat') if k_ in conf}
        self.note_recent(self.args.rom)
        self.deck_pos = tuple(conf['deck_pos']) if isinstance(conf.get('deck_pos'), list) and len(conf['deck_pos']) == 2 else None
        self.ctl_pos = tuple(conf['ctl_pos']) if isinstance(conf.get('ctl_pos'), list) and len(conf['ctl_pos']) == 2 else None
        self.help_geo = conf.get('help_geo') if isinstance(conf.get('help_geo'), str) else None
        self.win_pos = {k: tuple(v) for k, v in (conf.get('win_pos') or {}).items()
                        if isinstance(v, list) and len(v) == 2}   # (the other windows' places: deck.place)
        if isinstance(conf.get('deck_strip'), str):              # (Config: the strip it was on, and each strip's row)
            self.deck_strip = conf['deck_strip']
        self.deck_focus = {k: int(v) for k, v in conf.get('deck_focus', {}).items()} if isinstance(conf.get('deck_focus'), dict) else {}
        bl = conf.get('browse_last')                            # (the ROM browser's last folder)
        self.browse_last = (bl[0], list(bl[1]), bl[2], int(bl[3]) if len(bl) > 3 else 0) if isinstance(bl, list) and len(bl) in (3, 4) and isinstance(bl[0], str) else None
        self.show_bar()
        self.vrr = conf.get('gsync', False)                     # G-Sync / FreeSync mode (off by default: any monitor)
        self.rate = conf.get('screen_rate', 'max')              # 'max' (the monitor's full rate, the default: even on 144 / 165 Hz
                                                                #  screens, where 60 can only be paced by the clock) or '60'
        self.setup_display()
        self.ultra_rate = None
        self.root.bind('<F11>', self.toggle_full)
        if self.on_top:
            self.root.after(300, self.apply_on_top)               # (View > Always on top, as saved)
        self.root.bind('<F9>', self.toggle_rec)                # (Record: start / stop recording)
        self.root.bind('<F12>', self.snapshot)                 # (Record: the screen as shown, at the window's size)
        self.root.bind('<Shift-F12>', self.snapshot_hi)        # (and drawn again larger - the owner, 2026-11-25)
        self.root.bind('<F8>', self.vl_other_front)            # (Test VecLink on this PC: the other Vectrex in front)
        self.root.bind('<Motion>', self.pointer_moved)
        self.screen.bind('<Motion>', self.mouse_moved, add='+')
        self.screen.bind('<Leave>', lambda e: self.mouse_moved(None), add='+')
        self.screen.bind('<ButtonRelease-1>', lambda e: self.mouse_button(1, False), add='+')
        self.screen.bind('<ButtonPress-3>', lambda e: self.mouse_button(3, True), add='+')
        self.screen.bind('<ButtonRelease-3>', lambda e: self.mouse_button(3, False), add='+')
        self.screen.bind('<ButtonPress-2>', lambda e: self.mouse_button(2, True), add='+')
        self.screen.bind('<ButtonRelease-2>', lambda e: self.mouse_button(2, False), add='+')
        self.screen.bind('<Double-Button-1>', self.browse_double)
        vis = lambda: self.browser_geom()[3]
        LB = self.lib_mode                                      # (the library: a grid - library.py)
        for key, f in (('<Up>', lambda: self.browse(-1)), ('<Down>', lambda: self.browse(1)),
                       ('<Left>', lambda: self.lib.move(-1, 0) if LB() else self.browse(-vis())),
                       ('<Right>', lambda: self.lib.move(1, 0) if LB() else self.browse(vis())),
                       ('<Return>', self.browse_load), ('<BackSpace>', self.browser_back),
                       ('<Prior>', lambda: self.lib.page(-1) if LB() else self.browse(-vis())),
                       ('<Next>', lambda: self.lib.page(1) if LB() else self.browse(vis())),
                       ('<Home>', lambda: self.lib.home() if LB() else self.browse(-10 ** 6)),
                       ('<End>', lambda: self.lib.home(True) if LB() else self.browse(10 ** 6)),
                       ('<slash>', lambda: self.lib.focus_search() if LB() else None),
                       ('<Tab>', lambda: self.lib.next_cat() if LB() else None)):
            self.root.bind(key, lambda e, f=f: (f(), 'break')[1] if self.browser else None)
        self.screen.bind('<Button-1>', self.knob_click)
        self.screen.bind('<Motion>', self.knob_motion, add='+')
        self.screen.bind('<Leave>', lambda e: self.knob_motion(None), add='+')
        self.screen.bind('<ButtonRelease-1>', self.knob_release, add='+')
        self.screen.bind(RCLICK, self.cart_right, add='+')
        self.root.bind('<KeyPress>', self.any_key, add='+')    # (switched off: any key switches on)
        self.screen.bind('<MouseWheel>', self.knob_wheel)
        if not IS_WIN and not IS_MAC:                           # (X11, Tk 8.6: the wheel is buttons 4 / 5)
            wheel = lambda e, d: self.knob_wheel(type('E', (), dict(delta=d, x=e.x, y=e.y, widget=e.widget)))
            self.screen.bind('<Button-4>', lambda e: wheel(e, 120))
            self.screen.bind('<Button-5>', lambda e: wheel(e, -120))
        self.build_menu()
        # P L O without Ctrl (the players can not have them); only Ctrl+E (eject) and Ctrl+R (RESET) need
        # Ctrl - they end the game
        for k in ('<Key-l>', '<Key-L>'):
            self.root.bind(k, lambda e: (self.close_browser() if self.browser else self.open_browser(), 'break')[1])
        for k in ('<Key-o>', '<Key-O>'):
            self.root.bind(k, lambda e: (self.toggle_art(), 'break')[1])
        for k in ('<Key-c>', '<Key-C>'):
            self.root.bind(k, lambda e: (self.toggle_case(), 'break')[1])
        for k in ('<Key-g>', '<Key-G>'):                       # (G: the lightgun on / off - the owner, 2026-11-29)
            self.root.bind(k, lambda e: (self.toggle_gun(), 'break')[1])
        self.items = []; self.item_col = []; self.shown = 0
        self.colors = ['#%02x%02x%02x' % (int(v * 190), int(v * 220), int(v * 255))
                       for v in [min(1.0, 0.30 + c / 127 * 0.85) for c in range(128)]]
        self.root.bind_all('<FocusIn>', lambda e: setattr(self.inp, 'focused', True), add='+')    # (any of its windows:
        self.root.bind_all('<FocusOut>', lambda e: setattr(self.inp, 'focused', False), add='+')  #  the arrows and buttons
        # 1-4 reach the game with the Config window in front too - macOS / Linux; Windows asks which window is in front,
        # Input.update_focus. Moving between its windows: out, then in again)
        self.root.bind('<Control-e>', self.eject)
        for k in ('<Key-p>', '<Key-P>'):
            self.root.bind(k, lambda e: (self.toggle_pause(), 'break')[1])
        self.root.bind('<Control-r>', self.reset_button)
        for k in ('<Prior>', '<KP_Prior>'):                     # (also the numpad's Page Up / Down)
            self.root.bind(k, lambda e: self.turn_volume(+0.05))
        for k in ('<Next>', '<KP_Next>'):
            self.root.bind(k, lambda e: self.turn_volume(-0.05))
        for m in ('Control', 'Command') if IS_MAC else ('Control',):   # (Ctrl: the speech module's volume)
            for k in ('Prior', 'KP_Prior'):
                self.root.bind('<%s-%s>' % (m, k), lambda e: self.turn_voice(+0.05))
            for k in ('Next', 'KP_Next'):
                self.root.bind('<%s-%s>' % (m, k), lambda e: self.turn_voice(-0.05))
        self.root.bind('<Escape>', self.escape)
        self.root.bind('<Tab>', self.open_deck)                 # (the control deck)
        for k in ('<Control-t>', '<Control-T>'):
            self.root.bind(k, self.chat_window)                 # (online: the Chat window)
        for k in ('<Control-k>', '<Control-K>'):
            self.root.bind(k, self.toggle_usb_typing)          # (a UVMC2: the keyboard types on its USB keyboard)
        self.root.bind_class('usbtype', '<KeyPress>', lambda e: self.usb_key(e, True))
        self.root.bind_class('usbtype', '<KeyRelease>', lambda e: self.usb_key(e, False))
        self.root.protocol('WM_DELETE_WINDOW', self.quit)
        if IS_MAC:                                              # macOS: Command does what Ctrl does, Ctrl+Command+F
            for seq in self.root.bind():                        #  is full screen, Command+Q quits (settings saved)
                if seq.startswith('<Control-Key-') or seq.startswith('<Control-KP_'):
                    self.root.bind(seq.replace('<Control-', '<Command-'), self.root.bind(seq))
            self.root.bind('<Control-Command-Key-f>', self.toggle_full)
            self.root.createcommand('tk::mac::Quit', self.quit)
        self.last_t = self.t_start = time.perf_counter(); self.last_f = 0; self.fps = 0; self.disp_fps = 0
        self.speed = 100.0
        # Python's cycle collector only on this (the Tk) thread: run by itself it can start in the emulation thread
        # while that holds run.lock, and a dead Tk variable's __del__ (the Config window rebuilt: a slider dragged)
        # then waits for the Tk thread - which waits for run.lock: both stood still (2026-10-26, the brightness slider)
        gc.disable()
        self.root.after(2000, self.gc_tick)
        self.title()
        if args.demo:
            self.run.demo = True
            self.root.after(int(args.demo * 1000), self.quit)
        self.draw_ms = []; self.draw_t = []
        if self.run.power:
            self.crt_on(1e9)                                    # first start: a cold tube, and its click
            self.run.crt.overlay = list(self.run.crt.snd_on)
            self.run.flags = self.power_flags()
        self.run.start()
        if os.environ.get('VECTREX_TEST_KNOB'):                 # (test: turn the knob up after n ms)
            self.root.after(int(os.environ['VECTREX_TEST_KNOB']), lambda: self.set_volume(0.5))
        self.root.after(10, self.tick)
        self.net_vl_want = bool(getattr(args, 'net_veclink', False))   # (--net-veclink: a VecLink game offered)
        if getattr(args, 'net_host', None) or getattr(args, 'net_join', None) or getattr(args, 'net_online', False):   # (online play: netplay.py)
            self.root.after(600, self.net_start)
        if os.environ.get('VECTREX_TEST_GUNCAL'):              # (test: Lightgun calibration opened after n ms)
            self.root.after(int(os.environ['VECTREX_TEST_GUNCAL']), self.gun_cal_window)
        if os.environ.get('VECTREX_TEST_ONLINE'):              # (test: the Online window opened, as from the menu)
            if os.environ['VECTREX_TEST_ONLINE'] != '1':       # (a name for the test: the window itself, not the name window)
                self.gamer, self.gamer_ok = os.environ['VECTREX_TEST_ONLINE'], True
            self.root.after(1500, lambda: (self.online_window(), print('test: online window open: %s' % bool(getattr(self, 'net_win', None)), flush=True)))
        self.win_q = []                                         # (from the window procedure: dropped files, the close button)
        self.root.after(400, self.win_hooks)
        self.quiet = bool(getattr(args, 'no_dialogs', False))   # (--no-dialogs: nothing asked or told at the start)
        self.slow_skip = self.slow_skip or self.quiet
        self.signals()
        if getattr(args, 'exit_after', None):
            self.root.after(int(args.exit_after * 1000), self.quit)
        if not self.quiet: self.root.after(3000, self.update_start)   # (a new version on GitHub: asked once, a moment after start)
        if IS_MAC:
            try: self.root.createcommand('::tk::mac::OpenDocument', lambda *fs: self.win_q.append(('drop', list(fs))))
            except tk.TclError: pass
        if args.fullscreen:                                     # (a restart from full screen stays there)
            self.root.after(100, self.toggle_full)
        self.root.after(150, self.focus)
        if not self.quiet: self.root.after(2500, self.check_um2_data)
        if getattr(self, 'gl_error', None) and not self.quiet:
            self.root.after(1200, self.gl_notice)
        if not c1_setup_done(self.settings_f) and IS_PI and self.ren:   # (the first start on a Raspberry Pi: Low - at
            self.root.after(200, lambda: self.set_profile('low'))       #  Ultra its V3D draws ~300 ms a picture and its
                                                                         #  driver crashes now and then, 2026-10-28)
        if not c1_setup_done(self.settings_f) and not args.demo and not self.quiet:   # (the first start: the setup, once)
            if IN_GAMESCOPE:                                    # (Steam Deck Game Mode: its window would stay
                self.setup_done = True                          #  hidden - the defaults; View > Setup later)
                self.root.after(900, self.save_settings)
            else:
                self.root.after(900, lambda: deck.setup_window(self))
        self.root.after(500, self.pad_power)

    def gl_notice(self):
        """OpenGL did not start: the plain picture, and why (a black or plain window looked like a broken emulator)"""
        from tkinter import messagebox
        deck.dialog('warning', 'Vectrex_EMU', 'OpenGL could not start, so the picture is plain: no glow, afterglow, '
                               'overlays or on-screen knob.\n\nThe reason: %s\n\nPlease report it on GitHub '
                               "(Help > Copy system info puts your system's details on the clipboard)." % self.gl_error,
                               parent=self.root)
    def root_visible(self):
        """the main window seen (see tk.Tk() in __init__): alpha back to 1 - Tk then takes the layered style off again"""
        try: self.root.attributes('-alpha', 1.0)
        except tk.TclError: pass
    def focus(self):
        self.root.deiconify(); self.root.lift(); self.root.focus_force()
        try:                                                    # (Windows only lets the foreground
            u = ctypes.windll.user32                            #  thread give focus away: join it briefly)
            hwnd = int(self.root.wm_frame(), 16)
            fg = u.GetForegroundWindow()
            a = u.GetWindowThreadProcessId(fg, None); b = ctypes.windll.kernel32.GetCurrentThreadId()
            u.AttachThreadInput(a, b, True)
            u.BringWindowToTop(hwnd); u.SetForegroundWindow(hwnd)
            u.AttachThreadInput(a, b, False)
            self.root.focus_force()
        except Exception:       # noqa
            pass
        try:                                                    # bring it in front of everything once
            self.root.attributes('-topmost', True)              # (then back to View > Always on top - it went off here at
            self.root.after(300, lambda: self.root.attributes('-topmost', bool(getattr(self, 'on_top', False))))   #  every start: a user, 2026-11-16)
        except tk.TclError:
            pass

    def title(self):
        rec = getattr(self, 'rec', None)                        # (recording: the whole time, with how long - the owner,
        g = getattr(self, 'net_game', None)
        mode = (g.get('uvm2_net', 'exact') if g else getattr(self, 'uvm2_mode', 'exact'))   # (online: the agreed one)
        um = mode != 'exact' and (self.args.rom or '').lower().endswith('.um2')   # (a UVMC2 game in Fast / Dev: in the title)
        self.root.title('Vectrex%s - %s%s%s%s%s' % (' B (VecLink)' if self.veclink_b() else ' A (VecLink)' if self.veclink_on() else '', self.rom_name, '  [UVMC2 %s mode]' % mode.capitalize() if um else '',
                                                '  [PAUSED]' if self.run.paused else '',   #  2026-11-01)
                                                '  ● REC %d:%02d - F9 stops' % divmod(int(rec.seconds()), 60) if rec else '',
                                                '  [OFF - turn the volume knob up (Page Up) to switch on]' if not self.run.power else ''))
        self.title_t = int(rec.seconds()) if rec else -1
    def toggle_pause(self, e=None):
        net = getattr(self, 'net', None)
        if net is not None and getattr(self, 'net_game', None):  # (online: this side's own pause - the game stands while
            net.set_pause(not net.my_pause)                      #  either player has paused)
            self.set_paused(net.pause_on)
            self.net_pause_say(net)
            return
        self.set_paused(not self.run.paused)
    def net_pause_say(self, net):
        other = getattr(net, 'peer_name', '') or 'PLAYER %d' % (2 if getattr(self, 'net_role', 'host') == 'host' else 1)
        where = {2: 'IN ANOTHER APP'}.get(net.their_pause, 'IN THE MENU' if net.their_pause else '')
        if net.my_pause:
            self.net_flash('ONLINE: PAUSED FOR BOTH PLAYERS', 'P GOES ON', secs=600)
        elif net.their_pause:
            self.net_flash('PAUSED BY ' + other.upper(), where or 'WAITING', secs=600)
        else:
            self.net_flash('ONLINE: GOING ON', '', secs=2)
    def set_paused(self, on):
        if bool(on) == bool(self.run.paused):
            return
        self.run.paused = bool(on); self.title()
        now = time.perf_counter()                               # (paused: the afterglow stands still)
        if self.run.paused:
            self.pause_t = now
        else:
            self.pause_acc += now - getattr(self, 'pause_t', now)
    def escape(self, e=None):
        """Esc: closes the ROM browser; in full screen back to the window; in the window: pause / go on
        (it never quits - close the window for that: a user pressed Esc to leave a settings window and lost
        the game)"""
        if self.browser:
            self.close_browser()
        elif getattr(self.args, 'exit_on_esc', False):          # (--exit-on-esc: back to the launcher)
            self.root.after(10, self.quit)
        elif self.full:
            self.toggle_full()
        elif self.run.power:
            self.toggle_pause()
        return 'break'
    def signals(self):
        """told to end by the system or a launcher (SIGTERM, Ctrl+C in the terminal): as closing the window - the saves written"""
        import signal
        def end(*a): self.sig = True
        for n in ('SIGTERM', 'SIGINT', 'SIGHUP'):
            try: signal.signal(getattr(signal, n), end)
            except (AttributeError, ValueError, OSError): pass
        def look():
            if getattr(self, 'sig', False): return self.quit()
            self.root.after(200, look)
        look()
    def toggle_osd_meters(self):
        """Config > Display: the CPU and GPU meters in the on-screen display"""
        self.osd_meters = not getattr(self, 'osd_meters', True)
        self.save_settings()
    def headroom(self, parts=False):
        """(CPU, GPU) - the share of each frame's time used, 0..1+ (None: not known yet). CPU: the busier of the
        emulation (its thread and the core, against the game frame's length) and the drawing thread (against a
        picture's time); GPU: the graphics card's own time for a picture (GL_TIME_ELAPSED) against a picture's time.
        parts: (emulation, drawing, GPU) - the debug report's columns"""
        r = self.ren
        pics = 50.0 if self.vrr else max(1.0, getattr(self, 'hz', 60.0))   # (pictures a second wanted)
        emu = getattr(self.run, 'emu_share', None)
        draw = (r.cpu_ms * pics / 1000.0) if (r is not None and getattr(r, 'cpu_ms', None)
                                              and self.run.frames > 50) else None   # (a new game's first second: its
                                                                                      #  overlay and the tube's start loading)
        gpu = (r.gpu_ms * pics / 1000.0) if (r is not None and getattr(r, 'gpu_ms', None)) else None
        if parts:
            return emu, draw, gpu
        cpu = max([v for v in (emu, draw) if v is not None], default=None)
        return cpu, gpu
    def note_event(self, text):
        """a line in the debug report's timeline"""
        self.events.append((round(time.perf_counter(), 1), text))
    def ff_wanted(self):
        """fast forward this frame (the emulation thread asks): Space held, not in the ROM browser, not recording, no
        VecLink cable - and Space no player's control (then it is theirs)"""
        try:
            if not self.inp.keydown(FF_VK) or self.inp.block or getattr(self, 'rec', None) is not None:
                return False
            if getattr(Core, 'veclink', None) is not None:      # (VecLink: the other console runs in step)
                return False
            return not any(x[0] == FF_VK for p in list(self.inp.keys.values()) for ks in list(p.values()) for x in ks)
        except Exception:   # noqa (the mapping changed meanwhile: not this frame)
            return False
    def apply_on_top(self):
        """View > Always on top: the main window above every other program's, and the emulator's own windows (ROM
        browser, settings) above it while it is on - else they would open hidden behind it"""
        try:
            self.root.attributes('-topmost', bool(self.on_top))
        except Exception:   # noqa
            pass
        if not getattr(self, '_on_top_bound', False):
            self._on_top_bound = True
            def mapped(e):
                w = e.widget
                if isinstance(w, tk.Toplevel) and w is not self.root:
                    try:
                        w.attributes('-topmost', bool(self.on_top))
                    except Exception:   # noqa
                        pass
            self.root.bind_all('<Map>', mapped, add='+')
    def toggle_on_top(self, e=None):
        self.on_top = not self.on_top
        self.apply_on_top()
        self.note_event('always on top ' + ('on' if self.on_top else 'off'))
        self.save_settings()
        return 'break'
    def toggle_fps(self, e=None):
        """Ctrl+F: the OSD (game fps, screen Hz, G-Sync, emulation speed, volume): full screen in the
        corner, in the window the row below the picture"""
        self.fps_on = not self.fps_on
        self.strip_changed()
        return 'break'
    def show_bar(self):
        """the Tk status rows below the window: only to report an error (the OSD is drawn in the strip)"""
        if self.run.error and not self.full:
            self.bar.pack(side='bottom', fill='x', before=self.screen)
        else:
            self.bar.pack_forget()
    def toggle_vrr(self, e=None):
        """Ctrl+G: G-Sync / FreeSync mode (every game frame to the screen the moment it is drawn: the
        monitor runs at the game's rate - no tearing, the wobble stands still at 50 fps) or the fixed
        60 Hz screen (the smoothest afterglow; vsync)"""
        self.vrr = not self.vrr
        if self.ren and hasattr(self.ren, 'present'):
            self.ren.swap_interval(0 if self.vrr else self.vsync)
        self.next_present = time.perf_counter()
        self.save_settings()
        self.root.title('Vectrex - display: ' + ('G-Sync / FreeSync (the game\'s frame rate)' if self.vrr
                                                 else '%d Hz (vsync)' % round(self.hz) if self.vsync else '%d Hz' % round(self.hz)))
        self.root.after(2000, self.title)
        return 'break'
    # ---------------------------------------------------------------- the menu bar
    def build_menu(self):
        """every option, with its keyboard shortcut; ticks show what is on"""
        R = lambda: self.ren
        C = lambda: self.run.crt
        self.menu_checks = []                                   # (variable, current state) to refresh
        self.menu_deps = []                                     # (menu, entry, is it usable now) - greyed out when not
        def mac_key(key):
            """macOS: the menus show the Command shortcuts (as text: Tk's bindings do the work, so a key
            never fires twice through a menu key equivalent)"""
            if not IS_MAC or not key:
                return key
            return '⌃⌘F' if key == 'F11' else key.replace('Ctrl+', '⌘')
        def check(menu, label, key, get, cmd, tip=None):
            key = mac_key(key)
            v = tk.BooleanVar(value=False)
            kw = dict(tip=tip) if DARK_MENU else {}             # (an info box on hover: the dark menus only)
            menu.add_checkbutton(label=label, accelerator=key, variable=v, command=cmd, **kw)
            self.menu_checks.append((v, get))
        def item(menu, label, key, cmd, tip=None):
            key = mac_key(key)
            kw = dict(tip=tip) if DARK_MENU else {}
            menu.add_command(label=label, accelerator=key, command=cmd, **kw)
        def dep(menu, on):
            """the entry just added only matters while `on()` (its feature is on): greyed out otherwise"""
            self.menu_deps.append((menu, menu.index('end'), on))
        def refresh():
            for v, get in self.menu_checks:
                try:
                    v.set(bool(get()))
                except Exception:   # noqa
                    pass
            for menu, i, on in self.menu_deps:
                try:
                    menu.entryconfigure(i, state='normal' if on() else 'disabled')
                except Exception:   # noqa
                    pass
        Menu = darkmenu.DMenu if DARK_MENU else tk.Menu
        def fill(mb):
            m = Menu(mb, tearoff=0, postcommand=refresh); mb.add_cascade(label='Vectrex', menu=m)
            item(m, 'ROM browser', 'L', self.open_browser, "Your games in the roms folder, with their folders; the cartridge below the picture opens it too.")
            rec = Menu(m, tearoff=0, postcommand=lambda r=None: self.fill_recent(rec))   # (the last games played)
            m.add_cascade(label='Recent games', menu=rec)
            item(m, 'Open ROM file...', '', self.open_rom)
            item(m, 'Get games & extras...', '', lambda: getter.window(self),
                 "One click downloads the GCE Vectrex games, the overlays and the PiTrex's SD card files from their own sites, "
                 "unpacked and named for the ROM browser. Not part of the emulator: you download them yourself.")
            item(m, 'Open UVMC2 game...', '', self.open_um2, "A game for the Ultimate Vectrex Multicart 2 (.um2): it runs on the cartridge's own computer.")
            item(m, 'Vector movies', '', self.start_movies,
                 "Vectrex vector movies (Bad Apple, ...) played by the UVMC2 Movie Player; button 4 skips to the next one.")
            if PITREX_UI:
                pm = Menu(m, tearoff=0, postcommand=refresh); m.add_cascade(label='PiTrex', menu=pm)
                item(pm, 'Start the PiTrex', '', self.start_pitrex,
                     "A Raspberry Pi in the cartridge slot: its loader starts, the menu of its games and emulators (button 4 skips the intro).")
                item(pm, 'Open PiTrex program...', '', self.open_pitrex, "One PiTrex program (.img / .pit) on its own, without the loader.")
                item(pm, 'SD card folder...', '', self.choose_px_dir, "The folder the PiTrex sees as its SD card: the files of a PiTrex SD card.")
            item(m, 'Eject / insert cartridge', 'Ctrl+E', self.eject,
                 "Out of the slot: the Vectrex plays its built-in game, Mine Storm. Already out: the last cartridge goes back in. "
                 "A right click on the cartridge below the picture does the same.")
            m.add_separator()
            item(m, 'RESET button', 'Ctrl+R', self.reset_button, "As the button on the Vectrex: the game starts again, the RAM is kept.")
            check(m, 'Pause', 'P', lambda: self.run.paused, self.toggle_pause)
            item(m, 'Volume...', 'PgDn / PgUp', lambda: self.slider('volume'), "Turned all the way down (0 %) the Vectrex switches off, as its own knob does.")
            m.add_separator()
            item(m, 'Setup wizard...', '', lambda: deck.setup_window(self, first=False),
                 "The first-start setup again: what was found, the quality for this PC, the display mode and player 1's keys.")
            m.add_separator()
            item(m, 'Quit', '', self.quit)
            m = Menu(mb, tearoff=0, postcommand=refresh); mb.add_cascade(label='View', menu=m, underline=1)
            check(m, 'Full screen', 'F11', lambda: self.full, self.toggle_full)
            if IS_WIN and self.ren and hasattr(self.ren, 'hdr_start'):
                check(m, 'HDR', '', lambda: getattr(self, 'hdr_mode', 'auto') != 'off', self.toggle_hdr,
                      "An HDR monitor (Windows: Settings > Display > Use HDR): the brightest light above white, up to the "
                      "monitor's peak; the rest as on any screen. Off: an ordinary picture.")
            check(m, 'Always on top', '', lambda: self.on_top, self.toggle_on_top,
                  "The emulator's window stays above every other program's window, also when you click elsewhere.")
            item(m, 'Bigger', '+', lambda: self.zoom_step(1.1))
            item(m, 'Smaller', '-', lambda: self.zoom_step(1 / 1.1))
            item(m, 'Fit screen', '0', lambda: self.zoom_step(None), "The window as big as fits the desktop, above the task bar.")
            item(m, 'Authentic', '9', self.real_size, "As big as on a real Vectrex: the overlay 162 x 207 mm, worked out from your monitor's size.")
            m.add_separator()
            check(m, 'Overlay', 'O', lambda: bool(getattr(self.ren, 'art_on', False) and getattr(self.ren, 'art', None)), self.toggle_art,
                  "The game's plastic overlay in front of the screen, with its colours and artwork.")
            item(m, 'Choose overlay...', '', self.choose_art)
            check(m, 'Case', 'C', lambda: bool(getattr(self.ren, 'case_on', False)), self.toggle_case,
                  "The Vectrex's black plastic round the tube, mirroring the picture. Shown when there is no overlay.")
            check(m, 'Control deck', '', lambda: self.knob_on or self.fps_on or self.cart_on, self.toggle_strip,
                  "The strip below the picture - the on-screen display, P2 PORT, the cartridge, RESET and the volume knob - on or off at once. Off: the window gets smaller.")
            m.add_separator()
            qm = Menu(m, tearoff=0, postcommand=refresh); m.add_cascade(label='Quality', menu=qm)
            for key, tip in (('basic', "For the weakest graphics (a Raspberry Pi 5 with busy games): Low, and the lines drawn at half "
                                       "size too - softer lines, a quarter of the drawing work."),
                             ('low', "For weak graphics (old laptops, a Raspberry Pi): Medium's cuts, the phosphor drawn at half "
                                     "size (the vectors stay sharp) and 30 pictures a second."),
                             ('medium', "The Vectrex look for old laptops: the afterglow, the glow, the corner dots and the overlay's colours "
                                        "kept; the tube curve, glass edge, scratches, plastic glow, room light and reflections off; the glow at 3/4 size."),
                             ('high', "All but the room light and its reflections; a lighter glow."),
                             ('ultra', "Every effect on.")):
                check(qm, self.QUALITY_NAMES[key], '', lambda key=key: self.current_profile() == key, lambda key=key: self.set_profile(key), tip)
            check(qm, 'Custom', '', lambda: self.current_profile() == 'custom', lambda: None,
                  "A profile changed by hand in Config: shown here, chosen there.")
            dep(qm, lambda: False)
            qm.add_separator()
            item(qm, 'Optimize...', '', self.test_pc,
                 "A few short tests find the best settings this PC can run at full speed; it shows what it turned off "
                 "(Undo puts it back). Nothing changes by itself while playing.")
            lm = Menu(m, tearoff=0, postcommand=refresh); m.add_cascade(label='Room light', menu=lm)
            for name, k, tip in (('Dark', 0.5, "Half the default room light: the plastic almost black, mostly the vectors."),
                                 ('Evening', 1.0, "The default: a dimly lit room."),
                                 ('Daylight', 2.0, "Twice the default: the overlay's colours and print clearly lit, the glass grey.")):
                check(lm, name, '', lambda k=k: self.room_preset() == k, lambda k=k: self.set_room(k), tip)
            lm.add_separator()
            item(lm, 'Finer...', '', lambda: (setattr(self, 'deck_strip', 'Room light'), self.open_deck()),
                 "Config, the Room light tab: the slider, and the ceiling light reflected on the glass and the overlay.")
            m = Menu(mb, tearoff=0, postcommand=refresh); mb.add_cascade(label='Controls', menu=m, underline=1)
            item(m, 'Keyboard and controllers...', '', self.controls_window,
                 "Which controller and which keys each player uses, the stick's dead zone, and a test field.")
            check(m, 'Mouse steers player 1', '', lambda: self.mouse_stick, self.toggle_mouse_stick,
                  "The pointer's place on the picture is the stick (from the middle); left button = button 4, right = button 1.")
            check(m, 'Lightgun', 'G', lambda: self.gun_on, self.toggle_gun,
                  "The mouse aims the game's own sight (Star Hawk, Star Wars): point and fire - left button = button 4, right = 3, "
                  "middle = 2. Other games: the mouse steers the stick. G switches back to the stick. Not online.")
            for k, lbl, tip in (('steer', 'Lightgun: steer', "The stick moves the sight to the pointer, as fast as the game lets it - the game as it is."),
                                ('place', 'Lightgun: place', "The sight jumps to the pointer at once - as a real lightgun; the game's sight is set directly.")):
                check(m, lbl, '', lambda k=k: self.gun_style == k, lambda k=k: self.set_gun_style(k), tip)
            item(m, 'Lightgun calibration...', '', self.gun_cal_window,
                 "For a game whose sight sits where the stick is (Star Wars): click on the sight five times, fine-tune, save for this game.")
            check(m, 'TV mode shortcuts', '', lambda: self.pad_shortcuts, self.toggle_pad_shortcuts,
                  "From the sofa: hold the stick one way with all four buttons for a second - up: the ROM browser, down: RESET, left: port 2 VecVox / joystick, right: the overlay. Switch off for a game that uses that combination.")
            m.add_separator()
            for k, lbl, tip in (('off', 'Port 2: Joystick', "The second player's controller."),
                                ('vecvoice', 'Port 2: VecVoice', "A speech module (SP0256 chip) in port 2, for games that talk. Needs the speech ROM in the system folder."),
                                ('vecvox', 'Port 2: VecVox', "A speech module (SpeakJet chip) in port 2, for games that talk. Needs the speech ROM in the system folder."),
                                ('lightpen', 'Port 2: Light pen', "The light pen in port 2, for Art Master, AnimAction and Melody Master: the mouse is the pen - point at the picture, hold the left button to touch the screen."),
                                ('imager', 'Port 2: 3D Imager', "The 3D Imager goggles in port 2: its spinning colour disc makes 3D Mine Storm, 3D Narrow Escape and 3D Crazy Coaster colourful (the disc spins up first).")):
                check(m, lbl, '', lambda k=k: self.speech == k and not Core.veclink, lambda k=k: self.set_speech(k), tip)
            # (the 3D Imager's view under the ports, where people look for it - the owner, 2026-11-25: it was only in Config,
            #  and only while the goggles were in port 2)
            im = Menu(m, tearoff=0, postcommand=refresh); m.add_cascade(label='3D Imager view', menu=im)
            for k, lbl, tip in (('both', 'Both eyes (colour)', "Both eyes' pictures at once, in colour - as the screen looks without the goggles."),
                                ('left', 'Left eye only', "Only the left eye's pictures: no double image."),
                                ('right', 'Right eye only', "Only the right eye's pictures: no double image."),
                                ('centre', 'Centre eye', "One picture as from between the eyes: no double image, and the things where they are - for aiming.")):
                check(im, lbl, '', lambda k=k: getattr(self, 'imager_eye', 'both') == k, lambda k=k: self.set_imager_eye(k), tip)
            m = Menu(mb, tearoff=0, postcommand=refresh); mb.add_cascade(label='Online', menu=m)
            item(m, 'Host with a code...', '', lambda: (setattr(self, 'net_vl_want', False), self.online_window('host')),
                 "Play this game with someone over the internet: you are player 1. The Online window shows a five-letter code "
                 "to tell player 2 - no addresses, no router settings.")
            item(m, 'Host public game...', '', self.public_host_window,
                 "Put this game in the game room under your gamer name: anyone can see it in Find public games and join as "
                 "player 2.")
            item(m, 'Host on local network (LAN)...', '', lambda: (setattr(self, 'net_vl_want', False), self.host_lan()),
                 "Play with someone on the same local network (home, LAN party): no meeting point, no code, no internet - "
                 "your game appears in their Online window under 'Games on this network'; one click joins. Or they type "
                 "this PC's address.")
            item(m, 'Host VecLink game...', '', self.host_veclink,
                 "Play a VecLink game (Berzerk Arena's LINK GAME, ...) with someone over the internet: you are Vectrex A, "
                 "player 2 is Vectrex B, each with their own screen, the two consoles joined by the VecLink cable. Each PC "
                 "runs both consoles (the other one unseen); only the controllers travel. Player 2 joins with the code.")
            check(m, 'Test VecLink on this PC', '', self.veclink_on, self.toggle_veclink,
                  "A second Vectrex in its own window with the same game, its controller port 2 joined to this one's by "
                  "Alex Herbert's VecLink cable (V2): to try games made for two consoles - Berzerk Arena's LINK GAME - and "
                  "to test your own. Side by side; two controllers: one each; one controller or the keyboard: the window in front (F8: the other one). Again: the cable out, the second "
                  "Vectrex closes.")
            m.add_separator()
            item(m, 'Join with a code...', '', lambda: self.online_window('join'),
                 "Type the code player 1 tells you (or an address): you are player 2; the host's game starts here when you "
                 "have the same ROM.")
            item(m, 'Find public games...', '', self.find_players_window,
                 "The game room: the public games waiting for a player 2, with their gamer names - join one with a click.")
            item(m, 'Find LAN games...', '', lambda: self.online_window('join'),   # (the owner, 2026-11-25: the list was only behind Join with a code)
                 "The games hosted on this local network - another PC's Online > Host on local network, a phone's On this "
                 "Wi-Fi: listed under 'Games on this network', one click joins. No internet needed.")
            m.add_separator()
            item(m, 'Chat...', 'Ctrl+T', self.chat_window,
                 "Write to the other player while you play: the Chat window (it also opens by itself when they write).")
            dep(m, lambda: bool(getattr(self, 'net_game', None)))
            item(m, 'Take port 1', '', lambda: self.take_port(1),
                 "Your controller into controller port 1 (the other player's out of it): for a game where the players "
                 "take turns on one controller. The last one to take a port has it.")
            dep(m, lambda: bool(getattr(self, 'net_game', None)))
            item(m, 'Take port 2', '', lambda: self.take_port(2),
                 "Your controller into controller port 2 (the other player's out of it).")
            dep(m, lambda: bool(getattr(self, 'net_game', None)))
            item(m, 'Leave game', '', self.net_leave, "Leave the online game: it goes on here alone; the other player is told.")
            dep(m, self.net_busy)
            m.add_separator()
            item(m, 'Online settings...', '', lambda: self.online_window(),
                 "The meeting point that introduces the two players, hosting without it (a LAN, a forwarded port), and the "
                 "online state in the on-screen display.")
            m = Menu(mb, tearoff=0, postcommand=lambda: (refresh(), self.rec_menu_label())); mb.add_cascade(label='Record', menu=m)
            item(m, 'Start recording', 'F9', self.toggle_rec,
                 "A video of the game with its sound, as an MP4: F9 starts and stops it. The title bar and the control deck show REC "
                 "and the time while it records (never in the video). After Stop the video is saved in the background.")
            self.rec_menu = (m, m.index('end'))
            item(m, 'Snapshot', 'F12', self.snapshot,
                 "The screen as a PNG, exactly as shown, at the window's size.")
            item(m, 'High-res snapshot', 'Shift+F12', self.snapshot_hi,
                 "The screen drawn again at up to four times the window's size (Snapshot size in Recording settings), as a PNG.")
            m.add_separator()
            item(m, 'Open recordings folder', '', lambda: recorder.open_folder(self.rec_folder()))
            item(m, 'Recording settings...', '', self.rec_window,
                 "Where videos and snapshots go, the video quality and size, the snapshot size, the sound, the control deck.")
            if DARK_MENU:                                       # (Config: the Config window at once)
                mb.add_command(label='Config', command=self.open_deck)
            m = Menu(mb, tearoff=0); mb.add_cascade(label='Help', menu=m)
            item(m, 'Help...', '', lambda: self.help_window('start'))
            item(m, 'Config (Tab)...', '', lambda: self.help_window('deck'))
            item(m, 'What the menus and Config do...', '', lambda: self.help_window('vectrex'))
            item(m, 'The Vectrex: how it works...', '', lambda: self.help_window('system'))
            item(m, 'Cartridges, bank switching and saving...', '', lambda: self.help_window('carts'))
            m.add_separator()
            item(m, 'Copy system info', '', self.copy_system_info, "Your system and this program's version to the clipboard - for a GitHub issue.")
            item(m, 'Debug report...', '', self.report_window, "When something runs wrong: one report with your system, the "
                 "power settings, the speed of the last two minutes, the core's log and your settings (not your online key) - "
                 "sent to the author's server for a report number, or saved as a file. Add your email (optional) and "
                 "the author can tell you when a fix is out.")
            item(m, 'About this emulator...', '', lambda: self.help_window('accuracy'))
        if DARK_MENU:
            mb = darkmenu.DBar(self.root, font=(SANS, 10)); fill(mb)
            mb.bind_alt(self.root)
            for k in ('<KeyPress-Alt_L>', '<KeyPress-Alt_R>', '<F10>'):   # (full screen: the bar shown with its menus)
                self.root.bind(k, lambda e: self.full_menu(True) if self.full else None, add='+')
            self.menubar = mb
            self.menu_line = tk.Frame(self.root, bg=darkmenu.LINE, height=1)
            mb.pack(side='top', fill='x', before=self.screen); self.menu_line.pack(side='top', fill='x', before=self.screen)
            for cls in ('Tk', 'Toplevel'):                     # (every window's title bar dark too)
                self.root.bind_class(cls, '<Map>', lambda e: dark_title(e.widget) if e.widget is e.widget.winfo_toplevel() else None, add='+')
            dark_title(self.root)
        else:
            mb = tk.Menu(self.root); fill(mb)
            self.menubar = mb
            self.root.config(menu=mb)
    def chrome_h(self):
        """the height our menu bar takes inside the window (0: full screen, or macOS's own menu bar)"""
        if not DARK_MENU or self.full or not getattr(self, 'menubar', None):
            return 0
        return self.menubar.winfo_reqheight() + 1
    # every adjustable value: (title, keys, the object it lives on, attribute, low, high, log scale, format) -
    # low / high only for the volume knob and values that are off by default; the others: SLIDER_SPAN
    SLIDERS = {
        'volume':        ('Volume (0 % = off)', 'Page Down / Page Up', 'crt', 'volume', 0.0, 1.0, False, '%.0f %%', 100),
        'voice_vol':     ('Speech module volume (100 % = MiSTer Normal)', 'Ctrl+Page Down / Ctrl+Page Up', 'crt', 'voice_vol', 0.0, 2.0, False, '%.0f %%', 100),
        'trail':         ('Afterglow length (x1 = measured)', '', 'ren', 'trail', 0.05, 1.2, False, 'x%.2f', 1),
        'trail_k':       ('Afterglow brightness', '', 'ren', 'trail_k', 0.5, 3.0, False, 'x%.2f', 1),
        'geom_k':        ('Tube geometry strength (x1 = the owner\'s Vectrex, 0 = ideal)', '', 'ren', 'geom_k', 0.0, 2.0, False, 'x%.2f', 1),
        'glass_curve':   ('Glass curvature (1 = as on a Vectrex, 0 = flat; with Tube geometry)', '', 'ren', 'glass_curve', 0.0, 1.0, False, '%.2f', 1),
        'head_k':        ('Shift strength (x1 = 2 mm at the full reach)', '', 'ren', 'head_k', 0.0, 4.0, False, 'x%.2f', 1),
        'head_tilt':     ('Phone tilt (its angle: nearer / further seen as up / down)', '', 'ren', 'head_tilt', -45.0, 45.0, False, '%+.0f\u00b0', 1),
        'head_smooth_x': ('Left / right smoothing (less judder, a little later)', '', 'ren', 'head_smooth_x', 0.0, 200.0, False, '%.0f ms', 1),
        'head_smooth_z': ('Up / down smoothing (less judder, a little later)', '', 'ren', 'head_smooth_z', 0.0, 200.0, False, '%.0f ms', 1),
        'head_smooth_y': ('Near / far smoothing (less judder, a little later)', '', 'ren', 'head_smooth_y', 0.0, 200.0, False, '%.0f ms', 1),
        'head_glass_k':  ('Glass strength (x1 = a real mirror image)', '', 'ren', 'head_glass_k', 0.0, 1.0, False, 'x%.2f', 1),
        'head_ov_k':     ('Sheet strength (x1 = a real mirror image)', '', 'ren', 'head_ov_k', 0.0, 1.0, False, 'x%.2f', 1),
        'art_tint':      ('Overlay tint strength', '', 'ren', 'art_tint', 0.0, 2.0, False, '%.2f', 1),
        'art_room':      ('Room light (the overlay; without one, the glass)', '', 'ren', 'art_room', 0.0, 1.0, False, '%.2f', 1),
        'light_k':       ('Ceiling light on the glass: strength', '', 'ren', 'light_k', 0.0, 2.0, False, 'x%.2f', 1),
        'light_ov_k':    ('Ceiling light on the overlay: strength', '', 'ren', 'light_ov_k', 0.0, 2.0, False, 'x%.2f', 1),
        'art_print':     ('Overlay printed art brightness', '', 'ren', 'art_print', 0.0, 1.0, False, '%.2f', 1),
        'scr_wear':      ('Scratches: wear - how much the sheet was handled (all of them)', '', 'ren', 'scr_wear', 0.0, 2.0, False, 'x%.2f', 1),
        'scr_fine':      ('Fine scratches (steps 1-3: the matte buff)', '', 'ren', 'scr_fine', 0.0, 2.0, False, 'x%.2f', 1),
        'scr_medium':    ('Medium scratches (steps 4-7)', '', 'ren', 'scr_medium', 0.0, 2.0, False, 'x%.2f', 1),
        'scr_large':     ('Damage (steps 8-10: deep, through the colour)', '', 'ren', 'scr_large', 0.0, 2.0, False, 'x%.2f', 1),
        'scr_scrib':     ('Scratches: scribbles - the share of curly ones', '', 'ren', 'scr_scrib', 0.0, 2.0, False, 'x%.2f', 1),
        'scr_glint':     ('Scratches: glint strength', '', 'ren', 'scr_glint', 0.0, 2.0, False, 'x%.2f', 1),
        'art_glow_k':    ('Overlay plastic glow strength', '', 'ren', 'art_glow_k', 0.0, 2.0, False, 'x%.2f', 1),
        'case_refl':     ('Reflections - the picture mirrored in the case', '', 'ren', 'case_refl', 0.0, 2.0, False, 'x%.2f', 1),
        'case_wear':     ('Wear - scratches, the band the overlays rubbed', '', 'ren', 'case_wear', 0.0, 2.0, False, 'x%.2f', 1),
        'scr_reach':     ('Scratches: glint reach (left: close to the lines, right: farther out)', '', 'ren', 'scr_reach', 0.0, 2.0, False, 'x%.2f', 1),
        'art_dx':        ('Overlay left / right (picture heights; the picture moves, the sheet stays on the case)', '', 'ren', 'art_dx', -0.05, 0.05, False, '%+.3f', 1),
        'art_dy':        ('Overlay up / down (picture heights)', '', 'ren', 'art_dy', -0.05, 0.05, False, '%+.3f', 1),
        'art_scale':     ('Overlay size (the picture is sized the other way)', '', 'ren', 'art_scale', 0.9, 1.1, False, 'x%.3f', 1),
        'wob_strength':  ('Wobble strength', '', 'ren', 'wob_strength', 0.0, 1.0, False, '%.3f px', 1),
        'bend_strength': ('Bending strength', '', 'ren', 'bend_strength', 0.0, 10.0, False, '%.2f', 1),
        'buzz_vol':      ('Buzz volume', '', 'crt', 'buzz_vol', 0.0, 4.0, False, '%.3f', 1),
        'jack_vol':      ('UVMC2 headphone jack volume', '', 'crt', 'jack_vol', 0.0, 2.0, False, '%.0f %%', 100),
        'motor_vol':     ('Motor volume', '', 'crt', 'motor_vol', 0.0, 1.0, False, '%.0f %%', 100),
        'monitor_inch':  ('Monitor size (diagonal)', '', 'app', 'monitor_inch', 10.0, 100.0, True, '%.1f inch', 1),
    }
    def slider(self, name):
        """a small window with a slider for one value, at the mouse: drag to set, right click for the
        default; it follows the keys too. Esc or clicking elsewhere closes it."""
        title, keys, where, attr, lo, hi, log, fmt, show = self.SLIDERS[name]
        obj = lambda: self.run.crt if where == 'crt' else self if where == 'app' else self.ren
        if not obj() or not hasattr(obj(), attr):
            return
        default = (self.sound_default if where == 'crt' else self.look_default).get(attr, getattr(obj(), attr))
        if attr == 'monitor_inch':                              # (the size the monitor reports, else 24 inch)
            default = self.monitor_auto_inch() or 24.0
            if not self.monitor_inch:
                self.monitor_inch = default
        if attr == 'volume':
            default = 1.0
        # the defaults are the faithful values (measured, or the owner's side-by-side choice): the slider has
        # the default in its middle and goes 100 % below and above it (0 .. twice) - for small personal adjustments. (Not
        # the volume knob: 0 % is the power switch; not a value whose default is 0 = off.)
        default = ART_ADJ_DEFAULT.get(attr, default)            # (an overlay's position / size: 0, 0, x1)
        steps = SLIDER_STEPS.get(attr)                          # (the core's notches: its range)
        rel = not steps and attr not in ('volume', 'glass_curve', 'monitor_inch') + tuple(ART_ADJ_DEFAULT) and default > 0   # (fixed ranges, see SLIDERS)
        if rel:
            lo, hi, log = max(SLIDER_LOW.get(attr, 0.0), default * (1 - SLIDER_SPAN)), default * (1 + SLIDER_SPAN), False
        if getattr(self, 'slider_win', None):
            try: self.slider_win.destroy()
            except tk.TclError: pass
        N = 1000
        if steps:                                             # (evenly spaced notches)
            to_pos = lambda v: N * step_index(steps, v) / (len(steps) - 1.0)
            to_val = lambda p: steps[int(round(p * (len(steps) - 1.0) / N))]
        else:
            to_pos = lambda v: N * (math.log(v / lo) / math.log(hi / lo) if log else (v - lo) / (hi - lo))
            to_val = lambda p: lo * (hi / lo) ** (p / N) if log else lo + (hi - lo) * p / N
        g, bg = deck.G, deck.PANEL                               # (styled as the Config window)
        t = tk.Toplevel(self.root, bg=bg, highlightthickness=1, highlightbackground=deck.EDGE2); self.slider_win = t
        t.withdraw()                                            # (shown once built, in its place)
        t.title(title); t.transient(self.root); t.resizable(False, False)
        try: t.attributes('-toolwindow', True)
        except tk.TclError: pass
        t.after(30, lambda t=t: deck.no_close_button(t))       # (no close button: Esc / Enter / clicking elsewhere)
        head = tk.Label(t, fg=g, bg=bg, font=(MONO, 10, 'bold'), anchor='w'); head.pack(fill='x', padx=10, pady=(8, 0))
        busy = [False]
        def value_text():
            v = getattr(obj(), attr)
            return '%s   %s%s' % (title, fmt % (v * show), '   (%+d %% from the default)' % round((v / default - 1) * 100) if rel else '')
        def moved(p):
            if busy[0]: return
            v = to_val(float(p))
            if attr == 'volume':
                self.set_volume(round(v * 20) / 20.0)
            else:
                setattr(obj(), attr, round(v, 4))
            head.configure(text=value_text())
            if attr == 'monitor_inch':
                self.real_size(); return
            self.show_look(attr, obj())
        sc = tk.Scale(t, from_=0, to=N, orient='horizontal', length=420, showvalue=0, command=moved, bg=g, fg=g,
                      troughcolor='#123', highlightthickness=0, activebackground='#8cb', sliderrelief='flat', bd=0,
                      width=16, sliderlength=22)                # (the handle: green on a dark trough)
        sc.pack(padx=10, pady=4)
        tk.Label(t, fg=deck.DIM, bg=bg, font=(MONO, 9), anchor='w', justify='left',
                 text=('keys: %s   ' % keys if keys else '') + 'right click: default (%s)   Enter: keep   Esc: undo' % (fmt % (default * show))).pack(fill='x', padx=10, pady=(0, 8))
        def sync():                                             # (the keys change it too)
            if not t.winfo_exists(): return
            busy[0] = True; sc.set(to_pos(max(lo, min(hi, getattr(obj(), attr)))))
            busy[0] = False; head.configure(text=value_text())
            t.after(250, sync)
        def to_default(e=None):
            if attr == 'volume': self.set_volume(default)
            else: setattr(obj(), attr, default)
            if attr == 'monitor_inch': self.real_size()
            busy[0] = True; sc.set(to_pos(default)); busy[0] = False
            head.configure(text=value_text())
            return 'break'
        start = getattr(obj(), attr)                            # (Esc: back to this, as in any dialog)
        def undo(e=None):
            if attr == 'volume': self.set_volume(start)
            else: setattr(obj(), attr, start)
            if attr == 'monitor_inch': self.real_size()
            else: self.show_look(attr, obj())
            close()
            return 'break'
        def close(e=None):
            self.save_settings()
            try: t.destroy()
            except tk.TclError: pass
            self.slider_win = None
        def jump(e):                                            # (a click on the bar: the handle goes there)
            if 'trough' not in sc.identify(e.x, e.y):
                return None
            sc.set(max(0, min(N, (e.x - 11) / float(max(1, sc.winfo_width() - 22)) * N)))
            return 'break'
        sc.bind('<Button-1>', jump)
        sc.bind(RCLICK, to_default); t.bind(RCLICK, to_default)
        t.bind('<Escape>', undo); t.bind('<Return>', close); t.protocol('WM_DELETE_WINDOW', close)
        def lost(e=None):                                       # (focus went elsewhere: close)
            if not t.winfo_exists(): return
            f = t.focus_get()
            if f is None or not str(f).startswith(str(t)):
                close()
        t.bind('<FocusOut>', lambda e: t.after(150, lost))
        sync()
        t.update_idletasks()
        x, y = self.root.winfo_pointerxy()
        t.geometry('+%d+%d' % (max(0, x - t.winfo_reqwidth() // 2), max(0, y - 20)))
        deck.reveal(t); t.focus_force(); sc.focus_set()
    def sliders(self, title, names):
        """one small window with a slider for each of several values (renderer settings with the default in the
        middle, 0 .. twice): drag to set, right click on one for its default, Esc or clicking elsewhere closes"""
        if not self.ren:
            return
        if getattr(self, 'slider_win', None):
            try: self.slider_win.destroy()
            except tk.TclError: pass
        N = 1000; g, bg = deck.G, deck.PANEL                     # (styled as the Config window)
        t = tk.Toplevel(self.root, bg=bg, highlightthickness=1, highlightbackground=deck.EDGE2); self.slider_win = t
        t.withdraw()                                            # (shown once built, in its place)
        t.title(title); t.transient(self.root); t.resizable(False, False)
        try: t.attributes('-toolwindow', True)
        except tk.TclError: pass
        t.after(30, lambda t=t: deck.no_close_button(t))       # (no close button: Esc / Enter / clicking elsewhere)
        rows = []; busy = [False]
        for name in names:
            label, keys, where, attr, lo, hi, log, fmt, show = self.SLIDERS[name]
            default = self.look_default.get(attr, getattr(self.ren, attr))
            if attr not in ('scr_large',):                      # (Damage: its own range, a low default)
                lo, hi = default * (1 - SLIDER_SPAN), default * (1 + SLIDER_SPAN)
            head = tk.Label(t, fg=g, bg=bg, font=(MONO, 10, 'bold'), anchor='w'); head.pack(fill='x', padx=10, pady=(10, 0))
            r = dict(attr=attr, lo=lo, hi=hi, fmt=fmt, show=show, label=label, default=default, head=head)
            def text(r=r):
                v = getattr(self.ren, r['attr'])
                return '%s   %s' % (r['label'], r['fmt'] % (v * r['show']))
            def moved(p, r=r):
                if busy[0]: return
                setattr(self.ren, r['attr'], round(r['lo'] + (r['hi'] - r['lo']) * float(p) / N, 4))
                r['head'].configure(text=text(r)); self.show_look(r['attr'], self.ren)
            sc = tk.Scale(t, from_=0, to=N, orient='horizontal', length=420, showvalue=0, command=moved, bg=g, fg=g,
                          troughcolor='#123', highlightthickness=0, activebackground='#8cb', sliderrelief='flat', bd=0,
                          width=16, sliderlength=22)
            sc.pack(padx=10, pady=4)
            def to_default(e=None, r=r, sc=sc):
                setattr(self.ren, r['attr'], r['default'])
                busy[0] = True; sc.set(N * (r['default'] - r['lo']) / (r['hi'] - r['lo'])); busy[0] = False
                r['head'].configure(text=text(r)); self.show_look(r['attr'], self.ren)
                return 'break'
            def jump(e, sc=sc):                                 # (a click on the bar: the handle goes there)
                if 'trough' not in sc.identify(e.x, e.y):
                    return None
                sc.set(max(0, min(N, (e.x - 11) / float(max(1, sc.winfo_width() - 22)) * N)))
                return 'break'
            sc.bind('<Button-1>', jump); sc.bind(RCLICK, to_default)
            r.update(sc=sc, text=text); rows.append(r)
        tk.Label(t, fg=g, bg=bg, font=(MONO, 9), anchor='w', justify='left',
                 text='right click on a slider: its default   Enter: keep   Esc: undo').pack(fill='x', padx=10, pady=(4, 8))
        def sync():                                             # (other ways of changing them too)
            if not t.winfo_exists(): return
            busy[0] = True
            for r in rows:
                v = max(r['lo'], min(r['hi'], getattr(self.ren, r['attr'])))
                r['sc'].set(N * (v - r['lo']) / (r['hi'] - r['lo'])); r['head'].configure(text=r['text'](r))
            busy[0] = False
            t.after(250, sync)
        def close(e=None):
            self.save_settings()
            try: t.destroy()
            except tk.TclError: pass
            self.slider_win = None
        starts = [(r_, getattr(self.ren, r_['attr'])) for r_ in rows]   # (Esc: all back as they were)
        def undo(e=None):
            for r_, v in starts:
                setattr(self.ren, r_['attr'], v); self.show_look(r_['attr'], self.ren)
            close()
            return 'break'
        t.bind('<Escape>', undo); t.bind('<Return>', close); t.protocol('WM_DELETE_WINDOW', close)
        def lost(e=None):                                       # (focus went elsewhere: close)
            if not t.winfo_exists(): return
            f = t.focus_get()
            if f is None or not str(f).startswith(str(t)):
                close()
        t.bind('<FocusOut>', lambda e: t.after(150, lost))
        sync()
        t.update_idletasks()
        x, y = self.root.winfo_pointerxy()
        t.geometry('+%d+%d' % (max(0, x - t.winfo_reqwidth() // 2), max(0, y - 20)))
        deck.reveal(t); t.focus_force(); rows[0]['sc'].focus_set()
    # ---------------------------------------------------------------- the overlay
    def load_art(self):
        """the overlay for the cartridge in the slot: chosen for this game, else (Choose automatically) by
        its name, else none"""
        if not (self.ren and hasattr(self.ren, 'set_art')):
            return
        key = self.rom_name
        pick = self.art_for.get(key)
        if getattr(self.args, 'overlay_file', None) and key == getattr(self, 'rom_first', key):   # (--overlay FILE: the game it was started with)
            self.rom_first = key; pick = self.args.overlay_file
        path = None
        if pick == 'none':
            path = None
        elif pick and os.path.exists(pick):
            path = pick
        elif pick and moved_overlay(pick):                      # (its file moved to the overlays folder)
            path = self.art_for[key] = moved_overlay(pick)
        elif self.art_auto:
            if self.args.rom:
                path = find_overlay(key, card=self.args.rom.lower().endswith('.um2'))
                if not path and _art_base(key).lower() == 'mine storm':
                    path = builtin_overlay()
            else:                                               # (no cartridge: the console's own Mine Storm -
                path = next((p for p in (find_overlay('bios'), find_overlay('Mine Storm (built-in game)'),   # yours,
                                         find_overlay('Mine Storm'), builtin_overlay()) if p), None)  # else the one supplied)
        art = None
        if path:
            try:
                art = vart.load_overlay(path)
            except Exception as e:                              # noqa: not an overlay
                print('overlay %s: %s' % (path, e)); path = None
        self.ren.set_art(art)
        self.ren.art_name = os.path.basename(path) if path else ''
        self.art_path = path
        if path and self.rom_name not in self.art_adj_game and os.path.basename(path) in self.art_adj:
            self.art_adj_game[self.rom_name] = self.art_adj.pop(os.path.basename(path))   # (an older per-overlay one)
        a = self.art_adj_game.get(self.rom_name, self.art_adj_all) if path else [0.0, 0.0, 1.0]
        self.ren.art_dx, self.ren.art_dy, self.ren.art_scale = (float(v) for v in a)
        self.art_adj_ready = bool(path)                         # (from now on changes are saved for this game)
    def art_adj_now(self):
        return [round(float(getattr(self.ren, k)), 4) for k in ('art_dx', 'art_dy', 'art_scale')]
    def art_adj_note(self):
        """Config's line under the overlay's position: whose it is"""
        if self.rom_name in self.art_adj_game:
            return 'Kept for %s only (other games: the global default).' % self.rom_name
        return '%s uses the global default.' % self.rom_name
    def art_adj_global(self):
        """Make global default: the overlay's position and size now become the one for every game without its own
        (this game uses it too from now on; the sliders' own defaults stay as they are)"""
        if not self.ren:
            return
        self.art_adj_all = self.art_adj_now()
        self.art_adj_game.pop(self.rom_name, None)
        self.save_settings()
        self.show_look('overlay position and size: now the global default')
    def toggle_art(self, e=None):
        """O: the overlay on / off"""
        if not (self.ren and hasattr(self.ren, 'art_on')):
            return
        if not self.ren.art:
            self.show_look('no overlay for this game (Overlay > Choose overlay)')
            return
        self.ren.art_on = not self.ren.art_on
        self.show_look('overlay %s' % (('ON: ' + os.path.splitext(os.path.basename(self.art_path))[0]) if self.ren.art_on else 'OFF'))
    def toggle_scratches(self):
        """Overlay > Scratches: the sheet's wear from decades of handling (made on the graphics card)"""
        if self.ren and hasattr(self.ren, 'scr_on'):
            self.ren.scr_on = not self.ren.scr_on
            self.show_look('scr_on')
    def new_scratches(self):
        """Overlay > New random scratches: another pattern (each overlay its own variation of it)"""
        if self.ren and hasattr(self.ren, 'scr_seed'):
            self.ren.scr_seed = random.randint(2, 99999)
            if not self.ren.scr_on:
                self.ren.scr_on = True
            self.save_settings()
            self.show_look('new random scratches')
    def toggle_art_auto(self):
        self.art_auto = not self.art_auto
        self.load_art()
        self.show_look('overlay chosen automatically: %s' % ('ON' if self.art_auto else 'OFF'))
    def choose_art(self):
        """Overlay > Choose overlay: any .art file for this game (remembered for it)"""
        from tkinter import filedialog
        start = next((d for d in overlay_dirs() if os.path.isdir(d)), ROOT)
        fn = filedialog.askopenfilename(parent=self.root, title='Overlay for ' + self.rom_name, initialdir=start,
                                        filetypes=[('Vectrex overlay (.art, .png)', '*.art *.png'), ('All files', '*.*')])
        if not fn:
            return
        self.art_for[self.rom_name] = os.path.abspath(fn)
        if self.ren: self.ren.art_on = True
        self.load_art()
        self.show_look('overlay: ' + os.path.splitext(os.path.basename(fn))[0] if self.art_path else 'not an overlay file')
    def no_art(self):
        self.art_for[self.rom_name] = 'none'
        self.load_art()
        self.show_look('no overlay for ' + self.rom_name)
    def reset_art_adj(self):
        """Reset: this game's overlay position and size back to the sliders' defaults (kept for it; Make global default
        then puts every game back to normal)"""
        if not self.ren:
            return
        for k, v in ART_ADJ_DEFAULT.items(): setattr(self.ren, k, v)
        self.save_settings(); self.show_look('%s: overlay position and size at the defaults' % self.rom_name)
    def set_rotation(self, deg):
        """Display > Rotate screen: the whole screen turned (a monitor on its side: tate)"""
        if deg == self.rot or not (self.ren and hasattr(self.ren, 'set_art')):
            return
        turn = (deg in (90, 270)) != (self.rot in (90, 270))
        self.rot = deg; self.ren.rot = deg
        if turn and not self.full:
            self.root.update_idletasks()
            w, h = self.root.winfo_width(), self.root.winfo_height() - self.chrome_h()
            self.root.geometry('%dx%d' % (h, w + self.chrome_h()))
            self.root.update_idletasks()
        self.apply_scale()
        self.show_look('screen turned %s' % ({0: 'back to normal', 90: '90 degrees right', 180: '180 degrees', 270: '90 degrees left'}[deg]))
    def set_voice_full(self, on):
        """Sound > Speech module: the speakers plugged into its audio out - full range (as it comes, no
        filtering) or a small speaker (no deep bass, rounded treble - still better than the Vectrex's)"""
        self.run.crt.voice_full = on
        self.show_look('voice_full')
    def set_volume(self, v):
        """the knob to a value (the slider): through 0 % it switches the Vectrex off / on"""
        c = self.run.crt
        v = round(max(0.0, min(1.0, v)), 3)
        if v == c.volume:
            return
        c.volume = v
        if v > 0:
            c.new_turn()
        if (v > 0) != self.run.power:
            self.set_power(v > 0)
    def help_window(self, topic='start'):
        """Help: the topics on the left, the text on the right; 'More' buttons unfold a deep dive
        (the history and the mechanics behind a menu option) in place. Text: help_text.py."""
        import help_text, re
        if getattr(self, 'help_win', None):
            try:
                self.help_win.lift(); self.help_show(topic); return
            except tk.TclError:
                pass
        g, dim, bg, hi, txt = deck.G, '#5f8a74', deck.BODY, deck.HI, '#c9ddd3'   # (styled as the Config window)
        t = tk.Toplevel(self.root, bg=deck.BG); self.help_win = t
        t.withdraw()                                            # (shown once built, in its place)
        t.title('Help'); t.transient(self.root)
        ui = self.root.winfo_fpixels('1i') / 96.0
        geo = getattr(self, 'help_geo', None)                   # (its size and place from last time; else over the window)
        if not geo:
            w, h, r = int(980 * ui), int(700 * ui), self.root
            geo = '%dx%d+%d+%d' % (w, h, r.winfo_rootx() + max(0, (r.winfo_width() - w) // 2), r.winfo_rooty() + max(0, (r.winfo_height() - h) // 3))
        m = re.match(r'(\d+)x(\d+)\+(-?\d+)\+(-?\d+)$', geo)          # (on the desktop, all of it: a short screen)
        if m:
            w, h, x, y = (int(v) for v in m.groups())
            x0, y0, x1, y1 = deck.work_area(self.root)
            w = min(w, x1 - x0 - 20); h = min(h, y1 - y0 - 60)
            x = max(x0, min(x, x1 - w)); y = max(y0, min(y, y1 - h - 40))
            geo = '%dx%d+%d+%d' % (w, h, x, y)
        t.geometry(geo)
        def close(e=None):
            try: self.help_geo = '%dx%d+%d+%d' % (t.winfo_width(), t.winfo_height(), t.winfo_x(), t.winfo_y())
            except tk.TclError: pass
            self.save_settings()
            try: t.destroy()
            except tk.TclError: pass
            self.help_win = None
        top = tk.Frame(t, bg=deck.TOPBG, highlightthickness=1, highlightbackground=deck.EDGE); top.pack(fill='x')
        tk.Label(top, text='Esc: close   click a topic   More: the deep dive, in place', fg=deck.DIM, bg=deck.TOPBG,
                 font=(MONO, 9)).pack(side='left', padx=12, pady=6)
        foot = tk.Frame(t, bg=deck.TOPBG, highlightthickness=1, highlightbackground=deck.EDGE); foot.pack(side='bottom', fill='x')
        deck._button(foot, 'Close', close, self, small=True).pack(side='right', padx=12, pady=6)
        mid = tk.Frame(t, bg=deck.BG); mid.pack(fill='both', expand=True, padx=10, pady=10)
        lf = tk.Frame(mid, bg=deck.PANEL, highlightthickness=1, highlightbackground=deck.EDGE); lf.pack(side='left', fill='y')
        tk.Label(lf, text='TOPICS', fg=deck.DIM, bg=deck.PANEL, font=(MONO, 8), anchor='w').pack(fill='x', padx=10, pady=(6, 2))
        side = tk.Listbox(lf, bg=deck.PANEL, fg=g, selectbackground=darkmenu.SEL, selectforeground=hi, activestyle='none',
                          font=(MONO, 11), width=28, borderwidth=0, highlightthickness=0, exportselection=False)
        side.pack(side='left', fill='y', padx=(6, 6), pady=(0, 8))
        for _, title, _ in help_text.TOPICS:
            side.insert('end', ' ' + title)
        rf = tk.Frame(mid, bg=bg, highlightthickness=1, highlightbackground=deck.EDGE2); rf.pack(side='left', fill='both', expand=True, padx=(8, 0))
        sb = darkmenu.DScroll(rf, bg=bg); sb.pack(side='right', fill='y', padx=(0, 3), pady=3)
        tx = tk.Text(rf, bg=bg, fg=txt, wrap='word', borderwidth=0, highlightthickness=0, padx=16, pady=12,
                     font=(SANS, 11), spacing1=2, spacing3=6, cursor='arrow', yscrollcommand=sb.set,
                     selectbackground=darkmenu.SEL, inactiveselectbackground=darkmenu.SEL)
        tx.pack(side='left', fill='both', expand=True)
        sb.config(command=tx.yview)
        tx.tag_configure('h1', font=(MONO, 18, 'bold'), foreground=hi, spacing3=10)
        tx.tag_configure('h2', font=(MONO, 13, 'bold'), foreground=hi, spacing1=12, spacing3=4)
        tx.tag_configure('item', font=(SANS, 11, 'bold'), foreground=hi, spacing1=8, spacing3=0)
        tx.tag_configure('ind', lmargin1=22, lmargin2=22)
        tx.tag_configure('b', font=(SANS, 11, 'bold'), foreground=hi)
        tx.tag_configure('link', foreground=g, underline=True, lmargin1=22, lmargin2=22)
        tx.tag_bind('link', '<Enter>', lambda e: tx.config(cursor='hand2'))
        tx.tag_bind('link', '<Leave>', lambda e: tx.config(cursor='arrow'))
        tx.tag_configure('deep', lmargin1=22, lmargin2=22, foreground='#a9c2b6', background=deck.PANEL,
                         font=(SANS, 10), spacing1=4, spacing3=8)
        def put(text, *tags):                                   # (*word* = bold)
            for i, part in enumerate(re.split(r'\*([^*]+)\*', text)):
                tx.insert('end', part, tags + (('b',) if i % 2 else ()))
        def show(key):
            idx = next((i for i, (k, _, _) in enumerate(help_text.TOPICS) if k == key), 0)
            side.selection_clear(0, 'end'); side.selection_set(idx); side.see(idx)
            _, title, blocks = help_text.TOPICS[idx]
            tx.config(state='normal'); tx.delete('1.0', 'end')
            tx.insert('end', title + '\n', 'h1')
            for n, b in enumerate(blocks):
                if b[0] == 'p':
                    put(b[1] + '\n')
                elif b[0] == 'h':
                    tx.insert('end', b[1] + '\n', 'h2')
                elif b[0] == 'item':
                    tx.insert('end', b[1] + '\n', 'item'); put(b[2] + '\n', 'ind')
                elif b[0] == 'link':                                # (a click: the browser)
                    tag = 'link%d' % n
                    tx.insert('end', '→ ' + b[1] + '\n', ('link', tag))
                    tx.tag_bind(tag, '<Button-1>', lambda e, u=b[2]: __import__('webbrowser').open(u))
                elif b[0] == 'more':
                    tag = 'more%d' % n
                    btn = tk.Label(tx, text='▸  More: ' + b[1], bg=bg, fg=g, cursor='hand2',
                                   font=(SANS, 10, 'underline'))
                    def flip(e, tag=tag, btn=btn, title=b[1]):
                        hidden = tx.tag_cget(tag, 'elide') in ('1', 'true', True)
                        tx.tag_configure(tag, elide=not hidden)
                        btn.config(text=('▾  ' if hidden else '▸  More: ') + title)
                    btn.bind('<Button-1>', flip)
                    tx.insert('end', '   ', 'ind'); tx.window_create('end', window=btn); tx.insert('end', '\n')
                    put(b[2] + '\n', 'deep', tag)
                    tx.tag_configure(tag, elide=True)
            tx.config(state='disabled'); tx.yview_moveto(0)
        self.help_show = show
        side.bind('<<ListboxSelect>>', lambda e: side.curselection() and show(help_text.TOPICS[side.curselection()[0]][0]))
        t.bind('<Escape>', close)
        t.protocol('WM_DELETE_WINDOW', close)
        tx.bind('<MouseWheel>', lambda e: tx.yview_scroll(-3 * self.wheel_steps(e), 'units'))
        show(topic)
        deck.reveal(t, lambda: deck.no_close_button(t))
    def controls_window(self):
        """Controls > Keyboard and controllers: per player a controller (only the connected ones are listed, by their own
        names; one player's controller is not offered to the other) and the keys - both work at once.
        Click a box, then press a key / a controller button, or push the stick the way the box says;
        Shift+click adds a second; right click clears (a stick box: back to the controller's default).
        Each controller keeps its own mapping and dead zone; the test field shows what the Vectrex gets.
        Shortcut keys (F11, Esc, Page Up / Down, Ctrl+...) can not be taken."""
        if getattr(self, 'ctl_win', None):
            try: self.ctl_win.lift(); return
            except tk.TclError: pass
        inp = self.inp
        g, dim, bg, hi, off = deck.G, '#5f8a74', deck.BODY, deck.HI, '#2c4538'   # (styled as the Config window)
        f9 = (MONO, 10)
        P = ('p1', 'p2')
        col = lambda n, m=0: 1 + 2 * n + m
        R = lambda r: 2 * r                                     # (the grid's rows: a section line between)
        t = tk.Toplevel(self.root, bg=deck.BG); self.ctl_win = t
        t.withdraw()                                            # (shown once built, in its place)
        t.title('Controls'); t.transient(self.root); t.resizable(False, False)
        top = tk.Frame(t, bg=deck.TOPBG, highlightthickness=1, highlightbackground=deck.EDGE); top.pack(fill='x')
        tk.Label(top, text='Esc: close   click a box, then a key or a button   right click: clear', fg=deck.DIM,
                 bg=deck.TOPBG, font=(MONO, 9)).pack(side='left', padx=(12, 6), pady=6)
        how = ("Click a box, then press a key or a controller button, or push the stick the way the row says. Shift+click: "
               "add a second. Right click: clear (a stick box: back to the default axis).\n\n"
               "Stick bars: the ring is the controller's stick; drag the inner handles for the dead zone, the outer ones for "
               "the endpoint (where the Vectrex stick is already full); right click: back to the default.\n\n"
               "Test: the square is the full stick, the dark one the dead zone, the dashed one the endpoints; the ring is the "
               "controller's stick, the dot what the Vectrex gets. Keyboard and controller work together: the buttons add up, "
               "a direction key overrides the stick on its axis.\n\n"
               "Not allowed: F11, Esc, Page Up / Down, + - 0 9, P L O C and Ctrl+... (the emulator's shortcuts).")
        him = deck.info_mark(top, deck.TOPBG, how); him.pack(side='left')
        hl = tk.Label(top, text=' how it works', fg=deck.DIM, bg=deck.TOPBG, font=(MONO, 9)); hl.pack(side='left')
        deck.Tip(him, how)
        sc = deck.Scroller(t, deck.BG); sc.frame.pack(padx=10, pady=(10, 0)); sc.bind_wheel(t)   # (a short screen: it scrolls)
        area = tk.Frame(sc.holder, bg=bg, highlightthickness=1, highlightbackground=deck.EDGE2); area.pack()
        body = tk.Frame(area, bg=bg); body.pack(padx=12, pady=10)
        def section(r, caption):
            """a caption and a line above grid row r"""
            sf = tk.Frame(body, bg=bg); sf.grid(row=R(r) - 1, column=0, columnspan=5, sticky='ew', pady=(6, 1) if caption else (4, 2))
            if caption:                                         # (none: only the line - the row's own name says it)
                tk.Label(sf, text=caption, fg=deck.DIM, bg=bg, font=(MONO, 8)).pack(side='left', padx=(4, 8))
            tk.Frame(sf, bg=deck.EDGE, height=1).pack(side='left', fill='x', expand=True, pady=(2, 0))
        inp.refresh_devices()
        for n, text in enumerate(('Player 1 (1st port)', 'Player 2 (2nd port)')):
            tk.Label(body, text=text, fg=hi, bg=bg, font=f9).grid(row=R(0), column=col(n), columnspan=2, sticky='w', padx=4)
        # the controllers
        tk.Label(body, text='Controller', fg=dim, bg=bg, font=f9).grid(row=R(1), column=0, sticky='w', padx=4)
        menus = {}
        section(1, '')
        for n, p in enumerate(P):
            v = tk.StringVar()
            om = tk.Label(body, textvariable=v, bg=deck.PANEL, fg=g, font=f9, width=38, anchor='w', padx=8, pady=2,
                          cursor='hand2', highlightthickness=1, highlightbackground='#3d6b55')
            dm = darkmenu.DMenu(om)
            om.bind('<Button-1>', lambda e, om=om, dm=dm: dm.post(om.winfo_rootx(), om.winfo_rooty() + om.winfo_height(), t))
            om.grid(row=R(1), column=col(n), columnspan=2, sticky='w', padx=4, pady=4)
            menus[p] = (v, om, dm)
        def dev_options(p):
            """[(id, name)]: keyboard only, the connected controllers the other player does not have,
            and this player's own when it is unplugged"""
            o = inp.resolve(inp.other(p))
            opts = [('keyboard', 'Keyboard only')] + [(d['id'], d['name']) for d in inp._devs if not o or d['id'] != o['id']]
            cur = inp.dev[p]
            if cur not in ('keyboard', 'auto') and all(i != cur for i, _ in opts):
                opts.append((cur, inp.map(cur).get('name', cur) + ' - not connected'))
            return opts
        def fill_menus():
            for p in P:
                v, om, m = menus[p]
                opts = dev_options(p)
                m.delete(0, 'end')
                for i, nm in opts:
                    m.add_command(label=nm, command=lambda p=p, i=i: set_dev(p, i))
                v.set(next((nm for i, nm in opts if i == inp.dev[p]), opts[0][1]))
        def set_dev(p, i):
            inp.set_dev(p, i); cap['what'] = None
            fill_menus(); refresh(); self.save_settings()
        section(2, 'BUTTONS AND STICK')
        for n in range(2):
            for m, text in enumerate(('Keyboard', 'Controller')):
                tk.Label(body, text=text, fg=dim, bg=bg, font=f9).grid(row=R(2), column=col(n, m), sticky='w', padx=4)
        boxes = {}
        cap = {'what': None}
        def axis_text(d, m, which):
            a, flip = m[which], m[which + 'flip']
            name = XI_AXIS_NAMES.get(a, a) if d['kind'] == 'xi' else '%s axis' % a
            return name + (' (rev)' if flip else '')
        def pad_text(p, k):
            d = inp.resolve(p)
            if not d:
                return '-'
            m = inp.map(d['id'])
            if m['mode'] == 'analog':
                if k in ('up', 'down'):
                    return axis_text(d, m, 'y')
                if k in ('left', 'right'):
                    return axis_text(d, m, 'x')
                if k == 'half':
                    return '(analog)'
            return ', '.join(('button %s' % x[1:]) if x.startswith('J') else x for x in m[k]) or '-'
        def pad_live(p, k):
            d = inp.resolve(p)
            return bool(d) and (k != 'half' or inp.map(d['id'])['mode'] == 'buttons')
        def key_text(p, k):
            return ', '.join(nm for _, nm in inp.keys[p][k]) or '-'
        def refresh():
            for (p, k, kind), w in boxes.items():
                if cap['what'] == (p, k, kind):
                    continue
                live = kind == 'key' or pad_live(p, k)
                w.configure(text=key_text(p, k) if kind == 'key' else pad_text(p, k), fg=g if live else off,
                            highlightbackground='#3d6b55' if live else off, cursor='hand2' if live else '')
            for p in P:                                     # (the stick: analog / buttons, link X and Y)
                d = inp.resolve(p); ana, btns, link = toggles[p]
                m = inp.map(d['id']) if d else None
                for w, on in ((ana, m and m['mode'] == 'analog'), (btns, m and m['mode'] == 'buttons')):
                    w.configure(fg=(hi if on else dim) if m else off, bg='#123' if on else bg,
                                highlightbackground='#3d6b55' if m else off, cursor='hand2' if m else '')
                lk = m and m['mode'] == 'analog'
                link.configure(text=('[x]' if m and m['link'] else '[ ]') + ' link X and Y', fg=g if lk else off,
                               cursor='hand2' if lk else '')
        def start(p, k, kind, add=False):
            d = inp.resolve(p)
            if kind == 'pad' and not pad_live(p, k):
                return
            analog = bool(d) and inp.map(d['id'])['mode'] == 'analog'
            cap.update(what=(p, k, kind), add=add, t=time.perf_counter())
            refresh()
            if kind == 'key':
                prompt = 'press a key...'
            elif analog and k in ('up', 'down', 'left', 'right'):
                prompt = 'push the stick %s...' % k
            else:
                prompt = 'press a button...'
            boxes[(p, k, kind)].configure(text=prompt, fg=hi, highlightbackground=g)
            if kind == 'pad':
                st = inp.pad_state(d)
                cap['base'] = st['buttons'] if st else set()
                cap['axes'] = dict(st['axes']) if st else {}
                poll_pad()
        def poll_pad():
            w = cap['what']
            if not w or w[2] != 'pad' or not t.winfo_exists():
                return
            p, k, _ = w
            d = inp.resolve(p)
            st = inp.pad_state(d)
            if st and k in ('up', 'down', 'left', 'right') and inp.map(d['id'])['mode'] == 'analog':
                # the axis that moved most from where it was: the stick's x (left / right) or y (up / down)
                moved = [(abs(v - cap['axes'].get(a, v)), a, v - cap['axes'].get(a, v)) for a, v in st['axes'].items()]
                big = max(moved, default=(0, None, 0))
                if big[0] > 0.5:
                    _, a, delta = big
                    m = inp.map(d['id'])
                    which = 'y' if k in ('up', 'down') else 'x'
                    o = 'x' if which == 'y' else 'y'
                    if m[o] == a:                       # (the other way had that axis: they swap)
                        m[o], m[o + 'flip'] = m[which], False
                    want = 1.0 if k in ('up', 'right') else -1.0
                    m[which] = a
                    m[which + 'flip'] = delta * inp.natural(d, which) * want < 0
                    cap['what'] = None; refresh(); self.save_settings(); return
            elif st:
                new = st['buttons'] - cap['base']
                if new:
                    b = sorted(new, key=lambda x: (len(x), x))[0]
                    m = inp.map(d['id'])
                    for k2 in CTRL_INPUTS:                      # (a button does one thing)
                        if b in m[k2]: m[k2].remove(b)
                    m[k] = (m[k] if cap.get('add') else []) + [b]
                    cap['what'] = None; refresh(); self.save_settings(); return
                cap['base'] &= st['buttons']
            if time.perf_counter() - cap['t'] > 8.0:
                cap['what'] = None; refresh(); return
            t.after(30, poll_pad)
        def key_pressed(e):
            w = cap['what']
            if not w or w[2] != 'key':
                return
            p, k, _ = w
            vk = e.keycode if IS_WIN else osdep.vk_of(e.keysym)
            if not vk:
                return 'break'
            box = boxes[w]
            if vk in RESERVED_VK or e.state & 0x4:
                name = RESERVED_VK.get(vk, 'Ctrl+' + e.keysym)
                box.configure(text='%s is a shortcut' % name, fg='#e93')
                t.after(1200, lambda: (cap.update(what=None), refresh()))
                return 'break'
            name = e.keysym
            name = {'Shift_L': 'Shift', 'Shift_R': 'Shift', 'Alt_L': 'Alt', 'Alt_R': 'Alt', 'space': 'Space',
                    'Return': 'Enter', 'BackSpace': 'Backspace'}.get(name, name)
            name = name.upper() if len(name) == 1 else name.replace('_', ' ')
            for pp in P:                                        # (a key does one thing)
                for kk in CTRL_INPUTS:
                    inp.keys[pp][kk] = [x for x in inp.keys[pp][kk] if x[0] != vk]
            inp.keys[p][k] = (inp.keys[p][k] if cap.get('add') else []) + [(vk, name)]
            cap['what'] = None; refresh(); self.save_settings()
            return 'break'
        def clear(p, k, kind):
            d = inp.resolve(p)
            if kind == 'key':
                inp.keys[p][k] = []
            elif d and inp.map(d['id'])['mode'] == 'buttons':
                inp.map(d['id'])[k] = []
            elif d and k in ('up', 'down', 'left', 'right'):  # (a stick box: the controller's default axis)
                which = 'y' if k in ('up', 'down') else 'x'
                m, dm = inp.map(d['id']), default_map(d['id'])
                m[which], m[which + 'flip'] = dm[which], False
                if m['x'] == m['y']:
                    o = 'x' if which == 'y' else 'y'
                    m[o], m[o + 'flip'] = dm[o], False
            elif d and k in ('b1', 'b2', 'b3', 'b4'):
                inp.map(d['id'])[k] = []
            cap['what'] = None; refresh(); self.save_settings()
        for r, k in enumerate(CTRL_INPUTS):
            tk.Label(body, text=CTRL_NAMES[k], fg=g, bg=bg, font=f9).grid(row=R(3 + r), column=0, sticky='w', padx=4, pady=2)
            for n, p in enumerate(P):
                for m, kind in enumerate(('key', 'pad')):
                    w = tk.Label(body, text='', fg=g, bg=bg, font=f9, width=18, anchor='w', padx=6,
                                 highlightthickness=1, highlightbackground='#3d6b55')
                    w.grid(row=R(3 + r), column=col(n, m), sticky='w', padx=4, pady=2)
                    w.bind('<Button-1>', lambda e, p=p, k=k, kind=kind: start(p, k, kind, bool(e.state & 1)))
                    w.bind(RCLICK, lambda e, p=p, k=k, kind=kind: clear(p, k, kind))
                    boxes[(p, k, kind)] = w
        # the stick (the player's controller's): analog or on buttons; per axis a bar with the stick on it
        # (ring) and two handles to drag: the dead zone (inner) and the endpoint (outer: where full
        # deflection is reached, for sticks with a long travel); link: X and Y move together
        row = 3 + len(CTRL_INPUTS)
        section(row, '')
        tk.Label(body, text='Stick', fg=g, bg=bg, font=f9).grid(row=R(row), column=0, sticky='w', padx=4, pady=(2, 2))
        toggles = {}
        def ctl_map(p):
            d = inp.resolve(p)
            return inp.map(d['id']) if d else None
        def set_mode(p, mode):
            m = ctl_map(p)
            if m and m['mode'] != mode:
                m['mode'] = mode; cap['what'] = None; refresh(); self.save_settings()
        def toggle_link(p):
            m = ctl_map(p)
            if m and m['mode'] == 'analog':
                m['link'] = not m['link']
                if m['link']:                                   # (linked: Y takes X's settings)
                    m['dzy'], m['epy'] = m['dzx'], m['epx']
                refresh(); self.save_settings()
        for n, p in enumerate(P):
            f = tk.Frame(body, bg=bg); f.grid(row=R(row), column=col(n), columnspan=2, sticky='w', padx=4, pady=(2, 2))
            ws = []
            for mode, text in (('analog', 'analog stick'), ('buttons', 'buttons')):
                w = tk.Label(f, text=text, fg=g, bg=bg, font=f9, padx=8, highlightthickness=1, highlightbackground='#3d6b55')
                w.pack(side='left'); w.bind('<Button-1>', lambda e, p=p, mode=mode: set_mode(p, mode)); ws.append(w)
            link = tk.Label(f, text='', fg=g, bg=bg, font=f9); link.pack(side='left', padx=(18, 0))
            link.bind('<Button-1>', lambda e, p=p: toggle_link(p))
            toggles[p] = ws + [link]
        BW, BH, BM = 436, 46, 14                                # (a bar canvas: width, height, side margin)
        bx = lambda v: BW / 2 + v * (BW / 2 - BM)
        bars = {}
        def bar_pos(e):
            return min(1.0, abs((e.x - BW / 2) / (BW / 2 - BM)))
        def bar_press(p, a, e):
            m = ctl_map(p)
            if not m or m['mode'] != 'analog':
                return
            v = bar_pos(e)
            cap['drag'] = (p, a, 'ep' if abs(v - m['ep' + a]) < abs(v - m['dz' + a]) else 'dz')
            bar_drag(e)
        def bar_drag(e):
            dr = cap.get('drag')
            m = dr and ctl_map(dr[0])
            if not m:
                return
            p, a, h = dr
            v = round(bar_pos(e), 2)
            for ax in (('x', 'y') if m['link'] else (a,)):
                if h == 'ep':
                    m['ep' + ax] = max(m['dz' + ax] + 0.1, min(1.0, v))
                else:
                    m['dz' + ax] = max(0.0, min(0.5, m['ep' + ax] - 0.1, v))
        def bar_release(e):
            if cap.pop('drag', None):
                self.save_settings()
        def bar_reset(p, a):                                    # (right click: the default dead zone, full travel)
            m = ctl_map(p)
            if m and m['mode'] == 'analog':
                for ax in (('x', 'y') if m['link'] else (a,)):
                    m['dz' + ax], m['ep' + ax] = DEFAULT_DEADZONE, 1.0
                self.save_settings()
        for r, a in enumerate(('x', 'y')):
            tk.Label(body, text='%s axis' % a.upper(), fg=g, bg=bg, font=f9).grid(row=R(row + 1 + r), column=0, sticky='w', padx=4, pady=2)
            for n, p in enumerate(P):
                cv = tk.Canvas(body, width=BW, height=BH, bg=bg, highlightthickness=0)
                cv.grid(row=R(row + 1 + r), column=col(n), columnspan=2, sticky='w', padx=4, pady=2)
                cv.bind('<Button-1>', lambda e, p=p, a=a: bar_press(p, a, e))
                cv.bind('<B1-Motion>', bar_drag)
                cv.bind('<ButtonRelease-1>', bar_release)
                cv.bind(RCLICK, lambda e, p=p, a=a: bar_reset(p, a))
                bars[(p, a)] = cv
        def draw_bar(cv, a, m, raw, out):
            cv.delete('all')
            y0, y1 = 25, 39
            if not m or m['mode'] != 'analog':
                cv.create_rectangle(BM, y0, BW - BM, y1, outline=off)
                cv.create_text(BM, 8, text='-' if not m else 'stick on buttons', fill=off, font=f9, anchor='w')
                return
            dz, ep = m['dz' + a], m['ep' + a]
            cv.create_rectangle(BM, y0, BW - BM, y1, outline='#3d6b55')
            cv.create_rectangle(bx(-dz), y0 + 1, bx(dz), y1 - 1, fill='#0c1712', outline='')
            cv.create_rectangle(BM + 1, y0 + 1, bx(-ep), y1 - 1, fill='#13221b', outline='')      # (beyond the
            cv.create_rectangle(bx(ep), y0 + 1, BW - BM - 1, y1 - 1, fill='#13221b', outline='')  #  endpoints)
            if out:
                cv.create_rectangle(min(bx(0), bx(out * ep)), y0 + 4, max(bx(0), bx(out * ep)), y1 - 4, fill=g, outline='')
            for v in (-dz, dz):
                cv.create_rectangle(bx(v) - 1, y0 - 3, bx(v) + 1, y1 + 3, fill=g, outline='')
            for v in (-ep, ep):
                cv.create_rectangle(bx(v) - 2, y0 - 6, bx(v) + 2, y1 + 5, fill=hi, outline='')
            if raw is not None:
                cv.create_oval(bx(raw) - 6, (y0 + y1) / 2 - 6, bx(raw) + 6, (y0 + y1) / 2 + 6, outline=dim)
            cv.create_text(BM, 8, anchor='w', fill=g, font=(MONO, 9),
                           text='in %d %%  out %d' % (round((raw or 0) * 100), round(out * 127)))
            cv.create_text(BW - BM, 8, anchor='e', fill=g, font=(MONO, 9),
                           text='dead zone %d %%  end %d %%' % (round(dz * 100), round(ep * 100)))
        # the test field: what the Vectrex gets from the keys and the controller
        row += 3
        section(row, 'TEST: WHAT THE VECTREX GETS')
        tk.Label(body, text='Test', fg=g, bg=bg, font=f9).grid(row=R(row), column=0, sticky='nw', padx=4, pady=(2, 2))
        S, C = 48, 56                                           # (the square's half size, its centre)
        tests = {}
        for n, p in enumerate(P):
            cv = tk.Canvas(body, width=330, height=2 * C, bg=bg, highlightthickness=0)
            cv.grid(row=R(row), column=col(n), columnspan=2, sticky='w', padx=4, pady=(2, 2))
            cv.create_rectangle(C - S, C - S, C + S, C + S, outline='#3d6b55')
            cv.create_line(C - S, C, C + S, C, fill='#1c2e25'); cv.create_line(C, C - S, C, C + S, fill='#1c2e25')
            it = dict(dz=cv.create_rectangle(C, C, C, C, outline='#2c4538', fill='#0c1712'),
                      ep=cv.create_rectangle(C, C, C, C, outline=dim, dash=(3, 3)),
                      raw=cv.create_oval(0, 0, 0, 0, outline=dim, width=1),
                      out=cv.create_oval(0, 0, 0, 0, fill=hi, outline=''),
                      lamps=[], text=cv.create_text(2 * C + 14, C + 34, text='', fill=g, font=f9, anchor='w'))
            for i in range(4):
                x = 2 * C + 22 + i * 44
                it['lamps'].append(cv.create_oval(x - 13, C - 30, x + 13, C - 4, outline=g, width=1))
                cv.create_text(x, C - 17, text=str(i + 1), fill=g, font=f9)
            tests[p] = (cv, it)
        row -= 1
        bar = tk.Frame(t, bg=deck.TOPBG, highlightthickness=1, highlightbackground=deck.EDGE)   # (the foot, as Config's)
        def test():
            if not t.winfo_exists():
                return
            if time.perf_counter() - cap.get('scan', -9) > 1.0:   # (controllers plugged in / out)
                cap['scan'] = time.perf_counter()
                known = [d['id'] for d in inp._devs]
                inp.refresh_devices()
                if known != [d['id'] for d in inp._devs]:
                    fill_menus(); refresh()
            inp.update_focus()
            for p in P:
                cv, it = tests[p]
                jx, jy, btn, raw = inp.read_player(p)
                m = ctl_map(p)
                ana = bool(m) and m['mode'] == 'analog'
                zx, zy = (S * m['dzx'], S * m['dzy']) if ana else (0, 0)
                ex, ey = (S * m['epx'], S * m['epy']) if ana else (0, 0)
                cv.coords(it['dz'], C - zx, C - zy, C + zx, C + zy)
                cv.coords(it['ep'], C - ex, C - ey, C + ex, C + ey)
                for a, r in (('x', raw[0] if raw else None), ('y', raw[1] if raw else None)):
                    draw_bar(bars[(p, a)], a, m, r if ana else None,
                             shape(r, m['dz' + a], m['ep' + a]) if ana and r is not None else 0.0)
                if raw:
                    x, y = C + raw[0] * S, C - raw[1] * S
                    cv.coords(it['raw'], x - 7, y - 7, x + 7, y + 7)
                else:
                    cv.coords(it['raw'], 0, 0, 0, 0)
                x, y = C + jx / 127.0 * S, C - jy / 127.0 * S
                cv.coords(it['out'], x - 4, y - 4, x + 4, y + 4)
                for i, lamp in enumerate(it['lamps']):
                    cv.itemconfigure(lamp, fill=hi if btn & (1 << i) else '')
                cv.itemconfigure(it['text'], text='x %+4d   y %+4d' % (jx, jy))
            t.after(30, test)
        def reset():
            inp.reset(); cap['what'] = None
            fill_menus(); refresh(); self.save_settings()
        def close():
            cap['what'] = None
            try: self.ctl_pos = (t.winfo_x(), t.winfo_y())     # (it opens there next time)
            except tk.TclError: pass
            self.save_settings()
            try: t.destroy()
            except tk.TclError: pass
            self.ctl_win = None
        def layout(kind):
            """player 1's buttons 1-4 on the keyboard: a cross under the left hand (W A S D: left, top, bottom,
            right) or a row as on the controller (A S D F)"""
            keys = {'cross': ((0x41, 'A'), (0x57, 'W'), (0x53, 'S'), (0x44, 'D')),
                    'row': ((0x41, 'A'), (0x53, 'S'), (0x44, 'D'), (0x46, 'F'))}[kind]
            for i, k in enumerate(('b1', 'b2', 'b3', 'b4')):
                inp.keys['p1'][k] = [keys[i]]
            cap['what'] = None; refresh(); self.save_settings()
        tk.Label(bar, text='Player 1 buttons:', fg=deck.DIM, bg=deck.TOPBG, font=(MONO, 9)).pack(side='left', padx=(12, 4), pady=6)
        for text, kind in (('cross W A S D', 'cross'), ('row A S D F', 'row')):
            deck._button(bar, text, lambda k=kind: layout(k), self, small=True).pack(side='left', padx=3)
        deck._button(bar, 'Close', close, self, small=True).pack(side='right', padx=12)
        deck._button(bar, 'Reset to defaults', reset, self, small=True).pack(side='right')
        section(row + 4, 'OPTIONS')
        opts = tk.Frame(body, bg=bg); opts.grid(row=R(row + 4), column=0, columnspan=5, sticky='w', pady=(2, 0))
        for text, get, cmd, info in (
                ('Mouse steers player 1', lambda: self.mouse_stick, self.toggle_mouse_stick,
                 "The pointer's place on the picture is the stick (from the middle); left button = button 4, right = "
                 "button 1. A touchpad works too."),
                ('TV mode shortcuts', lambda: self.pad_shortcuts, self.toggle_pad_shortcuts,
                 "From the sofa: hold the stick one way with all four buttons for a second - up: the ROM browser, down: "
                 "RESET, left: port 2 VecVox / joystick, right: the overlay. Switch off for a game that uses that combination.")):
            v = tk.BooleanVar(value=bool(get()))
            of = tk.Frame(opts, bg=bg); of.pack(side='left', padx=(4, 30))   # (side by side: one row)
            cb = tk.Checkbutton(of, text=text, variable=v, command=cmd, fg=g, bg=bg, selectcolor=bg, activebackground=bg,
                                activeforeground=hi, font=f9, anchor='w', highlightthickness=0, bd=0); cb.pack(side='left')
            im = deck.info_mark(of, bg, info); im.pack(side='left', padx=(4, 0))
            deck.Tip(im, info)
        bar.pack(fill='x', pady=(10, 0))
        t.bind('<KeyPress>', key_pressed)
        t.bind('<Escape>', lambda e: (cap.update(what=None), refresh(), 'break')[2] if cap['what'] else close())
        t.protocol('WM_DELETE_WINDOW', close)
        fill_menus(); refresh(); test()
        sc.fit_window(t)
        t.update_idletasks()
        pos = getattr(self, 'ctl_pos', None)                    # (where it was last time, if still on a screen)
        vx, vy = t.winfo_vrootx(), t.winfo_vrooty()
        vw, vh = max(t.winfo_screenwidth(), t.winfo_vrootwidth()), max(t.winfo_screenheight(), t.winfo_vrootheight())
        if pos and vx - 50 <= pos[0] <= vx + vw - 100 and vy - 10 <= pos[1] <= vy + vh - 60:
            t.geometry('+%d+%d' % pos)
        else:
            r = self.root
            t.geometry('+%d+%d' % (r.winfo_rootx() + max(0, (r.winfo_width() - t.winfo_reqwidth()) // 2),
                                   r.winfo_rooty() + max(0, (r.winfo_height() - t.winfo_reqheight()) // 3)))
        deck.reveal(t, lambda: (deck.on_screen(t), deck.no_close_button(t)))
        t.focus_force()
    def set_cart_hw(self, k):
        """Vectrex > Cartridge hardware: Auto = the board the ROM's size calls for (64K PB6 carts,
        Vectorblade's 4 x 48K flash, the 512K latch flash, Sean Kelly's Multi-Cart), or one board for every
        ROM; Off = a bone-stock Vectrex: every ROM a plain 32K cartridge. The cartridge is put in again (a
        power cycle) with the new setting."""
        self.cart_hw = k
        self.restart(self.args.rom)
        self.show_look('cartridge: %s' % CART_HW[k].upper())
    def port2_auto(self, rom):
        """what is in port 2 for this game: the player's choice - or, with the joystick there, the accessory the game
        needs (port2_needed: the 3D Imager, the light pen), for this game only; a choice made by hand for this game
        stays"""
        user = getattr(self, 'speech_user', getattr(self, 'speech', 'off'))
        if not getattr(self, 'p2_auto', True):                  # (switched off: port 2 holds what was chosen, always)
            return user
        own = getattr(self, 'p2_games', {}).get(os.path.basename(rom)) if rom else None
        if own in PORT2 and not (own in ('vecvoice', 'vecvox') and not sp_rom()):
            return own                                          # (chosen by hand for this game: this game only)
        need = port2_needed(rom)
        return need if (need and user == 'off') else user
    def set_speech(self, k):
        """Vectrex > Controller port 2: the second joystick, or a speech accessory - the VecVoice (an
        SP0256-AL2) or the VecVox (a SpeakJet, spoken here with the SP0256's voice at the SpeakJet's
        pitch and lengths). Both need the SP0256-AL2 ROM in the bios folder (sp0256-al2.bin, from
        SP_ROM_URL); the Vectrex is switched off and on with the new setting."""
        if self.net_busy():                                     # (online - hosting, joining, waiting or playing: port 2
            self.net_flash('ONLINE: PORT 2 IS PLAYER 2', 'THE JOYSTICK STAYS IN',   #  is the other player's controller)
                           'UNTIL YOU LEAVE', secs=4)
            return
        if Core.veclink:                                        # (the VecLink cable is in port 2: nothing else fits)
            self.flash('PORT 2: VECLINK CABLE IN', 'UNPLUG IT FIRST' if not self.veclink_b() else
                       'UNPLUG IT IN VECTREX A', '(ONLINE > TEST VECLINK ON THIS PC)', secs=4)
            return
        if k in ('vecvoice', 'vecvox') and not sp_rom():
            self.speech_rom_help()
            return
        if getattr(self, 'p2_auto', True) and self.args.rom:    # (auto on: for this game only - the next game gets
            self.speech = k                                     #  what it needs, or the player's own choice)
            self.p2_games[os.path.basename(self.args.rom)] = k
            self.save_settings()
        else:
            self.speech = self.speech_user = k                  # (auto off, or no cartridge: every game, as a real Vectrex)
        if not self.port2_live(k):                              # (as on a Vectrex: plugged in while the game runs - the
            self.restart(self.args.rom)                         #  owner, 2026-11-02; else the old power cycle)
        dk = getattr(self, 'deck', None)                        # (Config open on Cartridge: the 3D Imager's rows come or go)
        if dk is not None and getattr(dk, 'strip', None) == 'Ports':
            try: dk.t.after_idle(lambda: dk.show('Ports'))
            except Exception: pass   # noqa
        self.show_look('port 2: %s' % PORT2[k].upper())
        self.flash('CONTROLLER PORT 2:', {'off': 'JOYSTICK', 'vecvoice': 'VECVOICE SPEECH', 'vecvox': 'VECVOX SPEECH',
                                          'imager': '3D IMAGER', 'lightpen': 'LIGHT PEN (THE MOUSE)'}[k])
    def port2_live(self, k):
        """controller port 2's device changed while the game runs (core vt_set_analog 27, p2_set): no power cycle.
        False when the running core cannot (none, stopped, or one started before it could load the speech ROM)"""
        core, run = getattr(self, 'core', None), getattr(self, 'run', None)
        if core is None or run is None or run.error or not getattr(run, 'power', True):
            return False
        if k in ('vecvoice', 'vecvox') and not getattr(core, 'sp_loaded', False):
            return False
        code = {'off': 0, 'vecvox': 1, 'vecvoice': 2, 'lightpen': 6}.get(k)
        if k == 'imager':
            code = {'narrow': 3, 'mine': 4, 'coaster': 5}[imager_disc(self.args.rom)]
        if code is None:
            return False
        core.set_analog(27, code)
        run.crt.motor = k == 'imager'                           # (the 3D Imager: its motor's sound)
        if k != 'lightpen':
            self.pen_sent = None                                # (the pen's place: sent again when it is back)
        return True
    def speech_rom_help(self):
        """a speech module chosen without the speech ROM: a small window saying where to get it and where it
        goes, with buttons for the download page and the system folder (styled as the Config window)"""
        sysdir = os.path.join(ROOT, 'system')
        t = tk.Toplevel(self.root, bg=deck.BG); t.withdraw()
        t.title('Speech ROM needed'); t.transient(self.root); t.resizable(False, False)
        top = tk.Frame(t, bg=deck.TOPBG, highlightthickness=1, highlightbackground=deck.EDGE); top.pack(fill='x')
        tk.Label(top, text='Esc: close', fg=deck.DIM, bg=deck.TOPBG, font=(MONO, 9)).pack(side='left', padx=12, pady=6)
        bx = tk.Frame(t, bg=deck.PANEL, highlightthickness=1, highlightbackground=deck.EDGE); bx.pack(fill='x', padx=10, pady=(10, 0))
        tk.Label(bx, text='THE SP0256-AL2 SPEECH ROM', fg=deck.DIM, bg=deck.PANEL, font=(MONO, 8), anchor='w').pack(fill='x', padx=10, pady=(4, 0))
        text = ("The speech modules (VecVoice, VecVox) need the SP0256-AL2 speech ROM.\n"
                "It is (c) Microchip and can not come with the emulator, but it is a free download:\n\n"
                "1.  Download al2.bin from\n      %s\n"
                "2.  Put it in the system folder next to the program:\n      %s\n"
                "      (as al2.bin or sp0256-al2.bin)\n"
                "3.  Choose the speech module again (Controls > Port 2)." % (SP_ROM_URL, sysdir))
        tk.Label(bx, text=text, fg=deck.G, bg=deck.PANEL, font=(MONO, 10), justify='left', anchor='w').pack(padx=10, pady=(2, 10), anchor='w')
        foot = tk.Frame(t, bg=deck.TOPBG, highlightthickness=1, highlightbackground=deck.EDGE); foot.pack(fill='x', pady=(10, 0))
        def opened(target):
            try:
                if IS_WIN: os.startfile(target)
                else: subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', target])
            except Exception as e:                              # noqa
                print('could not open %s: %s' % (target, e))
        def folder():
            os.makedirs(sysdir, exist_ok=True); opened(sysdir)
        deck._button(foot, 'Open the download page', lambda: opened(SP_ROM_URL), self, small=True).pack(side='left', padx=(12, 6), pady=6)
        deck._button(foot, 'Open the system folder', folder, self, small=True).pack(side='left')
        deck._button(foot, 'Close', t.destroy, self, small=True).pack(side='right', padx=12)
        t.bind('<Escape>', lambda e: t.destroy())
        t.update_idletasks()
        deck.place(t, 'speech_rom', self, lambda: deck.no_close_button(t))
    def set_lib(self, on):
        """Display > Game list: the library (as the phone apps') or the simple list"""
        if self.browser:
            self.close_browser()
        self.lib_on = bool(on); self.save_settings(); self.show_look('game list: ' + ('library' if on else 'simple list'))
    def set_palette(self, v):
        """Display > Colours: 'blue' or 'green' (palette.py) - at once"""
        global PALETTE_SET
        PALETTE_SET = v; self.save_settings()
        n = palette.switch(self.root, v)                        # (at once - the owner, 2026-11-25: every open window recoloured,
        for w in [self.root] + [c for c in self.root.winfo_children() if isinstance(c, tk.Toplevel)]:   #  the title bars too;
            try: dark_title(w)                                  #  the deck and the OSD (OpenGL) read it at their next picture)
            except Exception: pass   # noqa
        print('colours: %s - %d colours changed' % (v, n))
        self.show_look('colours: %s' % v)
    def set_look2(self, v):
        """Tube > Look: 'vectrex', 'medium' or 'bright' (vecrender blook, look_s)"""
        if self.ren:
            self.ren.look2 = v; self.show_look('look: ' + {'bright': 'Bright', 'medium': 'Medium'}.get(v, 'Vectrex')); self.save_settings()
    def set_mains(self, hz):
        if self.ren:
            self.ren.mains_hz = hz; self.ren.wob_on = True
            self.show_look('mains_hz')
    def set_bend_type(self, i):
        if self.ren:
            self.ren.bend_type = i; self.ren.bend_on = True
            self.show_look('bend_type')

    # ---------------------------------------------------------------- the volume knob on screen
    def knob_reserve(self):
        """the strip below the picture (share of the picture height): the knob panel and (window) the
        OSD; the picture and the strip are one block (in the window it grows by the strip; in full screen
        + makes the block at most as high as the screen)"""
        return vecrender.PAD_TOP + vecrender.PAD_BOT + (vecrender.KNOB_STRIP - 0.635 * vecrender.KNOB_R if self.knob_on or self.fps_on or self.cart_on else 0.0)
    def toggle_strip(self, e=None):
        """View > Control deck: the strip below the picture - the OSD, P2 PORT, the cartridge, RESET and the
        volume knob - on / off at once (the window shrinks by it); back on: as it was before"""
        parts = ('fps_on', 'knob_on', 'cart_on')
        if any(getattr(self, k) for k in parts):
            self.strip_was = {k: getattr(self, k) for k in parts}
            for k in parts: setattr(self, k, False)
            self.close_browser()
        else:
            was = getattr(self, 'strip_was', None) or {k: True for k in parts}
            for k in parts: setattr(self, k, was[k])
        self.strip_changed()
        self.show_look('control deck ' + ('on' if self.knob_on or self.fps_on or self.cart_on else 'off'))
        return 'break'
    def toggle_knob(self, e=None):
        """K: the volume knob and RESET button on screen, bottom right, outside the picture"""
        self.knob_on = not self.knob_on
        self.strip_changed()
        return 'break'
    def strip_changed(self):
        """the knob or the OSD switched: the window grows / shrinks by the strip below the picture, the
        picture keeps its size"""
        if self.ren and hasattr(self.ren, 'map') and not self.full:
            ph = ALG_MAX_Y * self.ren.map[0] / self.px()           # (Tk's units)
            hw = int(ph * (1.0 + self.knob_reserve()))
            fit = self.fit_h
            if hw > fit:
                ph *= fit / float(hw); hw = fit
            self.root.geometry('%dx%d' % (int(ph * vecrender.VIEW_AW), hw + self.chrome_h()))
        self.root.update_idletasks()
        self.apply_scale()
        self.save_settings()
    def pic_rect(self):
        """the picture's (left, top, right, bottom) in window pixels"""
        if not (self.ren and hasattr(self.ren, 'map')):        # (the Tk canvas: the whole of it)
            return 0, 0, self.W, self.H
        s, ox, oy = self.ren.map
        return ox * s, oy * s, (ox + ALG_MAX_X) * s, (oy + ALG_MAX_Y) * s
    def knob_geom(self, raw=False):
        """(knob centre x, y, radius, RESET centre x) in window pixels: just below the picture, lined
        up with its right edge (see vecrender.KNOB_R) - the whole strip moved by strip_dx (raw: not)"""
        pl, pt, pr, pb = self.pic_rect()
        r = vecrender.KNOB_R * (pb - pt)
        ar = (pl + pr) / 2 + (vecrender.GLASS_DX + vecrender.ART_AW) * (pb - pt) / 2   # (the overlay's right edge)
        cx = ar - 2.4 * r + (0.0 if raw else self.strip_dx())   # (VOL ends at the overlay's right edge)
        cy = pb + vecrender.PAD_BOT * (pb - pt) + 1.8 * r   # (the labels' tops below the case as far as the black round it -
                                                                #  the same gap as on every side; the overlay lies on the case)
        return cx, cy, r, cx - 3.4 * r
    def hint_state(self):
        """a line or two in the middle of the picture when it needs saying: paused (how to go on)"""
        if not (self.ren and hasattr(self.ren, 'map')):
            return None
        if self.browser:                                        # (the ROM browser open: paused - PAUSED alone in the strip,
            if self.run.paused and self.run.power:              #  the owner 2026-11-16)
                return self.slot_state(['PAUSED', ' '], [self.SPEED_COLORS[1][2], (0.40, 0.667, 0.533)], widest=('PAUSED', 0))
            return None
        if self.run.paused and self.run.power:              # (switched off: dark, as a real Vectrex - the knob)
            st = self.pause_state()
            if st:                                              # (in the strip below the picture: the picture clean
                return st                                       #  for a screenshot of the paused game)
            rows = ['PAUSED', 'ESC OR P TO GO ON']
        elif time.perf_counter() < getattr(self, 'flash_until', 0):   # (a short message: what just changed)
            rows = self.flash_rows
        else:
            return self.imager_hint()
        pl, pt, pr, pb = self.pic_rect()
        k = (pb - pt) / 330.0                                   # (the emulator's messages: in the middle of the picture)
        return dict(rows=rows, cx=(pl + pr) / 2.0, cy=pt + MSG_Y * (pb - pt) - len(rows) * 11.0 * k / 2.0, k=k)
    def pause_state(self):
        """PAUSED in the strip below the picture, between the OSD and P2 PORT (the owner, 2026-10-29): PAUSED big in
        orange, how to go on below it, the same room on both sides; up and down halfway between the frame's bottom
        edge and the bottom of the window (None without the strip: then in the picture)"""
        return self.slot_state(['PAUSED', 'ESC/P TO RESUME'], [self.SPEED_COLORS[1][2], (0.40, 0.667, 0.533)])   # (PAUSED in the OSD's orange)
    def rec_state(self):
        """recording: REC and the time in the strip below the picture, where PAUSED goes (the owner, 2026-11-01: no
        dot in the picture - on a red overlay it was not seen); drawn after the picture is taken for the video, so it
        is never in it (vecrender._rec_mark). None without the strip or while paused (then PAUSED is there)"""
        rec = self.rec
        if not rec or self.run.paused:
            return None
        n = int(rec.seconds())
        st = self.slot_state(['REC %d:%02d' % divmod(n, 60), 'F9 STOPS'], [self.SPEED_COLORS[2][2], (0.40, 0.667, 0.533)],
                             widest=('REC 0:00', 1.6), small=0.55)   # (room for the dot; the size stays as the time grows)
        if st:
            st['dot'] = True
        return st
    def slot_state(self, rows, cols, widest=None, small=0.42):
        """two rows in the strip below the picture, between the OSD and P2 PORT (the owner, 2026-10-29): the first big,
        the second small below it, the same room on both sides; up and down halfway between the frame's bottom edge
        and the bottom of the window (None without the strip). widest: (the widest first row, extra characters) - the
        first row's size from that instead of the row itself"""
        if not (self.fps_on or self.cart_on or self.knob_on):
            return None
        pl, pt, pr, pb = self.pic_rect()
        x, y, r = self.cart_geom()
        od = self.osd_state()                                   # (between the OSD and P2 PORT - the owner, 2026-10-29)
        if od:
            left = od['area'][0] + od.get('w', OSD_CHARS * 6.0 * od['k'])
        else:
            left = (pl + pr) / 2 + (vecrender.GLASS_DX - vecrender.ART_AW) * (pb - pt) / 2
        right = x - 3.6 * r - 1.1 * r                           # (P2 PORT's left edge)
        room = right - left
        if room <= 0:
            return None
        ph = pb - pt
        fb = (pt + pb) / 2.0 + vecrender.FRAME_Y * ph / 2.0     # (the frame's bottom edge)
        wb = pb + (vecrender.PAD_BOT + vecrender.KNOB_STRIP - 0.635 * vecrender.KNOB_R) * ph   # (the window's bottom)
        w0 = len(widest[0]) + widest[1] if widest else len(rows[0])
        kp = 0.80 * room / (6.0 * w0)                           # (PAUSED: most of the gap)
        kn = min(small * kp, 0.80 * room / (6.0 * len(rows[1])))
        hgt = 11.0 * kp + 6.0 * kn
        if hgt > 0.8 * (wb - fb):                               # (a low strip: smaller, to fit)
            f = 0.8 * (wb - fb) / hgt; kp *= f; kn *= f; hgt *= f
        return dict(rows=rows, ks=[1.0, kn / kp], cols=cols, cx=(left + right) / 2.0, cy=(fb + wb) / 2.0 - hgt / 2.0, k=kp)
    def imager_hint(self):
        """the 3D Imager's disc spinning up (the game draws nothing until it is at speed): a note in the middle of
        the picture with the speed, fading out once the game draws"""
        if not (getattr(self, 'speech', 'off') == 'imager' and getattr(self, 'imager_note', True) and self.run.power):
            return None
        now = time.perf_counter()
        v = getattr(self.core, 'imager_speed', 0.0)
        dark = now - getattr(self.core, 'lines_t', 0.0) > 0.4   # (nothing drawn for a while)
        if v < 0.3: self.im_note_done = False               # (the disc stopped: the next start shows it again)
        elif not dark and v > 20: self.im_note_done = True   # (the game draws, the disc near speed: not again mid-game -
        #  3D Crazy Coaster's dark moments between its scenes, 2026-11-27)
        a = getattr(self, 'im_note_a', 0.0)
        a = 1.0 if (dark and v > 0.3 and not getattr(self, 'im_note_done', False)) else max(0.0, a - 0.05)   # (~ a third of a second to fade)
        self.im_note_a = a
        if a <= 0.0:
            return None
        pl, pt, pr, pb = self.pic_rect()
        top = 26.0                                              # (the games keep their disc at about 26)
        return dict(rows=['3D IMAGER', 'DISC SPINNING UP'], cx=(pl + pr) / 2.0, cy=pt + MSG_Y * (pb - pt) - 2 * 11.0 * (pb - pt) / 330.0,
                    k=(pb - pt) / 330.0, bar=min(1.0, v / top), rows2=['%d / %d TURNS A SECOND' % (round(v), top)], a=a)
    def flash(self, *rows, secs=2.0):
        """a short message in the middle of the picture (seen in full screen and on a Steam Deck too, where the
        title bar is not)"""
        self.flash_rows = list(rows); self.flash_until = time.perf_counter() + secs
    def port2_state(self):
        """what is in controller port 2 - a joystick, the VecVox or the VecVoice - as a pictogram in the strip
        below the picture, between the OSD and the cartridge; a click on it plugs in the next (port2_click)"""
        if not (self.ren and hasattr(self.ren, 'map')):
            return None
        if not (self.fps_on or self.cart_on or self.knob_on):  # (no strip below the picture: only the message)
            return None
        x, y, r = self.cart_geom()
        return dict(cx=x - 3.6 * r, cy=y, r=r, kind='veclink' if Core.veclink or self.vl_net() else self.speech,
                    label=self.port_label(2) if self.ports_shown() else 'VECLINK' if Core.veclink else 'P2 PORT')
    def vl_net(self):
        """an online (or LAN) VecLink game, played or offered: both ports show the VecLink cable, with the players'
        names - the owner, 2026-11-13"""
        if getattr(self, 'vl_online', False):
            return True
        return bool(getattr(self, 'net_pending', None) and getattr(self, 'net_role', '') == 'host'
                    and getattr(self, 'net_vl_want', False) and not getattr(self, 'net_game', None))
    def ports_shown(self):
        """online (hosting, joining, playing): the two controller ports below the picture, each with who holds it"""
        return bool(getattr(self, 'net_game', None) or getattr(self, 'net_pending', None))
    def port_label(self, k):
        """the name above controller port k online: the player who holds it - else P1 PORT / P2 PORT; the pointer on a
        port you do not hold: TAKE PORT"""
        role = getattr(self, 'net_role', 'host')
        mine = 'host' if role == 'host' else 'join'
        if getattr(self, 'port_hover', None) == k and getattr(self, 'net_game', None):
            ports = getattr(self.run, 'ports', None) or {}
            if ports.get(mine) != k:
                return 'TAKE PORT'
        me = (getattr(self, 'gamer', '') or 'YOU') if (getattr(self, 'gamer_ok', False) or getattr(self, 'gamer_local', False)) else 'YOU'
        net = getattr(self, 'net', None) or getattr(self, 'net_pending', None)
        peer = (getattr(net, 'peer_name', '') or 'PLAYER %d' % (2 if role == 'host' else 1)).upper()
        names = {'host': me if role == 'host' else peer, 'join': me if role == 'join' else peer}
        if not getattr(self, 'net_game', None):                 # (waiting: you hold your own port)
            return me if (k == 1) == (role == 'host') else 'P%d PORT' % k
        ports = getattr(self.run, 'ports', None) or {'host': 1, 'join': 2}
        who = [names[w] for w in ('host', 'join') if ports.get(w) == k]
        return who[0] if who else 'P%d PORT' % k
    def port1_state(self):
        """online: controller port 1 right of the cartridge (as on a Vectrex: P1 right, P2 left), its holder's name - in
        the room between the cartridge and RESET, so nothing in the strip moves when you go online"""
        gun = not self.ports_shown() and self.gun_mode()       # (offline, the lightgun in: port 1 shows it - the owner, 2026-11-29)
        if not (self.ports_shown() or gun) or not (self.ren and hasattr(self.ren, 'map')):
            return None
        if not (self.fps_on or self.cart_on or self.knob_on):
            return None
        x, y, r = self.cart_geom()
        kx, ky, kr, rx = self.knob_geom()
        if gun:
            cx = ((x + 1.3 * r) + (rx - 0.95 * kr)) / 2.0
            return dict(cx=cx, cy=y, r=r, kind='lightgun', label='P1 PORT')                       # (in the middle between the cartridge and RESET - where
        cx = ((x + 1.3 * r) + (rx - 0.95 * kr)) / 2.0           #  nothing else is: the strip stays as it is)
        return dict(cx=cx, cy=y, r=r, kind='veclink' if self.vl_net() else 'off', label=self.port_label(1))
    def port_at(self, e):
        """which controller port pictogram the pointer is on: 1, 2 or None"""
        for k, st in ((1, self.port1_state()), (2, self.port2_state())):
            if st and math.hypot(e.x - st['cx'], e.y - st['cy']) <= 1.3 * st['r']:
                return k
        return None
    def port2_click(self, e):
        """a click on a port pictogram - online: that port taken (your controller into it); else the port 2 pictogram:
        joystick -> VecVox -> VecVoice -> 3D Imager -> light pen -> joystick (without the speech ROM: joystick -> 3D
        Imager -> light pen -> joystick)"""
        k = self.port_at(e)
        if k == 1 and not self.ports_shown() and self.gun_mode():   # (the lightgun in port 1: a click, the stick again - as G)
            self.toggle_gun()
            return 'break'
        if k and self.ports_shown():
            if getattr(self, 'net_game', None):
                self.take_port(k)
            else:                                               # (waiting: the hosting message again - the code)
                net = getattr(self, 'net_pending', None)
                if getattr(self, 'net_role', 'host') == 'host' and net is not None and getattr(net, 'code', None):
                    if getattr(self, 'net_public', None):
                        self.flash('IN THE GAME ROOM AS ' + self.net_public, 'WAITING FOR A PLAYER 2', secs=WAIT_MSG_S)
                    else:
                        self.flash('ONLINE CODE: ' + ' '.join(net.code), 'TELL PLAYER 2 THIS CODE', secs=WAIT_MSG_S)
                else:
                    self.flash('WAITING FOR A PLAYER 2', 'PORTS: ONCE THEY ARE HERE', secs=2)
            return True
        if k != 2:
            return False
        if Core.veclink:                                        # (the VecLink cable in: no device to choose - it shows
            self.set_speech('off')                              #  only while a VecLink game or test runs: said so)
            return True
        self.p2_hold_end()                                     # (a click: the next device when let go; held: the menu -
        self.p2_hold = {'xy': (e.x_root, e.y_root), 'menu': None}   #  the owner, 2026-11-13: tapping through all of
        self.p2_hold['job'] = self.root.after(P2_HOLD_MS, self.port2_menu)   #  them was cumbersome)
        return True
    def port2_next(self):
        """a click on the port 2 pictogram: the next device - joystick -> VecVox -> VecVoice -> 3D Imager -> light pen
        -> joystick (without the speech ROM: joystick -> 3D Imager -> light pen -> joystick)"""
        nxt = {'off': 'vecvox', 'vecvox': 'vecvoice', 'vecvoice': 'imager', 'imager': 'lightpen', 'lightpen': 'off'}.get(self.speech, 'off')
        if nxt in ('vecvox', 'vecvoice') and not sp_rom():
            nxt = 'imager'                                      # (no speech ROM: the speech modules skipped)
        self.set_speech(nxt)
    def port2_menu(self):
        """the port 2 pictogram held: every device in a menu above it - slide to one and let go (or let go first,
        then click one)"""
        h = getattr(self, 'p2_hold', None)
        if not h:
            return
        h['job'] = None
        m = h['menu'] = darkmenu.DMenu(self.root)
        m.bar = None
        class On:                                               # (the check mark: what is in port 2 now)
            def __init__(s, k): s.k = k
            def get(s): return self.speech == s.k and not Core.veclink
            def set(s, v): pass
        for k in ('off', 'vecvox', 'vecvoice', 'imager', 'lightpen'):
            name = {'off': 'Joystick', 'vecvox': 'VecVox speech', 'vecvoice': 'VecVoice speech', 'imager': '3D Imager',
                    'lightpen': 'Light pen'}[k]
            m.add_checkbutton(label=name, variable=On(k), command=lambda k=k: (setattr(self, 'p2_hold', None), self.set_speech(k)))
        m.add_separator()
        m.add_command(label='Port 2 settings...', command=lambda: (setattr(self, 'p2_hold', None), setattr(self, 'deck_strip', 'Ports'),
                                                                  self.open_deck()))
        x, y = h['xy']
        m.post(x - 24, y - 14, self.root, above=True)
    def p2_hold_end(self, e=None):
        """the button let go after a press on the port 2 pictogram: before the menu - a click (the next device);
        with the menu open - the row under the pointer, if any (else the menu stays, for a click)"""
        h = getattr(self, 'p2_hold', None)
        self.p2_hold = None
        if not h:
            return False
        if h.get('job'):
            self.root.after_cancel(h['job'])
            if e is not None:
                self.port2_next()
            return True
        m = h.get('menu')
        if m is not None and e is not None:
            m.drop_at(e.x_root, e.y_root)
        return True
    def osd_state(self):
        """the window's OSD: its two rows in the strip below the picture, left of the knob panel (full
        screen: in the top left corner, see hud_text)"""
        if not (self.fps_on and self.ren and hasattr(self.ren, 'map')):
            return None
        # always the same area (knob on or off): below the picture, from its left edge to where the knob
        # panel starts
        pl, pt, pr, pb = self.pic_rect()
        ph = pb - pt; pad = 0.012 * ph
        cx, cy, r, rx = self.knob_geom()
        top = cy - 1.8 * r                                      # (level with the RESET and OFF/ON labels)
        gl_ = (pl + pr) / 2 + (vecrender.GLASS_DX - vecrender.ART_AW) * ph / 2   # (from the overlay's left edge)
        rows = self.hud_text()
        k = 0.3 * r / 6.0                                       # (full screen the same as the window: 20 % larger text there
                                                                #  widened the strip and pushed its pieces outwards - the owner,
                                                                #  2026-11-13)
        mrows = vecrender.METER_ROWS if getattr(self, 'osd_meters', True) else 0.0   # (the CPU / GPU meters below the rows)
        k = min(k, (pb + (vecrender.PAD_BOT + vecrender.KNOB_STRIP - 0.635 * vecrender.KNOB_R) * ph - top) / ((len(rows) + mrows) * 9.0))   # (more rows - a UVMC2: smaller, to fit)
        meters = None
        if getattr(self, 'osd_meters', True):                   # (CPU / GPU: the share of each frame used, now and 10 s)
            idle = self.run.paused or not self.run.power
            meters = [(n, None if idle or v is None else int(round(100 * v)), ())     # (no history line: the owner -
                      for n, v in zip(('CPU', 'GPU'), self.headroom())]                 #  too small to read, messy)
        x1 = rx - 1.25 * r
        bot = pb + (vecrender.PAD_BOT + vecrender.KNOB_STRIP - 0.635 * vecrender.KNOB_R) * ph
        p2x = None
        if k >= OSD_KMIN:                                       # (the strip, the owner 2026-10-29: the OSD moved in, as far
            cxx, _, cr = self.cart_geom()                       #  from P2 PORT as the cartridge is from RESET - PAUSED sits
                                                                #  in that gap; the whole strip centred, strip_dx)
            gap = (rx - 0.95 * r) - (cxx + 1.3 * cr)            # (the cartridge's label to RESET's ring)
            left = (cxx - 3.6 * cr - 1.1 * cr) - gap - OSD_CHARS * 6.0 * k   # (P2 PORT's left edge, the gap, the
                                                                #  OSD's width - always the same)
            gl_ = left                                          # (always by this rule - in full screen too, where the
                                                                #  larger text reaches past the overlay's edge: the strip,
                                                                #  centred by strip_dx, stays one piece)
        thin = False
        if k < OSD_KMIN:                                        # (a low window: still in the strip under the frame - the
            cxx, _, cr = self.cart_geom()                       #  owner, 2026-10-29. Readable with the meters: so, larger
            p2l = cxx - 3.6 * cr - 1.1 * cr                     #  than the knob's labels, reaching right into PAUSED's
            gap = (rx - 0.95 * r) - (cxx + 1.3 * cr)            #  room (half of it kept); not: the meters two thin lines,
            right = p2l - gap                                   #  the text smaller and smaller. Its right edge where the
            room = OSD_CHARS * 6.0 * k                          #  rule puts it - as far from P2 PORT as the cartridge is
            cmin = self.OSD_CHARS_MIN                           #  from RESET - and no wider than at the knob's size: first
            kfit = (bot - top) / ((len(rows) + mrows) * 9.0)    #  the room between the names and the numbers closes up)
            if min(kfit, room / (cmin * 6.0)) >= OSD_KMIN:
                k = OSD_KMIN
            else:
                thin = bool(meters)
                k = min(OSD_KMIN, room / (cmin * 6.0), (bot - top) / (len(rows) * 9.0 + (vecrender.METER_THIN_H if thin else 0.0)))
            cols = max(cmin, min(OSD_CHARS, int(room / (6.0 * k))))
            rows = self.hud_text(cols)
            gl_ = right - max(len(t) for row in rows for t in [''.join(x for x, _ in row)]) * 6.0 * k
        w = max(len(''.join(t for t, _ in row)) for row in rows) * 6.0 * k
        return dict(area=(gl_, top, x1, bot), rows=rows, k=k, meters=meters, p2x=p2x, thin=thin, w=w)
                    # (the text as high as the knob's labels)
    # ---------------------------------------------------------------- the cartridge and the ROM browser
    def toggle_cart(self, e=None):
        """L: the cartridge pictogram below the picture (click it: the ROM browser)"""
        self.cart_on = not self.cart_on
        if not self.cart_on:
            self.close_browser()
        self.strip_changed()
        return 'break'
    def cart_geom(self, raw=False):
        """(centre x, y, size) of the cartridge: level with the knob, the right half of the P2 PORT + cartridge
        block that is centred below the picture - the whole strip moved by strip_dx (raw: not)"""
        pl, pt, pr, pb = self.pic_rect()
        cx, cy, r, rx = self.knob_geom(raw=True)
        return (pl + pr) / 2.0 + vecrender.GLASS_DX * (pb - pt) / 2 + 1.8 * r + (0.0 if raw else self.strip_dx()), cy, r
    def strip_dx(self):
        """the strip below the picture moved as one (its distances kept) so that the room left of the OSD and right
        of VOL is the same (the owner, 2026-10-29); the OSD is always OSD_CHARS wide"""
        if not (self.fps_on and self.ren and hasattr(self.ren, 'map')):
            return 0.0
        pl, pt, pr, pb = self.pic_rect()
        cx, cy, r, rx = self.knob_geom(raw=True)
        cxx, _, cr = self.cart_geom(raw=True)
        k = 0.3 * r / 6.0                                       # (as osd_state: the same in full screen)
        gap = (rx - 0.95 * r) - (cxx + 1.3 * cr)
        left = (cxx - 3.6 * cr - 1.1 * cr) - gap - OSD_CHARS * 6.0 * k   # (as osd_state places it)
        right = cx + 2.4 * r
        x0 = (pl + pr) / 2 + vecrender.GLASS_DX * (pb - pt) / 2
        return x0 - (left + right) / 2.0
    def cart_state(self):
        if not (self.cart_on and self.ren and hasattr(self.ren, 'map')):
            return None
        x, y, r = self.cart_geom()
        out = 0.0 if self.args.rom else 1.0                     # (no cartridge in the slot: it lies out of it)
        t0 = getattr(self, 'cart_slide_t', None)
        if t0 is not None:                                      # (a quarter second's slide)
            f = min(1.0, (time.perf_counter() - t0) / 0.25)
            out = f if out else 1.0 - f
            if f >= 1.0: self.cart_slide_t = None
        return dict(cx=x, cy=y, r=r, open=bool(self.browser), out=out)
    def cart_right(self, e):
        """a right click on the cartridge: out of the slot (the Vectrex plays Mine Storm); again: the same cartridge
        back in"""
        e = self.px_event(e)
        if self.browser and self.lib_mode():                    # (the library: a UVMC2 game's Play / Calibration)
            return self.lib.right_click(e)
        if self.browser or not self.cart_state():
            return None
        x, y, r = self.cart_geom()
        if math.hypot(e.x - x, e.y - y) > 1.3 * r:
            return None
        return self.eject()
    ROM_EXT = ('.bin', '.vec', '.gam', '.rom', '.v4e')
    def scan_roms(self, d=None):
        """one folder of the roms folder next to the program: (name, path, kind) - in a subfolder first BACK
        ('up'), then its folders ('dir'), then its ROMs ('rom'), each by name (not the overlays folder)"""
        top = os.path.join(ROOT, 'roms')
        d = d or top
        out = []
        rdir = os.path.join(top, ':recent')
        def kind_of_(p):
            ext = os.path.splitext(p)[1].lower()
            return 'um2' if ext in ('.um2', '.uvp') else 'pit' if ext in ('.img', '.pit') else 'rom'
        if os.path.abspath(d) == os.path.abspath(rdir):          # (Recent: the last games played, the newest first)
            out.append(('BACK', top, 'up'))
            for g in getattr(self, 'recent', []):
                if os.path.isfile(g):
                    if os.path.basename(g).lower() == 'pitrex.img':
                        out.append(('PiTrex', g, 'pitrex'))     # (the PiTrex's loader: as at the top of the roms folder)
                    else:
                        out.append((os.path.splitext(os.path.basename(g))[0], g, kind_of_(g)))
            return out
        if os.path.abspath(d) != os.path.abspath(top):
            out.append(('BACK', os.path.dirname(d), 'up'))
        try:
            names = sorted(os.listdir(d), key=str.lower)
        except OSError:
            return out
        def is_rom(p):
            ext = os.path.splitext(p)[1].lower()
            return (ext in self.ROM_EXT or (ext in ('.um2', '.uvp') and getattr(self, 'show_um2', True))
                    or (ext in ('.img', '.pit') and PITREX_UI))
        def kind_of(p):                                         # (a UVMC2 game, a PiTrex program: tinted in the list)
            ext = os.path.splitext(p)[1].lower()
            return 'um2' if ext in ('.um2', '.uvp') else 'pit' if ext in ('.img', '.pit') else 'rom'
        alias = {}                                              # (a Finder alias / Windows shortcut: what it points to)
        for f in names:
            p = os.path.join(d, f)
            if os.path.isfile(p) and not is_rom(p):
                t = links.target(p)
                if t:
                    alias[f] = t
        for f in names:
            p = os.path.join(d, f)
            if os.path.isdir(p) and f.lower() != 'overlays':
                out.append((f, p, 'dir'))
            elif f in alias and os.path.isdir(alias[f]):        # (an alias of a folder: shown as a subfolder)
                out.append((os.path.splitext(f)[0] if f.lower().endswith('.lnk') else f, alias[f], 'dir'))
        for f in names:
            p = os.path.join(d, f)
            if os.path.isfile(p) and is_rom(p):
                out.append((os.path.splitext(f)[0], p, kind_of(p)))
            elif f in alias and os.path.isfile(alias[f]) and is_rom(alias[f]):   # (an alias of a ROM)
                out.append((os.path.splitext(f)[0], alias[f], kind_of(alias[f])))
        # the PiTrex, at the top of the roms folder, when its SD card folder has its boot program
        boot = os.path.join(getattr(self, 'px_dir', '') or '', 'pitrex.img')
        if PITREX_UI and os.path.abspath(d) == os.path.abspath(top) and os.path.isfile(boot):
            out.insert(0, ('PiTrex', boot, 'pitrex'))
        if os.path.abspath(d) == os.path.abspath(top) and any(os.path.isfile(g) for g in getattr(self, 'recent', [])):
            out.insert(0, ('Recent', rdir, 'recent'))           # (the last games played - dropped ones too)
        return out
    def browser_dir(self, d, select=None):
        """show folder d in the ROM browser; select: the path to choose (else the first entry after BACK)"""
        b = self.browser
        if b and b.get('lib'):
            return self.lib.scan()
        b['dir'] = d; b['roms'] = self.scan_roms(d); b['top'] = 0
        hit = [i for i, (_, p, _k) in enumerate(b['roms']) if select and os.path.abspath(p) == os.path.abspath(select)]
        b['sel'] = hit[0] if hit else (1 if b['roms'] and b['roms'][0][2] == 'up' and len(b['roms']) > 1 else 0)
        self.scroll(b['sel'] - 3)
    def lib_mode(self):
        b = self.browser
        return bool(b and b.get('lib'))
    def open_library(self):
        """L, the deck's cartridge: the game library over the picture, as the phone apps' (library.py; Display > Game list)"""
        if getattr(self, 'lib', None) is None:
            self.lib = library.Library(self, sys.modules[__name__])
        cur = os.path.abspath(self.args.rom) if self.args.rom else None
        self.browser = self.lib.open(cur)
        self.inp.block = True
        self.browser_paused = False
        if self.run.power and not self.run.paused and not getattr(self, 'net_game', None):
            self.set_paused(True); self.browser_paused = True
        self.root.after(30, lambda bb=self.browser: self.browser_pad(bb))
    def open_browser(self):
        if not self.ren:                                        # (no OpenGL: the browser is drawn in the picture -
            return self.open_rom()                              #  the file dialog instead, GitHub issue 3)
        if getattr(self, 'lib_on', True) and not getattr(self, 'rot', 0) and hasattr(self.ren, 'real_size'):
            return self.open_library()
        top = os.path.join(ROOT, 'roms')
        cur = os.path.abspath(self.args.rom) if self.args.rom else None
        d = top                                                 # (the folder of the ROM in the slot, if it is in roms)
        stack = []
        ctx = getattr(self, 'browse_ctx', None)
        last = getattr(self, 'browse_last', None)
        sel = cur
        if last and os.path.isdir(last[0]):                     # (the folder it was last in)
            d, stack = last[0], list(last[1])
            if not (cur and os.path.abspath(os.path.dirname(cur)) == os.path.abspath(d)):
                sel = last[2]
        elif cur and ctx and os.path.abspath(os.path.dirname(cur)) == os.path.abspath(ctx[0]) and os.path.isdir(ctx[0]):
            d, stack = ctx[0], list(ctx[1])                     # (where it was loaded from: an alias's folder too)
        elif cur and os.path.abspath(os.path.dirname(cur)).lower().startswith(os.path.abspath(top).lower()):
            d = os.path.dirname(cur)
        self.browser = dict(roms=[], sel=0, top=0, dir=top, stack=stack)     # (the game paused until the browser closes -
        self.inp.block = True                                   #  the owner 2026-11-16, as the RetroArch core; online it runs on:
        self.browser_paused = False                             #  a pause there is both players')
        if self.run.power and not self.run.paused and not getattr(self, 'net_game', None):
            self.set_paused(True); self.browser_paused = True
        self.browser_dir(d, sel)
        b = self.browser
        if last and len(last) > 3 and os.path.abspath(d) == os.path.abspath(last[0]) and b['roms']:
            vis = self.browser_geom()[3]                         # (the list scrolled as it was, the choice in view)
            top = max(0, min(int(last[3]), max(0, len(b['roms']) - vis)))
            if b['sel'] < top or b['sel'] >= top + vis:
                top = max(0, min(b['sel'] - 3, max(0, len(b['roms']) - vis)))
            b['top'] = top
        self.root.after(1000, lambda bb=self.browser: self.browser_watch(bb))
        self.root.after(30, lambda bb=self.browser: self.browser_pad(bb))
    def browser_pad(self, bb):
        """the ROM browser with player 1's controller: the stick up / down chooses (held: it repeats), left /
        right turns a page; button 4 loads the ROM (a folder: opens it), button 1 goes back to the roms
        folder - there it closes the browser. (The keyboard's arrows, Enter, Backspace and Esc as before.)"""
        b = self.browser
        if not b or b is not bb:
            return
        jx, jy, btn, raw = self.inp.read_player('p1', kbd_dirs=False)
        now = time.perf_counter()
        d = (1 if jy < -64 else -1 if jy > 64 else 0, 1 if jx > 64 else -1 if jx < -64 else 0)
        if d[0] and d[1]:                                       # (a diagonal: the stronger way)
            d = (d[0], 0) if abs(jy) >= abs(jx) else (0, d[1])
        if 'pad_d' not in b:                                    # (the stick as it was when it opened - held up
            b['pad_d'] = d if d != (0, 0) else None; b['pad_t'] = now + 0.8    #  for the shortcut: no step yet)
        if d != (0, 0):
            step = False
            if d != b.get('pad_d'):
                b['pad_d'] = d; b['pad_t'] = now + 0.40; step = True
            elif now >= b['pad_t']:
                b['pad_t'] = now + (0.08 if d[0] else 0.25); step = True
            if step:
                b['pad'] = True
                if b.get('lib'): self.lib.move(d[1], d[0])
                else: self.browse(d[0] if d[0] else d[1] * self.browser_geom()[3])
        else:
            b['pad_d'] = None
        new = btn & ~b.get('pad_btn', btn)                      # (pressed now: held when it opened does not count)
        b['pad_btn'] = btn
        if new & 8:                                             # button 4: load / open
            b['pad'] = True
            self.browse_load()
            if not self.browser:
                return self.hold_until_released()
        elif b.get('lib') and new & 1:                          # (the library: button 1 goes back, on every platform -
            self.close_browser()                                #  buttons 2 and 3 stay free: held while button 4 starts a
                                                                #  UVMC2 game, 2 + 3 open its calibration, as on the cartridge)
            return self.hold_until_released()
        elif new & 1:                                           # button 1: the roms folder; there: close
            b['pad'] = True
            top = os.path.join(ROOT, 'roms')
            if os.path.abspath(b['dir']) != os.path.abspath(top):
                st = b.get('stack', [])
                came = st[1] if len(st) > 1 else b['dir']       # (the folder opened from the roms folder)
                b['stack'] = []
                self.browser_dir(top, came)
            else:
                self.close_browser()
                return self.hold_until_released()
        self.root.after(30, lambda: self.browser_pad(bb))
    def hold_until_released(self, t0=None, mask=None):
        """a controller button closed the ROM browser: the game does not get that button (nor the stick) until it
        is let go - button 4 would start the game just loaded at once (1.5 s at most). The other buttons reach the
        game: held at the load they count as held at power on (Last Human: 2 + 3, its calibration)"""
        t0 = t0 or time.perf_counter()
        if self.browser:
            self.inp.hold = None
            return
        jx, jy, btn, raw = self.inp.read_player('p1', kbd_dirs=False)
        if mask is None:
            mask = btn & 9                                      # (button 4 loads, button 1 closes)
        stick = abs(jx) >= 64 or abs(jy) >= 64
        if (not (btn & mask) and not stick) or time.perf_counter() - t0 > 1.5:
            self.inp.hold = None
            return
        self.inp.block = False
        self.inp.hold = (btn & mask, stick)
        self.root.after(30, lambda: self.hold_until_released(t0, btn & mask))
    def browser_watch(self, bb):
        """the ROM browser open: its folder looked at every second - ROMs copied in (or taken out) appear at
        once, the chosen one stays chosen (a user had to restart the program to see games just added)"""
        b = self.browser
        if not b or b is not bb:                                # (closed, or opened anew: that one's own watch)
            return
        roms = self.scan_roms(b['dir'])
        if [p for _, p, _k in roms] != [p for _, p, _k in b['roms']]:
            sel = b['roms'][b['sel']][1] if b['roms'] and 0 <= b['sel'] < len(b['roms']) else None
            self.browser_dir(b['dir'], sel)
        self.root.after(1000, lambda: self.browser_watch(bb))
    def browser_back(self, e=None):
        """Backspace / BACK: the folder above (the folder you came from chosen)"""
        b = self.browser
        if b and b.get('lib'):
            return
        if b and b.get('stack'):                                # (the way you came: an alias's folder lies elsewhere)
            return self.browser_dir(b['stack'].pop(), b['dir'])
        if b and os.path.abspath(b['dir']) != os.path.abspath(os.path.join(ROOT, 'roms')):
            self.browser_dir(os.path.dirname(b['dir']), b['dir'])
    def close_browser(self):
        b = self.browser
        if b and b.get('lib'):
            self.lib.closed()
        if b and b.get('dir'):                                  # (it opens there again: the folder, the way back, the row)
            sel = b['roms'][b['sel']][1] if b['roms'] and 0 <= b['sel'] < len(b['roms']) else None
            self.browse_last = (b['dir'], [x for x in b.get('stack', []) if isinstance(x, str)], sel, b.get('top', 0))
        self.browser = None
        self.inp.block = False
        if getattr(self, 'browser_paused', False):              # (paused by the browser: on again)
            self.browser_paused = False; self.set_paused(False)
    def browser_geom(self):
        """the browser's box over the picture, its list rows and the plug"""
        pl, pt, pr, pb = self.pic_rect()
        pw, ph = pr - pl, pb - pt
        x0, x1 = pl + 0.1 * pw, pr - 0.1 * pw
        y0, y1 = pt + 0.12 * ph, pt + 0.82 * ph
        n = 14
        rh = (y1 - y0) / (n + 4.6)
        k = rh / 13.5                                           # (the names a little smaller than the rows)
        lst = (x0 + 0.6 * rh, y0 + 1.6 * rh, x1 - 0.6 * rh, y0 + 1.6 * rh + n * rh)
        plug = (x1 - 2.9 * rh, lst[3] + 0.55 * rh, x1 - 1.0 * rh, lst[3] + 1.7 * rh)  # (the load icon: smaller,
                                                                                # clear of the list, edge and help line)
        b = 1.2 * rh                                            # (the buttons: up, down below the list; close)
        up = (lst[0], lst[3] + 0.5 * rh, lst[0] + b, lst[3] + 0.5 * rh + b)
        dn = (lst[0] + 1.4 * b, up[1], lst[0] + 2.4 * b, up[3])
        cl = (x1 - 0.6 * rh - b, y0 + 0.3 * rh, x1 - 0.6 * rh, y0 + 0.3 * rh + b)
        return (x0, y0, x1, y1), lst, plug, n, rh, k, up, dn, cl
    def browser_state(self):
        b = self.browser
        if not (b and self.ren and hasattr(self.ren, 'map')):
            return None
        if b.get('lib'):
            return self.lib.state()
        rect, lst, plug, n, rh, k, up, dn, cl = self.browser_geom()
        rel = os.path.relpath(b['dir'], os.path.join(ROOT, 'roms'))
        where = 'ROMS' if rel == '.' else 'ROMS / RECENT' if rel == ':recent' else 'ROMS / ' + rel.replace(os.sep, ' / ').upper()
        return dict(rect=rect, list=lst, plug=plug, up=up, dn=dn, close=cl, n_vis=n, row_h=rh, k=k,
                    names=[t for t, _, _k in b['roms']], kinds=[k_ for _, _, k_ in b['roms']],
                    top=b['top'], sel=b['sel'], title='%s  (%d)' % (where, sum(1 for r in b['roms'] if r[2] in ('rom', 'um2', 'pit'))),
                    empty='NO ROMS FOUND.\nPUT YOUR ROMS IN THE FOLDER\nROMS NEXT TO THE PROGRAM.',
                    help=(('STICK: CHOOSE / PAGE   BUTTON 4: LOAD   BUTTON 1: CLOSE' if rel == '.' else
                           'STICK: CHOOSE / PAGE   BUTTON 4: OPEN/LOAD   BUTTON 1: BACK') if b.get('pad') else
                          'UP/DOWN: CHOOSE   LEFT/RIGHT: PAGE   ENTER/PLUG: LOAD   ESC: CLOSE' if rel == '.' else
                          'UP/DOWN: CHOOSE   ENTER: OPEN/LOAD   BACKSPACE: BACK   ESC: CLOSE'))
    def browse(self, d):
        """move the choice by d rows (and keep it in view)"""
        b = self.browser
        if b and b.get('lib'):
            return self.lib.move(0, d)
        if b and b['roms']:
            vis = self.browser_geom()[3]
            b['sel'] = max(0, min(len(b['roms']) - 1, b['sel'] + d))
            if b['sel'] < b['top']: b['top'] = b['sel']
            if b['sel'] >= b['top'] + vis: b['top'] = b['sel'] - vis + 1
    def scroll(self, d):
        """scroll the list by d rows"""
        b = self.browser
        if b and b.get('lib'):
            return self.lib.wheel(d)
        if b:
            vis = self.browser_geom()[3]
            b['top'] = max(0, min(max(0, len(b['roms']) - vis), b['top'] + d))
    def browser_row(self, e):
        rect, lst, plug, n, rh, k, up, dn, cl = self.browser_geom()
        if lst[0] <= e.x <= lst[2] and lst[1] <= e.y < lst[3]:
            j = self.browser['top'] + int((e.y - lst[1]) / rh)
            return j if j < len(self.browser['roms']) else None
        return None
    def browser_click(self, e):
        if self.lib_mode():
            return self.lib.click(e)
        rect, lst, plug, n, rh, k, up, dn, cl = self.browser_geom()
        inside = lambda bx: bx[0] <= e.x <= bx[2] and bx[1] <= e.y <= bx[3]
        if plug[0] - 6 * 6 * k <= e.x <= plug[2] and plug[1] <= e.y <= plug[3]:
            return self.browse_load()
        if inside(up): return self.scroll(-(n - 1))
        if inside(dn): return self.scroll(n - 1)
        if inside(cl): return self.close_browser()
        j = self.browser_row(e)
        if j is not None:
            self.browser['sel'] = j
        elif not (rect[0] <= e.x <= rect[2] and rect[1] <= e.y <= rect[3]):
            if not (self.cart_state() and math.hypot(e.x - self.cart_geom()[0], e.y - self.cart_geom()[1]) <= 1.3 * self.cart_geom()[2]):
                return self.close_browser()                     # (a click outside closes it)
            return self.close_browser()
    def browse_double(self, e):
        e = self.px_event(e)
        if self.browser and not self.lib_mode() and self.browser_row(e) is not None:
            self.browser['sel'] = self.browser_row(e)
            self.browse_load()
    def browse_load(self):
        """plug the chosen cartridge in (a power cycle with it); a folder: open it; BACK: the folder above"""
        b = self.browser
        if b and b.get('lib'):
            return self.lib.load()
        if b and b['roms']:
            name, path, kind = b['roms'][b['sel']]
            if kind == 'up':
                return self.browser_back()
            if kind in ('dir', 'recent'):
                b.setdefault('stack', []).append(b['dir'])
                return self.browser_dir(path)
            self.browse_ctx = (b['dir'], list(b.get('stack', [])))   # (opened again there: rebuild, load, repeat)
            self.close_browser()
            self.restart(path)
    def knob_state(self):
        if not (self.knob_on and self.ren and hasattr(self.ren, 'map')):
            return None
        cx, cy, r, rx = self.knob_geom()
        vol = self.run.crt.volume if self.run.power else 0.0
        st = dict(cx=cx, cy=cy, r=r, rx=rx, vol=vol, pressed=time.perf_counter() < getattr(self, 'reset_shown_until', 0))
        drag = getattr(self, 'kdrag', None)
        if drag or getattr(self, 'knob_hover', False):        # (the pointer on it: the volume, and how to turn it)
            st['label'] = 'VOL %d%%' % round(vol * 100) if self.run.power else 'OFF'
            if not (drag and drag['moved']):
                st['hint'] = 'DRAG ROUND TO TURN'
        return st
    def px(self):
        """the picture's pixels per Tk point: 2 on a Mac's Retina screen (the picture is drawn at its full
        resolution), else 1 - the knob, the cartridge, the browser and the OSD are laid out in pixels"""
        return getattr(getattr(self.ren, 'ctxo', None), 'scale', 1.0) if self.ren else 1.0
    def px_event(self, e):
        """a mouse event on the picture in its pixels (a turned screen: in the turned picture's)"""
        k = self.px()
        rot = getattr(self, 'rot', 0)
        if k == 1.0 and not rot:
            return e
        x, y = e.x * k, e.y * k
        if rot and self.ren and hasattr(self.ren, 'real_size'):
            rw, rh = self.ren.real_size
            x, y = {90: (y, rw - x), 180: (rw - x, rh - y), 270: (rh - y, x)}[rot]
        return type('E', (), dict(x=x, y=y, delta=getattr(e, 'delta', 0), widget=e.widget,
                                  x_root=getattr(e, 'x_root', 0), y_root=getattr(e, 'y_root', 0)))
    def clickable(self, e):
        """the pointer over something in the strip below the picture that a click works: the volume knob, RESET,
        the cartridge (the ROM browser), the port 2 pictogram (the hand pointer)"""
        if self.knob_hit(e):
            return True
        if self.cart_state():
            cx, cy, r = self.cart_geom()[:3]
            if math.hypot(e.x - cx, e.y - cy) <= 1.3 * r:
                return True
        return bool(self.port_at(e)) or self.osd_hit(e)
    def osd_hit(self, e):
        """the pointer on the OSD's text (vecrender _osd: rows 9 k high, characters 6 k wide) - a click opens Config"""
        od = self.osd_state()
        if not od or not od['rows']:
            return False
        x0, y0 = od['area'][:2]; k = od['k']
        chars = max(sum(len(t) for t, _ in r) for r in od['rows'])
        return x0 - 2 * k <= e.x <= x0 + 6 * k * chars + 2 * k and y0 - 2 * k <= e.y <= y0 + 9 * k * len(od['rows']) + k
    def knob_hit(self, e):
        """'knob' / 'reset' / None for a mouse position"""
        if not self.knob_state():
            return None
        cx, cy, r, rx = self.knob_geom()
        if math.hypot(e.x - cx, e.y - cy) <= 1.15 * r: return 'knob'
        if math.hypot(e.x - rx, e.y - cy) <= 1.0 * r: return 'reset'
        return None
    def power_up(self, e=None):
        """switched off: on, the volume back where it was (a click on the picture or the knob, any key)"""
        if self.run.power or self.browser:
            return None
        self.turn_volume(getattr(self, 'vol_before_off', 0) or 0.5)
        return 'break'
    def pad_power(self):
        """player 1's controller beyond the game. Switched off: a button switches on (as any key does - a
        controller alone, a Steam Deck in Game Mode, had no way to turn the volume knob). The controller
        shortcuts (Vectrex menu, on by default): the stick and all four buttons held for a second -
        up: the ROM browser, down: the RESET button, left: port 2 VecVox / joystick, right: the overlay on /
        off (the keyboard's player keys too) - every game with a controller only. What was held does not
        reach the game afterwards (held back until let go)."""
        try:
            if not self.run.power and not self.browser:
                jx, jy, btn, raw = self.inp.read_player('p1', kbd_dirs=False)
                if btn and raw is not None:
                    self.power_up()
                    self.hold_until_released()
            elif self.run.power and not self.browser and self.pad_shortcuts and not self.demo_mode():
                jx, jy, btn, raw = self.inp.read_player('p1')
                d = None
                if btn & 15 == 15:
                    if abs(jy) >= abs(jx):
                        d = 'up' if jy > 64 else 'down' if jy < -64 else None
                    else:
                        d = 'right' if jx > 64 else 'left' if jx < -64 else None
                now = time.perf_counter()
                if d is None:
                    self.combo = None
                elif not getattr(self, 'combo', None) or self.combo[0] != d:
                    self.combo = [d, now, False]
                elif not self.combo[2] and now - self.combo[1] >= 1.0:
                    self.combo[2] = True                        # (once per hold)
                    self.pad_shortcut(d)
        finally:
            self.root.after(100, self.pad_power)
    def pad_shortcut(self, d):
        """a controller shortcut (see pad_power)"""
        if d == 'up':
            return self.open_browser()
        if d == 'down':
            self.reset_shown_until = time.perf_counter() + 0.18
            self.reset_button()
            self.show_look('RESET')
        elif d == 'left':
            self.set_speech('off' if self.speech == 'vecvox' else 'vecvox')
        elif d == 'right':
            self.toggle_art()
        self.hold_until_released()
    def demo_mode(self):
        return bool(getattr(self.args, 'demo', None))
    def any_key(self, e):
        """a key while switched off: on (not the emulator's own keys: Esc, F-keys, modifiers, with Ctrl / Alt)"""
        if self.run.power or self.browser or (e.state & 0x2000c):
            return None
        if e.keysym in ('Escape', 'Shift_L', 'Shift_R', 'Control_L', 'Control_R', 'Alt_L', 'Alt_R', 'Win_L', 'Win_R',
                        'Caps_Lock', 'Num_Lock', 'Prior', 'Next') or e.keysym.startswith('F') and e.keysym[1:].isdigit():
            return None
        return self.power_up()
    def knob_click(self, e):
        """a press on the knob grabs it (knob_motion: turned round as a real knob; let go without turning: a
        click, knob_release); switched off, a click on the picture switches on; on RESET: the RESET button"""
        e = self.px_event(e)
        if self.browser:
            return self.browser_click(e)
        if self.gun_cal_pick(e):                                # (Lightgun calibration: where the sight is)
            return 'break'
        if self.cart_state() and math.hypot(e.x - self.cart_geom()[0], e.y - self.cart_geom()[1]) <= 1.3 * self.cart_geom()[2]:
            return self.open_browser()
        if self.port2_click(e):
            return 'break'
        if self.osd_hit(e):                                     # (the OSD: the Config window)
            return self.open_deck()
        hit = self.knob_hit(e)
        if not (self.mouse_stick or self.gun_mode()) and not hit and self.usb_live():  # (a UVMC2: the USB mouse's left button)
            pl, pt, pr, pb = self.pic_rect()
            if pl <= e.x <= pr and pt <= e.y <= pb:
                return self.mouse_button(1, True)
        if self.pen_live() and not hit:                          # (the light pen: a press on the picture: button 1, draw)
            pl, pt, pr, pb = self.pic_rect()
            if pl <= e.x <= pr and pt <= e.y <= pb:
                self.pen_update(e)
                self.mouse_button(1, True)
                return 'break'
        if (self.mouse_stick or self.gun_mode()) and self.run.power and not hit:   # (steering with the mouse, the lightgun:
                                                                #  a click on the picture fires)
            pl, pt, pr, pb = self.pic_rect()
            if pl <= e.x <= pr and pt <= e.y <= pb:
                return self.mouse_button(1, True)
        if hit == 'knob':
            cx = self.knob_geom()[0]
            self.kdrag = dict(a=self.knob_angle(e), x=e.x, y=e.y, moved=False, up=e.x >= cx, acc=0.0, vol0=self.run.crt.volume)
            return 'break'
        if not self.run.power and hit != 'reset':
            pl, pt, pr, pb = self.pic_rect()
            if pl <= e.x <= pr and pt <= e.y <= pb:
                return self.power_up()
        if hit == 'reset':
            self.reset_shown_until = time.perf_counter() + 0.18
            self.reset_button()
    def knob_angle(self, e):
        """the pointer's direction from the knob's centre: degrees clockwise from 12 o'clock (None: too close
        to the centre to say)"""
        cx, cy, r, rx = self.knob_geom()
        if math.hypot(e.x - cx, e.y - cy) < 0.3 * r:
            return None
        return math.degrees(math.atan2(e.x - cx, -(e.y - cy)))
    def knob_motion(self, e):
        """the pointer over the knob (its label shows the volume, the hand pointer) and the grabbed knob turned:
        round its centre, clockwise louder, one to one with its marker (KNOB_SWEEP) - the owner's tester
        (2026-10-26): a click on a half was not what a hand on a knob expects. Down to 0 % it switches off, up
        from there on, as on the Vectrex"""
        if e is None:
            self.knob_hover = self.hand_hover = False; self.port_hover = None
            return
        h = getattr(self, 'p2_hold', None)                      # (the port 2 menu open while the button is held: the row
        if h and h.get('menu') is not None and h['menu'].win is not None:   #  under the pointer lit)
            h['menu'].motion(e)
            return
        e = self.px_event(e)
        self.knob_hover = self.knob_hit(e) == 'knob'            # (the knob's label: the volume)
        self.port_hover = self.port_at(e) if self.ports_shown() else None   # (online, a port: TAKE PORT)
        self.hand_hover = self.clickable(e)                     # (the hand pointer: anything a click works)
        d = getattr(self, 'kdrag', None)
        if not d:
            return
        r = self.knob_geom()[2]
        if not d['moved'] and math.hypot(e.x - d['x'], e.y - d['y']) >= max(3.0, 0.12 * r):
            d['moved'] = True                              # (a turn, not a click: see knob_release)
        a = self.knob_angle(e)                             # (it turns from the first movement, however slight)
        if a is None or d['a'] is None:
            d['a'] = a
            return
        da = (a - d['a'] + 180.0) % 360.0 - 180.0
        d['a'] = a
        d['acc'] += da / (2.0 * vecrender.KNOB_SWEEP)
        if abs(d['acc']) >= 0.005:                         # (the volume in 0.5 % steps, the rest carried over)
            step, d['acc'] = d['acc'], 0.0
            if not self.run.power:
                if step < 0:                                   # (off: down further does nothing)
                    return
                self.run.crt.volume = 0.0                      # (on from 0, as the knob turns)
            self.turn_volume(step)
    def knob_release(self, e=None):
        """the knob let go: not turned - a click: switched off, it switches on; else the right half +5 %, the
        left half -5 %"""
        if e is not None and getattr(self, 'p2_hold', None) and self.p2_hold_end(e):   # (the port 2 pictogram's press)
            return 'break'
        d = getattr(self, 'kdrag', None)
        self.kdrag = None
        if not d or d['moved']:
            return None
        if self.run.crt.volume != d['vol0']:               # (a click: the hand's slight turn undone first)
            self.turn_volume(d['vol0'] - self.run.crt.volume)
        if not self.run.power:
            return self.power_up()
        return self.turn_volume(+0.05 if d['up'] else -0.05)
    def wheel_steps(self, e):
        """whole wheel notches in this event: a mouse wheel sends 120 a notch, a precision touchpad's two-finger
        scroll many small amounts - added up, so a short swipe is not a dozen notches (macOS: lines already)"""
        if IS_MAC:
            return int(e.delta) or (1 if e.delta > 0 else -1)
        self.wheel_acc = getattr(self, 'wheel_acc', 0) + e.delta
        if time.perf_counter() - getattr(self, 'wheel_t', 0.0) > 0.5:
            self.wheel_acc = e.delta                            # (a new gesture: what was left is forgotten)
        self.wheel_t = time.perf_counter()
        n = int(self.wheel_acc / 120)
        self.wheel_acc -= n * 120
        return n
    def knob_wheel(self, e):
        """the mouse wheel over the knob turns it (the ROM browser open: it scrolls)"""
        e = self.px_event(e)
        n = self.wheel_steps(e)
        if not n:
            return
        if self.browser:
            return self.scroll(-3 * n)
        if self.knob_hit(e) == 'knob':
            self.turn_volume(0.05 * max(-3, min(3, n)))
        elif self.usb_live():                                   # (a UVMC2: the USB mouse's wheel)
            self.core.usb_mouse_move(self.usb_btn, 0, 0, max(-127, min(127, n)))

    def setup_display(self):
        self.hz = 60.0
        self.pause_acc = 0.0
        self.presents = collections.deque(maxlen=2000)
        self.vsync = 0
        self.apply_rate()
    def apply_rate(self):
        """the screen rate (Display > Screen): fixed 60 Hz - on a 60 / 120 / 240 Hz monitor by vsync
        (every 1st / 2nd / 4th refresh), else paced by the clock; or the monitor's full rate - vsync on
        every refresh (120 / 144 / 165 / 240 Hz...: the afterglow fades in finer steps); or G-Sync /
        FreeSync - a screen frame per game frame (see tick_timed)"""
        self.next_present = time.perf_counter()
        r = self.ren
        if not (r and hasattr(r, 'present')):
            return
        try:
            refresh = r.refresh_rate()
        except Exception:   # noqa
            refresh = 0
        self.refresh = refresh
        self.hz = 60.0; self.vsync = 0
        vs_ok = os.environ.get('VECTREX_VSYNC', '1') != '0'
        if getattr(self, 'rate', '60') == 'max' and refresh >= 50:
            self.hz = float(refresh)
            if vs_ok: self.vsync = 1
            # (a UVMC2 game on a very fast screen: every refresh would cost the window thread time the emulation needs -
            # divided down to ~120 Hz, still smooth: 240 / 360 / 480 Hz -> 120)
            if vs_ok and refresh > 170 and (getattr(self.args, 'rom', '') or '').lower().endswith('.um2'):
                self.vsync = max(1, int(round(refresh / 120.0)))
                self.hz = refresh / self.vsync
        else:
            # matched to the monitor: 60 Hz where the monitor runs a multiple of it (60 / 120 / 240), else
            # its own rate divided down to the step nearest the game's 50 Hz - 144 Hz: 72, 165: 55, 75: 75,
            # 50: 50 - always in step with the refresh (vsync). Paced by the clock instead, a 144 or 165 Hz
            # laptop screen showed the frames on an uneven 2-3-2-3 refresh rhythm, torn: a hard flicker
            n = round(refresh / self.hz) if refresh else 0
            if vs_ok and n >= 1 and abs(refresh - n * self.hz) <= 1:
                self.vsync = n
            elif vs_ok and refresh >= 50:
                self.vsync = max(1, int(refresh // 50))
                self.hz = refresh / self.vsync
        if getattr(r, 'half_rate', False) and self.hz > 40 and not self.vrr:   # (Quality Low: every 2nd picture;
                                                                #  G-Sync / FreeSync: every 2nd game frame, tick_timed)
            if self.vsync: self.vsync *= 2
            self.hz /= 2.0
        self._hr_applied = bool(getattr(r, 'half_rate', False))
        if self.vsync > getattr(getattr(r, 'ctxo', None), 'max_swap_interval', 99):
            self.vsync = 0                                      # (macOS: only every refresh; else paced by the clock)
        if os.environ.get('VECTREX_HZ'):                       # (test: a rate by the clock)
            self.hz = float(os.environ['VECTREX_HZ']); self.vsync = 0
        r.swap_interval(0 if self.vrr else self.vsync)
    def set_unit(self, key, v, name='custom'):
        """one part of the Vectrex unit, live (gap: the line gaps, the renderer's line_gap)"""
        if key == 'dacofs' and getattr(self, 'net_game', None):  # (online: R302 moves the joystick comparator - the game
            self.flash("ONLINE: R302 IS THE HOST'S", 'CHANGE IT WHEN OFFLINE', secs=4)   #  itself - so it stays the host's)
            return
        self.unit[key] = v
        self.unit_name = name
        if key == 'gap':
            if self.ren and hasattr(self.ren, 'line_gap'): self.ren.line_gap = v
            self.core.set_gap(v); return
        if key == 'knob' and self.ren:
            self.ren.knob_bright = knob_bias(v)                 # (the renderer turns the lines; the core sends the web)
        if key in UNIT_PICTURE_KEYS:
            self.apply_picture(); return
        for k, i, label, lo, hi, fmt, var in UNIT_PARAMS:
            if k == key and not (i == 1 and self.core.rom.lower().endswith(ADDON_ROM)):   # (the add-ons: the standard
                self.core.set_analog(i, knob_bias(v) if k == 'knob' else v)              #  zero reference, see Core)
    def apply_picture(self):
        """the picture's pots and the yoke (unit_picture): the lines' transform to the core's frames, the high voltage's
        light and spot to the renderer"""
        xf, light, width = unit_picture(self.unit)
        core = getattr(self, 'core', None)
        ideal = getattr(self.args, 'ideal', False)
        if core is not None:
            core.picture = None if ideal else xf
        if self.ren:
            self.ren.hv_light, self.ren.hv_width = light, width
            self.ren.unit_warp = None if ideal else unit_warp(self.unit)   # (the picture's shape: in the tube map)
    def reset_unit(self, part=None):
        """Config's reset: the Unit tab (part 'unit': its rows, switched off at the start, the intro shown), the Circuit
        tab ('circuit': its rows) or all - the owner's measured Vectrex, the pots as the factory set them"""
        own = UNIT_PRESETS['owner']
        if part is None:
            self.unit_preset('owner')
        else:
            keys = [k for k in own if (k in UNIT_TAB_KEYS or k in UNIT_SHAPE_KEYS) == (part == 'unit')]   # (the shape: on Unit)
            for k in keys:
                self.set_unit(k, own[k], self.unit_name)
            same = all(abs(float(self.unit.get(k, own[k])) - float(own[k])) < 1e-9 for k in own)
            self.unit_name = 'owner' if same else 'custom'
        if part in (None, 'unit'):
            self.start_on = False; self.skip_boot = False
        self.save_settings()
    def unit_preset(self, name):
        """the Vectrex unit: a preset ('owner', 'ideal'), or 'random' / 'cranky' - a new believable unit each time,
        slightly off or further off (UNIT_SPREAD)"""
        u = random_unit(name == 'cranky') if name in ('random', 'cranky') else dict(UNIT_PRESETS[name])
        for k, v in u.items():
            self.set_unit(k, v, name)
        self.save_settings()
        self.show_look('Vectrex unit: ' + UNIT_NAMES[name])
    def export_unit(self):
        from tkinter import filedialog
        fn = filedialog.asksaveasfilename(parent=self.root, title='Export this Vectrex unit', defaultextension='.vxunit',
                                          initialdir=ROOT, filetypes=[('Vectrex unit', '*.vxunit'), ('All files', '*.*')])
        if fn:
            try:
                json.dump(dict(vectrex_unit=3, name=UNIT_NAMES.get(self.unit_name, 'Custom'), **self.unit), open(fn, 'w'), indent=1)
                self.show_look('Vectrex unit exported: ' + os.path.basename(fn))
            except OSError as e:
                self.show_look('could not export: %s' % e)
    def import_unit(self):
        from tkinter import filedialog
        fn = filedialog.askopenfilename(parent=self.root, title='Import a Vectrex unit', initialdir=ROOT,
                                        filetypes=[('Vectrex unit', '*.vxunit'), ('All files', '*.*')])
        if not fn:
            return
        try:
            d = json.load(open(fn))
            u = {k: float(d[k]) for k in UNIT_PRESETS['owner'] if k in d}
            if 'beamoff' in u and int(d.get('vectrex_unit', 1)) < 2: u['beamoff'] = float(int(u['beamoff']))   # (see unit_fix 2)
            for k in UNIT_RATE_OWNER:                           # (a file from before the rates: even - see unit_fix 3)
                u.setdefault(k, 0.0)
        except (OSError, ValueError, TypeError) as e:
            self.show_look('not a Vectrex unit file: %s' % e); return
        for k, v in u.items():
            self.set_unit(k, v)
        self.save_settings()
        self.show_look('Vectrex unit imported: ' + os.path.basename(fn))
    QUALITY_NAMES = dict(basic='Basic', low='Low', medium='Medium', high='High', ultra='Ultra', custom='Custom')
    def base_values(self):
        """the picture switches the settings are compared with (Config's changed marks): the Quality profile shown, or
        under Custom the one chosen last - or Optimize's result, when that came last"""
        cur = self.current_profile()
        base = cur if cur != 'custom' else getattr(self, 'quality_base', 'ultra')
        if base == 'optimized':
            vals = dict(self.profile_values('ultra'))
            vals.update({k: v for k, v in getattr(self, 'quality_opt', {}).items() if k in vals})
            return vals
        return self.profile_values(base)
    def base_name(self):
        cur = self.current_profile()
        base = cur if cur != 'custom' else getattr(self, 'quality_base', 'ultra')
        return 'Optimal' if base == 'optimized' else self.QUALITY_NAMES.get(base, base)
    def profile_values(self, key):
        """a Quality profile's switches (vecrender PROFILE_OFF): Ultra - the defaults, High, Medium and Low - some off"""
        r = self.ren
        if not r or not hasattr(r, 'PROFILE_KEYS'):
            return {}
        vals = {k: self.look_default.get(k, getattr(r, k)) for k in r.PROFILE_KEYS if hasattr(r, k)}
        vals.update({k: v for k, v in r.PROFILE_OFF.get(key, {}).items() if k in vals})
        return vals
    def current_profile(self):
        """'low' / 'medium' / 'high' when the picture settings are exactly that profile's - its switches, and every
        other picture setting (Tube, Room light, Case, Overlay) at its default - else 'custom': as in games, changing
        anything under a profile makes it Custom (the owner, 2026-10-26)"""
        r = self.ren
        if not r or not hasattr(r, 'PROFILE_KEYS'):
            return 'ultra'
        def same(v, d):
            return abs(float(v) - float(d)) <= 1e-6 if isinstance(d, float) else v == d
        rest = [k for k in self.look_keys if k not in r.PROFILE_KEYS and k != 'line_gap']   # (line_gap: the Vectrex unit's)
        if not all(same(getattr(r, k), self.look_default[k]) for k in rest):
            return 'custom'
        for key in ('ultra', 'high', 'medium', 'low', 'basic'):
            if all(same(getattr(r, k), v) for k, v in self.profile_values(key).items()):
                return key
        return 'custom'
    def set_profile(self, key):
        """Quality: a profile (Low / Medium / High) - as a game's presets: every picture setting (Tube, Room light, Case,
        Overlay) to its default, then the profile's switches; changed by hand afterwards they make it Custom. (Not the
        Vectrex unit's line gaps, nor which overlay a game uses or where it sits)"""
        r = self.ren
        if not r:
            return
        art = False
        for k in self.look_keys:
            if k != 'line_gap' and getattr(r, k) != self.look_default[k]:
                setattr(r, k, self.look_default[k]); art = art or k.startswith(('art_', 'scr_'))
        for k, v in self.profile_values(key).items():
            setattr(r, k, v)
        self.quality_base = key
        if art:
            self.load_art()
        self.apply_rate()                                       # (Low: 30 pictures a second - half_rate)
        self.save_settings()
        if getattr(self, 'deck', None):
            try: self.deck.sync_all()
            except Exception: pass   # noqa
        self.show_look('quality: ' + self.QUALITY_NAMES[key])
        self.flash('QUALITY: ' + self.QUALITY_NAMES[key].upper())   # (in the middle of the picture: seen at once)
    def reset_all(self):
        """the Config window's Reset all: every strip to its defaults, under the Quality profile chosen - Low, Medium
        or High: that profile's; Custom: High"""
        base, name = self.base_values(), self.base_name()   # (before anything changes: the reference)
        if self.ren:
            for k, v in base.items():
                setattr(self.ren, k, v)
        self.reset_tube(); self.reset_light(); self.reset_case(); self.reset_overlay()
        self.reset_sound(); self.reset_unit(); self.reset_display(); self.reset_addons(); self.reset_head()
        self.save_settings()
        self.show_look('all settings: the defaults (quality %s)' % name)
        self.flash('DEFAULTS: ' + name.upper())
    # Config > Reset all settings: every setting as a new install has it (the owner, 2026-11-26: the look, HDR - everything;
    # the phone apps alike). Not settings, kept: the gamer name and its key, the debug report's email, the window's size
    # and the windows' places, the recent games and the ROM browser's folder, Config's tab, the Quality profile (this PC's,
    # from the setup or Optimize) and Optimize's result, the volume knob (the power switch), the notes not to show again,
    # the first-start setup done
    def factory_list(self):
        """(name, now, a new install's) for every setting factory_reset puts back - factory_changed compares them"""
        r, c, base = self.ren, self.run.crt, self.base_values()
        own = UNIT_PRESETS['owner']
        s = self.inp.save()
        keys = {p: {k: [list(x) for x in DEFAULT_KEYS[p][k] if x[0] not in RESERVED_VK] for k in CTRL_INPUTS} for p in ('p1', 'p2')}
        L = [('look ' + k, getattr(r, k), base.get(k, self.look_default[k])) for k in self.look_keys if k != 'line_gap'] if r else []
        L += [('sound ' + k, getattr(c, k), self.sound_default[k]) for k in self.sound_keys if k != 'volume']
        L += [('unit', (self.unit_name, {k: float(self.unit.get(k, v)) for k, v in own.items()}), ('owner', {k: float(v) for k, v in own.items()})),
              ('controls', (s['keys'], s['dev'], all(m == default_map(d) for d, m in s['pads'].items())), (keys, {'p1': 'auto', 'p2': 'keyboard'}, True)),
              ('game settings', bool(self.per_game), False), ('overlays chosen', bool(self.art_for), False),
              ('overlay places', (bool(self.art_adj_game) or bool(self.art_adj), [float(v) for v in self.art_adj_all],
                                  self.art_adj_now() if r and getattr(self, 'art_adj_ready', False) else [0.0, 0.0, 1.0]), (False, [0.0, 0.0, 1.0], [0.0, 0.0, 1.0])),
              ('overlay auto', self.art_auto, True), ('scratches', getattr(r, 'scr_seed', 1), 1),
              ('rotate', self.rot, 0), ('monitor size', self.monitor_inch, 0.0), ('real size', self.real_on, False),
              ('deck', (self.fps_on, self.knob_on, self.cart_on, self.osd_meters), (True, True, True, True)),
              ('smooth', self.smooth, True), ('run-ahead', self.run_ahead, False), ('screen', (self.vrr, self.rate), (False, 'max')),
              ('on top', self.on_top, False), ('hdr', (self.hdr_mode, float(self.hdr_frac)), ('auto', 1.0)) if hasattr(self, 'hdr_mode') else ('hdr', 0, 0),
              ('colours', PALETTE_SET, 'blue'), ('game list', self.lib_on, True),
              ('library', (self.lib.look, self.lib.cols, self.lib.cat) if self.lib else tuple(self.lib_keep.get(k, v) for k, v in
                           (('lib_look', 'boxes'), ('lib_cols', 4), ('lib_cat', 'All'))), ('boxes', 4, 'All')),
              ('cartridge', (self.cart_hw, self.speech_user, bool(self.p2_games), self.p2_auto, self.usb_hid, self.uvm2_mode, self.show_um2),
               ('auto', 'off', False, True, True, 'exact', True)),
              ('power', (self.start_on, self.skip_boot), (False, False)), ('tv shortcuts', self.pad_shortcuts, True), ('mouse', self.mouse_stick, False),
              ('3d imager', (self.imager_note, self.imager_eye), (True, 'centre')), ('sd cards', (self.sd_dir, self.px_dir), (SD_DEFAULT, PX_DEFAULT)),
              ('recording', dict(self.rec_opts), dict(recorder.DEFAULTS)),
              ('online', (self.net_server_s, self.net_osd, self.chat_sound), ('', True, True)), ('update check', self.update_check, True)]
        if r and hasattr(r, 'line_gap'):
            L.append(('line gap', float(r.line_gap), float(own['gap'])))
        return L
    def factory_changed(self):
        """the settings not as a new install has them: their names (Config's Reset all settings: nothing to do when none)"""
        def same(v, d):
            if isinstance(d, float) and not isinstance(v, (bool, str)):
                return abs(float(v) - d) <= 1e-6
            if isinstance(d, dict) and isinstance(v, dict) and d.keys() == v.keys():
                return all(same(v[k], d[k]) for k in d)
            if isinstance(d, tuple) and isinstance(v, tuple) and len(v) == len(d):
                return all(same(a, b) for a, b in zip(v, d))
            return v == d
        return [n for n, v, d in self.factory_list() if not same(v, d)]
    def factory_reset(self):
        """Config > Reset all settings: everything factory_list names back to a new install's, at once - Config's tabs
        (under the Quality profile, as Reset all always did), the games' own settings, overlays and places, the controls,
        the display and screen rate, HDR, the colours, the game list, the cartridge and port 2, recording, online"""
        changed = self.factory_changed()
        self.per_game = {}; self.game_global = None             # (no game's own: the everyday settings, as new)
        self.art_for = {}; self.art_adj_game = {}; self.art_adj = {}; self.art_adj_all = [0.0, 0.0, 1.0]; self.art_auto = True
        r = self.ren
        if r and hasattr(r, 'scr_seed'):
            r.scr_seed = 1
        base = self.base_values()
        self.reset_all()                                        # (every tab: the picture, the sound, the unit, the display,
        if r:                                                   #  the ports - the cartridge in again if its hardware changed)
            for k in self.look_keys:                            # (and what those leave: head tracking on / off ...)
                if k != 'line_gap':
                    setattr(r, k, base.get(k, self.look_default[k]))
            self.load_art()
        self.start_on = False; self.skip_boot = False; self.pad_shortcuts = True
        self.inp.reset()
        self.mouse_stick = False; self.mouse_btn = 0; self.inp.mouse = None
        if self.on_top:
            self.on_top = False; self.apply_on_top()
        if hasattr(self, 'hdr_mode') and (self.hdr_mode != 'auto' or self.hdr_frac != 1.0):
            if r and getattr(r, 'hdr', None) and self.hdr_frac != 1.0:
                r.hdr_stop()
            self.hdr_mode = 'auto'; self.hdr_frac = 1.0; self.hdr_apply()
        if PALETTE_SET != 'blue':
            self.set_palette('blue')
        if not self.lib_on:
            self.set_lib(True)
        if self.lib:
            self.lib.look, self.lib.cols, self.lib.cat = 'boxes', 4, 'All'
        self.lib_keep = {'lib_look': 'boxes', 'lib_cols': 4, 'lib_cat': 'All'}   # (written over the file's: save_settings keeps the rest)
        self.rec_opts = dict(recorder.DEFAULTS)
        self.net_server_s = ''; self.net_osd = True; self.chat_sound = True; self.update_check = True
        self.ultra_rate = None
        self.game_loaded = self.rom_name; self.game_start = json.loads(json.dumps(self.game_now()))
        self.save_settings()
        if getattr(self, 'deck', None):
            try: self.deck.sync_all()
            except Exception: pass   # noqa
        left = self.factory_changed()
        print('settings: reset all, as a new install (%d changed: %s)%s' % (len(changed), ', '.join(changed),
              ' - still not: ' + ', '.join(left) if left else ''), flush=True)
        self.show_look('all settings: as a new install')
        self.flash('SETTINGS RESET')
        return changed
    def set_quality(self, mode):
        """(older callers: 'auto' / '0'..'2')"""
        self.set_profile({'0': 'medium', '1': 'high'}.get(mode, 'ultra'))
    def test_pc(self, parent=None):
        """Quality > Optimize...: the tests, what they turned off (pctest.py)"""
        return pctest.window(self, parent)
    def set_screen(self, mode):
        """Display > Screen: '60' (fixed 60 Hz), 'max' (the monitor's full rate), 'vrr' (G-Sync / FreeSync)"""
        self.vrr = mode == 'vrr'
        self.ultra_rate = None                                  # (chosen by hand: Ultra leaves it alone)
        if mode != 'vrr':
            self.rate = mode
        self.apply_rate()
        self.save_settings()
        self.show_look('screen: ' + ("G-Sync / FreeSync (the game's frame rate)" if self.vrr else
                                     '%d Hz' % round(self.hz) + (' (vsync)' if self.vsync else '')))
    def turn_volume(self, d):
        """Page Up / Page Down: the volume knob (and its dirty potentiometer). As on the Vectrex it is
        also the power switch: turned all the way down (0 %) it clicks off, turned up from there on.
        At either end stop it does not turn (no scratch)."""
        c = self.run.crt
        old = c.volume
        new = round(max(0.0, min(1.0, old + d)), 3)                 # (5 % steps)
        if new == old:
            return 'break'
        c.volume = new
        if new == 0 and old > 0:
            self.vol_before_off = old                           # (switched on again: back to this)
        if new > 0:
            c.new_turn()
        if (new > 0) != self.run.power:
            self.set_power(new > 0)
        self.show_look('volume')
        return 'break'
    def turn_voice(self, d):
        """Ctrl+Page Up / Ctrl+Page Down: the speech module's own volume (5 % steps, 0 - 200 %)"""
        c = self.run.crt
        c.voice_vol = round(max(0.0, min(2.0, c.voice_vol + d)), 3)
        self.show_look('voice_vol')
        return 'break'
    def reset_button(self, e=None):
        """Ctrl+R: the Vectrex RESET button (RAM kept: the BIOS warm-starts the cartridge)"""
        if self.run.power:
            self.run.flags |= 4
        return 'break'
    # ---------------------------------------------------------------- the tube switching on and off
    # On: the cathode heater warms up, so a cold tube fades in from black: 5 s after 30 s or more off
    # (or the first start), shorter the shorter it was off (15 s off: 2.5 s), at least 0.3 s. A still
    # warm tube comes on almost at once, but its high voltage builds up abruptly: the picture bulges
    # out and settles. Off: the deflection collapses in a flash: mostly a zap - the vector being drawn
    # cut off, one smooth bright freehand stroke (mostly 5-8 cm) anywhere on the screen; now and then
    # the picture shrinking into the centre in 0.05 s and stopping at 30 %. Everything the beam drew -
    # the last picture, the zap, every shrinking copy - then fades in the phosphor as measured
    # (vecrender.PHOS_A), like any picture.
    CRT_COLLAPSE = 0.05                 # (the shrinking picture: to 30 % in 0.05 s, then only its afterglow)
    def crt_on(self, off_for):
        self.crt_on_t = time.perf_counter()
        self.crt_fade = max(0.3, min(5.0, off_for / 30.0 * 5.0))
        self.crt_bulge = 0.07 * max(0.0, 1.0 - off_for / 30.0)
    def crt_off(self):
        self.crt_off_t = time.perf_counter(); self.zap_lit = False
        self.flush = True                                       # (the beam stops: all into the afterglow)
        # (only what was on screen: lines the core clamped to the border would streak in from the
        #  corners as the picture collapses)
        self.off_lines = [ln for ln in self.lines
                          if -6000 < ln[0] < ALG_MAX_X + 6000 and -6000 < ln[2] < ALG_MAX_X + 6000
                          and -6000 < ln[1] < ALG_MAX_Y + 6000 and -6000 < ln[3] < ALG_MAX_Y + 6000]   # (the core's margin, vecx.c ALG_CLIP)
        # the real Vectrex mostly flashes one cut-off stroke (the zap); now and then the picture
        # shrinks into the centre instead
        import random
        rnd = random.Random()
        self.crt_warp_ph0 = rnd.uniform(0, 6.3)                 # (the snapshot's fixed warp)
        self.crt_mode = os.environ.get('VECTREX_OFF_MODE') or ('streak' if rnd.random() < 0.7 else 'warp')
        # the zap: the last vector the beam was drawing, cut off - one smooth stroke anywhere within
        # the last picture
        if self.off_lines:
            xs = [v for ln in self.off_lines for v in (ln[0], ln[2])]; ys = [v for ln in self.off_lines for v in (ln[1], ln[3])]
            box = (min(xs), min(ys), max(xs), max(ys))
        else:
            box = (ALG_MAX_X * 0.2, ALG_MAX_Y * 0.2, ALG_MAX_X * 0.8, ALG_MAX_Y * 0.8)
        # 6 in 10 are 5-8 cm long on the tube, 3 in 10 are 2-5 cm, 1 in 10 is a squiggle (a small open
        # loop with a longer curved tail); always one freehand line, hardly ever straight, anywhere on
        # the screen. Its bend changes smoothly along the way.
        cm = ALG_MAX_Y / 24.0                                   # (the tube is about 24 cm tall)
        def bend():
            return rnd.choice((-1, 1)) * rnd.uniform(0.8, 3.2)
        roll = rnd.random()
        if roll < 0.6:
            length = rnd.uniform(5.0, 8.0) * cm
        elif roll < 0.9:
            length = rnd.uniform(2.0, 5.0) * cm
        else:
            length = rnd.uniform(4.0, 7.0) * cm
        squiggle = roll >= 0.9
        k0, k1 = bend(), bend()
        kw = rnd.choice((0.0, rnd.uniform(1.5, 4.0))); fw = rnd.uniform(0.6, 1.6); pw = rnd.uniform(0, 6.3)
        loop = rnd.choice((-1, 1)) * rnd.uniform(1.4, 1.9) * 2 * math.pi   # (squiggle: the loop's turn)
        x, y = rnd.uniform(0.08, 0.92) * ALG_MAX_X, rnd.uniform(0.08, 0.92) * ALG_MAX_Y
        a = rnd.uniform(0, 2 * math.pi)
        n = 80; step = length / n
        pts = [(x, y)]
        for i in range(n):
            u = i / float(n)
            if squiggle and u < 0.35:                         # a small loop, tightening, then the tail
                da = loop * (u / 0.35) * 2.0 / (0.35 * n)
            else:
                da = (k0 * (1.0 - u) ** 2 + k1 * u * u + kw * math.sin(2 * math.pi * fw * u + pw)) / n
            a += da
            x += step * math.cos(a); y += step * math.sin(a)
            pts.append((x, y))
        # within the visible picture (not past its edge, off the sheet or on the overlay's border):
        # shifted back inside, or (too big) made smaller - still one smooth stroke
        bx0, bx1, by0, by1 = 0.06 * ALG_MAX_X, 0.94 * ALG_MAX_X, 0.05 * ALG_MAX_Y, 0.95 * ALG_MAX_Y
        xs = [p_[0] for p_ in pts]; ys = [p_[1] for p_ in pts]
        k = min(1.0, (bx1 - bx0) / max(1.0, max(xs) - min(xs)), (by1 - by0) / max(1.0, max(ys) - min(ys)))
        cx0, cy0 = (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0
        pts = [(cx0 + (px_ - cx0) * k, cy0 + (py_ - cy0) * k) for px_, py_ in pts]
        xs = [p_[0] for p_ in pts]; ys = [p_[1] for p_ in pts]
        dx = max(0.0, bx0 - min(xs)) - max(0.0, max(xs) - bx1); dy = max(0.0, by0 - min(ys)) - max(0.0, max(ys) - by1)
        pts = [(px_ + dx, py_ + dy) for px_, py_ in pts]
        self.streaks = [(int(x0), int(y0), int(x1), int(y1), 90, 40, 0) for (x0, y0), (x1, y1) in zip(pts, pts[1:])]

    def crt_fx(self):
        """set the renderer's tube state for this draw; returns the lines to show while switched off"""
        r = self.ren
        if not r:
            return None
        now = time.perf_counter()
        if self.run.power:
            t = now - getattr(self, 'crt_on_t', now)
            f = min(1.0, t / getattr(self, 'crt_fade', 0.3))
            r.crt_gain = (f * f * (3.0 - 2.0 * f)) ** 2.6       # slow start, then up to full brightness
            s = 1.0
            if t < 0.5 and getattr(self, 'crt_bulge', 0):
                s = 1.0 + self.crt_bulge * math.sin(math.pi * t / 0.5) * (1.0 - t / 0.5) * 2.0
            r.crt_sx = r.crt_sy = s; r.crt_skew = r.crt_shift = r.crt_garble = r.crt_warp = 0.0
            r.overlay = None; r.crt_width = 1.0
            r.decay_override = None
            return None
        t = (now - getattr(self, 'crt_off_t', now - 99)) / float(os.environ.get('VECTREX_OFF_SLOW', 1))   # (test: slow motion)
        r.decay_override = None; r.overlay = None; r.imm_max = False
        r.crt_sx = r.crt_sy = 1.0; r.crt_skew = r.crt_shift = r.crt_garble = r.crt_warp = 0.0
        r.crt_gain = 1.0; r.crt_width = 1.0
        if getattr(self, 'crt_mode', 'warp') == 'streak':
            if not getattr(self, 'zap_lit', True):            # the zap: drawn once, bright, as one even
                self.zap_lit = True                           # line (overlapping pieces do not add up);
                r.crt_gain = 1.2; r.imm_max = True            # then it fades in the phosphor
                return self.streaks
            return []
        c = self.CRT_COLLAPSE
        if t < c:                                             # the picture shrinking very fast into the
            p = t / c                                         # centre, stopping at 30 %: every copy is
            s = 1.0 - 0.7 * p                                 # drawn into the phosphor and fades there
            r.crt_sx = s; r.crt_sy = s                        # (not warped: the picture, smaller - but the
            r.crt_width = 1.0 / s ** 0.15                     #  spot does not shrink, it even blooms, so
            r.crt_warp_ph = self.crt_warp_ph0                 #  the small copy loses its detail; about
            r.crt_gain = 0.15 + 0.85 * p * p                  #  1.2x at 30 %; the last copy is the brightest)
            return getattr(self, 'off_lines', [])
        return []

    def set_power(self, on):
        """the power switch (on the volume knob): off - dark, silent; on - a cold start"""
        if on == self.run.power:
            return
        if not on and getattr(self, 'net_game', None):          # (online: switching off and on would start the game
            self.net_flash('ONLINE: THE VECTREX STAYS ON', 'LEAVE THE GAME TO SWITCH OFF', secs=3)   #  again on one side)
            return 'break'
        self.run.power = on
        c = self.run.crt
        c.overlay = list(c.snd_on if self.run.power else c.snd_off)
        if self.run.power:
            self.run.flags |= self.power_flags()
            self.crt_on(time.perf_counter() - getattr(self, 'crt_off_t', -1e9))
        else:
            self.crt_off()
        self.title()
        return 'break'

    # ---------------------------------------------------------------- online play (netplay.py, a prototype)
    def hdr_apply(self):
        """View > HDR: the picture through an HDR monitor's headroom when Windows has HDR on (vecrender.hdr_start)"""
        r = self.ren
        if not r or not hasattr(r, 'hdr_start'):
            return
        if getattr(self, 'hdr_mode', 'auto') == 'off':
            if r.hdr:
                r.hdr_stop(); print('HDR: off', flush=True)
            return
        msg = r.hdr_start(force=bool(os.environ.get('VECTREX_TEST_HDR')), frac=getattr(self, 'hdr_frac', 1.0))
        if msg:
            print(msg, flush=True)
        if r.hdr is None and getattr(self, 'hdr_mode', 'auto') == 'auto':
            self.root.after(5000, self.hdr_apply)                # (HDR switched on in Windows later: taken up)
    def toggle_hdr(self):
        self.hdr_mode = 'off' if getattr(self, 'hdr_mode', 'auto') != 'off' else 'auto'
        self.hdr_apply(); self.save_settings()
        self.flash('HDR: ' + ('ON' if self.ren and self.ren.hdr else 'OFF' if self.hdr_mode == 'off' else 'NO HDR MONITOR'), secs=2)
    def net_start(self):
        """--net-host / --net-join / --net-online: as the Online window's Host and Join"""
        a = self.args
        online = getattr(a, 'net_online', False)                # (through the meeting point: a code instead of an address)
        if a.net_host or online:
            self.net_begin('host', direct_port=None if online else (a.net_host or None))
        else:
            self.net_begin('join', target=a.net_join)
    def net_server(self):
        """the meeting point (host, port): Online settings, else netplay.SERVER"""
        import netplay
        s = (getattr(self, 'net_server_s', '') or '').strip()
        if s:
            h, _, p = s.rpartition(':') if ':' in s else (s, '', '')
            try:
                return (h or s, int(p) if p else netplay.SERVER[1])
            except ValueError:
                pass
        return netplay.SERVER
    # ---------------------------------------------------------------- VecLink: two consoles on one PC
    def lan_info(self, net, port):
        """what a direct host announces on this network (netplay.LanBeacon): its game and how to reach it"""
        g = net.offer or {}
        return dict(name=g.get('name', ''), md5=g.get('md5', ''), size=g.get('size', 0), port=port,
                    gamer=net.me_name or '', veclink=bool(g.get('veclink')))
    def lan_announce(self, net, port):
        """a direct host waiting for player 2: its game announced on the local network once a second (no meeting point,
        no code - the Online window's 'Games on this network'), until player 2 came or the hosting ended"""
        import netplay
        old = getattr(self, 'net_beacon', None)
        if old is not None:
            old.stop()
        b = self.net_beacon = netplay.LanBeacon(self.lan_info(net, port)); b.start()
        def watch():
            if getattr(self, 'net_pending', None) is not net or getattr(self, 'net_game', None) or net.lost:
                b.stop(); return
            b.info = dict(self.lan_info(net, port), nver=netplay.NET_VER)   # (the host changed its game: the new one)
            self.root.after(1000, watch)
        self.root.after(1000, watch)
    def lan_join(self, g):
        """a game from 'Games on this network': joined directly at its address"""
        self.net_last_join = '%s:%d' % (g['addr'], g['port']); self.net_via_room = False
        self.net_begin('join', target=self.net_last_join)
    def host_lan(self):
        """Online > Host on local network (LAN): hosting directly (UDP 7744), announced on the local network - player 2 picks it
        from the list in their Online window, or types this PC's address; no meeting point, no internet needed"""
        import netplay
        self.online_window()
        self.net_begin('host', direct_port=netplay.PORT)
    def host_veclink(self):
        """Online > Host VecLink game: hosting as usual, the game offered as a VecLink game (net_offer)"""
        self.net_vl_want = True
        self.online_window('host')
    def veclink_b(self):
        """this window is Vectrex B of a VecLink pair (started by the other with --veclink FILE,B)"""
        v = getattr(self.args, 'veclink', None)
        return bool(v) and v.rsplit(',', 1)[-1].upper() == 'B'
    def veclink_on(self):
        return bool(Core.veclink) and not getattr(self, 'vl_online', False)
    def toggle_veclink(self):
        """Online > Test VecLink on this PC: a second Vectrex (a second window, Vectrex B) with the same game, its port 2 joined
        to this one's by Alex Herbert's VecLink cable (V2: buttons 1-3 and ground straight through, veclink.c) - for games
        made for two consoles (Berzerk Arena's LINK GAME) and for testing your own. Again: the cable out, Vectrex B closes."""
        if self.veclink_b():
            return self.flash('VECLINK: CHANGE IT IN', 'THE OTHER WINDOW (VECTREX A)', secs=3)
        if getattr(self, 'vl_online', False):
            return self.flash('ONLINE VECLINK GAME', 'ONLINE > LEAVE ENDS IT', secs=3)
        if self.veclink_on():
            self.veclink_stop()
            Core.veclink = None
            self.inp.pad_needs_focus = False
            self.vl_restore()
            self.restart(self.args.rom)
            return self.flash('VECLINK: CABLE OUT', 'VECTREX B CLOSED', secs=3)
        if self.net_busy():
            return self.flash('VECLINK: NOT WHILE ONLINE', secs=3)
        path = os.path.join(CACHE_DIR, 'veclink_%d.lnk' % os.getpid())
        try:                                                    # (cables of earlier sessions: 1 MB each - one still in use
            for old in os.listdir(CACHE_DIR):                   #  by another pair can not be removed, and is left)
                if old.startswith('veclink_') and not old.startswith('veclink_%d.' % os.getpid()):
                    try: os.remove(os.path.join(CACHE_DIR, old))
                    except OSError: pass
        except OSError:
            pass
        for f in (path, path + '.stop'):
            try: os.remove(f)
            except OSError: pass
        cmd = [sys.executable] if getattr(sys, 'frozen', False) else [sys.executable, os.path.abspath(__file__)]
        cmd += ([self.args.rom] if self.args.rom else []) + ['--veclink', path + ',B', '--veclink-partner', str(os.getpid())]
        if self.settings_f != getattr(self.args, 'settings_own', self.settings_f): cmd += ['--session', self.settings_f]
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            self.vl_proc = subprocess.Popen(cmd, cwd=ROOT)
        except OSError as e:
            return self.rom_error('VecLink: Vectrex B did not start: %s' % e)
        Core.veclink = (path, 'A')
        self.inp.pad_needs_focus = True
        self.restart(self.args.rom)                             # (both consoles switched on together: the cable's clocks)
        self.flash('VECLINK: CABLE IN', 'VECTREX B STARTS IN ITS OWN WINDOW',
                   'TWO CONTROLLERS: ONE EACH' if self.inp.split_pads() else 'F8: THE OTHER VECTREX', secs=5)
        if not self.full:
            self.vl_saved = (self.zoom, self.root.geometry())  # (the window as it was: back when the cable is out)
            self.vl_place('A')
        self.root.after(1000, self.veclink_watch)
        self.root.after(500, self.vl_front_poll)
    def vl_place(self, side):
        """Test VecLink on this PC: the two windows side by side - A the left half of the desktop, B the right (made
        smaller to fit when wider than half) - the owner, 2026-11-13"""
        if self.full or not Core.veclink:
            return
        try:
            l, t, r, b = self.desktop()
            half = (r - l) // 2
            fr = vecrender.frame_rect(self.root.winfo_id())
            x, y, ow = self.root.winfo_x(), self.root.winfo_y(), self.root.winfo_width()
            ex0, ex1 = (x - fr[0], fr[2] - (x + ow)) if fr else (8, 8)
            if ow + ex0 + ex1 > half and ow > 1:
                self.set_zoom(self.zoom * (half - ex0 - ex1) / float(ow))
                self.root.update_idletasks()
            ow = self.root.winfo_width()
            nx = (l if side == 'A' else l + half) + ex0 + max(0, (half - ow - ex0 - ex1) // 2)
            self.root.geometry('+%d+%d' % (nx, self.root.winfo_y()))
        except Exception:   # noqa
            pass
    def vl_restore(self):
        """the cable out: Vectrex A's window back to its size and place from before"""
        sv = getattr(self, 'vl_saved', None); self.vl_saved = None
        if sv and not self.full:
            try:
                self.set_zoom(sv[0]); self.root.geometry(sv[1])
            except Exception:   # noqa
                pass
    def vl_other_front(self, e=None):
        """F8 with Test VecLink on this PC: the other Vectrex's window in front (and with it the keyboard and a single
        controller)"""
        if not Core.veclink or getattr(self, 'vl_online', False):
            return None
        me = Core.veclink[1]
        pid = getattr(self.args, 'veclink_partner', 0) if me == 'B' else getattr(getattr(self, 'vl_proc', None), 'pid', 0)
        if IS_WIN and pid:
            try: ctypes.windll.user32.AllowSetForegroundWindow(int(pid))   # (this program is in front: it may hand it on)
            except Exception: pass   # noqa
        try:
            open(Core.veclink[0] + '.front' + ('A' if me == 'B' else 'B'), 'w').close()
        except OSError:
            pass
        return 'break'
    def vl_front_poll(self):
        """every 0.1 s while the cable is in: the other window asked (F8) for this one to come to the front"""
        if not Core.veclink or getattr(self, 'vl_online', False):
            return
        f = Core.veclink[0] + '.front' + Core.veclink[1]
        if os.path.exists(f):
            try: os.remove(f)
            except OSError: pass
            try:
                self.root.deiconify(); self.root.lift(); self.root.focus_force()
                self.screen.focus_set()
            except tk.TclError:
                pass
        self.root.after(100, self.vl_front_poll)
    def veclink_stop(self):
        """Vectrex B closes (it watches for this file - a frozen program's own process, not killed)"""
        if Core.veclink:
            try:
                open(Core.veclink[0] + '.stop', 'w').close()
            except OSError:
                pass
        self.vl_proc = None
    def veclink_watch(self):
        """once a second while the cable is in. A: Vectrex B closed - the cable out (its wires idle already).
        B: Vectrex A asked it to close, or A is gone - B closes."""
        if not Core.veclink:
            return
        if self.veclink_b():
            gone = os.path.exists(Core.veclink[0] + '.stop') or not pid_alive(getattr(self.args, 'veclink_partner', 0) or 0)
            if gone:
                return self.quit()
        else:
            pr = getattr(self, 'vl_proc', None)
            if pr is not None and pr.poll() is not None:
                Core.veclink = None; self.vl_proc = None
                self.inp.pad_needs_focus = False
                self.vl_restore()
                return self.flash('VECLINK: VECTREX B CLOSED', 'CABLE OUT', secs=4)
        self.root.after(1000, self.veclink_watch)
    def net_busy(self):
        """online now: connected, or waiting for the other player"""
        return bool(getattr(self, 'net_game', None) or getattr(self, 'net_pending', None))
    def net_uvm2_note(self, rom, g):
        """online, a UVMC2 game in Fast or Dev: who decided it (the slower PC) - for the chat; None in Exact"""
        mine, used = getattr(self, 'uvm2_mode', 'exact'), g.get('uvm2_net', 'exact')
        if not rom.lower().endswith('.um2') or used == 'exact':
            return None
        slow = 'Exact' if used == 'fast' else 'Exact and Fast'
        if mine == used:                                    # (this PC's own setting decided it)
            return ('Your PC is set to %s mode for UVMC2 games, so this game runs in %s mode for both players.'
                    % (used.capitalize(), used.capitalize()))
        who = getattr(self.net, 'peer_name', '') if getattr(self, 'net', None) else ''
        who = ("%s's PC" % who) if who else "The other player's PC"
        return ('%s is too slow for %s, so UVMC2 games run in %s mode for this game. Your own setting (%s) is kept: '
                'it is back when you leave online play.' % (who, slow, used.capitalize(), mine.capitalize()))
    def net_uvm2_rows(self, g):
        """the same, short, for the picture"""
        return ('ONLINE: UVMC2 IN %s MODE' % g.get('uvm2_net', 'exact').upper(), 'THE SLOWER PC DECIDES')
    def net_flash(self, *rows, secs=2.0):
        """an online message: in the picture, and the Online window's state line"""
        rows = [r.replace('ONLINE: ', '').replace('ONLINE ', '') for r in rows]
        self.net_msg = (' - '.join(r.lower() for r in rows if r) + '.').capitalize()
        self.flash(*rows, secs=secs)
    def net_leave(self):
        """Online > Leave: the game goes on here alone (or the waiting stops); this PC's own network ends too"""
        self.net_rehost_left = 0
        try:
            import adhoc
            adhoc.stop()
        except Exception:
            pass
        if getattr(self, 'net_pending', None) is not None:
            self.net_cancel = True
            self.net_msg = 'Stopped waiting.'
        if getattr(self, 'net_game', None):
            self.net_end('ONLINE: YOU LEFT')
    def net_begin(self, role, target=None, direct_port=None, public=None):
        """host (player 1: this game, through the meeting point - or direct_port: straight on that UDP port) or join
        (target: a code, or an address[:port]) - waits in a thread; net_poll takes the result. public: a gamer name -
        the game is listed in the meeting point's game room (Find players) until someone joins"""
        import netplay
        a = self.args
        if self.net_busy():
            self.net_flash('ONLINE: LEAVE THE GAME FIRST', secs=4); return
        addr, port, server, code, game = None, netplay.PORT, None, None, None
        if role == 'host':
            port = direct_port or netplay.PORT
            if not (a.rom and os.path.isfile(a.rom)):
                self.net_flash('ONLINE: HOST A GAME', 'START WITH A VECTREX ROM', secs=8); return
            game, note = self.net_offer(a.rom)
            if not direct_port:
                server = self.net_server()
        elif netplay.is_code(target or ''):
            server, code = self.net_server(), target.strip().upper()
        else:
            addr, _, p = (target or '').strip().partition(':')
            if not addr:
                self.net_flash('ONLINE: TYPE A CODE', 'OR AN ADDRESS', secs=4); return
            port = int(p) if p.isdigit() else netplay.PORT
        self.net_log = []; self.net_msg = ''; self.net_cancel = False
        try:
            net = netplay.NetPlay(role, addr, port, log=self.net_log.append, server=server, code=code)
        except OSError as e:
            self.net_flash('ONLINE: THE NETWORK REFUSED', str(e)[:34].upper(), secs=8); return
        net.me_name = self.gamer if getattr(self, 'gamer_ok', False) else ''
        net.me_key = getattr(self, 'player_key', '') if net.me_name else ''
        if not net.me_name and getattr(self, 'gamer_local', False) and server is None:   # (a direct game: the name
            net.me_name = self.gamer                            #  used on this network only - no key, no meeting point)
        self.net_pending, self.net_role, self.net_direct = net, role, bool(direct_port)
        if self.speech != 'off' and a.rom:                      # (online: port 2 is the other player's - the joystick in)
            self.restart(a.rom)
        label = (target or '').strip().upper()
        if role == 'host':
            game['host_name'] = net.me_name                     # (the joiner's chat names the host)
            game['uvm2'] = getattr(self, 'uvm2_mode', 'exact')  # (its UVMC2 mode: the joiner answers with the agreed one)
            net.offer, net.offer_rom = game, os.path.abspath(a.rom)
            net.game_info = dict(name=game['name'], md5=game['md5'], size=game['size'])
            if public:
                net.game_info.update(pub=1, gamer=public)           # (the game room lists it under this name)
            self.net_public = public if server else None
            if server:
                self.flash('ONLINE: ASKING THE MEETING POINT', 'FOR A CODE', secs=600)
                def show_code(net=net):                           # (the code, as soon as the meeting point gave it)
                    if getattr(self, 'net_result', 1) is not None or net.lost:
                        return
                    if net.code and public:
                        self.flash('IN THE GAME ROOM AS ' + public, 'WAITING FOR A PLAYER 2', secs=WAIT_MSG_S)
                    elif net.code:
                        self.flash('ONLINE CODE: ' + ' '.join(net.code), 'TELL PLAYER 2 THIS CODE', secs=WAIT_MSG_S)
                    else:
                        self.root.after(200, show_code)
                self.root.after(200, show_code)
            else:
                self.flash('ONLINE: WAITING FOR PLAYER 2', 'UDP PORT %d' % port, secs=WAIT_MSG_S)
                self.lan_announce(net, port)                    # (on this network: in every Online window's list)
        else:
            self.flash('ONLINE: JOINING', label, secs=600)
        self.net_result = None
        def work():
            stop = lambda: getattr(self, 'quitting', False) or getattr(self, 'net_cancel', False)
            g = net.connect(game, timeout=600.0, stop=stop)
            rom = None
            if g == 'missing':
                g, rom = None, 'missing'
            elif g == 'version':                                # (the other side has another emulator version)
                g, rom = None, 'version'
            elif g == 'bios':                                   # (player 2 has another BIOS)
                g, rom = None, 'bios'
            elif isinstance(g, str):                            # (no meeting point, or its answer: no such code...)
                g, rom = None, 'server:' + g
            elif g and role == 'join' and g.get('bios') and netplay.rom_md5(BIOS) and g['bios'] != netplay.rom_md5(BIOS):
                net.accept(False, netplay.BIOS_NO.decode('latin-1'))   # (another BIOS here: the games would part)
                g, rom = None, 'bios_here'
            elif g and role == 'join':
                here = a.rom if (a.rom and netplay.rom_md5(a.rom) == g.get('md5')) else None
                dirs = [os.path.join(ROOT, 'roms')] + ([os.path.dirname(os.path.abspath(a.rom))] if a.rom else [])
                if g.get('card'):                                   # (a PiTrex program lives on its card)
                    dirs += [d for d in (self.px_dir, self.sd_dir) if d and os.path.isdir(d)]
                rom = here or netplay.find_rom(g.get('md5'), g.get('size', -1), dirs)
                g['jit_fast'] = bool(rom is not None and g.get('arch') and g.get('arch') == netplay.arch())
                g['uvm2_net'] = netplay.uvm2_agree(g.get('uvm2', 'exact'), getattr(self, 'uvm2_mode', 'exact'))
                net.accept(rom is not None, g.get('name', '') + (netplay.JIT_FAST.decode() if g['jit_fast'] else '')
                           + netplay.REGAME_TAG.decode() + netplay.RGMODE_TAG.decode() + netplay.SAVE_TAG.decode()
                           + (netplay.RB_TAG.decode('latin-1') if IS_WIN else '')
                           + (netplay.STREAM_TAG.decode('latin-1') if g.get('card') and g.get('stream') else '')
                           + (netplay.UVM2_TAG + g['uvm2_net'].encode()).decode())
                net.rb_peer = bool(g.get('rb'))                     # (the host runs on guesses too)
                net.stream = bool(g.get('card') and g.get('stream'))   # (a card game: the host's lines shown here)
                if rom and g.get('sv') and not g.get('card'):           # (the host's saves - its calibration - for this game)
                    g['save_blob'] = net.recv_save(int(g['sv']), int(g.get('svi', 0)), stop=stop)
                    if g['save_blob'] is None:
                        g = None                                    # (they did not come: no game - both would differ)
                                                                    # (the same processor type on both sides: the PiTrex JIT
                                                                    #  runs at full speed - its blocks fall the same on both)
                if rom and g and g.get('card') and not net.stream:  # (the host's card list: which files are the same here)
                    folder = self.card_dir(rom); mine = {}
                    def answer(m):
                        mine['ok'] = netplay.card_matches(m, folder, CARD_CACHE); return mine['ok']
                    m = net.recv_card(answer, stop=stop)
                    g['card_only'] = (folder, None if m is None else {e[0].lower() for e, k in zip(m, mine['ok']) if k},
                                      0 if m is None else len(m))
            elif g:
                rom = net.offer_rom or a.rom                        # (the game offered when player 2 came)
                sv = getattr(self, 'net_sv_out', None)
                if not g.get('card') and sv and g.get('sv') and getattr(net, 'save_peer', False):   # (ours to player 2)
                    g['save_blob'] = sv[0] if net.send_save(sv[0], sv[1], stop=stop) else None
                    if g['save_blob'] is None:
                        g = None
                if g and g.get('card') and not getattr(net, 'stream', False):   # (ours to player 2: the files both have)
                    folder = self.card_dir(rom)
                    m = netplay.card_manifest(folder, CARD_CACHE)
                    ok = net.send_card(m, stop=stop)
                    g['card_only'] = (folder, None if ok is None else {e[0].lower() for e, k in zip(m, ok) if k}, len(m))
            self.net_result = (net, g, rom, role)
        threading.Thread(target=work, daemon=True).start()
        self.root.after(100, self.net_poll)
    # ---------------------------------------------------------------- a new version on GitHub
    def update_start(self):
        """asks GitHub for the newest release (in a thread; nothing said when it does not answer)"""
        if not getattr(self, 'update_check', True) or getattr(self, 'update_asked', False):
            return
        self.update_asked = True
        mine = app_version()
        def work():
            import urllib.request
            try:
                req = urllib.request.Request(UPDATE_API, headers={'User-Agent': 'Vectrex_EMU ' + mine,
                                                                  'Accept': 'application/vnd.github+json'})
                with urllib.request.urlopen(req, timeout=8) as r:
                    rel = json.loads(r.read().decode('utf-8'))
                tag = str(rel.get('tag_name') or '')
            except Exception:   # noqa: no network, GitHub busy - asked again at the next start
                return
            self.update_release = rel                       # (its downloads: the one-click update - updater.py)
            import updater
            self.update_news = updater.fetch_news(tag, 'Vectrex_EMU ' + mine)   # (its short list: WHATS_NEW.md)
            self.update_net = updater.fetch_netver(tag, 'Vectrex_EMU ' + mine)  # (its online version: same as ours =
                                                                                 #  still connects)
            a, b = ver_key(tag), ver_key(mine)
            if a and b and (a > b or os.environ.get('VX_UPDATE_FORCE')):   # (VX_UPDATE_FORCE: tests, any version)
                self.update_latest = tag
                self.root.after(0, self.update_told)
        threading.Thread(target=work, daemon=True).start()
    def update_told(self):
        if self.update_latest and self.update_latest != getattr(self, 'update_skip', '') and not getattr(self, 'quitting', False):
            self.update_window()
    def update_window(self):
        """a new version: what it is, why it matters online, the link - and 'don't remind me until the next version'"""
        import webbrowser
        if getattr(self, 'upd_win', None):
            return
        new, mine = self.update_latest, app_version()
        t, body, foot, close = self._room_window('A new version of Vectrex_EMU', '', 'upd_win', banner=False)
        f9, bg = (MONO, 10), deck.PANEL
        tk.Label(body, text='%s is out (you have %s).' % (new, mine), fg=deck.HI, bg=bg, font=f9, anchor='w').pack(fill='x', padx=12, pady=(10, 0))
        import updater
        force = bool(os.environ.get('VX_UPDATE_FORCE'))
        news = (updater.whats_new(getattr(self, 'update_news', ''), mine, always=force)   # (WHATS_NEW.md; without it the
                or updater.highlights((getattr(self, 'update_release', None) or {}).get('body', ''), mine, always=force))   #  notes)
        if news:                                                # (what it brings - the release notes' main points)
            tk.Label(body, text="What's new:", fg=deck.HI, bg=bg, font=f9, anchor='w').pack(fill='x', padx=12, pady=(8, 0))
            for line in news:
                tk.Label(body, text=('  ' if line.startswith('...') else '• ') + line, fg=deck.G, bg=bg, font=(MONO, 9),
                         anchor='w').pack(fill='x', padx=14)
        ok = self.update_online_ok()                            # (online: still connects to the new version?)
        if ok is not None:
            tk.Label(body, text=('Online: compatible with %s.' if ok else 'Online: update needed to play with %s.')
                     % new, fg=deck.G if ok else deck.WARN, bg=bg, font=f9, anchor='w').pack(fill='x', padx=12, pady=(8, 0))
        link = tk.Label(body, text=UPDATE_PAGE.replace('https://', ''), fg=deck.HI, bg=bg, font=(MONO, 10, 'underline'),
                        anchor='w', cursor='hand2')
        link.pack(fill='x', padx=12, pady=(6, 0))
        link.bind('<Button-1>', lambda e: webbrowser.open(UPDATE_PAGE))
        quiet = tk.BooleanVar(value=False)
        tk.Checkbutton(body, text="Don't remind me until the next version", variable=quiet, fg=deck.G, bg=bg, selectcolor=bg,
                       activebackground=bg, activeforeground=deck.HI, font=(MONO, 9), anchor='w', highlightthickness=0,
                       bd=0).pack(fill='x', padx=10, pady=(10, 10))
        busy = {'on': False, 'stop': False, 'ready': None}
        def drop():                                     # (a finished download not installed: its files gone)
            r = busy['ready']; busy['ready'] = None
            for x in (r or ())[1:]:
                try: shutil.rmtree(x) if os.path.isdir(x) else os.remove(x)
                except OSError: pass   # noqa
        def done(open_page=False):
            if quiet.get():
                self.update_skip = new; self.save_settings()
            busy['stop'] = True; drop()
            close()
            if open_page:
                webbrowser.open(UPDATE_PAGE)
        import updater
        why = updater.can_update(ROOT)
        rel = getattr(self, 'update_release', None) or {}
        url = updater.asset_url(rel)
        if not why and not url:
            why = 'This release has no download for this system yet: try again a little later.'
        status = tk.Label(body, text=why or 'Update now downloads it; then you are asked before it installs. Your ROMs, '
                          'overlays, SD cards, saves and settings are kept.',
                          fg=deck.DIM if not why else deck.WARN, bg=bg, font=(MONO, 9), anchor='w', justify='left', wraplength=520)
        status.pack(fill='x', padx=12, pady=(0, 10))
        def install():                                  # (after the download, asked in this window - the owner,
            cmd = busy['ready'][0]; busy['ready'] = None   #  2026-11-13: no extra window that gets lost)
            status.configure(text='Installing %s: the emulator closes and starts again...' % new, fg=deck.HI)
            updater.start(cmd)
            self.root.after(300, self.quit)
        def update_now():
            if why:
                return
            if busy['ready']:
                return install()
            if busy['on']:
                return
            busy['on'] = True
            upd_b.configure(state='disabled')
            def say(text, fg=deck.HI):
                def f():
                    try: status.configure(text=text, fg=fg)
                    except tk.TclError: pass   # noqa  (the window was closed)
                self.root.after(0, f)
            def work():
                folder = script = None
                try:
                    folder = updater.work_folder(); z = os.path.join(folder, updater.ASSET)
                    sp = {'last': 0.0, 'pts': []}
                    def prog(d, tot):                   # (a few times a second: MB, percent and the speed of the
                        if busy['stop']:                #  last 3 seconds)
                            raise RuntimeError('stopped')
                        now = time.monotonic()
                        sp['pts'].append((now, d))
                        while len(sp['pts']) > 2 and now - sp['pts'][0][0] > 3: sp['pts'].pop(0)
                        if now - sp['last'] < 0.25 and d != tot: return
                        sp['last'] = now
                        t0, d0 = sp['pts'][0]
                        rate = (d - d0) / (now - t0) if now > t0 else 0
                        say('Downloading %s: %.1f of %.1f MB%s, %.1f MB/s' % (new, d / 1e6, tot / 1e6,
                            ' (%d%%)' % (100 * d // tot) if tot else '', rate / 1e6))
                    updater.download(url[0], url[1], z, prog, 'Vectrex_EMU ' + mine)
                    say('Unpacking...')
                    cmd, script = updater.prepare(z, ROOT, getattr(self.args, 'settings_own', None) or self.settings_f, os.getpid(), new, exe_path=os.path.abspath(sys.executable))
                except Exception as e:   # noqa
                    busy['on'] = False
                    for x in (script, folder):
                        try: x and (shutil.rmtree(x) if os.path.isdir(x) else os.remove(x))
                        except OSError: pass   # noqa
                    if not busy['stop']:
                        say('The update failed (%s): nothing was changed. Open GitHub to download it.' % e, deck.WARN)
                        self.root.after(0, lambda: upd_b.winfo_exists() and upd_b.configure(state='normal'))
                    return
                def ready():
                    busy['ready'] = (cmd, script, folder)
                    if busy['stop'] or not upd_b.winfo_exists():
                        return drop()
                    status.configure(fg=deck.HI, text=(
                        'Download complete. Install & restart closes the emulator, puts %s in its place and starts it '
                        'again (a few seconds).\n'
                        'Kept: your ROMs, overlays, SD cards, saves, calibrations and all your settings.\n'
                        'Backed up: your settings, as system/settings_before_%s.json.\n'
                        'Replaced: the program and the included game Last Human (ROMs and overlay; its saves stay). '
                        'New files of the release are added.\n'
                        'Later: nothing is changed.' % (new, new)))
                    upd_b.configure(text='Install & restart', state='normal')
                self.root.after(0, ready)
            threading.Thread(target=work, daemon=True).start()
        upd_b = deck._button(foot, 'Update now', update_now, self, on=True)
        if not why:
            upd_b.pack(side='left')
        deck._button(foot, 'Open GitHub', lambda: done(True), self, on=bool(why)).pack(side='left', padx=(6, 0))
        deck._button(foot, 'Later', done, self).pack(side='right')
        t.protocol('WM_DELETE_WINDOW', done); t.bind('<Escape>', lambda ev: done())
        deck.place(t, 'update', self)
        try: dark_title(t)
        except Exception: pass   # noqa
    def update_online_ok(self):
        """True: this version still connects to the newest one online (the same netplay.NET_VER); False: it can't;
        None: not known (GitHub not read)"""
        import netplay
        n = getattr(self, 'update_net', None)
        return None if n is None else n == netplay.NET_VER
    def update_banner(self, t):
        """in the online windows: a newer version is out - white when this one still connects to it, orange when not"""
        new = getattr(self, 'update_latest', None)
        if not new:
            return
        import webbrowser
        ok = self.update_online_ok()
        col = deck.WARN if ok is False else deck.HI
        b = tk.Frame(t, bg=deck.BG, highlightthickness=1, highlightbackground=col); b.pack(fill='x', padx=10, pady=(8, 0))
        tk.Label(b, text=('%s is out. Update needed to play with it.' if ok is False else
                          '%s is out. Online compatible.' if ok else '%s is out.') % new, fg=col, bg=deck.BG,
                 font=(MONO, 9), anchor='w').pack(side='left', padx=8, pady=4)
        deck._button(b, 'Get it', lambda: webbrowser.open(UPDATE_PAGE), self, small=True).pack(side='right', padx=6, pady=3)
    def net_note(self, rom):
        """what is known about a game online - None, or (the rows on the screen, the chat's line): the 3D Imager's and
        the light pen's games (port 2 is the other player's joystick online), the games for one player. Any game can
        be played: both see the same picture - player 2's controller just does nothing in a game that has no use for it"""
        need = port2_needed(rom)
        if need in ('imager', 'lightpen'):
            what = 'the 3D Imager' if need == 'imager' else 'the light pen'
            return (('THIS GAME NEEDS ' + what.upper(), 'NO TWO PLAYERS: CHOOSE ANOTHER'),
                    'This game needs %s in port 2 (online, port 2 is player 2\'s joystick): it does not support two '
                    'players online - please choose another game.' % what)
        if game_two_pads(rom):
            return (('TWO PLAYERS AT ONCE', 'PLAYER 2 ON PORT 2'),
                    'This game is for two players at once: player 1 on port 1, player 2 on port 2 - just play.')
        if game_turns(rom):
            return (('PLAYERS TAKE TURNS ON PORT 1', 'YOUR TURN: TAKE PORT 1'),
                    'In this game two players take turns on one controller (port 1): on your turn press Take port 1 - '
                    "here, or in the Online menu - and your controller plays; the other player's is out of it until they "
                    'take it back.')
        if game_players(rom) == 1:
            return (('A GAME FOR ONE PLAYER', 'PLAYER 2 CAN WATCH'),
                    'This is a game for one player: player 2 sees the same game, but their controller does nothing '
                    'in it. Choose another game to play together.')
        return None
    def name_ready(self, then, lan=False):
        """online: this player's name first (asked once, reserved at the meeting point) - True when it is there; else
        the name window opens and then() follows it. lan: the Online window - a name used on this network only (the
        meeting point did not answer: a LAN without internet) is enough there"""
        if getattr(self, 'gamer', '') and (getattr(self, 'gamer_ok', False) or (lan and getattr(self, 'gamer_local', False))):
            return True
        if not getattr(self, 'gamer', '') and not getattr(self, 'whoami_asked', False):   # (a fresh install: this PC's name back?)
            self.whoami_asked = True
            import netplay
            if not self.player_key:
                self.player_key = netplay.machine_key(); self.save_settings()
            server, key = self.net_server(), self.player_key
            def work():
                got = netplay.whoami(server, key)
                def ui():
                    if got:
                        self.gamer, self.gamer_ok = got, True; self.save_settings()
                        print('online: welcome back %s' % got, flush=True)
                        self.flash('WELCOME BACK,', got, secs=3)
                        if then:
                            self.root.after(50, then)
                    else:
                        self.name_window(then)
                self.root.after(0, ui)
            threading.Thread(target=work, daemon=True).start()
            return False
        self.name_window(then)
        return False
    def name_window(self, then=None, change=False):
        """Your player name: asked once (a new name: Change name in Online settings) - reserved at the meeting point for
        this program's key, so nobody else can take it"""
        import netplay, secrets
        if getattr(self, 'name_win', None):
            try: self.name_win.lift(); return
            except tk.TclError: pass
        t, body, foot, close = self._room_window('Change your player name' if change else 'Your player name',
                                                 'The old name is free for others once the new one is yours.' if change else
                                                 'Asked once: other players know you by it, in the game room and the chat.',
                                                 'name_win', banner=False)
        f9, bg = (MONO, 10), deck.PANEL
        r1 = tk.Frame(body, bg=bg); r1.pack(fill='x', padx=10, pady=(10, 4))
        tk.Label(r1, text='Name', fg=deck.G, bg=bg, font=f9, width=6, anchor='w').pack(side='left')
        nv = tk.StringVar(value='' if change else getattr(self, 'gamer', ''))
        e = tk.Entry(r1, width=14, textvariable=nv, bg='#06100d', fg='#bfe', insertbackground='#bfe', font=f9, relief='flat',
                     highlightthickness=1, highlightbackground='#2a5a48', highlightcolor=deck.G)
        e.pack(side='left')
        e.bind('<FocusIn>', lambda ev: setattr(self.inp, 'block', True))
        e.bind('<FocusOut>', lambda ev: setattr(self.inp, 'block', False))
        tk.Label(r1, text='  up to 10: A-Z 0-9', fg=deck.DIM, bg=bg, font=(MONO, 9)).pack(side='left')
        msg = tk.Label(body, text='', fg=deck.WARN, bg=bg, font=(MONO, 9), anchor='w'); msg.pack(fill='x', padx=10, pady=(0, 8))
        busy = {'on': False}
        def take():
            if busy['on']:
                return
            name = netplay.gamer_name(nv.get(), own=True)
            if not name:
                msg.configure(text='A name: 1 to 10 of A-Z 0-9'); return
            if not self.player_key:
                self.player_key = netplay.machine_key(); self.save_settings()   # (from the machine: a reinstall gets the name back)
            old = self.gamer if (change and self.gamer_ok and self.gamer != name) else None
            busy['on'] = True; msg.configure(text='Asking the meeting point...'); nv.set(name)
            server, key = self.net_server(), self.player_key
            def work():
                res = netplay.claim_name(server, name, key, old=old)
                self.root.after(0, lambda: done(res))
            threading.Thread(target=work, daemon=True).start()
        def done(res):
            busy['on'] = False
            if getattr(self, 'name_win', None) is not t:
                return
            if res and res[0] == 'ok':
                self.gamer, self.gamer_ok = res[1], True; self.save_settings()
                close()
                self.flash('YOUR PLAYER NAME:', self.gamer, secs=3)
                if then:
                    self.root.after(50, then)
            elif res and res[0] == 'taken':
                msg.configure(text='That name belongs to another player. Pick another.')
            elif res:
                msg.configure(text='That name is not allowed: 1 to 10 of A-Z 0-9')
            else:
                msg.configure(text='The meeting point did not answer (no internet?). Try again in a moment - or, to play '
                                   'on this network now, Use on this network.')
                if not local_b.winfo_ismapped():
                    local_b.pack(side='left', padx=(6, 0))
        def local():                                            # (a LAN without internet - the owner, 2026-11-13: the name
            name = netplay.gamer_name(nv.get(), own=True)       #  for this network, this session; reserved once the
            if not name:                                        #  meeting point answers again)
                msg.configure(text='A name: 1 to 10 of A-Z 0-9'); return
            self.gamer, self.gamer_local = name, True; self.save_settings()
            close()
            self.flash('YOUR PLAYER NAME:', name, 'ON THIS NETWORK', secs=3)
            if then:
                self.root.after(50, then)
        deck._button(foot, 'Take this name', take, self, on=True).pack(side='left')
        local_b = deck._button(foot, 'Use on this network', local, self)
        deck._button(foot, 'Cancel', close, self).pack(side='right')
        e.bind('<Return>', lambda ev: take())
        deck.place(t, 'name', self)
        try: dark_title(t)
        except Exception: pass   # noqa
        e.focus_set()
    def peer_label(self):
        """the other player: their name, or 'Player 1' / 'Player 2'"""
        n = getattr(getattr(self, 'net', None), 'peer_name', '') or ''
        return n or 'Player %d' % (2 if getattr(self, 'net_role', 'host') == 'host' else 1)
    def take_port(self, k):
        """Take port 1 / Take port 2 (the chat, the Online menu): this player's controller into that port - with the next
        frame's input, on both sides at once; the other player's out of it (the last one to take a port has it)"""
        if not getattr(self, 'net_game', None) or getattr(self.run, 'net', None) is None:
            self.flash('ONLY IN AN ONLINE GAME', secs=2); return
        self.run.port_req = 0x10 if k == 1 else 0x20
    def port_text(self):
        """who holds each port now (for the chat window)"""
        ports = getattr(self.run, 'ports', None)
        if not ports:
            return ''
        me = 'host' if getattr(self, 'net_role', 'host') == 'host' else 'join'
        them = self.peer_label()
        def holder(k):
            h = [('you' if w == me else them) for w in ('host', 'join') if ports.get(w) == k]
            return ' + '.join(h) if h else 'nobody'
        return 'Port 1: %s     Port 2: %s' % (holder(1), holder(2))
    def net_save_pack(self, rom):
        """the host's saves of rom for player 2: (package, its number)"""
        import netplay
        chip = rom + '.ds2431' if last_human_rom(rom) else V4E_ENV.get(rom, {}).get('VT_DS2431')
        self.net_sv_n = (getattr(self, 'net_sv_n', 0) + 1) & 0x7FFF or 1
        return netplay.save_blob(rom, self.cart_hw, chip), self.net_sv_n
    def net_offer(self, rom):
        """the game a host offers (the ROM's identity and what must be the same on both sides), and its note (net_note)"""
        import netplay
        game = netplay.new_game(rom, dict(skip_boot=self.skip_boot, cart_hw=self.cart_hw,   # (R302 moves the joystick
                                          dacofs=0.0,                                     #  comparator: online the factory's on both - no unit value copied)
                                          bios=netplay.rom_md5(BIOS) or ''))               # (the BIOS: the same on both)
        if self.card_dir(rom):
            game['card'] = True                                 # (a UVMC2 / PiTrex: the SD card is agreed after -
            game['stream'] = True                               #  or streamed: this PC plays it, its lines to player 2)
        elif IS_WIN:
            game['rb'] = True                                   # (rollback: this PC's core keeps saved frames)
        else:                                                   # (its saves - the calibration - for player 2: netplay.save_blob)
            self.net_sv_out = self.net_save_pack(rom); game['sv'], game['svi'] = len(self.net_sv_out[0]), self.net_sv_out[1]
        if game_turns(rom):
            game['turns'] = True                                # (the players take turns on port 1: a note)
        if getattr(self, 'net_vl_want', False):
            game['veclink'] = True                              # (online VecLink: a console each, joined by the cable)
        return game, self.net_note(rom)
    def net_offer_changed(self, net):
        """host, waiting for player 2: another cartridge - offered from now on (the game room lists it at once)"""
        if getattr(self, 'net_pending', None) is not net or getattr(self, 'net_game', None):
            return
        rom = self.args.rom
        if not (rom and os.path.isfile(rom)):
            why = ('ONLINE: STOPPED WAITING', 'NO CARTRIDGE IN THE SLOT')
            self.net_stop_why = why; self.net_leave(); self.net_flash(*why, secs=8); return
        game, note = self.net_offer(rom)
        if note:
            self.chat_add('sys', note[1])
        net.update_offer(game, os.path.abspath(rom), dict(name=game['name'], md5=game['md5'], size=game['size']))
        name = os.path.splitext(game['name'])[0].upper()[:34]
        rows = ('NOW OFFERING', name) + (('',) + note[0] if note else ())
        if getattr(self, 'net_public', None):
            self.flash('IN THE GAME ROOM AS ' + self.net_public, *rows, secs=WAIT_MSG_S)
        elif net.code:
            self.flash('ONLINE CODE: ' + ' '.join(net.code), *rows, secs=WAIT_MSG_S)
        else:
            self.flash('ONLINE: WAITING FOR PLAYER 2', *rows, secs=WAIT_MSG_S)
    def net_regame(self, rom):
        """the host, online: another game for both (the iOS app's way, R / r and a flag 8 in the host's input) - True
        when offered; False: not possible (player 2 can not follow, a card game, VecLink) - online play ends as before"""
        net = getattr(self, 'net', None)
        import netplay
        if net is None or net.lost or getattr(self, 'net_role', '') != 'host' or not getattr(net, 'peer_regame', False):
            return False
        card = bool(self.card_dir(rom)); was_card = bool(self.card_dir(getattr(self, 'net_rom', '') or ''))
        if ((card or was_card) and not getattr(net, 'rgm_peer', False)) or getattr(self.run, 'core2', None) is not None:
            return False                                        # (to or from a card game: player 2 must follow that - streamed)
        g = netplay.new_game(rom, dict(skip_boot=self.skip_boot, cart_hw=self.cart_hw, dacofs=0.0))   # (R302: online the factory's)
        if game_turns(rom): g['turns'] = True
        g['delay'] = net.delay
        if card:                                                # (a card game: streamed - this PC plays it, its lines to player 2)
            g['card'] = True; g['stream'] = True; g['uvm2'] = getattr(self, 'uvm2_mode', 'exact'); sv = (b'', 0); g['sv'], g['svi'] = 0, 0
        else:
            sv = self.net_save_pack(rom); g['sv'], g['svi'] = len(sv[0]), sv[1]   # (its saves along - player 2's yes waits for them)
        if IS_WIN and not card: g['rb'] = True
        net.regame_offer(g, sv); self.net_rg_pick = (os.path.abspath(rom), g)
        self.net_flash('ONLINE: STARTING %s' % os.path.splitext(os.path.basename(rom))[0].upper()[:24], 'FOR BOTH...', secs=3)
        return True
    def net_regame_poll(self):
        """(the Tk side, each poll: the host's offer answered; player 2's offer looked up; the flag: both switch)"""
        net = getattr(self, 'net', None)
        if net is None or not getattr(self, 'net_game', None):
            return
        import netplay
        tr = os.environ.get('VECTREX_TEST_REGAME')               # (test: "frame:rom" - the host picks that game then)
        if tr and not getattr(self, 'test_rg_done', False) and getattr(self, 'net_role', '') == 'host':
            fr, _, trom = tr.partition(':')
            if net.f >= int(fr): self.test_rg_done = True; self.restart(trom)
        if net.rg_answer is not None:                          # (the host: player 2 has it - the flag in the next input)
            ok, net.rg_answer = net.rg_answer, None
            pick = getattr(self, 'net_rg_pick', None)
            if ok and pick and getattr(net, 'stream', False):    # (streamed: no input frames - switched here now, the word sent)
                net.x_seq = net.rg_seq; net.x_until = time.perf_counter() + 3.0
                self.run.rg_due = pick; self.run.rg_switched = True
            elif ok and pick:
                self.run.rg_due = pick; self.run.rg_flag = 8
            else:
                self.net_flash('ONLINE: THE OTHER PLAYER', 'DOES NOT HAVE THAT GAME', secs=5); self.net_rg_pick = None
        if net.rg_offer is not None:                           # (player 2: the host's next game - here?)
            g = net.rg_offer[1]
            dirs = [os.path.join(ROOT, 'roms')] + ([os.path.dirname(os.path.abspath(self.args.rom))] if self.args.rom else [])
            rom = netplay.find_rom(g.get('md5'), g.get('size', -1), dirs)
            net.regame_reply(rom is not None)
            if rom is not None:
                self.net_rg_pick = (os.path.abspath(rom), g); self.run.rg_due = self.net_rg_pick
            else:
                self.net_flash('ONLINE: YOU DO NOT HAVE', os.path.splitext(g.get('name', '?'))[0].upper()[:24], secs=5)
        run = self.run
        if getattr(net, 'x_got', None) is not None and getattr(run, 'rg_due', None) is not None:   # (player 2: the host switched out of
            net.x_got = None; run.rg_switched = True                                             #  its streamed game)
        if getattr(run, 'rg_switched', False) and getattr(run, 'rg_due', None) is not None:   # (both: the switch, at the flag's frame)
            rom, g = run.rg_due; run.rg_due = None; net.rg_ans_out = None
            self.net_game, self.net_rom = g, rom; self.net_rg_pick = None
            Core.force_seed = g.get('seed'); self.net_rg_now = True
            Core.net_save = (net.rg_sv[0] if net.rg_sv else None) if getattr(self, 'net_role', '') == 'host' else net.rg_sv_blob   # (the host's saves)
            new_stream = bool(g.get('card') and g.get('stream'))
            if new_stream or getattr(net, 'stream', False):     # (to or from a streamed game: frame 0 again, streamed or in step)
                net.reset_mode(new_stream)
            net.rb = IS_WIN and not new_stream and not os.environ.get('VX_NO_ROLLBACK'); net.rb_ok = False
            if getattr(self, 'net_role', '') != 'host': net.rb_peer = bool(g.get('rb'))   # (the host runs it on guesses too)
            if new_stream:                                      # (streamed: each side as offline - the host plays its own way)
                Core.force_seed = None; Core.net_card = None; Core.net_jitfast = False; Core.net_uvm2 = 'exact'; Core.net_save = None
            try:
                self.restart(rom)
            finally:
                Core.force_seed = None; self.net_rg_now = False; Core.net_save = None
            self.flash('ONLINE: NOW PLAYING', os.path.splitext(os.path.basename(rom))[0].upper()[:24], secs=3)
            self.chat_add('sys', 'Both switched to %s.' % os.path.splitext(os.path.basename(rom))[0])
    def net_poll(self):
        """the Tk side: the connection made (the game loaded, both switched on at once), or lost"""
        self.net_regame_poll()
        res = getattr(self, 'net_result', None)
        if res is not None:
            self.net_result = None
            net, g, rom, role = res
            self.net_pending = None
            if getattr(self, 'net_cancel', False) and not g:
                why, self.net_stop_why = getattr(self, 'net_stop_why', None), None   # (stopped for a reason: it shown)
                net.close(); self.net_flash(*(why or ('ONLINE: STOPPED',)), secs=8 if why else 3)
                return
            if not g and isinstance(rom, str) and rom.startswith('server:'):
                why = rom[7:]
                net.close()
                if why == 'server' and getattr(self, 'net_rehost_left', 0) > 0:   # (waiting again after a drop: the
                    self.net_rehost_left -= 1                                    #  internet not back yet - tried again)
                    self.net_flash('ONLINE: NO CONNECTION YET', 'TRYING AGAIN IN 5 S', secs=5)
                    self.root.after(5000, self.net_rehost)
                    return
                self.net_flash('ONLINE: NO MEETING POINT' if why == 'server' else 'ONLINE: THE MEETING POINT SAYS', ('THE SERVER DID NOT ANSWER' if why == 'server' else why)[:34].upper(), secs=8)
                return
            if not g and rom in ('bios', 'bios_here'):
                net.close(); self.net_flash('ONLINE: THE BIOS DIFFERS', "THE HOST'S" if rom == 'bios_here' else "PLAYER 2'S", secs=8)
                self.chat_add('sys', 'The two players have different BIOS files (system/bios.bin): online, both need the same one, '
                              'or the two games would differ from the start.')
                return
            if not g and rom == 'version':
                net.close(); self.net_flash('ONLINE: THE OTHER PLAYER HAS', 'ANOTHER EMULATOR VERSION', secs=8)
                self.chat_add('sys', 'The other player has another version of Vectrex_EMU: online, both need the same '
                              'one (the latest from GitHub), or the two games could differ.')
                return
            if not g:
                net.close()
                self.net_flash(*(('ONLINE: PLAYER 2 DOES NOT HAVE', os.path.splitext(os.path.basename(self.args.rom))[0].upper())
                             if rom == 'missing' else ('ONLINE: NOBODY CAME',) if role == 'host' else ('ONLINE: NO GAME FROM THE HOST',)), secs=8)
                return
            if not rom:
                net.close(); self.net_flash('ONLINE: YOU DO NOT HAVE', os.path.splitext(g.get('name', '?'))[0].upper(), secs=8)
                return
            card = g.get('card_only')
            if g.get('card') and not getattr(net, 'stream', False) and (not card or card[1] is None):
                net.close(); self.net_flash('ONLINE: THE SD CARDS', 'COULD NOT BE COMPARED', secs=8)
                return
            if role == 'join' and g.get('host_name'):
                net.peer_name = netplay_name(g['host_name'])
            self.net_rehost_left = 0
            self.chat_log = []                                  # (a new link, a new chat: not the last player's lines,
            w = getattr(self, 'chat_win', None)                 #  nor a window that names the last player)
            if w is not None:
                try: w.destroy()
                except tk.TclError: pass
                self.chat_win = None
            self.net, self.net_game, self.net_rom = net, g, os.path.abspath(rom)
            Core.force_seed = g.get('seed')
            Core.net_card = (card[0], card[1]) if card else None
            Core.net_jitfast = bool(g.get('jit_fast'))
            Core.net_uvm2 = g.get('uvm2_net', 'exact')          # (this game only: the Config setting stays as it is)
            Core.net_save = g.get('save_blob')                  # (the host's saves: this start only)
            if getattr(net, 'stream', False):                   # (streamed: each side as offline - the host plays its own
                Core.force_seed = None; Core.net_card = None; Core.net_jitfast = False; Core.net_uvm2 = 'exact'; Core.net_save = None   #  way)
            net.rb = IS_WIN and not g.get('card') and not os.environ.get('VX_NO_ROLLBACK')   # (rollback: a 6809 game, this
                                                                #  PC's core with saved frames - checked with it at the start)
            try:
                self.restart(rom)
            finally:
                Core.force_seed = None; Core.net_card = None; Core.net_jitfast = False; Core.net_uvm2 = 'exact'; Core.net_save = None
            um2 = self.net_uvm2_note(rom, g)
            if um2:
                self.chat_add('sys', um2)
                self.root.after(4300, lambda t=um2: self.net_game and self.flash(*self.net_uvm2_rows(g), secs=6))
            if card and len(card[1]) < card[2]:                 # (the card both play from: the files both have)
                self.chat_add('sys', "SD card: %d of the host's %d files are the same on both sides - the game sees only "
                              "those (a file that is missing shows as missing on both screens)." % (len(card[1]), card[2]))
            self.net_msg = ''
            self.flash('ONLINE: CONNECTED' + (' (RELAYED)' if getattr(net, 'relay', False) else ''), 'YOU ARE PLAYER %d' % (1 if role == 'host' else 2), secs=4)
            note = self.net_note(rom)
            if note:                                            # (the 3D Imager's, the light pen's, one player's)
                self.chat_add('sys', note[1])
                self.root.after(4200, lambda r=note[0]: self.net_game and self.flash(*r, secs=6))
            if port2_needed(rom) in ('vecvox', 'vecvoice') or getattr(self, 'speech_user', 'off') in ('vecvox', 'vecvoice'):
                self.chat_add('sys', "Online, port 2 is player 2's controller: the speech module is unplugged, so this "
                              "game plays without its speech.")
            if getattr(self, 'chat_win', None) is None:          # (the chat: open from the start - it can be closed;
                self.root.after(600, lambda: self.chat_window(focus=False))   #  a new line opens it again)
            self.show_look('online: player %d of %s' % (1 if role == 'host' else 2, os.path.basename(rom)))
        self.chat_poll()
        net = getattr(self, 'net', None)
        if net is not None and getattr(self, 'net_game', None) and net.pause_peer:   # (the other side paused, or went on)
            net.pause_peer = False
            self.set_paused(net.pause_on)
            self.net_pause_say(net)
        if net is not None and net.desync is not None and not getattr(net, 'desync_told', False):
            net.desync_told = True                              # (the two games have parted: say so, once)
            self.net_flash('ONLINE: OUT OF SYNC', 'THE GAMES DIFFER NOW', secs=8)
            self.chat_add('sys', 'Out of sync at frame %d: the two games are no longer the same. Leave and start '
                          'again to play together.' % net.desync)
        if net is not None and getattr(self, 'net_game', None) and not net.lost:
            import netplay
            out = net.out_s()
            if out > 0:                                         # (the connection gone: both wait for it - only Leave ends a game)
                if not getattr(self, 'net_out', False):
                    self.net_out = True
                    self.chat_add('sys', 'No connection - waiting for %s. Online > Leave to stop.' % self.peer_label())
                self.flash('NO CONNECTION', 'WAITING FOR %s' % self.peer_label().upper()[:22], 'LEAVE TO STOP', secs=0.6)
            elif getattr(self, 'net_out', False):
                self.net_out = False
                self.chat_add('sys', 'The connection is back.')
                self.flash('CONNECTION BACK', secs=2)
        if getattr(self, 'net_game', None) and getattr(self.run, 'net_lost', False):
            left = bool(getattr(net, 'left', False))
            role, pub, direct = self.net_role, getattr(self, 'net_public', None), getattr(self, 'net_direct', False)
            via_room = getattr(self, 'net_via_room', False)
            self.net_out = False
            self.net_end('ONLINE: THE OTHER PLAYER LEFT' if left else 'ONLINE: CONNECTION LOST')
            if role == 'host':                                  # (the host: waiting for a player again - the same way;
                import netplay                                  #  tried again for 2 minutes while the internet is not back)
                self.net_rehost_args = dict(direct_port=netplay.PORT if direct else None, public=pub)
                self.net_rehost_left = 24
                self.root.after(2500, self.net_rehost)
            elif via_room:                                      # (the joiner: plays on alone; looks for players again)
                self.root.after(2500, self.find_players_window)
            else:
                self.root.after(2500, lambda: self.online_window('join'))
        if getattr(self, 'net_game', None) or res is None:
            self.root.after(200, self.net_poll)
    def net_rehost(self):
        """the host after a drop: waiting for a player again, as before (net_rehost_left: tries still)"""
        args = getattr(self, 'net_rehost_args', None)
        if args is None or self.net_busy() or getattr(self, 'quitting', False):
            return
        self.net_begin('host', **args)
    def net_end(self, why):
        net = getattr(self, 'net', None)
        self.net = None; self.net_game = None; self.net_rom = None
        if self.run is not None:
            self.run.net = None
        if net is not None:
            self.chat_add('sys', why.replace('ONLINE: ', '').capitalize() + ' - the chat ends here.')
            net.close()
            self.net_flash(why, 'THE GAME GOES ON HERE ALONE', secs=6)
    # ---------------------------------------------------------------- the chat (online play)
    def chat_add(self, who, text):
        """a line in the chat: who 'me', 'them' or 'sys' - kept for this session, shown in the Chat window"""
        log = self.__dict__.setdefault('chat_log', [])
        log.append((who, text)); del log[:-200]
        w = getattr(self, 'chat_win', None)
        if w is not None:
            try: w.add_line(who, text)
            except tk.TclError: self.chat_win = None
    def chat_poll(self):
        """the other player's lines (netplay: they arrive with the frames) - into the Chat window, which opens by itself
        (the keyboard stays with the game), and briefly in the picture (seen in full screen too)"""
        net = getattr(self, 'net', None)
        if net is None or not hasattr(net, 'chat_in'):
            return
        other = self.peer_label().upper()
        me = 'host' if getattr(self, 'net_role', 'host') == 'host' else 'join'
        ev = getattr(self.run, 'port_events', None)
        while ev:                                               # (a port taken: said in the chat and on the screen)
            who, k = ev.popleft()
            self.chat_add('sys', '%s took port %d.' % ('You' if who == me else self.peer_label(), k))
            self.flash(('YOU HAVE' if who == me else other + ' HAS') + ' PORT %d' % k, secs=2)
        w = getattr(self, 'chat_win', None)
        if w is not None and hasattr(w, 'ports_l'):
            try: w.ports_l.configure(text=self.port_text())
            except tk.TclError: pass
        while net.chat_in:
            line = net.chat_in.popleft()
            self.chat_add('them', line)
            self.chat_chime()
            if getattr(self, 'chat_win', None) is None:
                self.chat_window(focus=False)
            self.flash(other + ':', line.upper()[:34], secs=4)
        while net.chat_failed:
            self.chat_add('sys', 'Not delivered (the other emulator has no chat yet): ' + net.chat_failed.popleft())
    def chat_chime(self):
        """a soft two-note chime in the game's sound (Online settings: on / off) - not while the Chat window is the one
        you are in"""
        if not getattr(self, 'chat_sound', True):
            return
        w = getattr(self, 'chat_win', None)
        try:
            f = self.root.focus_get()
            if w is not None and f is not None and f.winfo_toplevel() is w:
                return
        except (tk.TclError, KeyError):
            pass
        c = getattr(self.run, 'crt', None)
        if c is not None and not c.overlay:
            c.overlay = list(chime_samples())
    def chat_window(self, e=None, focus=True):
        """Online > Chat (Ctrl+T): write to the other player while playing. Typing here is not the game's keyboard
        (a game controller still plays); Enter sends, Esc gives the keyboard back to the game"""
        if not getattr(self, 'net_game', None):
            if focus:
                self.flash('CHAT: ONLY IN AN ONLINE GAME', secs=2)
            return 'break'
        w = getattr(self, 'chat_win', None)
        if w is not None:
            try:
                w.deiconify(); w.lift()
                if focus: w.entry.focus_force()
                return 'break'
            except tk.TclError:
                self.chat_win = None
        try: had_keys = self.root.focus_get() is not None    # (the emulator has the keyboard now - not another program)
        except (tk.TclError, KeyError): had_keys = False
        g, dim, bg = deck.G, deck.DIM, deck.PANEL
        f9 = (MONO, 10)
        me = 'You'; them = self.peer_label()
        t = tk.Toplevel(self.root, bg=deck.BG); self.chat_win = t
        t.withdraw()
        t.title('Chat'); t.transient(self.root); t.resizable(False, False)
        top = tk.Frame(t, bg=deck.TOPBG, highlightthickness=1, highlightbackground=deck.EDGE); top.pack(fill='x')
        tk.Label(top, text='Enter: send   Esc: back to the game', fg=dim, bg=deck.TOPBG, font=(MONO, 9)).pack(side='left', padx=12, pady=6)
        body = tk.Frame(t, bg=bg, highlightthickness=1, highlightbackground=deck.EDGE); body.pack(fill='both', padx=10, pady=(8, 0))
        log = tk.Text(body, width=46, height=9, bg='#06100d', fg='#bfe', font=f9, relief='flat', wrap='word', bd=0,
                      highlightthickness=0, padx=8, pady=6, cursor='arrow', takefocus=0,
                      spacing1=9, spacing2=1, spacing3=4)       # (room between two messages: the emulator's own
                                                                #  lines one after another stay apart too)
        sbar = darkmenu.DScroll(body, command=log.yview, bg=bg)
        tk.Canvas.configure(sbar, height=10)                    # (the text's lines set the height, not the bar)
        sbar.pack(side='right', fill='y', padx=(0, 3), pady=3)
        log.pack(side='left', fill='both', expand=True)
        newbar = tk.Label(log, text='\u25bc new message', fg=deck.BG, bg=deck.HI, font=(MONO, 9), padx=8, pady=1,
                          cursor='hand2')                       # (scrolled up when a line came: it stays where it was)
        blink = {'on': False, 'job': None}
        def bar_off():
            blink['on'] = False
            newbar.place_forget()
        def bar_on():
            if not blink['on']:
                blink['on'] = True
                newbar.place(relx=0.5, rely=1.0, anchor='s', y=-4)
                tick()
        def tick():
            if not blink['on']:
                return
            try:
                newbar.configure(bg=deck.HI if newbar.cget('bg') != palette.hexs(deck.HI) else deck.G)
                t.after(500, tick)
            except tk.TclError:
                pass
        def to_end(e=None):
            log.see('end'); bar_off()
        newbar.bind('<Button-1>', to_end)
        def scrolled(a, b):
            sbar.set(a, b)
            if float(b) >= 0.999:
                bar_off()
        log.configure(yscrollcommand=scrolled)
        log.tag_configure('me', foreground=CHAT_ME); log.tag_configure('them', foreground=CHAT_THEM)   # (three colours:
                                                                #  muted white; the emulator's own lines green)
        log.tag_configure('sys', foreground=g)
        log.tag_configure('who_me', foreground=CHAT_ME, font=(MONO, 10, 'bold'))   # (you white, the other player orange,
        log.tag_configure('who_them', foreground=CHAT_THEM, font=(MONO, 10, 'bold'))   #  the emulator green)
        import tkinter.font as tkfont

        def add_line(who, text):
            at_end = log.yview()[1] >= 0.999
            log.configure(state='normal')
            row = 'row_' + who                                  # (the line's end in the row's tag too: its shade runs to
            if who == 'sys':                                    #  the right edge)
                log.insert('end', text, ('sys', row))
            else:
                log.insert('end', (me if who == 'me' else them) + ': ', ('who_' + who, row)); log.insert('end', text, (who, row))
            log.insert('end', '\n', (row,))
            log.configure(state='disabled')
            if at_end or who == 'me':
                to_end()
            else:
                bar_on()
        t.add_line = add_line
        if not getattr(self, 'chat_log', None):
            self.__dict__.setdefault('chat_log', []).append(('sys', 'Connected - say hello to %s.' % them.lower()))
        for who, text in self.chat_log:
            add_line(who, text)
        pr = tk.Frame(t, bg=deck.BG); pr.pack(fill='x', padx=10, pady=(8, 0))   # (the controller ports: who holds them)
        deck._button(pr, 'Take port 1', lambda: self.take_port(1), self, small=True).pack(side='left')
        deck._button(pr, 'Take port 2', lambda: self.take_port(2), self, small=True).pack(side='left', padx=(6, 0))
        t.ports_l = tk.Label(pr, text=self.port_text(), fg=dim, bg=deck.BG, font=(MONO, 9), anchor='e')
        t.ports_l.pack(side='right', padx=(16, 0))              # (room after the buttons)
        row = tk.Frame(t, bg=deck.BG); row.pack(fill='x', padx=10, pady=8)
        v = tk.StringVar()
        en = tk.Entry(row, textvariable=v, bg='#06100d', fg='#e8fff6', insertbackground='#bfe', font=f9, relief='flat',
                      highlightthickness=1, highlightbackground='#2a5a48', highlightcolor=g)
        en.pack(side='left', fill='x', expand=True, ipady=3)
        t.entry = en
        def limit(*_):                                          # (a line: at most netplay.CHAT_MAX bytes)
            s_ = v.get()
            while len(s_.encode('utf-8')) > 200:
                s_ = s_[:-1]
            if s_ != v.get(): v.set(s_)
        v.trace_add('write', limit)
        def send(ev=None):
            txt = v.get().strip()
            net = getattr(self, 'net', None)
            if txt and net is not None and hasattr(net, 'say'):
                net.say(txt); self.chat_add('me', txt); v.set('')
            elif txt:
                self.chat_add('sys', 'Not connected - not sent.')
            return 'break'
        deck._button(row, 'Send', send, self, on=True, small=True).pack(side='left', padx=(6, 0))
        en.bind('<Return>', send)
        en.bind('<FocusIn>', lambda ev: setattr(self.inp, 'kbd_off', True))     # (typing: not the game's keyboard)
        en.bind('<FocusOut>', lambda ev: setattr(self.inp, 'kbd_off', False))
        def back(ev=None):                                      # (Esc: the keyboard back to the game, the window stays)
            self.inp.kbd_off = False
            try: self.root.focus_force()
            except tk.TclError: pass
            return 'break'
        def close():
            self.inp.kbd_off = False
            self.chat_win = None
            t.destroy()
        t.bind('<Escape>', back)
        t.protocol('WM_DELETE_WINDOW', close)
        try:                                                    # (as many lines as the screen holds, 9 to 22)
            import tkinter.font as tkfont
            t.update_idletasks()
            x0, y0, x1, y1 = deck.work_area(t)
            lh = tkfont.Font(font=f9).metrics('linespace') + 2
            other = t.winfo_reqheight() - log.winfo_reqheight()
            title = int(40 * t.winfo_fpixels('1i') / 96.0)       # (the title bar, scaled)
            lines = int(((y1 - y0) * 0.85 - other - title) / lh)
            log.configure(height=max(9, min(22, lines)))
        except (tk.TclError, ValueError):
            pass
        deck.place(t, 'chat', self, focus=focus)               # (opened by itself: shown, the keyboard not taken -
        deck.over_full(t, self)                                 #  the player may be in another program)
        try: dark_title(t)
        except Exception: pass   # noqa
        if focus:
            en.focus_force()
        elif had_keys:                                          # (opened by itself while you played: the keys stay with
            self.root.after(50, lambda: self.root.focus_force())   #  the game; in another program: nothing taken)
        return 'break'
    def _room_window(self, title, sub, attr, banner=True):
        """a small window in the Online window's style: (toplevel, body frame, foot frame, close)"""
        t = tk.Toplevel(self.root, bg=deck.BG); setattr(self, attr, t)
        t.withdraw()
        t.title(title); t.transient(self.root); t.resizable(False, False)
        top = tk.Frame(t, bg=deck.TOPBG, highlightthickness=1, highlightbackground=deck.EDGE); top.pack(fill='x')
        tk.Label(top, text=title.upper(), fg=deck.HI, bg=deck.TOPBG, font=(MONO, 11, 'bold'), anchor='w').pack(fill='x', padx=14, pady=(8, 0))
        if sub:
            tk.Label(top, text=sub, fg=deck.DIM, bg=deck.TOPBG, font=(MONO, 9), anchor='w').pack(fill='x', padx=14, pady=(0, 8))
        else:
            tk.Frame(top, bg=deck.TOPBG, height=8).pack(fill='x')
        if banner:
            self.update_banner(t)                               # (a new version: online, both need the same)
        body = tk.Frame(t, bg=deck.PANEL, highlightthickness=1, highlightbackground=deck.EDGE); body.pack(fill='x', padx=10, pady=(10, 0))
        foot = tk.Frame(t, bg=deck.BG); foot.pack(fill='x', padx=10, pady=10)
        def close():
            self.inp.block = False
            setattr(self, attr, None)
            try: t.destroy()
            except tk.TclError: pass
        t.bind('<Escape>', lambda ev: close())
        t.protocol('WM_DELETE_WINDOW', close)
        return t, body, foot, close
    def public_host_window(self):
        """Online > Host public game: a gamer name, then this game in the meeting point's game room for anyone to join"""
        self.net_vl_want = False
        if self.veclink_on() and not getattr(self, 'vl_online', False):   # (the VecLink cable in: two windows here, not online)
            return self.flash('ONLINE: NOT WITH THE VECLINK CABLE IN', 'ONLINE > TEST VECLINK ON THIS PC: OFF', secs=4)
        import netplay
        if not self.name_ready(self.public_host_window):
            return
        if getattr(self, 'pub_win', None):
            try: self.pub_win.lift(); return
            except tk.TclError: pass
        t, body, foot, close = self._room_window('Host public game', 'Anyone can see this game and join it as player 2.', 'pub_win')
        f9, bg = (MONO, 10), deck.PANEL
        r1 = tk.Frame(body, bg=bg); r1.pack(fill='x', padx=10, pady=(10, 4))
        tk.Label(r1, text='Player name', fg=deck.G, bg=bg, font=f9, width=12, anchor='w').pack(side='left')
        tk.Label(r1, text=self.gamer, fg=deck.HI, bg=bg, font=f9, anchor='w').pack(side='left')
        r2 = tk.Frame(body, bg=bg); r2.pack(fill='x', padx=10, pady=(0, 4))
        tk.Label(r2, text='Game', fg=deck.G, bg=bg, font=f9, width=12, anchor='w').pack(side='left')
        game_l = tk.Label(r2, text='', bg=bg, font=f9, anchor='w'); game_l.pack(side='left')
        def slot():                                             # (the cartridge in the slot now: it may change any time)
            rom = self.args.rom
            return rom if (rom and os.path.isfile(rom)) else None
        def show_slot():
            rom = slot()
            txt = os.path.splitext(os.path.basename(rom))[0] if rom else 'put a cartridge in the slot first'
            if game_l.cget('text') != txt:
                game_l.configure(text=txt, fg=deck.HI if rom else deck.WARN)
                if rom and msg.cget('text').startswith('Put a cartridge'):
                    msg.configure(text='')
        msg = tk.Label(body, text='', fg=deck.WARN, bg=bg, font=(MONO, 9), anchor='w'); msg.pack(fill='x', padx=10, pady=(0, 8))
        show_slot()
        tk.Label(t, text="Your player name and the game show in everyone's Find players list until someone joins.\n"
                         'A private game: Online > Host with a code.', fg=deck.DIM, bg=deck.BG, font=(MONO, 9),
                 justify='left', anchor='w').pack(fill='x', padx=14, before=foot)
        state = {'net': None}
        def watch():
            if getattr(self, 'pub_win', None) is not t:
                return
            show_slot()
            net = state['net']
            err = getattr(net, 'server_error', None) if net is not None else None
            if err:
                msg.configure(text={'name taken': 'You have a game in the room already.',
                                    'that name belongs to another player': 'That name is reserved by another player.',
                                    'the game room is full': 'The game room is full. Try again in a minute.'}.get(err, err[:60]))
                deck._paint(go, True); state['net'] = None
            elif net is not None and getattr(net, 'code', None):
                close(); return
            elif net is not None and getattr(self, 'net_pending', None) is not net and not getattr(self, 'net_game', None):
                msg.configure(text='The meeting point did not answer.'); deck._paint(go, True); state['net'] = None
            t.after(200, watch)
        def host():
            if state['net'] is not None:
                return
            name = self.gamer
            if not slot():
                msg.configure(text='Put a cartridge in the slot first: that is the game you host.'); return
            msg.configure(text='Asking the meeting point...')
            self.net_begin('host', public=name)
            state['net'] = getattr(self, 'net_pending', None)
            deck._paint(go, False)
        go = deck._button(foot, 'Host public game', host, self, on=True); go.pack(side='left')
        deck._button(foot, 'Cancel', close, self).pack(side='right')
        t.bind('<Return>', lambda ev: host())
        watch()
        deck.place(t, 'pubhost', self)
        try: dark_title(t)
        except Exception: pass   # noqa
        t.focus_set()
    def find_players_window(self):
        """Online > Find players: the game room's public games waiting for a player 2 - Join one"""
        if self.veclink_on() and not getattr(self, 'vl_online', False):   # (the VecLink cable in: two windows here, not online)
            return self.flash('ONLINE: NOT WITH THE VECLINK CABLE IN', 'ONLINE > TEST VECLINK ON THIS PC: OFF', secs=4)
        import netplay
        if not self.name_ready(self.find_players_window):
            return
        if getattr(self, 'find_win', None):
            try: self.find_win.lift(); return
            except tk.TclError: pass
        t, body, foot, close = self._room_window('Find public games', 'Public games waiting for a player 2. You need the same game '
                                                 'in your roms folder.', 'find_win')
        f9, bg = (MONO, 10), deck.PANEL
        grid = tk.Frame(body, bg=bg); grid.pack(fill='x', padx=10, pady=8)
        note = tk.Label(t, text='', fg=deck.DIM, bg=deck.BG, font=(MONO, 9), anchor='w'); note.pack(fill='x', padx=14, before=foot)
        have = getattr(self, 'room_have', None) or {}               # (md5 -> the ROM here or None: looked up once)
        self.room_have = have
        def dirs_for(name):
            d = [os.path.join(ROOT, 'roms')] + ([os.path.dirname(os.path.abspath(self.args.rom))] if self.args.rom else [])
            if name.lower().endswith(('.um2', '.img', '.pit')):     # (as joining looks: the roms folder, the game's folder,
                d += [x for x in (self.px_dir, self.sd_dir) if x and os.path.isdir(x)]   #  the SD cards)
            return d
        def show(games):
            if getattr(self, 'find_win', None) is not t:
                return
            for w in grid.winfo_children():
                w.destroy()
            if games is None:
                note.configure(text='The meeting point did not answer (no network, or it has no game room).')
                return
            for c, h in enumerate(('GAMER', 'GAME', 'WAITING', 'YOU HAVE IT')):
                tk.Label(grid, text=h, fg=deck.DIM, bg=bg, font=(MONO, 9), anchor='w',
                         width=(14, 26, 9, 12)[c]).grid(row=0, column=c, sticky='w')
            for i, g in enumerate(games, 1):
                same = g.get('ver', 1) == netplay.NET_VER          # (the same emulator version: only then a game)
                mine = have.get(g['md5']) if same else None
                w = int(g['wait'])
                for c, (txt, col) in enumerate(((g['gamer'], deck.HI), (os.path.splitext(g['name'])[0][:26], deck.G),
                                                ('%d:%02d' % (w // 60, w % 60), deck.DIM),
                                                ('yes' if mine else 'no' if same else 'other ver', deck.G if mine else deck.RED))):
                    lb = tk.Label(grid, text=txt, fg=col, bg=bg, font=f9, anchor='w', width=(14, 26, 9, 12)[c])
                    lb.grid(row=i, column=c, sticky='w'); lb.room_code = g['code']
                def join(code=g['code'], same=same, mine=mine):
                    if not same:                                # (another emulator version: it would only be refused)
                        note.configure(text='That player has another version of Vectrex_EMU - both need the same.', fg=deck.WARN); return
                    if not mine:
                        note.configure(text='You do not have that game in your roms folder.', fg=deck.WARN); return
                    close(); self.net_last_join = code; self.net_via_room = True
                    self.net_begin('join', target=code)
                b = deck._button(grid, 'Join', join, self, small=True); b.grid(row=i, column=4, sticky='e', padx=(6, 0), pady=1)
                deck._paint(b, bool(mine) and not self.net_busy())
            note.configure(text=('%d game%s waiting.' % (len(games), '' if len(games) == 1 else 's')) if games else
                           'No public games waiting now. Host one: Online > Host public game.', fg=deck.DIM)
        live = {'busy': False, 'last': None}
        def refresh():                                          # (the list, live: asked again every LIVE_S seconds while
            if getattr(self, 'find_win', None) is not t:        #  the window is open - no button to press)
                return
            if not live['busy']:
                live['busy'] = True
                if live['last'] is None:
                    note.configure(text='Asking the meeting point...')
                server = self.net_server()
                def work():
                    games = netplay.list_games(server)
                    for g in games or []:
                        if g['md5'] not in have:                # (the same ROM here: by its contents, any file name)
                            have[g['md5']] = netplay.find_rom(g['md5'], g['size'] or -1, dirs_for(g['name']))
                    self.root.after(0, lambda: done(games))
                threading.Thread(target=work, daemon=True).start()
            t.after(int(ROOM_LIVE_S * 1000), refresh)
        def done(games):
            live['busy'] = False
            key = None if games is None else [(g['code'], g['name'], g.get('ver')) for g in games]
            if key != live['last'] or games is None:            # (redrawn only when the list changed - the waiting
                live['last'] = key                              #  times tick on by themselves)
                show(games)
            else:
                tick(games)
        def tick(games):
            rows = grid.grid_slaves(column=2)
            for g in games:
                for w in rows:
                    if getattr(w, 'room_code', None) == g['code']:
                        s_ = int(g['wait']); w.configure(text='%d:%02d' % (s_ // 60, s_ % 60))
        deck._button(foot, 'Close', close, self).pack(side='right')
        refresh()
        deck.place(t, 'findplayers', self)
        try: dark_title(t)
        except Exception: pass   # noqa
    def online_window(self, what=None):
        """Online: host (a code for player 2), join (type the code), the state now, the settings. what: 'host' starts
        hosting this game at once, 'join' puts the cursor in the code box"""
        if self.veclink_on() and not getattr(self, 'vl_online', False):   # (the VecLink cable in: two windows here, not online)
            return self.flash('ONLINE: NOT WITH THE VECLINK CABLE IN', 'ONLINE > TEST VECLINK ON THIS PC: OFF', secs=4)
        import netplay
        if not self.name_ready(lambda: self.online_window(what), lan=True):
            return
        if what == 'host' and not self.net_busy():
            self.net_begin('host')
        if getattr(self, 'net_win', None):
            try:
                self.net_win.deiconify(); self.net_win.lift()
                if what == 'join': self.net_win.join_e.focus_set()
                return
            except tk.TclError:
                pass
        g, dim, bg = deck.G, deck.DIM, deck.PANEL
        f9 = (MONO, 10)
        t = tk.Toplevel(self.root, bg=deck.BG); self.net_win = t
        t.withdraw()
        t.title('Online'); t.transient(self.root); t.resizable(False, False)
        top = tk.Frame(t, bg=deck.TOPBG, highlightthickness=1, highlightbackground=deck.EDGE); top.pack(fill='x')
        tk.Label(top, text='Esc: close   the game runs on behind this window', fg=dim, bg=deck.TOPBG, font=(MONO, 9)).pack(side='left', padx=12, pady=6)
        self.update_banner(t)                                   # (a new version: online, both need the same)
        body = tk.Frame(t, bg=deck.BG); body.pack(fill='x', padx=10, pady=(4, 0))
        def box(caption):
            b = tk.Frame(body, bg=bg, highlightthickness=1, highlightbackground=deck.EDGE); b.pack(fill='x', pady=(6, 0))
            tk.Label(b, text=caption, fg=dim, bg=bg, font=(MONO, 8), anchor='w').pack(fill='x', padx=8, pady=(4, 0))
            inner = tk.Frame(b, bg=bg); inner.pack(fill='x', padx=8, pady=(2, 8))
            return inner
        def field(parent, width, var=None):
            e = tk.Entry(parent, width=width, textvariable=var, bg='#06100d', fg='#bfe', insertbackground='#bfe', font=f9,
                         relief='flat', highlightthickness=1, highlightbackground='#2a5a48', highlightcolor=g)
            e.bind('<FocusIn>', lambda ev: setattr(self.inp, 'block', True))       # (typing here: not the game's keys)
            e.bind('<FocusOut>', lambda ev: setattr(self.inp, 'block', False))
            return e
        # host
        h = box('HOST: YOU ARE PLAYER 1, YOU CHOOSE THE GAME')
        r1 = tk.Frame(h, bg=bg); r1.pack(fill='x')
        host_b = deck._button(r1, 'Host', lambda: (self.net_begin('host'), sync()), self, on=True, small=True); host_b.pack(side='left')
        tk.Label(r1, text='  code ', fg=dim, bg=bg, font=f9).pack(side='left')
        code_l = tk.Label(r1, text='', fg='#bfe', bg='#06100d', font=(MONO, 12, 'bold'), width=11, highlightthickness=1,
                          highlightbackground='#2a5a48'); code_l.pack(side='left')
        def copy():
            c = getattr(getattr(self, 'net_pending', None), 'code', None)
            if c:
                self.root.clipboard_clear(); self.root.clipboard_append(c)
        copy_b = deck._button(r1, 'Copy', copy, self, small=True); copy_b.pack(side='left', padx=(6, 0))
        host_note = tk.Label(h, text='', fg=dim, bg=bg, font=f9, anchor='w'); host_note.pack(fill='x', pady=(4, 0))
        r1b = tk.Frame(h, bg=bg); r1b.pack(fill='x', pady=(4, 0))
        lan_host_b = deck._button(r1b, 'Host on local network', lambda: (self.net_begin('host', direct_port=netplay.PORT), sync()),
                                  self, small=True)
        lan_host_b.pack(side='left')
        vlv = tk.BooleanVar(value=bool(getattr(self, 'net_vl_want', False)))
        tk.Checkbutton(r1b, text='VecLink game (two consoles, a screen each)', variable=vlv,
                       command=lambda: setattr(self, 'net_vl_want', vlv.get()), fg=g, bg=bg, selectcolor=bg,
                       activebackground=bg, activeforeground=deck.HI, font=f9, highlightthickness=0, bd=0).pack(side='left', padx=(10, 0))
        # join
        j = box('JOIN: YOU ARE PLAYER 2')
        r2 = tk.Frame(j, bg=bg); r2.pack(fill='x')
        tk.Label(r2, text='code or address ', fg=dim, bg=bg, font=f9).pack(side='left')
        jv = tk.StringVar(value=getattr(self, 'net_last_join', ''))
        je = field(r2, 22, jv); je.pack(side='left'); t.join_e = je
        def join():
            self.net_last_join = jv.get().strip(); self.net_via_room = False
            self.net_begin('join', target=self.net_last_join); sync()
        join_b = deck._button(r2, 'Join', join, self, on=True, small=True); join_b.pack(side='left', padx=(6, 0))
        je.bind('<Return>', lambda ev: join())
        # the games announced on this network (a direct host: Online > Host on this network)
        lanb = box('GAMES ON THIS NETWORK')
        lan_rows = tk.Frame(lanb, bg=bg); lan_rows.pack(fill='x')
        lan_l = netplay.LanListener(); lan_l.start()
        lan_shown = [None]
        def lan_refresh():
            try:
                if not t.winfo_exists():
                    lan_l.stop(); return
            except tk.TclError:
                lan_l.stop(); return
            games = lan_l.games()
            key = [(g['addr'], g['port'], g.get('name'), g.get('gamer'), g.get('veclink'), g.get('nver')) for g in games]
            if key != lan_shown[0]:
                lan_shown[0] = key
                for w in lan_rows.winfo_children():
                    w.destroy()
                if not lan_l.ok:
                    tk.Label(lan_rows, text='(this PC can not listen on UDP %d - another program has it)' % netplay.LAN_PORT,
                             fg=deck.WARN, bg=bg, font=f9, anchor='w').pack(fill='x')
                elif not games:
                    tk.Label(lan_rows, text='(none found yet: on the other PC, Online > Host on local network)', fg=dim, bg=bg,
                             font=f9, anchor='w').pack(fill='x')
                for g in games[:6]:
                    row = tk.Frame(lan_rows, bg=bg); row.pack(fill='x', pady=(2, 0))
                    nm = os.path.splitext(g.get('name') or '?')[0]
                    txt = '%s%s  -  %s  %s:%d' % (nm, '  [VecLink]' if g.get('veclink') else '',
                                                 g.get('gamer') or 'host', g['addr'], g['port'])
                    if g.get('nver', netplay.NET_VER) != netplay.NET_VER:
                        tk.Label(row, text=txt + '   (another emulator version)', fg=deck.WARN, bg=bg, font=f9,
                                 anchor='w').pack(side='left')
                    else:
                        deck._button(row, 'Join', lambda g=g: (self.lan_join(g), sync()), self, small=True).pack(side='left')
                        tk.Label(row, text='  ' + txt, fg=g_col, bg=bg, font=f9, anchor='w').pack(side='left')
            t.after(1000, lan_refresh)
        g_col = g
        t.after(300, lan_refresh)
        # nearby: no router, no internet - this PC's own Wi-Fi network (adhoc.py), or the nearby host's
        import adhoc
        nb = box('NEARBY: NO ROUTER, NO INTERNET')
        r5 = tk.Frame(nb, bg=bg); r5.pack(fill='x')
        ah_ssid, ah_pw = adhoc.creds(os.path.dirname(SETTINGS_F))
        ah_l = tk.Label(nb, text='Network %s   password %s   (kept on this PC: the next time the other device knows it)' % (ah_ssid, ah_pw),
                        fg=dim, bg=bg, font=f9, anchor='w', justify='left', wraplength=560)
        def ah_host():
            if self.net_busy():
                return self.flash('ONLINE: LEAVE THE GAME FIRST', secs=2)
            ah_l.config(text='Making the network %s...' % ah_ssid, fg=deck.HI)
            def done(ok, msg):
                def ui():
                    if ok:
                        ah_l.config(text='Your network: %s   password: %s\nPlayers join it in their Wi-Fi settings, then pick your game '
                                         '(Games on this network, or Join the nearby host).' % (ah_ssid, ah_pw), fg=deck.HI)
                        self.net_begin('host', direct_port=netplay.PORT); sync()
                    else:
                        ah_l.config(text=msg, fg=deck.WARN)
                    print('online: ad hoc %s' % ('up: ' + ah_ssid if ok else msg), flush=True)
                self.root.after(0, ui)
            adhoc.start(os.path.dirname(SETTINGS_F), done)
        def ah_join():
            a = adhoc.host_addr(netplay.lan_addresses())
            if not a:
                return ah_l.config(text="Not on a network: join the host's network first (DIRECT-VX-VECTREX-..., VECTREX-EMU-... or "
                                        "the host phone's hotspot)", fg=deck.WARN)
            self.net_last_join = a; self.net_via_room = False; self.net_begin('join', target=a); sync()
        ah_host_b = deck._button(r5, 'Make a network and host', ah_host, self, small=True); ah_host_b.pack(side='left')
        ah_join_b = deck._button(r5, 'Join the nearby host', ah_join, self, small=True); ah_join_b.pack(side='left', padx=(6, 0))
        ah_l.pack(fill='x', pady=(4, 0))
        # now
        n = box('NOW')
        now_l = tk.Label(n, text='', fg=g, bg=bg, font=f9, anchor='w', justify='left', wraplength=560); now_l.pack(fill='x')
        # settings
        st = box('SETTINGS')
        r3 = tk.Frame(st, bg=bg); r3.pack(fill='x')
        tk.Label(r3, text='Meeting point ', fg=dim, bg=bg, font=f9).pack(side='left')
        sv = tk.StringVar(value=self.net_server_s or '%s:%d' % netplay.SERVER)
        se = field(r3, 24, sv); se.pack(side='left')
        def server_set(*_):
            s = sv.get().strip()
            self.net_server_s = '' if s in ('', '%s:%d' % netplay.SERVER) else s
            self.save_settings()
        se.bind('<FocusOut>', server_set, add='+'); se.bind('<Return>', server_set)
        deck._button(r3, 'Default', lambda: (sv.set('%s:%d' % netplay.SERVER), server_set()), self, small=True).pack(side='left', padx=(6, 0))
        r4 = tk.Frame(st, bg=bg); r4.pack(fill='x', pady=(6, 0))
        tk.Label(r4, text='Without it (LAN, or a forwarded port): ', fg=dim, bg=bg, font=f9).pack(side='left')
        direct_b = deck._button(r4, 'Host on local network (UDP %d)' % netplay.PORT,
                                lambda: (self.net_begin('host', direct_port=netplay.PORT), sync()), self, small=True)
        direct_b.pack(side='left')
        ov = tk.BooleanVar(value=self.net_osd)
        def osd_flip():
            self.net_osd = ov.get(); self.save_settings()
        tk.Checkbutton(st, text='Show the online state in the on-screen display', variable=ov, command=osd_flip, fg=g, bg=bg,
                       selectcolor=bg, activebackground=bg, activeforeground=deck.HI, font=f9, anchor='w', highlightthickness=0,
                       bd=0).pack(fill='x', pady=(6, 0))
        cv_ = tk.BooleanVar(value=self.chat_sound)
        tk.Checkbutton(st, text='Chime when the other player writes', variable=cv_,
                       command=lambda: (setattr(self, 'chat_sound', cv_.get()), self.save_settings()), fg=g, bg=bg,
                       selectcolor=bg, activebackground=bg, activeforeground=deck.HI, font=f9, anchor='w', highlightthickness=0,
                       bd=0).pack(fill='x', pady=(4, 0))
        nr = tk.Frame(st, bg=bg); nr.pack(fill='x', pady=(6, 0))
        tk.Label(nr, text='Player name: ', fg=dim, bg=bg, font=f9).pack(side='left')
        tk.Label(nr, text=self.gamer if self.gamer_ok else (self.gamer + ' (this network only)') if getattr(self, 'gamer_local', False)
                 else '(not chosen yet)', fg=deck.HI, bg=bg, font=f9).pack(side='left')
        deck._button(nr, 'Change name', lambda: self.name_window(change=True), self, small=True).pack(side='left', padx=(8, 0))
        uv = tk.BooleanVar(value=self.update_check)
        upd_note = tk.Label(st, text='Online play needs everyone on the same version:\nwithout the check you may miss one.',
                            fg=deck.WARN, bg=bg, font=f9, anchor='w', justify='left')
        def upd_flip():
            self.update_check = uv.get(); self.save_settings()
            if self.update_check:
                upd_note.pack_forget(); self.update_start()
            else:
                upd_note.pack(fill='x', after=upd_cb, pady=(2, 0))
        upd_cb = tk.Checkbutton(st, text='Check GitHub for a new version at start', variable=uv, command=upd_flip, fg=g, bg=bg,
                                selectcolor=bg, activebackground=bg, activeforeground=deck.HI, font=f9, anchor='w',
                                highlightthickness=0, bd=0)
        upd_cb.pack(fill='x', pady=(4, 0))
        if not self.update_check:
            upd_note.pack(fill='x', after=upd_cb, pady=(2, 0))
        tips = ((host_b, "Wait for player 2 with the game in the slot now: the meeting point gives a code to tell them."),
                (copy_b, "The code to the clipboard - to paste into a chat."),
                (join_b, "Ask the host for their game: it starts here when you have the same ROM (found by its contents, "
                         "any file name, in the roms folder)."),
                (direct_b, "No meeting point: player 2 joins with your address (your LAN address, or your public one with "
                           "UDP %d forwarded to this PC)." % netplay.PORT),
                (lan_host_b, "Host on the local network, no internet needed: your game shows in player 2's Online window "
                             "under Games on this network (or they type your address). Tick VecLink game for a game made "
                             "for two consoles."),
                (ah_host_b, "This PC makes a Wi-Fi network of its own (no router, no internet) and hosts the game in the slot on "
                            "it: players join the network in their Wi-Fi settings."),
                (ah_join_b, "This PC is on a nearby host's network (a phone's, a PC's): join its game - the network's host is "
                            "its router."),
                (se, "The server that introduces the two players and passes the game on when two routers will not "
                     "connect directly. Both players need the same one."))
        for w, txt in tips:
            deck.Tip(w, txt)
        foot = tk.Frame(t, bg=deck.TOPBG, highlightthickness=1, highlightbackground=deck.EDGE); foot.pack(fill='x', pady=(10, 0))
        def close():
            self.inp.block = False
            self.net_win = None
            t.destroy()
        deck._button(foot, 'Close', close, self, small=True).pack(side='right', padx=(6, 12), pady=6)
        leave_b = deck._button(foot, 'Leave game', lambda: (self.net_leave(), sync()), self, small=True); leave_b.pack(side='right', pady=6)
        t.bind('<Escape>', lambda ev: close())
        t.protocol('WM_DELETE_WINDOW', close)
        def sync():
            if self.net_win is not t:
                return
            pend, ng, net = getattr(self, 'net_pending', None), getattr(self, 'net_game', None), getattr(self, 'net', None)
            busy = self.net_busy()
            rom = self.args.rom
            name = os.path.splitext(os.path.basename(rom))[0] if rom else ''
            can_host = bool(rom and os.path.isfile(rom))
            host_b.configure(text=('Host ' + (name if len(name) <= 26 else name[:25] + '…')) if can_host else 'Host (start a Vectrex ROM first)',
                             state='normal' if can_host and not busy else 'disabled')
            deck._paint(host_b, can_host and not busy)                  # (lit only while it can be pressed)
            deck._paint(join_b, not busy)
            hn = pend if pend is not None else net if ng else None     # (the code: while waiting, and kept while playing)
            code = getattr(hn, 'server', None) and getattr(hn, 'code', None) if getattr(self, 'net_role', '') == 'host' else None
            code_l.configure(text=' '.join(code) if code else '')
            copy_b.configure(state='normal' if code else 'disabled')
            if pend is not None and self.net_role == 'host':
                host_note.configure(text=('Tell player 2 this code. Waiting for player 2...' if code else
                                          'Waiting for player 2 on UDP %d...' % pend.port if self.net_direct else
                                          'Asking the meeting point for a code...'), fg=deck.WARN)
            else:
                host_note.configure(text='Then tell player 2 the code.' if not ng else '', fg=dim)
            for w in (join_b, direct_b):
                w.configure(state='disabled' if busy else 'normal')
            leave_b.configure(state='normal' if busy else 'disabled')
            if ng and net is not None:
                now = 'Connected: you are player %d  ·  %s  ·  round trip %d ms  ·  input delay %d frames  ·  %s' % (
                    1 if self.net_role == 'host' else 2, os.path.splitext(ng.get('name', '?'))[0], ng.get('rtt_ms', 0),
                    getattr(net, 'delay', 0), 'relayed by the meeting point' if getattr(net, 'relay', False) else 'direct')
            elif pend is not None:
                now = 'Waiting for player 2.' if self.net_role == 'host' else 'Joining %s...' % (getattr(self, 'net_last_join', '') or '')
            else:
                now = getattr(self, 'net_msg', '') or 'Not online.'
            now_l.configure(text=now)
            t.after(300, sync)
        sync()
        deck.place(t, 'online', self)
        try: dark_title(t)
        except Exception: pass   # noqa
        if what == 'join':
            je.focus_set()
    def power_flags(self):
        """the core's flags for switching on: 8 = a cold start, 16 = run the BIOS intro unseen"""
        ng = getattr(self, 'net_game', None)                    # (online: as the host has it)
        return 8 | (16 if (ng.get('skip_boot', self.skip_boot) if ng else self.skip_boot) else 0)
    def fill_recent(self, menu):
        """Vectrex > Recent games: the last games played (the newest first), one click starts one"""
        menu.delete(0, 'end')
        games = [g for g in getattr(self, 'recent', []) if os.path.isfile(g)]
        top = os.path.abspath(os.path.join(ROOT, 'roms'))
        for g in games:
            name = 'PiTrex' if os.path.basename(g).lower() == 'pitrex.img' else os.path.splitext(os.path.basename(g))[0]
            out = not os.path.abspath(g).lower().startswith(top.lower() + os.sep)   # (dropped on the window, or opened from elsewhere)
            if DARK_MENU:
                menu.add_command(label=name, icon=RECENT_MARK if out else '', command=lambda g=g: self.restart(g),
                                 tip=g if out else None)
            else:
                menu.add_command(label=(RECENT_MARK + ' ' if out else '') + name, command=lambda g=g: self.restart(g))
        if not games:
            menu.add_command(label='(none yet)', state='disabled')
    def note_recent(self, rom):
        if rom and not self.args.demo:
            r = [g for g in getattr(self, 'recent', []) if os.path.abspath(g) != os.path.abspath(rom)]
            self.recent = [os.path.abspath(rom)] + r[:9]
    def room_preset(self):
        """View > Room light: which step the room light is at (x0.5 / x1 / x2 the default), else None"""
        d = self.look_default.get('art_room') if hasattr(self, 'look_default') else None
        v = getattr(self.ren, 'art_room', None) if self.ren else None
        if not d or v is None:
            return None
        return next((k for k in (0.5, 1.0, 2.0) if abs(v - d * k) < 1e-4), None)
    def set_room(self, k):
        if self.ren and hasattr(self.ren, 'art_room'):
            self.ren.art_room = round(self.look_default['art_room'] * k, 4)
            self.save_settings()
            self.show_look('art_room', self.ren)
    def toggle_pad_shortcuts(self):
        self.pad_shortcuts = not self.pad_shortcuts
        self.save_settings()
        self.show_look('TV mode shortcuts (stick + all four buttons for a second): ' + ('on' if self.pad_shortcuts else 'off'))
    def toggle_start_on(self):
        self.start_on = not self.start_on
        self.save_settings()
        self.show_look('start: ' + ('switched on' if self.start_on else 'switched off (turn the volume knob)'))
    def toggle_p2_auto(self):
        """Config > Cartridge: plug in what a game needs (the 3D Imager, the light pen, a speech module) by itself, or
        leave port 2 to the player (as on a real Vectrex)"""
        self.p2_auto = not getattr(self, 'p2_auto', True)
        if self.p2_auto and getattr(self, 'speech_user', 'off') in ('imager', 'lightpen'):
            self.speech_user = 'off'                            # (auto: those two only for the games that need them -
                                                                #  from the next game on)
        self.save_settings()
        self.show_look('port 2: ' + ('the accessory a game needs, plugged in for it' if self.p2_auto else 'as chosen, always'))
    def toggle_run_ahead(self):
        """Display > Run-ahead: the core runs each game frame, then one more unseen with the same input, and shows that
        one - the game's reaction to a press ~20 ms sooner, as on a real Vectrex (which draws while the game runs; an
        emulator shows a frame once it is done). The game itself runs the same frames. Off online; 6809 games only"""
        self.run_ahead = not getattr(self, 'run_ahead', False)
        self.save_settings()
        why = self.run_ahead_blocked()
        self.show_look('run-ahead: ' + ('on (one game frame less input lag)' if self.run_ahead else 'off')
                       + (' - not now: ' + why if self.run_ahead and why else ''))
    def run_ahead_blocked(self):
        """why run-ahead does not run now (None: it does)"""
        if getattr(self.run, 'net', None) is not None:
            return 'online play'
        if getattr(self.core, 'ra_ok', None) is False:
            r = (self.args.rom or '').lower()
            return 'UVMC2 and PiTrex games' if r.endswith(('.um2', '.img', '.pit')) else 'this build of the core'
        return None
    def toggle_skip_boot(self):
        self.skip_boot = not self.skip_boot
        self.save_settings()
        self.show_look('power on: ' + ('straight into the cartridge' if self.skip_boot else 'the Vectrex intro first'))
    def on_resize(self, e):
        if self.ren:
            self.ren.resize(e.width, e.height)
            if not hasattr(self.ren, 'present'):
                self.ren.draw(self.lines)
        else:
            self.W, self.H = e.width, e.height
    def zoom_step(self, f):
        """+ / - / 0: the window size (0: the start size, as big as fits the desktop); in full screen the
        picture size on the black screen (kept apart; 0: as big as the screen allows - the owner, 2026-10-29)"""
        self.real_on = False
        if not self.full:
            if f is None:
                self.measure_fit()
                return self.set_zoom(1.0)
            z = self.cur_zoom() * f
            if f > 1.0:                                         # (+: never bigger than fits the screen it is on - the
                try: z = min(z, max(self.cur_zoom(), self.fit_pic_h() / float(self.H0)))   #  owner, 2026-10-29)
                except Exception: pass   # noqa
            return self.set_zoom(z)
        self.full_scale = 1.0 if f is None else max(0.2, min(1.0, (self.full_scale or 1.0) * f))
        self.apply_scale()
        self.save_settings()
    def win_fit(self):
        """the windowed picture height as a share of the full-screen height"""
        sh = self.root.winfo_screenheight()
        rs = self.knob_reserve()                                # (full screen: the picture + its strip)
        return max(0.2, min(1.0, getattr(self, 'win_pic_h', sh) * (1.0 + rs) / float(sh)))
    def apply_scale(self):
        if self.ren:
            self.ren.view_scale = self.full_scale if self.full else 1.0
            self.ren.reserve = self.knob_reserve()
            self.ren.resize(self.screen.winfo_width(), self.screen.winfo_height())
            if hasattr(self.ren, 'clear'): self.ren.clear()
    def cur_zoom(self):
        """the picture's height now, relative to the start size"""
        try:
            pl, pt, pr, pb = self.pic_rect()
            return (pb - pt) / float(self.H0) if pb > pt else self.zoom
        except Exception:       # noqa
            return self.zoom
    def set_zoom(self, z):
        if self.full:
            return
        self.zoom = max(0.3, min(4.0, z))
        h = int(self.H0 * self.zoom); w = int(h * vecrender.VIEW_AW)
        h = int(h * (1.0 + self.knob_reserve()))                # (+ the strip)
        if getattr(self, 'rot', 0) in (90, 270):                # (a turned screen: a wide window)
            w, h = h, w
        h += self.chrome_h()
        try:                                                    # (its middle stays where it is: it grows and shrinks
            ow, oh = self.root.winfo_width(), self.root.winfo_height()   #  round it - the owner, 2026-10-29; kept on the
            x, y = self.root.winfo_x(), self.root.winfo_y()     #  desktop after)
        except tk.TclError:
            ow = oh = 0
        if ow > 1 and oh > 1:
            nx, ny = x + (ow - w) // 2, y + (oh - h) // 2
            fr = vecrender.frame_rect(self.root.winfo_id())     # (the whole window, its frame and title too)
            if fr:                                              # (an edge that reaches the desktop's edge stays there: it
                l, t, r, b = self.desktop()                     #  grows the other way from then on - the owner)
                ex0, ey0 = x - fr[0], y - fr[1]                 # (the frame round the inside, each side)
                ex1, ey1 = fr[2] - (x + ow), fr[3] - (y + oh)
                if nx - ex0 < l: nx = l + ex0
                elif nx + w + ex1 > r and w + ex0 + ex1 <= r - l: nx = r - ex1 - w
                if ny - ey0 < t: ny = t + ey0
                elif ny + h + ey1 > b and h + ey0 + ey1 <= b - t: ny = b - ey1 - h
            self.root.geometry('%dx%d+%d+%d' % (w, h, nx, ny))
        else:
            self.root.geometry('%dx%d' % (w, h))
        self.root.after(60, self.keep_on_desktop)
    def start_fit(self, geo):
        """after the start: the start size measured on the real frame; the first time (no remembered
        size) the window takes it, else it is only kept on the desktop"""
        if self.full:
            return
        self.measure_fit()
        if getattr(self.args, 'geometry', None):                 # (--geometry: the size asked for, not the picture's own shape)
            return
        if not geo and not self.args.height_mm:
            self.set_zoom(self.args.scale)
        else:
            self.strip_changed()                                # (a remembered size: the window's shape fitted to the
            self.keep_on_desktop()                              #  picture again - narrower since the tighter frame)
    def frame_overhead(self):
        """(width, height) the window's frame adds to its inside: borders, title bar, menu bar (measured
        once it is on screen; a guess before)"""
        fr = vecrender.frame_rect(self.root.winfo_id())
        iw, ih = self.root.winfo_width(), self.root.winfo_height()
        if fr and iw > 1:
            return fr[2] - fr[0] - iw, fr[3] - fr[1] - ih
        ui = self.root.winfo_fpixels('1i') / 96.0
        return int(16 * ui), int(150 * ui)
    def desktop(self):
        """the desktop without the task bar (left, top, right, bottom) of the window's monitor"""
        mi = vecrender.monitor_info(self.root.winfo_id())
        if mi:
            return mi['work']
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight() - 80
    def fit_pic_h(self):
        """the picture's height that just fits the desktop of the window's monitor, above the task bar"""
        l, t, r, b = self.desktop()
        ow, oh = self.frame_overhead()
        aw, ah = r - l - ow - 4, b - t - oh - 4 - self.chrome_h()
        s, a = 1.0 + self.knob_reserve(), vecrender.VIEW_AW
        if getattr(self, 'rot', 0) in (90, 270):
            return min(aw / s, ah / a)
        return min(ah / s, aw / a)
    def measure_fit(self):
        """the start size: the window as big as fits the desktop, above the task bar"""
        l, t, r, b = self.desktop()
        ow, oh = self.frame_overhead()
        aw, ah = r - l - ow - 4, b - t - oh - 4 - self.chrome_h()
        s, a = 1.0 + self.knob_reserve(), vecrender.VIEW_AW
        if getattr(self, 'rot', 0) in (90, 270):                # (turned: the picture's height runs across)
            h0 = min(aw / s, ah / a)
        else:
            h0 = min(ah / s, aw / a)
        if not self.args.height_mm:
            self.H0 = max(200, int(h0))
        self.fit_h = int(h0 * s)
    def keep_on_desktop(self):
        """move the window back onto the desktop if it now reaches behind the task bar or off the screen"""
        fr = vecrender.frame_rect(self.root.winfo_id())
        if not fr or self.full:
            return
        l, t, r, b = self.desktop()
        dx = (l - fr[0]) if fr[0] < l else (r - fr[2]) if fr[2] > r and fr[2] - fr[0] <= r - l else 0
        dy = (t - fr[1]) if fr[1] < t else (b - fr[3]) if fr[3] > b and fr[3] - fr[1] <= b - t else 0
        if fr[3] - fr[1] > b - t:
            dy = t - fr[1]                                      # (taller than the desktop: the top on screen)
        if dx or dy:
            self.root.geometry('+%d+%d' % (self.root.winfo_x() + dx, self.root.winfo_y() + dy))
    def center_vertically(self):
        """the window in the middle of the desktop's height (above the task bar), left / right unchanged"""
        fr = vecrender.frame_rect(self.root.winfo_id())
        if not fr or self.full:
            return
        l, t, r, b = self.desktop()
        dy = t + ((b - t) - (fr[3] - fr[1])) // 2 - fr[1]
        if dy:
            self.root.geometry('+%d+%d' % (self.root.winfo_x(), self.root.winfo_y() + dy))
    def monitor_auto_inch(self):
        """the monitor's diagonal as it reports it (EDID), inches, or None"""
        mi = vecrender.monitor_info(self.root.winfo_id())
        if mi and mi['mm'][0]:
            return round(math.hypot(*mi['mm']) / 25.4, 1)
        return None
    def real_size(self, quiet=False):
        """Display > Real size (9): the overlay sheet as big as a real one, 162 x 207 mm - the picture as tall
        as the sheet (REAL_PIC_MM), from the monitor's
        size (Monitor size, else as it reports it) and resolution - in the window and in full screen (it
        stays until + / - / 0)"""
        inch = self.monitor_inch or self.monitor_auto_inch()
        mi = vecrender.monitor_info(self.root.winfo_id())
        if mi:
            px = mi['px']
        else:
            px = (self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        if not inch:                                            # (unknown: ask for it)
            return self.slider('monitor_inch')
        ppmm = math.hypot(*px) / (inch * 25.4)
        h = REAL_PIC_MM * ppmm                                  # (the sheet's height on this monitor, px)
        hp = h / vecrender.ART_TUBE_K                           # (the picture's: the sheet is ART_TUBE_K of it - since the real sizes,
        self.real_on = True                                     #  2026-10-28, the sheet came out 0.924 of 207 mm: 191 mm, the owner 2026-11-22)
        if self.full:
            sh = self.root.winfo_screenheight()
            self.full_scale = max(0.2, min(1.0, hp * (1.0 + self.knob_reserve()) / float(sh)))
            self.apply_scale(); self.save_settings()
        else:
            self.set_zoom(hp / float(self.H0))
            self.root.after(120, self.center_vertically)        # (left / right: where the player keeps it)
        self.root.after(250, lambda: self.real_fit(h, 2))       # (measured on the picture as laid out, and set right)
        self.save_settings()
        if quiet:
            return
        self.show_look('real size: overlay %d x %d mm (%d px high) on a %.1f inch monitor%s' % (
            round(REAL_PIC_MM * 846 / 1080.0), REAL_PIC_MM, round(h), inch, '' if self.monitor_inch else ' (as it reports it)'))
    def real_fit(self, want, tries):
        """Real size: the sheet's height as the renderer lays it out (art_rect: ART_TUBE_K of the picture's) against the
        height wanted, px - the window's size (full screen: its scale) corrected by what is missing; the layout's pads and
        the case change the picture's share of the window"""
        r = self.ren
        if not (self.real_on and r is not None and hasattr(r, 'map')):
            return
        have = r.map[0] * ALG_MAX_Y * vecrender.ART_TUBE_K
        if getattr(r, 'rot', 0) in (90, 270) or have <= 0 or abs(have / want - 1.0) < 0.004 or tries <= 0:
            return
        k = want / have
        if self.full:
            self.full_scale = max(0.2, min(1.0, self.full_scale * k)); self.apply_scale()
        else:
            self.set_zoom(self.zoom * k); self.root.after(120, self.center_vertically)
        self.save_settings()
        self.root.after(250, lambda: self.real_fit(want, tries - 1))
    def look_text(self):
        r = self.ren
        if not self.look_keys:
            return ''
        if getattr(r, 'wob_on', False):
            w = '   wobble %.3f px %d Hz' % (r.wob_strength, getattr(r, 'mains_hz', 50))
        else:
            w = '   wobble OFF'
        if getattr(r, 'bend_on', False):
            w += '   bend %s %.2f' % (vecrender.BEND_TYPES[r.bend_type % len(vecrender.BEND_TYPES)], r.bend_strength)
        else:
            w += '   bend OFF'
        if getattr(r, 'curve_on', False):
            w += '   tube geometry'
        c = self.run.crt
        w += '   buzz %s   speaker %s' % ('%.3f' % c.buzz_vol if c.buzz_on else 'OFF', 'Vectrex' if c.speaker_on else 'clean')
        if not r.phosphor:
            return 'phosphor OFF (crisp lines)' + w
        tl = ('afterglow x%.2f%s' % (r.trail, ' (measured)' if abs(r.trail - 1) < 0.01 else '')) if getattr(r, 'trail_on', False) else 'afterglow OFF'
        return tl + w
    # what the title bar says about a changed setting: (name, format of its value; None: on / off)
    LOOK_LABELS = dict(volume=('volume', '%d %%'), trail=('afterglow length', 'x%.2f'), trail_k=('afterglow brightness', 'x%.2f'),
                       wob_strength=('wobble strength', '%.3f px'), mains_hz=('mains', '%d Hz'), bend_strength=('bending strength', '%.2f'),
                       buzz_vol=('buzz volume', '%.3f'), phosphor=('phosphor', None), trail_on=('afterglow', None),
                       curve_on=('tube geometry', None), geom_k=('tube geometry strength', 'x%.2f'), glass_curve=('glass curvature', '%.2f'), head_on=('head tracking', None), head_k=('head tracking: picture shift strength', 'x%.2f'), head_pic_on=('head tracking: picture shift', None), head_tilt=('head tracking: phone tilt', '%+.0f degrees'), head_smooth_x=('head tracking: left / right smoothing', '%.0f ms'), head_smooth_z=('head tracking: up / down smoothing', '%.0f ms'), head_smooth_y=('head tracking: near / far smoothing', '%.0f ms'), head_glass_on=('head tracking: reflections on the glass', None), head_glass_k=('head tracking: glass reflections strength', 'x%.2f'), head_ov_on=('head tracking: reflections on the overlay', None), head_ov_k=('head tracking: overlay reflections strength', 'x%.2f'), glass_on=('glass edge', None), glass_room=('glass catches room light', None), light_on=('ceiling light on the glass', None), light_k=('glass reflection strength', 'x%.2f'), light_ov=('ceiling light on the overlay', None), light_ov_k=('overlay reflection strength', 'x%.2f'), halo_on=('corner glow', None), halo_k=('corner glow strength', '%.3f'), look=('look', '%s'), dot_k=('corner dot brightness', 'x%.2f'), even_beam=('even beam (an ideal vector display)', None), beam_trace=('beam trace', None), line_gap=('line gaps (stop delay)', '%.1f cycles'), art_on=('overlay', None), art_tint=('overlay tint strength', '%.2f'), art_room=('overlay room light', '%.2f'), art_print=('overlay printed art brightness', '%.2f'), art_parallax=('overlay parallax', None), scr_on=('overlay scratches', None), scr_wear=('scratches: wear', 'x%.2f'), scr_fine=('fine scratches', 'x%.2f'), scr_medium=('medium scratches', 'x%.2f'), scr_large=('damage', 'x%.2f'), scr_glint=('scratches: glint strength', 'x%.2f'), scr_reach=('scratches: glint reach', 'x%.2f'), scr_scrib=('scratches: scribbles', 'x%.2f'), art_glow=('plastic glow', None), art_glow_k=('plastic glow strength', 'x%.2f'), case_on=('case', None), case_refl=('case reflections', 'x%.2f'), case_wear=('case wear', 'x%.2f'), art_dx=('overlay left / right', '%+.3f'), art_dy=('overlay up / down', '%+.3f'), art_scale=('overlay size', 'x%.3f'), wob_on=('mains hum wobble', None), bend_on=('brightness bending', None),
                       buzz_on=('Vectrex buzz', None), speaker_on=('Vectrex speaker', None), voice_vol=('speech module volume', '%d %%'), voice_full=('speech module speakers', None), jack_vol=('UVMC2 headphone volume', '%d %%'))
    def show_look(self, what=None, obj=None):
        """save, and show only the setting that changed in the title bar for 2 s"""
        self.save_settings()
        if what == 'bend_type':
            text = 'bending type: %s' % vecrender.BEND_TYPES[self.ren.bend_type % len(vecrender.BEND_TYPES)]
        elif what in self.LOOK_LABELS:
            obj = obj or (self.run.crt if what in ('volume', 'buzz_vol', 'buzz_on', 'speaker_on', 'voice_vol', 'voice_full') else self.ren)
            name, fmt = self.LOOK_LABELS[what]; v = getattr(obj, what)
            if what == 'volume':
                text = 'volume %d %%' % round(v * 100) if self.run.power else 'volume 0 % (off)'
            elif what == 'voice_vol':
                text = 'speech module volume %d %%' % round(v * 100)
            elif what == 'voice_full':
                text = 'speech module: %s' % ('full-range speakers' if v else 'small speaker')
            else:
                text = '%s %s' % (name, ('ON' if v else 'OFF') if fmt is None else fmt % v)
        else:
            text = what or ''
        self.root.title('Vectrex - ' + text)
        if getattr(self, 'title_job', None):
            self.root.after_cancel(self.title_job)
        self.title_job = self.root.after(2000, self.title)
    def toggle_phosphor(self, e=None):
        if self.ren and hasattr(self.ren, 'phosphor'):
            self.ren.phosphor = not self.ren.phosphor
            self.ren.hist = []                                  # (clears)
            self.show_look('phosphor')
    def toggle_wobble(self, e=None):
        if self.ren and hasattr(self.ren, 'wob_on'):
            self.ren.wob_on = not self.ren.wob_on
            self.show_look('wob_on')
        return 'break'
    @staticmethod
    def cartridge(rom):
        """(file for the core, name to show); no ROM = an empty slot: the BIOS starts Mine Storm"""
        if rom:
            rom = os.path.abspath(rom)
            name = os.path.splitext(os.path.basename(rom))[0]
            if rom.lower().endswith('.v4e'):                    # (VecFever: unpacked first)
                return v4e_rom(rom), name
            d = os.path.dirname(rom)                            # a PiTrex program built for the Pi Zero 2 (ARMv7): the emulated
            if rom.lower().endswith(('.img', '.pit')) and os.path.basename(d).lower() == 'pizero2':   #  Pi is a Zero 1 - its own build of it
                alt = os.path.join(os.path.dirname(d), 'piZero1', os.path.basename(rom))
                if os.path.isfile(alt):
                    return alt, name
            return rom, name
        return NUL, 'Mine Storm (built in)'                    # (NUL reads as an empty cartridge)
    def restart(self, rom):
        """swap the cartridge and power-cycle the Vectrex inside this window: the window, full screen,
        sound and settings stay; the screen goes black until the new game draws"""
        if rom and rom.lower().endswith('.uvp'):               # (a package: installed on the card, its game runs -
            try:                                                #  one that cannot: the game stays)
                rom = uvp_rom(os.path.abspath(rom))
            except (ValueError, OSError) as e:
                self.rom_error('%s:\n%s' % (os.path.basename(rom), e)); return
        if rom and rom.lower().endswith('.v4e'):               # (a .v4e that cannot run here: the game stays)
            try:
                v4e_rom(os.path.abspath(rom))
            except (ValueError, OSError) as e:
                self.rom_error('%s:\n%s' % (os.path.basename(rom), e)); return
        net_ = getattr(self, 'net', None)
        if getattr(self, 'net_game', None) and net_ is not None and not net_.lost and net_.f > 0 and not getattr(self, 'net_rg_now', False) and \
                os.path.abspath(rom or '') == os.path.abspath(getattr(self, 'net_rom', '') or ''):
            self.net_flash('ONLINE: NOT WHILE CONNECTED', 'IT STARTS THE GAME AGAIN HERE', 'ONLY: KEPT FOR THE NEXT GAME', secs=5)
            self.chat_add('sys', 'That setting starts the game again - on this PC only, so the two games would part. It '
                          'is kept for the next game.')
            return                                              # (the same game started again on one side: refused -
                                                                #  Cartridge hardware, USB keys, a tab's reset...)
        if getattr(self, 'net_game', None) and os.path.abspath(rom or '') != os.path.abspath(getattr(self, 'net_rom', '') or '') \
                and not getattr(self, 'net_rg_now', False):
            if self.net_regame(rom):                            # (the host's pick: started for both - the other side follows)
                return
            self.net_end('ONLINE: GAME CHANGED')                # (the other side would not follow: online play ends)
        old = self.run
        old.stop = True; old.join(timeout=2)
        self.core.close()
        if getattr(old, 'core2', None) is not None:             # (online VecLink: the other console too)
            old.core2.close(); old.core2 = None
        for path, data in getattr(self, 'card_writes', []):     # (Reset UVMC2 calibration: written now - the game that
            try:                                                #  ran gave its card back above, with the old file)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, 'wb') as f:
                    f.write(data)
            except OSError as e:
                self.rom_error('%s:\n%s' % (path, e))
        self.card_writes = []
        self.save_settings()                                    # (the old game's own settings kept)
        self.art_adj_ready = False                              # (the overlay's position too, until the new one's is in)
        self.game_loaded = None                                 # (until the new one's settings are in: nothing of
        path, self.rom_name = self.cartridge(rom)               #  the old game's look saved as the new game's)
        if bool(rom) != bool(self.args.rom):
            self.cart_slide_t = time.perf_counter()             # (in, or out of, the slot: it slides)
        self.args.rom = os.path.abspath(rom) if rom else None
        self.note_recent(self.args.rom)
        pend = getattr(self, 'net_pending', None)
        host_waiting = pend is not None and getattr(self, 'net_role', '') == 'host' and not getattr(self, 'net_game', None)
        if host_waiting:
            self.root.after(0, lambda: self.net_offer_changed(pend))   # (a host waiting: this game offered now)
        was = self.speech
        self.speech = self.port2_auto(self.args.rom)
        if self.speech != was and self.speech == port2_needed(self.args.rom) and not getattr(self, 'net_game', None) \
                and not Core.veclink                 and not host_waiting:   # (plugged in
            #  for this game: said so)
            self.root.after(300, lambda k=self.speech: self.flash(
                'THIS GAME TALKS' if k in ('vecvox', 'vecvoice') else 'THIS GAME NEEDS',
                {'imager': 'THE 3D IMAGER', 'lightpen': 'THE LIGHT PEN', 'vecvox': 'VECVOX SPEECH', 'vecvoice': 'VECVOICE SPEECH'}[k],
                'PLUGGED INTO PORT 2', secs=3.0))
        ng = getattr(self, 'net_game', None)                    # (online: the host's cartridge hardware, port 2 a joystick)
        if ng or self.net_busy():
            self.speech = 'off'
        if Core.veclink and self.speech != 'off':               # (the VecLink cable in port 2: the game's accessory out -
            dev = {'imager': 'THE 3D IMAGER', 'lightpen': 'THE LIGHT PEN', 'vecvox': 'VECVOX SPEECH',   #  said so)
                   'vecvoice': 'VECVOICE SPEECH'}.get(self.speech, self.speech.upper())
            self.root.after(300, lambda: self.flash('VECLINK CABLE IN PORT 2:', dev + ' UNPLUGGED', secs=4))
            self.speech = 'off'
        unit = dict(self.unit, dacofs=float(ng.get('dacofs', 0.0))) if ng else self.unit   # (online: the host's R302 -
        core2 = None
        if ng and ng.get('veclink'):                            # online VecLink: this PC runs both consoles - its player's in the
            vlf = os.path.join(CACHE_DIR, 'veclink_net_%d.lnk' % os.getpid())   #  window (host A, joiner B), the other's
            try:                                                                 #  unseen; only the controllers travel
                os.makedirs(CACHE_DIR, exist_ok=True)
                if os.path.exists(vlf): os.remove(vlf)
            except OSError:
                pass
            mine = 'A' if getattr(self, 'net_role', 'host') == 'host' else 'B'
            Core.veclink_slice = 30000
            Core.veclink = (vlf, 'B' if mine == 'A' else 'A'); Core.headless = True
            try:
                core2 = Core(path, self.args.ideal, ng.get('cart_hw', self.cart_hw), 'off', self.sd_dir, self.px_dir, unit, False)
            finally:
                Core.headless = False
            Core.veclink = (vlf, mine)
            self.vl_online = True
        elif getattr(self, 'vl_online', False):                 # (the online VecLink game is over: the cable out)
            Core.veclink = None; Core.veclink_slice = 0; self.vl_online = False
        self.core = Core(path, self.args.ideal, ng.get('cart_hw', self.cart_hw) if ng else self.cart_hw, self.speech,   #  the rest
                         self.sd_dir, self.px_dir, unit, self.usb_hid)                                                  #  only moves the picture)
        self.imager_centre_to_core()                            # (the 3D Imager's centre view, as chosen)
        self.usb_typing_off()
        if self.ren and hasattr(self.ren, 'line_gap'):
            self.core.set_gap(self.ren.line_gap)
        run = Runner(self.core, self.inp, self.audio, False)
        if core2 is not None:
            run.core2 = core2; run.vl_role = getattr(self, 'net_role', 'host')
        run.beam_of = old.beam_of
        run.ra_of = old.ra_of
        run.ff_of = old.ff_of
        run.crt = old.crt; run.crt.overlay = []
        run.crt.jack = bool(rom and rom.lower().endswith('.um2'))
        run.crt.motor = self.speech == 'imager'
        run.power = old.power                                   # (switched off: it stays off, cartridge in)
        net = getattr(self, 'net', None)
        if ng and net is not None and not net.lost:             # (online: on, and the frames counted from this power-on)
            run.power = True; run.crt.volume = run.crt.volume or 0.5
            if getattr(self, 'net_rg_now', False):              # (another game in a game: the frames go on - the old
                run.pending_got = getattr(old, 'rg_got', None)  #  game's last input runs the new game's first frame)
            else:
                net.reset()
            run.net = net
            run.ports = {'host': 1, 'join': 2}                  # (one player a port, always: a resting stick drifts)
        if run.power:
            run.flags = self.power_flags()
            if old.power and not ng:                            # (the Vectrex was on already: the new cartridge starts
                run.flags = 8                                   #  as after RESET - the BIOS's warm start: a 6809 game's
                run.then_flags = 4                              #  title screen at once, a UVMC2 game its own start-up;
                                                                #  no VECTREX logo and tune again - the owner, 2026-11-13.
                                                                #  Buttons 2 + 3 held at the load reach the game: Last
                                                                #  Human's calibration)
        self.run = run
        self.lines = []; self.last_f = 0
        if self.ren:                                            # the old game's picture fades in the phosphor
            if hasattr(self.ren, 'present'): self.flush = True
            else:
                for _ in range(12): self.draw([])
        if run.power:
            self.crt_on(0.0)                                    # a quick power cycle: warm tube, a bulge
        self.load_art()
        self.game_memory()
        self.save_settings()
        self.title()
        run.start()
        self.root.after(1500, self.check_um2_data)
    def system_info(self):
        """what a bug report needs: the version, the system, the graphics card, the monitor and how the emulator
        runs on it now"""
        import platform
        import vrrdetect
        ver = '?'
        for d in (ROOT, RES, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')):
            try:
                ver = open(os.path.join(d, 'VERSION')).read().strip(); break
            except OSError:
                pass
        gpu = glv = '?'
        try:
            gl = self.ren.gl; gl.glGetString.restype = ctypes.c_char_p
            gpu = (gl.glGetString(0x1F01) or b'?').decode(errors='replace')
            glv = (gl.glGetString(0x1F02) or b'?').decode(errors='replace')
        except Exception:   # noqa
            pass
        try:
            v = vrrdetect.detect(self.screen.winfo_id())
        except Exception as e:  # noqa
            v = dict(why=str(e), monitor='?')
        cpu = platform.processor() or platform.machine()
        if IS_WIN:
            try:
                import winreg
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as k:
                    cpu = winreg.QueryValueEx(k, 'ProcessorNameString')[0].strip()
            except OSError:
                pass
        rows = [('Vectrex_EMU', ver + (' (exe)' if getattr(sys, 'frozen', False) else ' (from source, Python %s)' % platform.python_version())),
                ('System', '%s %s (%s)' % (platform.system(), platform.release(), platform.version())),
                ('Processor', '%s, %d logical cores' % (cpu, os.cpu_count() or 0)),
                ('Graphics', '%s (OpenGL %s)' % (gpu, glv)),
                ('Monitor', '%s, %s Hz; G-Sync / FreeSync: %s' % (v.get('monitor', '?'), getattr(self, 'refresh', '?'), v.get('why', '?'))),
                ('Screen mode', ('G-Sync / FreeSync' if self.vrr else "the monitor's full rate" if self.rate == 'max' else 'matched to the monitor')
                 + ', %.1f Hz, vsync every %d refresh(es)' % (self.hz, self.vsync) + (', full screen' if self.full else ', window')),
                ('Picture', '%d x %d px' % tuple(self.ren.size) if self.ren and hasattr(self.ren, 'size') else 'Tk canvas'),
                ('Quality', self.QUALITY_NAMES[self.current_profile()]),
                ('Now', 'game %s, emulation %s, game %d fps, monitor %d Hz' % (self.rom_name, 'paused' if self.run.paused else 'off' if not self.run.power
                                                                                else '%d %%' % round(self.speed), round(self.fps), round(self.disp_fps))),
                ('numpy', 'yes' if _np is not None else 'no')]
        return '\n'.join('%-12s %s' % r for r in rows)
    def slow_watch(self):
        """once a second: below real time (EMU RATE < 95 %) for 5 seconds in a row - the slow-PC note, once a run (not
        online, paused, off, in a game's first seconds, or with 'don't show again')"""
        emu, draw, gpu = self.headroom(parts=True)
        late, drops = getattr(self.run, 'slow', 0) or 0, getattr(self.run.audio, 'underruns', 0) or 0
        r2 = lambda v: None if v is None else round(v, 2)
        idle = self.run.paused or not self.run.power             # (paused / off: no numbers - the report says so)
        self.speed_hist.append((round(time.perf_counter(), 1), None if idle else round(self.speed, 1),
                                *((None, None, None) if idle else (r2(emu), r2(draw), r2(gpu))),
                                max(0, late - self.hist_counts[0]), max(0, drops - self.hist_counts[1])))
        self.hist_counts = (late, drops)
        self.hist_n += 1
        if self.hist_n % 10 == 0:                               # (every 10 seconds: their average, kept longer)
            last = list(self.speed_hist)[-10:]
            avg = lambda i: (None if not [e[i] for e in last if e[i] is not None] else
                             round(sum(e[i] for e in last if e[i] is not None) / len([e for e in last if e[i] is not None]), 2))
            self.speed_long.append((last[0][0], avg(1), avg(2), avg(3), avg(4), sum(e[5] for e in last), sum(e[6] for e in last)))
        busy = (not self.run.power or self.run.paused or self.run.frames < 250 or getattr(self, 'net_game', None)
                or getattr(self, 'browser', None))
        self.slow_n = 0 if busy or self.speed >= 95 else self.slow_n + 1
        if self.slow_n >= 5 and not self.slow_told and not self.slow_skip:
            self.slow_told = True
            self.root.after(0, self.slow_window)
    def gl_name(self):
        """the graphics chip that draws the picture (GL_RENDERER)"""
        r = getattr(self.ren, 'gl_renderer', None)
        if r:
            return r
        try:
            gl = self.ren.gl; gl.glGetString.restype = ctypes.c_char_p
            return (gl.glGetString(0x1F01) or b'').decode(errors='replace') or None
        except Exception:   # noqa
            return None
    def slow_window(self):
        """the emulation runs slower than real time: what this PC's settings show (on battery, the power mode, the
        built-in graphics chip, the JIT blocked), what to do, and the debug report"""
        if getattr(self, 'slow_win', None):
            return
        found = perfcheck.causes(self.gl_name(), getattr(self.core, 'jit_blocked', None))
        t, body, foot, close = self._room_window('Running slower than real time', '', 'slow_win', banner=False)
        f9, bg = (MONO, 10), deck.PANEL
        tk.Label(body, text='EMU RATE has been below 95 %% for a while (%d %% now).' % self.speed_shown(), fg=deck.HI, bg=bg,
                 font=f9, anchor='w').pack(fill='x', padx=12, pady=(10, 0))
        if found:
            tk.Label(body, text='Found on this PC:', fg=deck.HI, bg=bg, font=f9, anchor='w').pack(fill='x', padx=12, pady=(8, 0))
            for what, fix in found:                             # (the bullet in a column of its own: wrapped lines
                row = tk.Frame(body, bg=bg); row.pack(fill='x', padx=14, pady=(2, 0))   #  keep their indent)
                tk.Label(row, text='\u2022', fg=deck.WARN, bg=bg, font=(MONO, 9), anchor='nw').pack(side='left', anchor='n')
                col = tk.Frame(row, bg=bg); col.pack(side='left', fill='x', padx=(6, 0))
                tk.Label(col, text=what, fg=deck.WARN, bg=bg, font=(MONO, 9), anchor='w', justify='left',
                         wraplength=540).pack(fill='x')
                tk.Label(col, text=fix, fg=deck.G, bg=bg, font=(MONO, 9), anchor='w', justify='left',
                         wraplength=540).pack(fill='x')
        else:
            tk.Label(body, text="Nothing found in the power or graphics settings. A laptop maker's own\n"
                     'quiet or silent mode can slow it down too. Lower Quality in Config may help.', fg=deck.G, bg=bg,
                     font=(MONO, 9), anchor='w', justify='left').pack(fill='x', padx=12, pady=(8, 0))
        nxt = None                                              # (a UVMC2 game, not online: a faster UVMC2 mode - on a click)
        if (self.args.rom or '').lower().endswith('.um2') and not getattr(self, 'net_game', None):
            nxt = {'exact': 'fast', 'fast': 'dev'}.get(getattr(self, 'uvm2_mode', 'exact'))
        if nxt:
            tk.Label(body, text=('This is a UVMC2 game: %s mode (Config > Ports > Emulation) runs it with much less work%s. '
                                 'The game starts again with it.' % (nxt.capitalize(), ', in clean lines' if nxt == 'dev' else '')),
                     fg=deck.HI, bg=bg, font=(MONO, 9), anchor='w', justify='left', wraplength=560).pack(fill='x', padx=12, pady=(8, 0))
        tk.Label(body, text='Still slow? Send a debug report and give the author its number.', fg=deck.DIM, bg=bg,
                 font=(MONO, 9), anchor='w').pack(fill='x', padx=12, pady=(8, 0))
        quiet = tk.BooleanVar(value=False)
        tk.Checkbutton(body, text="Don't show this again", variable=quiet, fg=deck.G, bg=bg, selectcolor=bg,
                       activebackground=bg, activeforeground=deck.HI, font=(MONO, 9), anchor='w', highlightthickness=0,
                       bd=0).pack(fill='x', padx=10, pady=(10, 10))
        def done():
            if quiet.get():
                self.slow_skip = True; self.save_settings()
            close()
        def report():
            done(); self.report_window()
        deck._button(foot, 'Debug report...', report, self).pack(side='left')
        if nxt:
            deck._button(foot, 'Use %s mode' % nxt.capitalize(), lambda: (done(), self.set_uvm2_mode(nxt)), self).pack(side='left', padx=8)
        deck._button(foot, 'OK', done, self, on=True).pack(side='right')
        t.protocol('WM_DELETE_WINDOW', done); t.bind('<Escape>', lambda ev: done())
        deck.place(t, 'slow', self)
        try: dark_title(t)
        except Exception: pass   # noqa
    def make_report(self, path, email=''):
        """the debug report's zip at path (perfcheck.report); email: the user's, optional - contact.txt in the zip (the
        server shows it with the report, tools/vxreport.py)"""
        short = list(self.speed_hist)
        cut = short[0][0] if short else time.perf_counter()
        long_ = [e for e in self.speed_long if e[0] < cut]     # (the averages before the per-second lines)
        t0 = min([e[0] for e in long_ + short] + [ev[0] for ev in self.events if ev[0] >= (long_ or short or [(cut,)])[0][0] - 30] or [cut])
        pc = lambda v: '   -' if v is None else '%3d%%' % round(v * 100)
        row = lambda e, avg: ('%7.1f s %s paused or switched off' % (e[0] - t0, '~' if avg else ' ') if e[1] is None else
                              '%7.1f s %s speed %5.1f %%  emu %s  draw %s  GPU %s  late %3d  drops %3d' % (
            e[0] - t0, '~' if avg else ' ', e[1], pc(e[2]), pc(e[3]), pc(e[4]), e[5], e[6]))
        timeline = [(e[0], 0, row(e, True)) for e in long_] + [(e[0], 0, row(e, False)) for e in short]
        start = (long_ or short or [(cut,)])[0][0]
        timeline += [(t, -1, '%7.1f s   >> %s' % (t - t0, txt)) for t, txt in self.events if t >= start - 30]   # (and the start's)
        timeline.sort()
        hist = [ln for _, _, ln in timeline]
        jb = getattr(self.core, 'jit_blocked', None)
        exe = os.path.abspath(sys.executable) if getattr(sys, 'frozen', False) else None
        extra = {'Game': os.path.basename(self.args.rom or '') or '(built-in)', 'Quality': self.current_profile(),
                 'Full screen': self.full, 'G-Sync': self.vrr, 'Screen rate': getattr(self, 'rate', None),
                 'JIT blocked': jb,
                 'Found': '; '.join(w for w, _ in perfcheck.causes(self.gl_name(), jb, _np is None)) or 'nothing',
                 'Build': build_info(), 'Libraries': perfcheck.versions(),
                 'Windows graphics': '; '.join(perfcheck.gfx_settings(exe)) or '-',
                 'Running for': '%d min' % ((time.time() - T_START) / 60),
                 'Game frames': '%s, late %s' % (self.run.frames, getattr(self.run, 'slow', '?')),
                 'Sound': 'on %s, dropouts %s' % (getattr(self.run.audio, 'ok', '?'), getattr(self.run.audio, 'underruns', '?')),
                 'Core threads': getattr(self.core, 'threads', '?'),
                 'Speed (a line a second for the last 2 minutes; ~ before that: 10-second averages; emu: the '
                 'emulation, draw: the drawing thread, GPU: the graphics card, each against its time; late frames and '
                 'sound dropouts in that time; >> what happened)': '\n' + '\n'.join(hist)}
        return perfcheck.report(path, self.system_info(), self.settings_f, os.path.join(CACHE_DIR, 'core_log.txt'), extra,
                                app_log=''.join(APP_LOG), files=dict({'screen.jpg': self.report_picture()},
                                                                     **({'contact.txt': (email + '\n').encode('utf-8')} if email else {})))
    def report_picture(self):
        """the window's picture as a small JPEG (about 30-60 KB) for the debug report, or None"""
        g = getattr(self.ren, 'grab', None)              # (read back from OpenGL when the report window opened -
        if not g:                                       #  never a grab of the screen: other windows stay private)
            return None
        try:
            from PIL import Image
            import io
            im = Image.frombytes('RGBA', (g[0], g[1]), g[2]).transpose(Image.FLIP_TOP_BOTTOM).convert('RGB')
            im.thumbnail((640, 640))
            b = io.BytesIO(); im.save(b, 'JPEG', quality=70)
            return b.getvalue()
        except Exception:   # noqa: no picture (a screen that can not be read)
            return None
    def report_window(self):
        """Help > Debug report: what goes in it; Send (to the author's server: a report number to give him) or Save
        (a zip in Downloads)"""
        if getattr(self, 'rep_win', None):
            try: self.rep_win.lift(); return
            except tk.TclError: pass
        if self.ren is not None:                        # (the picture for the report: the next one drawn)
            self.ren.grab_req = True
        t, body, foot, close = self._room_window('Debug report', '', 'rep_win', banner=False)
        f9, bg = (MONO, 10), deck.PANEL
        tk.Label(body, text='For the author, when something runs wrong. It holds:', fg=deck.HI, bg=bg, font=f9,
                 anchor='w').pack(fill='x', padx=12, pady=(10, 0))
        for ln in ("this program's version, your system, graphics chip and monitor",
                   'the power and graphics settings, the speed of the last 17 minutes',
                   "the emulator core's log and your settings (not your online key)",
                   "a small picture of the emulator's screen (not your desktop)"):
            tk.Label(body, text='\u2022 ' + ln, fg=deck.G, bg=bg, font=(MONO, 9), anchor='w').pack(fill='x', padx=14)
        tk.Label(body, text='No ROMs, no files of yours, no name - your email only if you add it.', fg=deck.G, bg=bg,
                 font=(MONO, 9), anchor='w').pack(fill='x', padx=12, pady=(6, 0))
        er = tk.Frame(body, bg=bg); er.pack(fill='x', padx=12, pady=(10, 0))   # (the owner, 2026-11-01: to tell them of a fix)
        tk.Label(er, text='Your email (optional):', fg=deck.HI, bg=bg, font=f9, anchor='w').pack(side='left')
        ev = tk.StringVar(value=getattr(self, 'report_email', ''))
        tk.Entry(er, width=34, textvariable=ev, bg='#06100d', fg='#bfe', insertbackground='#bfe', font=f9, relief='flat',
                 highlightthickness=1, highlightbackground=deck.EDGE, highlightcolor=deck.HI).pack(side='left', padx=(8, 0))
        tk.Label(body, text='Optional: so the author can tell you when a fix is out.', fg=deck.DIM, bg=bg,
                 font=(MONO, 9), anchor='w').pack(fill='x', padx=12, pady=(2, 0))
        def email():
            """the email typed (remembered for next time): '' for none, None when it does not look like one"""
            e = ev.get().strip()
            if e and not re.match(r'^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$', e) or len(e) > 120:
                status.configure(text="That email does not look right - fix it or leave the field empty.", fg=deck.WARN)
                return None
            if e != getattr(self, 'report_email', ''):
                self.report_email = e; self.save_settings()
            return e
        status = tk.Label(body, text='Send: it goes to the author\'s server, you get a number to give the author.', fg=deck.DIM,
                          bg=bg, font=(MONO, 9), anchor='w', justify='left', wraplength=560)
        status.pack(fill='x', padx=12, pady=(8, 10))
        busy = {'on': False}
        def send():
            if busy['on']:
                return
            em = email()
            if em is None:
                return
            busy['on'] = True; status.configure(text='sending...', fg=deck.HI)
            path = os.path.join(CACHE_DIR, 'report_send.zip')
            try:
                os.makedirs(CACHE_DIR, exist_ok=True); self.make_report(path, em)
            except Exception as e:   # noqa
                busy['on'] = False; status.configure(text='The report could not be made: %s' % e, fg=deck.WARN); return
            def work():
                try:
                    num = perfcheck.upload(path, app_version())
                    def ok():
                        status.configure(text='Sent. Your report number: %s\n(copied to the clipboard - give it to the author)'
                                         % num, fg=deck.HI)
                        self.root.clipboard_clear(); self.root.clipboard_append(num)
                    self.root.after(0, ok)
                except Exception as e:   # noqa
                    busy['on'] = False
                    self.root.after(0, lambda e=e: status.configure(text='Sending failed (%s). Save it as a file instead and '
                                                                         'send that.' % e, fg=deck.WARN))
            threading.Thread(target=work, daemon=True).start()
        def save():
            em = email()
            if em is None:
                return
            path = perfcheck.report_path()
            try:
                self.make_report(path, em)
            except Exception as e:   # noqa
                status.configure(text='The report could not be saved: %s' % e, fg=deck.WARN); return
            status.configure(text='Saved: %s' % path, fg=deck.HI)
            try:
                if IS_WIN: subprocess.Popen(['explorer', '/select,', path])
                else: subprocess.Popen(['open' if IS_MAC else 'xdg-open', os.path.dirname(path)])
            except OSError:
                pass
        deck._button(foot, 'Send', send, self, on=True).pack(side='left')
        deck._button(foot, 'Save as file', save, self).pack(side='left', padx=(6, 0))
        deck._button(foot, 'Close', close, self).pack(side='right')
        deck.place(t, 'report', self)
        try: dark_title(t)
        except Exception: pass   # noqa
    def crash_window(self):
        """the emulation core stopped (a crash): say so, offer the debug report (its core log holds the crash) or
        the game again (the owner, 2026-11-02: a crash should ask for a report)"""
        if getattr(self, 'crash_win', None):
            try: self.crash_win.lift(); return
            except tk.TclError: pass
        if self.full:
            try: self.toggle_full()
            except Exception: pass   # noqa (the window over the picture: out of full screen first)
        rom = self.args.rom
        game = os.path.splitext(os.path.basename(rom))[0] if rom else 'The game'
        t, body, foot, close = self._room_window('The emulator stopped unexpectedly', '', 'crash_win', banner=False)
        f9, bg = (MONO, 10), deck.PANEL
        tk.Label(body, text='%s crashed the emulation core.' % game, fg=deck.HI, bg=bg, font=f9, anchor='w',
                 wraplength=520, justify='left').pack(fill='x', padx=12, pady=(10, 0))
        tk.Label(body, text='A debug report helps the author fix it.', fg=deck.G, bg=bg, font=f9,
                 anchor='w').pack(fill='x', padx=12, pady=(4, 10))
        def report():
            close(); self.report_window()
        def again():
            close()
            if rom and os.path.isfile(rom):
                self.restart(rom)
        deck._button(foot, 'Send debug report', report, self, on=True).pack(side='left')
        deck._button(foot, 'Restart game', again, self).pack(side='left', padx=(6, 0))
        deck._button(foot, 'Close', close, self).pack(side='right')
        deck.place(t, 'crash', self)
        try: dark_title(t)
        except Exception: pass   # noqa
    def copy_system_info(self):
        """Help > Copy system info: on the clipboard, and shown - to paste into a GitHub issue"""
        text = self.system_info()
        self.root.clipboard_clear(); self.root.clipboard_append(text)
        t = tk.Toplevel(self.root, bg=deck.BG); t.withdraw()   # (styled as the Config window)
        t.title('System info'); t.transient(self.root); t.resizable(False, False)
        top = tk.Frame(t, bg=deck.TOPBG, highlightthickness=1, highlightbackground=deck.EDGE); top.pack(fill='x')
        tk.Label(top, text='Copied to the clipboard - paste it into your GitHub issue.   Esc: close', fg=deck.DIM,
                 bg=deck.TOPBG, font=(MONO, 9)).pack(side='left', padx=12, pady=6)
        bx = tk.Frame(t, bg=deck.PANEL, highlightthickness=1, highlightbackground=deck.EDGE); bx.pack(fill='x', padx=10, pady=(10, 0))
        tk.Label(bx, text='YOUR SYSTEM', fg=deck.DIM, bg=deck.PANEL, font=(MONO, 8), anchor='w').pack(fill='x', padx=10, pady=(4, 0))
        box = tk.Text(bx, width=max(96, max(len(l) for l in text.splitlines()) + 2), height=len(text.splitlines()) + 1, fg=deck.G, bg=deck.PANEL, font=(MONO, 9), bd=0,
                      highlightthickness=0, selectbackground=darkmenu.SEL, inactiveselectbackground=darkmenu.SEL)
        box.insert('1.0', text); box.configure(state='disabled'); box.pack(padx=10, pady=(2, 8))
        foot = tk.Frame(t, bg=deck.TOPBG, highlightthickness=1, highlightbackground=deck.EDGE); foot.pack(fill='x', pady=(10, 0))
        def again():
            self.root.clipboard_clear(); self.root.clipboard_append(text); self.show_look('system info copied')
        deck._button(foot, 'Copy again', again, self, small=True).pack(side='left', padx=12, pady=6)
        deck._button(foot, 'Close', t.destroy, self, small=True).pack(side='right', padx=12)
        t.bind('<Escape>', lambda e: t.destroy())
        t.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - t.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - t.winfo_reqheight()) // 3
        t.geometry('+%d+%d' % (max(0, x), max(0, y)))
        deck.reveal(t, lambda: deck.no_close_button(t)); t.focus_force()
    # ---------------------------------------------------------------- Record: videos (F9) and snapshots (F12)
    def rec_folder(self):
        return self.rec_opts.get('rec_dir') or recorder.default_dir()
    def rec_ff(self):
        """the bundled ffmpeg, or None (said on screen)"""
        ff = recorder.ffmpeg_path(ROOT, RES)
        if not ff:
            self.rec_say('NO FFMPEG FOUND', 'Recording needs ffmpeg: system/ffmpeg next to the program (it comes with it)')
        return ff
    def rec_say(self, short, long=None):
        """a message: in the middle of the picture (never while recording: it would be in the video), and the title bar"""
        if not self.rec:
            self.flash(short.upper(), secs=2.5)
        self.root.title('Vectrex - ' + (long or short))
        self.title_until = time.perf_counter() + 4.0            # (while recording: then the REC title again)
        if getattr(self, 'title_job', None):
            self.root.after_cancel(self.title_job)
        self.title_job = self.root.after(4000, self.title)
    def rec_box(self, deck_on, size=None):
        """the part recorded, OpenGL's way: (x, y from the bottom left, width, height), even sizes - the whole window, or
        without the control deck below the picture (not on a turned screen: there the whole window). size: of R (a big
        snapshot: the picture not turned yet), else the window"""
        r = self.ren
        rw, rh = size or r.real_size
        bot = rh
        if not deck_on and (size or not getattr(r, 'rot', 0)) and (self.knob_on or self.fps_on or self.cart_on):
            pl, pt, pr, pb = self.pic_rect()
            bot = int(min(rh, max(16, pb + vecrender.PAD_BOT * (pb - pt))))   # (the case's bottom: the strip starts there)
        x0, w = 0, rw
        if not getattr(r, 'rot', 0) and hasattr(r, 'map'):     # (full screen: the case's width only, as in a window - not the
            pl, pt, pr, pb = self.pic_rect()                    #  black of the rest of the screen)
            cw = int((pb - pt) * vecrender.VIEW_AW)
            if 0 < cw < rw:
                x0 = max(0, int((pl + pr) / 2 - cw / 2)); w = min(cw, rw - x0)
        w, h = w & ~1, bot & ~1
        return (x0, rh - h, w, h)
    def rec_ok(self):
        r = self.ren
        if not (r and hasattr(r, '_rec_grab') and hasattr(r, 'real_size') and hasattr(r, 'map')):
            self.rec_say('NEEDS THE OPENGL PICTURE', 'Recording needs the OpenGL picture')
            return False
        return True
    def toggle_rec(self, e=None):
        if self.rec:
            self.stop_rec()
        else:
            self.start_rec()
        return 'break'
    def start_rec(self):
        if self.rec or not self.rec_ok():
            return
        ff = self.rec_ff()
        if not ff:
            return
        box = self.rec_box(self.rec_opts.get('rec_deck'))
        try:
            rec = recorder.Recording(ff, self.rec_folder(), box[2], box[3], dict(self.rec_opts), self.audio,
                                     lambda path, msg: self.root.after(0, lambda: self.rec_done(path, msg)))
        except Exception as e:   # noqa (the folder can not be made, ...)
            self.rec_say('RECORDING COULD NOT START', 'Recording could not start: %s' % e)
            return
        self.flash_until = 0                                    # (no message in the first pictures)
        self.rec = rec
        self.ren.rec_box = box; self.ren.rec = rec; self.ren.rec_mark = None
        if getattr(self, 'title_job', None):
            self.root.after_cancel(self.title_job); self.title_job = None
        self.title_until = 0.0
        self.title()
    def stop_rec(self, why=None):
        rec, self.rec = self.rec, None
        if not rec:
            return
        if self.ren:
            self.ren.rec = None; self.ren.rec_mark = None
        rec.stop()
        self.rec_say(why or 'SAVING VIDEO', (why or 'Saving the video').capitalize() + ' - %d:%02d' % divmod(int(rec.seconds()), 60))
    def rec_tick(self):
        """each picture while recording: the window the same size still? (else stopped: a video has one size)"""
        rec = self.rec
        if not rec:
            return
        box = self.rec_box(rec.opts.get('rec_deck'))
        if (box[2], box[3]) != (rec.w, rec.h) or rec.size_changed:
            self.stop_rec('RECORDING STOPPED: NEW WINDOW SIZE')
        elif rec.failed:
            self.stop_rec('RECORDING STOPPED')
        else:
            self.ren.rec_box = box
            self.ren.rec_mark = self.rec_state()
            if int(rec.seconds()) != getattr(self, 'title_t', -1) and time.perf_counter() >= getattr(self, 'title_until', 0.0):
                self.title()                                    # (the time in the title bar, each second)
    def rec_done(self, path, msg):
        """from the saving: progress (path False), saved (the file) or failed (None)"""
        if path is False:
            self.rec_say(msg.upper(), msg)
        elif path:
            self.rec_say('VIDEO SAVED', msg)
        else:
            self.rec_say('SAVING FAILED', msg)
    def rec_menu_label(self):
        m, i = getattr(self, 'rec_menu', (None, None))
        if m is None:
            return
        try:
            if self.rec:
                m.entryconfigure(i, label='Stop recording (%d:%02d)' % divmod(int(self.rec.seconds()), 60))
            else:
                m.entryconfigure(i, label='Start recording')
        except Exception:   # noqa
            pass

    def snapshot_hi(self, e=None):
        """Shift+F12: the high-res snapshot"""
        return self.snapshot(e, hi=True)
    def snapshot(self, e=None, hi=False):
        """F12: the screen as a PNG, the picture last shown at the window's size. Shift+F12 (hi): drawn again at the
        Snapshot size - up to four times the window's (a few pictures at that size first: the phosphor lit again), then back"""
        if self.snap_job or not self.rec_ok():
            return 'break'
        ff = self.rec_ff()
        if not ff:
            return 'break'
        r = self.ren
        rw, rh = r.real_size
        opt = self.rec_opts.get('rec_snap', 'max')
        if opt == 'window':
            opt = 'max'                                         # (Shift+F12 is the larger one: Window size is F12's)
        k = {'2x': 2.0}.get(opt, min(4.0, recorder.SNAP_MAX_H / float(max(1, rh))))
        try:
            mx = ctypes.c_int(0); r.gl.glGetIntegerv(0x0D33, ctypes.byref(mx))     # (GL_MAX_TEXTURE_SIZE)
            k = min(k, (mx.value or 8192) / float(max(rw, rh)))
        except Exception:   # noqa
            k = min(k, 8192 / float(max(rw, rh)))
        k = min(k, math.sqrt(recorder.SNAP_MAX_PX / float(rw * rh)))
        try:
            os.makedirs(self.rec_folder(), exist_ok=True)
        except OSError as e:
            self.rec_say('SNAPSHOT FAILED', 'Snapshot failed: %s' % e); return 'break'
        path = recorder.free_name(self.rec_folder(), '.png')
        deck_on = self.rec_opts.get('rec_deck')
        # the picture on the screen at this moment, exactly (the owner, 2026-11-22: not some frames later, not drawn again larger -
        # a picture drawn again has other light in it): the one last shown, kept by the renderer, at the window's size
        if not hi and hasattr(r, 'read_last') and not getattr(r, 'rot', 0):
            box = self.rec_box(deck_on)
            data = r.read_last(box)
            if data:
                self.flash_until = 0
                ffp, w_, h_ = recorder.ffmpeg_path(ROOT, RES), box[2], box[3]
                def work():
                    ok = recorder.save_png(ffp, path, w_, h_, data, turn=None)
                    self.root.after(0, lambda: self.rec_say('SNAPSHOT SAVED' if ok else 'SNAPSHOT FAILED',
                                                            'Snapshot saved: %s (%d x %d)' % (os.path.basename(path), w_, h_) if ok else 'Snapshot failed'))
                threading.Thread(target=work, daemon=True).start()
                return 'break'
        big = (hi and k > 1.05 and getattr(r, 'R', None) and getattr(r, 'float_ok', False) and hasattr(r, '_win_wh')
               and not self.rec)                                # (recording: the window's size - a video keeps its size)
        if not big:
            self.flash_until = 0                                # (no message in the snapshot)
            if getattr(r, 'R', None) and r.out == r.R[1]:       # (the finished screen in R, not turned yet: read there)
                self.snap_job = dict(kind='R', path=path, deck=deck_on, n=1)
            else:
                r.snap_out = None; r.snap_req = self.rec_box(deck_on)
                self.snap_job = dict(kind='win', path=path, n=8)
            return 'break'
        ww, wh = r._win_wh
        self.flash_until = 0                                    # (no message in the snapshot)
        self.snap_job = dict(kind='big', path=path, deck=deck_on, n=10, win=(ww, wh), real=r.real_size,
                             dither=getattr(r, 'dither_on', True), raw=getattr(r, 'last_raw', None))
        r.dither_on = True                                      # (the picture in R: read from there)
        r.resize(int(round(ww * k)), int(round(wh * k)))
        r.real_size = self.snap_job['real']                     # (the window still shows it, smaller)
        return 'break'
    def snap_stalled(self):
        """paused, or no game frame for a while: the phosphor is not lit by new frames"""
        pr = getattr(self, 'presents', None)
        return bool(self.run.paused or not pr or time.perf_counter() - pr[-1] > 0.05)
    def snap_refeed(self, j):
        """paused (or no new frame): the last game frame drawn again - a resize starts the phosphor dark - timed to
        have ended at the phosphor's clock now (its lines all lit)"""
        raw = j.get('raw')
        if not raw or not self.snap_stalled():
            return
        r = self.ren
        ln = raw[1] or 0.02
        try:
            r.add_frame(raw[0], (getattr(r, 'T_prev', None) or 0.0) - ln - 0.002, ln, raw[2])
        except Exception as e:   # noqa
            print('snapshot: frame not drawn again (%s)' % e)
    def snap_tick(self):
        """after each picture: the snapshot's next step"""
        a = getattr(self, 'snap_after', None)
        if a:
            a['n'] -= 1
            self.snap_refeed(a)
            if a['n'] <= 0:
                self.snap_after = None
        j = self.snap_job
        if not j:
            return
        r = self.ren
        j['n'] -= 1
        data = None
        turn = None
        if j['kind'] == 'win':
            out = getattr(r, 'snap_out', None)
            if not out and j['n'] > 0:
                return
            r.snap_out = None
            if out and out[2]:
                w, h, data = out
        else:
            if j['kind'] == 'big' and j['n'] > 0:
                self.snap_refeed(j)                             # (the phosphor at the new size lit)
                return
            box = self.rec_box(j['deck'], r.size)
            try:
                data = r.read_px(r.R[1], box); w, h = box[2], box[3]
            except Exception as e:   # noqa
                print('snapshot: not read (%s)' % e)
            if j['kind'] == 'big':
                r.dither_on = j['dither']
                r.resize(*j['win'])
                if self.snap_stalled():                         # (paused: the picture lit again at the window's size)
                    self.snap_after = dict(raw=j.get('raw'), n=4)
            turn = getattr(r, 'rot', 0)
        self.snap_job = None
        if not data:
            self.rec_say('SNAPSHOT FAILED', 'Snapshot failed: the picture could not be read'); return
        ff, path = recorder.ffmpeg_path(ROOT, RES), j['path']
        def work():
            ok = recorder.save_png(ff, path, w, h, data, turn=turn)
            sz = (h, w) if turn in (90, 270) else (w, h)
            self.root.after(0, lambda: self.rec_say('SNAPSHOT SAVED' if ok else 'SNAPSHOT FAILED',
                                                    'Snapshot saved: %s (%d x %d)' % (os.path.basename(path), sz[0], sz[1])
                                                    if ok else 'Snapshot failed'))
        threading.Thread(target=work, daemon=True).start()

    def rec_window(self):
        """Record > Recording settings: the folder, the video's quality and size, the snapshot's size, sound, the deck"""
        if getattr(self, 'recset_win', None):
            try: self.recset_win.lift(); return
            except tk.TclError: pass
        t, body, foot, close = self._room_window('Recording settings', 'Videos (F9) and snapshots (F12) go to one folder.',
                                                 'recset_win', banner=False)
        f9, bg = (MONO, 10), deck.PANEL
        o = self.rec_opts
        save = self.save_settings
        r0 = tk.Frame(body, bg=bg); r0.pack(fill='x', padx=10, pady=(10, 4))
        tk.Label(r0, text='Save to', fg=deck.G, bg=bg, font=f9, width=14, anchor='w').pack(side='left')
        dir_l = tk.Label(r0, text='', fg=deck.HI, bg=bg, font=(MONO, 9), anchor='w'); dir_l.pack(side='left', fill='x', expand=True)
        def show_dir():
            d = self.rec_folder()
            dir_l.configure(text=d if len(d) <= 44 else '...' + d[-41:])
        show_dir()
        def change():
            from tkinter import filedialog
            here = self.rec_folder()
            d = filedialog.askdirectory(parent=t, initialdir=here if os.path.isdir(here) else os.path.expanduser('~'),
                                        title='Folder for videos and snapshots')
            if d:
                o['rec_dir'] = os.path.normpath(d); show_dir(); save()
        deck._button(r0, 'Change...', change, self, small=True).pack(side='right', padx=(6, 0))
        def row_of(label, key, opts):
            row = tk.Frame(body, bg=bg); row.pack(fill='x', padx=10, pady=4)
            tk.Label(row, text=label, fg=deck.G, bg=bg, font=f9, width=14, anchor='w').pack(side='left')
            bs = {}
            def pick(v):
                o[key] = v
                for kk, b in bs.items():
                    deck._paint(b, kk == v)
                save()
            for v, txt in opts:
                b = deck._button(row, txt, lambda v=v: pick(v), self, on=o.get(key) == v, small=True)
                b.pack(side='left', padx=(0, 6)); bs[v] = b
        row_of('Video quality', 'rec_quality', [(k, v[0]) for k, v in recorder.QUALITY.items()])
        row_of('Video size', 'rec_size', list(recorder.VSIZE.items()))
        row_of('Snapshot size', 'rec_snap', list(recorder.SNAP.items()))
        row_of('Sound', 'rec_sound', [(True, 'On'), (False, 'Off')])
        row_of('Control deck', 'rec_deck', [(True, 'In it'), (False, 'Left out')])
        tk.Label(body, text='Names: the date and time, e.g. %s.mp4' % recorder.stamp(), fg=deck.DIM, bg=bg,
                 font=(MONO, 9), anchor='w').pack(fill='x', padx=10, pady=(6, 10))
        deck._button(foot, 'Open folder', lambda: recorder.open_folder(self.rec_folder()), self).pack(side='left')
        deck._button(foot, 'Close', close, self).pack(side='right')
        deck.place(t, 'recset', self)
    def open_deck(self, e=None):
        """Tab: the control deck - opens, or closes when open"""
        return deck.open_deck(self)
    GAME_FREE = ('art_on', 'art_tint', 'art_room', 'art_print', 'art_parallax', 'art_glow', 'art_glow_k')
                                                                # (the same for every game, never a game's own: the
                                                                #  overlay's look - its place and size are per game)
    def game_now(self):
        """this game's own settings, as they are now: the look and the controls"""
        return dict(look={k: getattr(self.ren, k) for k in self.look_keys if k not in self.GAME_FREE} if self.ren else {},
                    controls=self.inp.save())
    def game_apply(self, s):
        old_gap(s.get('look', {}))
        for k, v in s.get('look', {}).items():
            if k in self.look_keys and k not in self.GAME_FREE:   # (older saves: their overlay on / off ignored)
                setattr(self.ren, k, type(self.look_default[k])(v))
        if s.get('controls'):
            self.inp.load(s['controls']); self.inp.refresh_devices()
        if self.ren and hasattr(self.ren, 'line_gap'):
            self.core.set_gap(self.ren.line_gap); self.unit['gap'] = self.ren.line_gap
    def game_memory(self):
        """the cartridge just put in: its own look and controls if it has them (the everyday ones kept aside),
        else the everyday ones back"""
        own = self.per_game.get(self.rom_name)
        if own:
            if self.game_global is None:
                self.game_global = self.game_now()
            self.game_apply(own)
        elif self.game_global is not None:
            self.game_apply(self.game_global)
            self.game_global = None
        self.game_loaded = self.rom_name                        # (its settings in place: from now on changes are its)
        self.game_start = json.loads(json.dumps(self.game_now()))   # (as they were when it went in: Revert)
    def game_state(self):
        """for the control deck: 'everyday' (this game uses the everyday settings, changes kept for all games),
        'own' (its own settings, changes kept for it), 'changed' (its own, changed since the cartridge went in -
        kept too; Revert: as they were then)"""
        own = self.per_game.get(self.rom_name)
        if not own:
            return 'everyday'
        now = json.loads(json.dumps(self.game_now()))
        return 'own' if now == getattr(self, 'game_start', now) else 'changed'
    def save_game(self):
        """Save for this game: from now on this game starts with the look and controls it has now (the
        everyday settings stay as they were)"""
        if self.game_global is None:
            try:
                d = json.load(open(self.settings_f))
                self.game_global = dict(look=dict(d.get('display', {})), controls=d.get('controls') or self.inp.save())
            except Exception:   # noqa
                self.game_global = self.game_now()
        self.per_game[self.rom_name] = self.game_now()
        self.game_loaded = self.rom_name; self.game_start = json.loads(json.dumps(self.game_now()))
        self.save_settings()
        self.show_look('%s: settings saved for this game' % self.rom_name)
    def revert_game(self):
        """Revert: back to this game's settings as they were when its cartridge went in"""
        if self.rom_name in self.per_game and getattr(self, 'game_start', None):
            self.game_apply(self.game_start); self.save_settings()
            self.show_look('%s: its settings as they were' % self.rom_name)
    def remove_game(self):
        """Remove game settings: this game forgets its own settings, the everyday ones come back"""
        if self.rom_name in self.per_game:
            del self.per_game[self.rom_name]
            if self.game_global is not None:
                self.game_apply(self.game_global); self.game_global = None
            self.save_settings()
            self.show_look('%s: the everyday settings' % self.rom_name)
    def make_default(self):
        """Make default: the settings now (this game's) become the everyday settings for every game without
        its own"""
        if self.game_global is not None:
            self.game_global = self.game_now()
        self.save_settings()
        self.show_look('these settings are now the everyday settings')
    def check_um2_data(self):
        """a UVMC2 game that needs files of its own (Doom's WAD, Quake's pak0.pak) and has not got them on the SD card
        folder: what it needs and where, and the folder opened on request (a real UVMC2's card is the same: the folder
        is this emulator's card)"""
        miss = um2_missing(self.args.rom, self.sd_dir)
        if not miss:
            return
        from tkinter import messagebox
        folder, what = miss
        d = os.path.join(self.sd_dir, folder)
        if self.full:                                   # (pop-ups hide behind a full-screen picture)
            self.toggle_full()
        game = os.path.splitext(os.path.basename(self.args.rom))[0]
        if deck.dialog('question', 'Vectrex_EMU', '%s needs %s.\n\nUVMC2 games read such files from the cartridge\'s SD card. '
                               'In this emulator the SD card is a folder - put the file in:\n\n%s\n\nthen load the game '
                               'again (click the cartridge: the ROM browser).\n\nOpen that folder now?' % (game, what, d),
                               parent=self.root, yesno=True):
            open_folder(d)
    def cart_message(self, msg):
        from tkinter import messagebox
        name = 'PiTrex' if (self.args.rom or '').lower().endswith(('.img', '.pit')) else 'Ultimate Vectrex Multicart 2'
        if name == 'PiTrex' and 'undefined' in msg:            # (most likely a program for another Pi)
            msg += (chr(10) + chr(10) + 'The emulated PiTrex has a Raspberry Pi Zero (the first one). This program uses '
                    "instructions it does not have - it is probably made for the Pi Zero 2 (a PiTrex SD card's piZero2 "
                    'folder). Use its build in the piZero1 folder.')
        if 'without its JIT' in msg:                            # (a note: it runs on, only slower)
            deck.dialog('info', 'Vectrex_EMU', msg[0].upper() + msg[1:] + '.', parent=self.root)
            return
        deck.dialog('warning', 'Vectrex_EMU', 'The cartridge (' + name + ') stopped:' + chr(10) + chr(10) + msg, parent=self.root)
    def rom_error(self, msg):
        if getattr(self, 'quiet', False):                       # (--no-dialogs: for the one who started it)
            import cmdline
            cmdline.say('Vectrex_EMU: this cartridge cannot be loaded. ' + msg, err=True)
            if msg == getattr(self, 'v4e_err', None): self.exit_code = 2; self.quit()
            return
        from tkinter import messagebox
        deck.dialog('error', 'Vectrex_EMU', 'This cartridge cannot be loaded.\n\n' + msg, parent=self.root)
    def open_rom(self, e=None):
        """Vectrex > Open ROM file: pick a ROM; the Vectrex power-cycles with it, in the same window"""
        from tkinter import filedialog
        start = os.path.dirname(os.path.abspath(self.args.rom)) if self.args.rom else ROOT
        fn = filedialog.askopenfilename(parent=self.root, title='Open a Vectrex ROM', initialdir=start,
                                        filetypes=[('Vectrex ROM', '*.bin *.vec *.gam *.rom *.v4e' + (' *.um2 *.uvp' if getattr(self, 'show_um2', True) else '')), ('All files', '*.*')])
        if fn:
            self.restart(fn)
        return 'break'
    def eject(self, e=None):
        """Ctrl+E, a right click on the cartridge: out of the slot (Mine Storm) - or, out, the last cartridge back in
        (the one taken out, else the last one played; none: nothing happens)"""
        if self.args.rom:
            self.ejected_rom = os.path.abspath(self.args.rom)
            self.restart(None)
            return 'break'
        last = [g for g in [getattr(self, 'ejected_rom', None)] + list(getattr(self, 'recent', [])) if g and os.path.isfile(g)]
        if last:
            self.restart(last[0])
        return 'break'
    def tune_mul(self, what, f, lo, hi, obj=None):
        obj = obj or self.ren
        if obj and hasattr(obj, what):
            v = getattr(obj, what) * f
            if v < 0.005: v = 0.005 if f > 1 else 0.0
            setattr(obj, what, round(max(lo, min(hi, v)), 4))
            self.show_look(what, obj)
        return 'break'
    # ---- head tracking (Overlay > Head tracking: headtrack.py)
    def head_sync(self):
        """twice a second: the receiver running while head tracking is on, and what it hears said once"""
        import headtrack
        try:
            on = bool(self.ren and getattr(self.ren, 'head_on', False))
            h = self.head
            if on and h is None:
                h = self.head = headtrack.HeadTrack(headtrack.PORT, ROOT); self.head_t0 = time.perf_counter(); self.head_said = None
                if h.err:
                    self.flash('HEAD TRACKING: UDP PORT %d IN USE' % headtrack.PORT, secs=4)
                self.ren.head_src = h
            elif not on and h is not None:
                h.close(); self.head = None
                if self.ren: self.ren.head_src = None
            if h is not None:
                h.tilt_deg = float(getattr(self.ren, 'head_tilt', 0.0))   # (Config > Head > Phone tilt)
                h.smooth_s = tuple(max(0.0, float(getattr(self.ren, 'head_smooth_' + a, d))) / 1000.0   # (Config > Head:
                                   for a, d in (('x', 30.0), ('y', 80.0), ('z', 80.0)))       #  the smoothing per axis)
            if h is not None and on and not h.err:
                if h.receiving() and self.head_said != 'yes':
                    self.head_said = 'yes'; self.flash('HEAD TRACKING: CONNECTED', 'OVER USB' if h.src[0] == 'USB' else 'FROM %s' % h.src[0], secs=3)
                    self.head_via = h.src[0] == 'USB'
                elif h.receiving() and (h.src[0] == 'USB') != getattr(self, 'head_via', None):   # (USB in or out: said)
                    self.head_via = h.src[0] == 'USB'
                    self.flash('HEAD TRACKING', 'NOW OVER USB' if self.head_via else 'NOW OVER WI-FI', secs=2)
                elif not h.receiving() and self.head_said is None and time.perf_counter() - self.head_t0 > 8:
                    self.head_said = 'no'
                    self.flash('HEAD TRACKING: NOTHING ON UDP %d' % headtrack.PORT, 'PHONE APP TO %s' % self.head_ip(), secs=5)
                elif not h.receiving() and self.head_said == 'yes':
                    self.head_said = 'lost'
        finally:
            self.root.after(500, self.head_sync)
    def head_ip(self):
        import headtrack
        ips = headtrack.local_ips()
        return ips[0] if ips else 'THIS PC'
    def head_note(self):
        """Config's line under Head tracking: where the phone app sends to, and whether it does"""
        import headtrack
        h = self.head
        where = 'phone app to %s, port %d' % (self.head_ip(), headtrack.PORT)
        if h is None:
            return where
        if h.err:
            return 'UDP port %d is in use by another program' % headtrack.PORT
        if h.receiving():
            x, y, z = h.smooth() or h.pos                    # (z with the phone's tilt taken out: Phone tilt)
            return 'receiving %s: x %+.1f  y %+.1f  z %+.1f  (%.0f cm: shift x%.2f, reflections x%.2f)' % (
                'over USB' if h.src[0] == 'USB' else 'from ' + h.src[0], x, y, z, h.distance_cm(), h.distance_k(), h.refl_k())
        return where + ' - waiting'
    def head_centre(self):
        """the head's place now is the middle"""
        if self.head is not None:
            self.head.recentre()
    def flip(self, obj, what):
        if obj and hasattr(obj, what):
            setattr(obj, what, not getattr(obj, what)); self.show_look(what, obj)
        return 'break'
    def cycle(self, obj, what, n, on=None):
        if obj and hasattr(obj, what):
            setattr(obj, what, (getattr(obj, what) + 1) % n)
            if on: setattr(obj, on, True)
            self.show_look(what, obj)
        return 'break'
    # each menu's reset puts back only what that menu sets
    def reset_tube(self, e=None):
        """Tube > Reset tube settings to default (not the overlay's: those are in the Overlay menu)"""
        base = self.base_values()                       # (the profile's switches: what Config's marks compare with)
        for k, v in self.look_default.items():
            if not k.startswith(('art_', 'scr_', 'light_', 'glass_room', 'case_', 'head_')) and k not in ('phos_scale', 'half_rate', 'phos_full', 'line_half', 'line_gap'):
                setattr(self.ren, k, base.get(k, v))
        if self.ren and hasattr(self.ren, 'hist'):
            self.ren.hist = []
        if self.ren and hasattr(self.ren, 'line_gap'):
            self.core.set_gap(self.ren.line_gap)
        self.show_look('tube settings: the defaults')
    def reset_overlay(self):
        """Overlay > Reset overlay settings to default: on, chosen automatically, tint, room light, print,
        parallax, scratches (off, wear, glint); for this game no chosen overlay, for its overlay no position
        / size of its own (other games keep theirs)"""
        base = self.base_values()
        for k, v in self.look_default.items():
            if k.startswith(('art_', 'scr_')) and k != 'art_room':
                setattr(self.ren, k, base.get(k, v))
        self.art_auto = True
        self.art_for.pop(self.rom_name, None)
        self.art_adj_game.pop(self.rom_name, None)
        self.load_art()
        self.save_settings()
        self.show_look('overlay settings: the defaults')
    def reset_head(self):
        """the deck's Head tab: its reset - every head tracking setting at its default (on / off: as it was)"""
        for k, v in self.look_default.items():
            if k.startswith('head_') and k != 'head_on':
                setattr(self.ren, k, v)
        self.save_settings()
        self.show_look('head tracking settings: the defaults')
    def reset_case(self):
        """the deck's Case tab: its reset - on, the reflections and the wear at their defaults"""
        base = self.base_values()
        for k, v in self.look_default.items():
            if k.startswith('case_'):
                setattr(self.ren, k, base.get(k, v))
        self.save_settings()
        self.show_look('case settings: the defaults')
    def toggle_case(self, e=None):
        """C: the plastic case round the glass on / off (it only shows without an overlay)"""
        if not (self.ren and hasattr(self.ren, 'case_on')):
            return
        self.ren.case_on = not self.ren.case_on
        on_art = bool(getattr(self.ren, 'art_on', False) and getattr(self.ren, 'art', None))
        self.show_look('case %s' % ('ON' + (' (shows without an overlay)' if on_art else '') if self.ren.case_on else 'OFF'))
    def reset_light(self):
        """Light > Reset light settings to default: the room light, the glass, the ceiling light"""
        base = self.base_values()
        for k, v in self.look_default.items():
            if k.startswith('light_') or k in ('art_room', 'glass_room'):
                setattr(self.ren, k, base.get(k, v))
        self.save_settings()
        self.show_look('light settings: the defaults')
    def light_pad(self):
        """Light > Light position: a small window with a field and a dot - drag it to move the ceiling light
        (left / right; up / down between just visible at the top and its middle a quarter down); right click:
        the default, Esc or clicking elsewhere closes it"""
        r = self.ren
        if not r:
            return
        if getattr(self, 'slider_win', None):
            try: self.slider_win.destroy()
            except tk.TclError: pass
        g, bg, dim = deck.G, deck.PANEL, '#3d6b55'               # (styled as the Config window)
        t = tk.Toplevel(self.root, bg=bg, highlightthickness=1, highlightbackground=deck.EDGE2); self.slider_win = t
        t.withdraw()                                            # (shown once built, in its place)
        t.title('Light position'); t.transient(self.root); t.resizable(False, False)
        try: t.attributes('-toolwindow', True)
        except tk.TclError: pass
        t.after(30, lambda t=t: deck.no_close_button(t))       # (no close button: Esc / Enter / clicking elsewhere)
        head = tk.Label(t, fg=g, bg=bg, font=(MONO, 10, 'bold'), anchor='w'); head.pack(fill='x', padx=10, pady=(8, 0))
        W, Hh, M = 420, 180, 12
        cv = tk.Canvas(t, width=W + 2 * M, height=Hh + 2 * M, bg=bg, highlightthickness=0); cv.pack(padx=10, pady=4)
        cv.create_rectangle(M, M, M + W, M + Hh, outline=g, width=2)
        cv.create_text(M + 6, M + 4, text='top: just visible', anchor='nw', fill=dim, font=(MONO, 9))
        cv.create_text(M + 6, M + Hh - 4, text='bottom: a quarter down', anchor='sw', fill=dim, font=(MONO, 9))
        dot = cv.create_oval(0, 0, 0, 0, fill=g, outline=g)
        dx0, dy0 = self.look_default.get('light_x', 0.0), self.look_default.get('light_y', 0.273)
        def show():
            x, y = M + r.light_x * W, M + r.light_y * Hh
            cv.coords(dot, x - 8, y - 8, x + 8, y + 8)
            head.configure(text='Light position   left / right %d %%   height %d %%' % (round(r.light_x * 100), round(r.light_y * 100)))
        def move(e):
            r.light_x = round(max(0.0, min(1.0, (e.x - M) / float(W))), 3)
            r.light_y = round(max(0.0, min(1.0, (e.y - M) / float(Hh))), 3)
            show(); return 'break'
        def default(e=None):
            r.light_x, r.light_y = dx0, dy0; show(); return 'break'
        cv.bind('<Button-1>', move); cv.bind('<B1-Motion>', move); cv.bind(RCLICK, default); t.bind(RCLICK, default)
        tk.Label(t, fg=g, bg=bg, font=(MONO, 9), anchor='w', text='drag the dot   right click: default   Esc: close').pack(fill='x', padx=10, pady=(0, 8))
        def close(e=None):
            self.save_settings()
            try: t.destroy()
            except tk.TclError: pass
            self.slider_win = None
        t.bind('<Escape>', close); t.protocol('WM_DELETE_WINDOW', close)
        def lost(e=None):
            if not t.winfo_exists(): return
            f = t.focus_get()
            if f is None or not str(f).startswith(str(t)):
                close()
        t.bind('<FocusOut>', lambda e: t.after(150, lost))
        show(); t.update_idletasks()
        x, y = self.root.winfo_pointerxy()                      # (at the mouse, kept on the screen)
        x = min(max(0, x - t.winfo_reqwidth() // 2), t.winfo_screenwidth() - t.winfo_reqwidth())
        y = min(max(0, y - 20), t.winfo_screenheight() - t.winfo_reqheight() - 60)
        t.geometry('+%d+%d' % (x, y)); deck.reveal(t); t.focus_force(); cv.focus_set()
    def reset_sound(self):
        """Sound > Reset sound settings to default (not the volume knob: it is the power switch)"""
        for k, v in self.sound_default.items():
            if k != 'volume' and not k.startswith('jack_'):
                setattr(self.run.crt, k, v)
        self.save_settings()
        self.show_look('sound settings: the defaults')
    def reset_addons(self):
        """Add-ons > Reset add-on settings to default: UVMC2 games listed, the jack clean at 100 %, the 3D Imager's
        motor heard and its note shown, its centre view"""
        for k, v in self.sound_default.items():
            if k.startswith(('jack_', 'motor_')):
                setattr(self.run.crt, k, v)
        self.imager_note = True
        self.set_imager_eye('centre')
        self.show_um2 = True
        self.sd_dir = SD_DEFAULT
        self.px_dir = PX_DEFAULT
        self.usb_hid = True
        self.uvm2_mode = Core.uvm2_mode = 'exact'
        self.p2_auto = True; self.p2_games = {}
        again = self.cart_hw != 'auto' or getattr(self, 'speech_user', 'off') != 'off'
        self.cart_hw = 'auto'; self.speech_user = 'off'
        if again:                                       # (the hardware or port 2 changed: the cartridge in again)
            self.speech = self.port2_auto(self.args.rom)
            self.restart(self.args.rom)
        self.save_settings()
        self.show_look('add-on settings: the defaults')
    def reset_uvm2_cal(self):
        """Config > Ports > Reset UVMC2 calibration: the card's .conf/uvm2.cfg and config/uvm2.cfg (UVM2_CFG_FILES) back
        to the calibration that comes with the emulator (UVM2_CFG_DEFAULT) - for a file a calibration went wrong in. The
        old ones are kept beside them (uvm2.cfg.bak); a UVMC2 game in the slot starts again with it"""
        paths = [os.path.join(self.sd_dir, *f) for f in UVM2_CFG_FILES]
        mark = (os.path.join(self.sd_dir, *UVM2_CFG_MARK), (UVM2_CFG_VERSION + '\n').encode())   # (this version's: done)
        if not deck.dialog('question', 'Reset UVMC2 calibration',
                           'Put the UVMC2 calibration that comes with the emulator back on the SD card?' + chr(10) + chr(10) +
                           chr(10).join(paths) + chr(10) + chr(10) + 'The current files are kept as uvm2.cfg.bak.',
                           parent=self.root, yesno=True, buttons=('Reset', 'Cancel')):   # (Cancel, Esc and the
            #  window's x leave the card's files as they are)
            return
        for path in paths:
            try:
                if os.path.isfile(path):
                    shutil.copy2(path, path + '.bak')
            except OSError:
                pass
        if (self.args.rom or '').lower().endswith('.um2'):      # (the game has the card: written when it gives it back)
            self.card_writes = getattr(self, 'card_writes', []) + [(path, UVM2_CFG_DEFAULT) for path in paths] + [mark]
            self.restart(self.args.rom)
        else:
            for path, data in [(path, UVM2_CFG_DEFAULT) for path in paths] + [mark]:
                try:
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    with open(path, 'wb') as f:
                        f.write(data)
                except OSError as e:
                    return self.rom_error('%s:\n%s' % (path, e))
        self.show_look('UVMC2 calibration: as it comes with the emulator')
    def toggle_motor_snd(self):
        self.run.crt.motor_on = not self.run.crt.motor_on
        self.save_settings()
        self.show_look('3D Imager motor sound: ' + ('on' if self.run.crt.motor_on else 'off'))
    def set_imager_eye(self, k):
        """the 3D Imager's view: both eyes' pictures (in colour, as without the goggles), or one eye's only - no double image -,
        or the centre eye: one picture as from between the eyes (the core's vtest.c imager_centre moves the left eye's lines
        halfway to the right eye's: Tony, 2026-11-26 - for aiming in 3D Narrow Escape)"""
        self.imager_eye = k
        if self.ren is not None:
            self.ren.imager_eye = {'left': 1, 'right': 0, 'centre': 1}.get(k, -1)
        self.imager_centre_to_core()
        self.save_settings()
        self.show_look('3D Imager: ' + {'both': 'both eyes', 'left': 'the left eye only', 'right': 'the right eye only',
                                        'centre': 'the centre eye'}[k])
    def imager_centre_to_core(self):
        """the centre view on or off in the running core (live setting 30)"""
        core = getattr(self, 'core', None)
        if core is not None:
            try: core.set_analog(30, 1.0 if getattr(self, 'imager_eye', 'both') == 'centre' else 0.0)
            except Exception: pass   # noqa
    def toggle_imager_note(self):
        self.imager_note = not self.imager_note
        self.save_settings()
        self.show_look('3D Imager spin-up note: ' + ('on' if self.imager_note else 'off'))
    def set_jack(self, mode):
        self.run.crt.jack_mode = mode
        self.save_settings()
        self.show_look('UVMC2 headphone jack: ' + {'clean': 'clean, full range', 'speaker': 'through the Vectrex speaker', 'off': 'off'}[mode])
    def set_uvm2_mode(self, mode):
        """Config > Ports > UVMC2 emulation: Exact - the cartridge's chip as it is, cycle for cycle (the default; online
        play always); Fast - for slower PCs: games made with the uvmc2 SDK get their drawing list replayed by the
        emulator itself instead of through the chip's PIO and DMA, the rest (the game, its music, the controls) as
        before; Dev - Fast plus an ideal Vectrex beam (no drift, lag or offsets: clean lines), the fastest, for
        developing on weak PCs. A UVMC2 game in the slot starts again with it."""
        self.uvm2_mode = Core.uvm2_mode = mode
        self.save_settings()
        if (self.args.rom or '').lower().endswith('.um2'):
            self.restart(self.args.rom)
        self.show_look('UVMC2 emulation: ' + UVM2_MODES[mode])
        self.title()
    def toggle_um2 (self):
        self.show_um2 = not self.show_um2
        self.save_settings()
        if getattr(self, 'browser', None):
            self.browser_dir(self.browser['dir'])
        self.show_look('UVMC2 games in the ROM list: ' + ('shown' if self.show_um2 else 'hidden'))
    def open_sd_dir(self):
        open_folder(self.sd_dir)
    def open_px_dir(self):
        """Config > Cartridge, PiTrex: its SD card folder in the file manager"""
        os.makedirs(self.px_dir, exist_ok=True)
        open_folder(self.px_dir)
    def choose_sd_dir(self):
        """Add-ons > SD card folder: the folder a UVMC2 game sees as its SD card (from its next start on)"""
        from tkinter import filedialog
        d = filedialog.askdirectory(parent=self.root, title='The folder a UVMC2 game sees as its SD card',
                                    initialdir=self.sd_dir if os.path.isdir(self.sd_dir) else ROOT)
        if d:
            self.sd_dir = os.path.abspath(d)
            self.save_settings()
            self.show_look('UVMC2 SD card: ' + self.sd_dir + ' (from the next start of the game)')
    def choose_px_dir(self):
        """Add-ons > PiTrex SD card folder: the folder the PiTrex sees as its SD card (the files of a PiTrex
        baremetal SD card: pitrex.img, loader.pit, piZero1/..., the ini files)"""
        from tkinter import filedialog
        d = filedialog.askdirectory(parent=self.root, title='The folder the PiTrex sees as its SD card',
                                    initialdir=self.px_dir if os.path.isdir(self.px_dir) else ROOT)
        if d:
            self.px_dir = os.path.abspath(d)
            self.save_settings()
            self.show_look('PiTrex SD card: ' + self.px_dir + ' (from the next start)')
    def start_pitrex(self, e=None):
        """Add-ons > Start the PiTrex: as when a Vectrex with a PiTrex is switched on - its boot program
        (pitrex.img on its SD card) starts the loader, the menu of its programs"""
        boot = os.path.join(self.px_dir, 'pitrex.img')
        if not os.path.isfile(boot):
            from tkinter import messagebox
            deck.dialog('info', 'Vectrex_EMU', 'The PiTrex needs its SD card: put the files of a PiTrex baremetal SD card '
                                '(pitrex.img, loader.pit, the piZero1 folder, ...) in' + chr(10) + chr(10) + self.px_dir + chr(10) + chr(10) +
                                'or choose another folder in Vectrex > PiTrex > SD card folder.', parent=self.root)
            return 'break'
        self.restart(boot)
        return 'break'
    def open_pitrex(self, e=None):
        """Add-ons > Open PiTrex program: one program (.img / .pit) started on its own, without the loader"""
        from tkinter import filedialog
        start = os.path.join(self.px_dir, 'piZero1') if os.path.isdir(os.path.join(self.px_dir, 'piZero1')) else self.px_dir if os.path.isdir(self.px_dir) else ROOT
        fn = filedialog.askopenfilename(parent=self.root, title='Open a PiTrex program', initialdir=start,
                                        filetypes=[('PiTrex program', '*.img *.pit'), ('All files', '*.*')])
        if fn:
            self.restart(fn)
        return 'break'
    GAME_EXT = ('.bin', '.vec', '.gam', '.rom', '.v4e', '.um2', '.uvp', '.img', '.pit')
    def win_hooks(self):
        """Windows: the window takes files dropped on it (WM_DROPFILES), and its close button closes the emulator
        even while a menu or a message has the mouse (Tk would only beep). Both noted here and handled in tick."""
        if not IS_WIN or getattr(self, '_wndproc', None):
            return
        try:
            u, sh = ctypes.windll.user32, ctypes.windll.shell32
            hwnd = int(self.root.wm_frame(), 16)
            LRESULT = ctypes.c_ssize_t
            WNDPROC = ctypes.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
            u.CallWindowProcW.argtypes = [ctypes.c_void_p, W.HWND, W.UINT, W.WPARAM, W.LPARAM]; u.CallWindowProcW.restype = LRESULT
            u.SetWindowLongPtrW.argtypes = [W.HWND, ctypes.c_int, ctypes.c_void_p]; u.SetWindowLongPtrW.restype = ctypes.c_void_p
            sh.DragQueryFileW.argtypes = [ctypes.c_void_p, W.UINT, ctypes.c_wchar_p, W.UINT]; sh.DragQueryFileW.restype = W.UINT
            sh.DragFinish.argtypes = [ctypes.c_void_p]
            old = [None]
            def proc(h, msg, wp, lp):
                if msg == 0x0233:                               # WM_DROPFILES
                    files = []
                    for i in range(sh.DragQueryFileW(wp, 0xFFFFFFFF, None, 0)):
                        n = sh.DragQueryFileW(wp, i, None, 0)
                        buf = ctypes.create_unicode_buffer(n + 1); sh.DragQueryFileW(wp, i, buf, n + 1)
                        files.append(buf.value)
                    sh.DragFinish(wp)
                    self.win_q.append(('drop', files))
                    return 0
                if msg == 0x00A1 and wp == 20:                  # WM_NCLBUTTONDOWN on the close button (HTCLOSE)
                    self.win_q.append(('close', None))
                    return 0
                return u.CallWindowProcW(old[0], h, msg, wp, lp)
            self._wndproc = WNDPROC(proc)                       # (kept: the window calls it)
            old[0] = u.SetWindowLongPtrW(hwnd, -4, ctypes.cast(self._wndproc, ctypes.c_void_p))
            sh.DragAcceptFiles(hwnd, True)
        except Exception:                                       # noqa  (no drop, the usual close button)
            pass
    def win_events(self):
        q, self.win_q = self.win_q, []
        for what, arg in q:
            if what == 'close':
                self.quit_anyway(); return True
            if what == 'drop':
                self.drop_files(arg)
    def drop_files(self, files):
        """files dropped onto the window: the first game among them starts at once (it stays where it is - Recent
        games finds it again)"""
        games = [f for f in files if os.path.isfile(f) and os.path.splitext(f)[1].lower() in self.GAME_EXT]
        if not games:
            if files:
                self.show_look('Not a Vectrex game: ' + os.path.basename(files[0]))
            return
        if self.browser:
            self.close_browser()
        self.restart(games[0])
        try: self.focus()
        except Exception: pass                                  # noqa
    def quit_anyway(self):
        """the close button: whatever is open - a menu, a message - the emulator closes"""
        try:
            mb = getattr(self, 'menubar', None)
            if mb is not None and getattr(mb, 'open', None) is not None:
                mb.open.close_all()
        except Exception:                                       # noqa
            pass
        try:
            g = self.root.grab_current()
            if g is not None: g.grab_release()
        except Exception:                                       # noqa
            pass
        self.quit()
    def start_movies(self, e=None):
        """Vectrex > Vector movies: the UVMC2 Movie Player (in the roms folder, or anywhere below it); it plays the
        movies in the UVMC2's SD card folder, movies (and says where they go when there are none)"""
        top = os.path.join(ROOT, 'roms')
        found = None
        for dp, dn, fn in os.walk(top):
            dn[:] = [x for x in dn if x.lower() != 'overlays']
            for f in fn:
                if f.lower().endswith('.um2') and 'movie' in f.lower():
                    found = os.path.join(dp, f); break
            if found:
                break
        if not found:
            deck.dialog('info', 'Vectrex_EMU', 'The movie player (UVMC2 Movie Player.um2) is not in the roms folder:'
                        + chr(10) + chr(10) + top + chr(10) + chr(10) + 'It comes with the emulator - copy it back there from the download.',
                        parent=self.root)
            return 'break'
        self.restart(found)
        return 'break'
    def open_um2(self, e=None):
        """Add-ons > Open UVMC2 game: a .um2 file (native ARM for the cartridge's RP2350)"""
        from tkinter import filedialog
        start = os.path.dirname(os.path.abspath(self.args.rom)) if self.args.rom else os.path.join(ROOT, 'roms')
        fn = filedialog.askopenfilename(parent=self.root, title='Open an Ultimate Vectrex Multicart 2 game', initialdir=start,
                                        filetypes=[('UVMC2 game', '*.um2 *.uvp'), ('All files', '*.*')])
        if fn:
            self.restart(fn)
        return 'break'
    def reset_display(self):
        """Display > Reset display settings to default: the start size (no real size, the monitor size as
        it reports it), not turned, the OSD, the knob and the cartridge on, the monitor's full rate with smooth
        motion on (full screen stays as it is; its picture as big as in the window)"""
        self.monitor_inch = 0.0; self.real_on = False
        if self.rot:
            self.set_rotation(0)
        for on, flip in ((self.fps_on, self.toggle_fps), (self.knob_on, self.toggle_knob), (self.cart_on, self.toggle_cart)):
            if not on:
                flip()
        self.osd_meters = True
        if not self.smooth:
            self.toggle_smooth()
        self.run_ahead = False                          # (Run-ahead: off, its default)
        if self.ren:                                    # (the weak-graphics switches: the profile's)
            base = self.base_values()
            for k in ('phos_scale', 'half_rate', 'phos_full', 'line_half'):
                if k in base:
                    setattr(self.ren, k, base[k])
        self.vrr = False; self.rate = 'max'; self.apply_rate()
        if self.full:
            self.full_scale = self.win_fit(); self.apply_scale()
        else:
            self.full_scale = None
            self.zoom_step(None)
        self.save_settings()
        self.show_look('display settings: the defaults')
    def reset_vectrex(self):
        """Vectrex > Reset Vectrex settings to default: cartridge hardware Auto, port 2 the joystick, start
        switched off, with the intro (the Vectrex is switched off and on if the hardware changes; the
        controls keep theirs - the Controls window has its own reset; the volume knob stays)"""
        again = self.cart_hw != 'auto' or self.speech != 'off'
        self.cart_hw = 'auto'; self.speech = self.speech_user = 'off'; self.p2_games = {}
        self.start_on = False; self.skip_boot = False; self.pad_shortcuts = True; self.p2_auto = True
        self.save_settings()
        if again:
            self.restart(self.args.rom)
        self.show_look('Vectrex settings: the defaults')
    def save_settings(self):
        if self.veclink_b():                                    # (Vectrex B: A's settings are the user's - not overwritten)
            return
        try:
            d = json.load(open(self.settings_f))
        except Exception:           # noqa
            d = {}
        if not self.full:
            d['geometry'] = (getattr(self, 'vl_saved', None) or (0, self.root.geometry()))[1]   # (VecLink side by side: the window from before)
        if not self.args.demo:
            d['last_rom'] = self.args.rom or None               # (the cartridge in the slot: none = Mine Storm)
        d['recent'] = list(getattr(self, 'recent', []))
        d['fps_counter'] = getattr(self, 'fps_on', True)
        d['on_top'] = bool(getattr(self, 'on_top', False))
        d['quality_base'] = getattr(self, 'quality_base', 'ultra')
        d['quality_opt'] = dict(getattr(self, 'quality_opt', {}))
        d['osd_meters'] = getattr(self, 'osd_meters', True)
        d['net_server'] = getattr(self, 'net_server_s', '')
        d['gamer_name'] = getattr(self, 'gamer', '')
        d['report_email'] = getattr(self, 'report_email', '')
        d['gamer_ok'] = getattr(self, 'gamer_ok', False)
        d['player_key'] = getattr(self, 'player_key', '')
        d['net_osd'] = getattr(self, 'net_osd', True)
        d['update_check'] = getattr(self, 'update_check', True)
        d['chat_sound'] = getattr(self, 'chat_sound', True)
        d['update_skip'] = getattr(self, 'update_skip', '')
        d['slow_skip'] = getattr(self, 'slow_skip', False)
        d['gsync'] = getattr(self, 'vrr', False)
        d['screen_rate'] = getattr(self, 'rate', '60')
        d.update(getattr(self, 'rec_opts', {}))                # (Record: rec_dir, rec_quality, ...)
        own = hasattr(self, 'per_game') and self.rom_name in self.per_game   # (a game's own settings: its changes kept
        g = getattr(self, 'game_global', None) if own else None              #  for it, as the everyday ones are - the
        if own and self.ren and getattr(self, 'game_loaded', None) == self.rom_name:   #  owner, 2026-10-29: lost at a
            self.per_game[self.rom_name] = self.game_now()                  #  restart before; only once its own are in)
        d['controls'] = g['controls'] if g else self.inp.save()
        if hasattr(self, 'per_game'):
            d['per_game'] = self.per_game
        d['cart_hw'] = getattr(self, 'cart_hw', 'auto')
        d['speech'] = getattr(self, 'speech_user', getattr(self, 'speech', 'off'))
        d['p2_games'] = dict(getattr(self, 'p2_games', {}))
        d['show_um2'] = getattr(self, 'show_um2', True)
        d['uvm2_sd_dir'] = getattr(self, 'sd_dir', None)
        d['pitrex_sd_dir'] = getattr(self, 'px_dir', None)
        if hasattr(self, 'art_for'):
            if self.art_path and self.ren and getattr(self, 'art_adj_ready', False):   # (the overlay's position and
                cur = self.art_adj_now()                        #  size: kept for this game by itself - the owner,
                if cur == [round(float(v), 4) for v in self.art_adj_all]:   #  2026-10-29; the same as the global
                    self.art_adj_game.pop(self.rom_name, None)  #  default: nothing of its own)
                else:
                    self.art_adj_game[self.rom_name] = cur
            d['art_auto'] = self.art_auto; d['overlay_for'] = self.art_for; d['overlay_adjust2'] = self.art_adj
            d['overlay_adjust_all'] = self.art_adj_all; d['overlay_adjust_game'] = self.art_adj_game
            d['rotate'] = self.rot
            d['monitor_inch'] = self.monitor_inch
            if self.ren and hasattr(self.ren, 'scr_seed'):
                d['scratch_seed'] = self.ren.scr_seed
            d['real_size'] = self.real_on
        d['start_on'] = getattr(self, 'start_on', False)
        d['pad_shortcuts'] = getattr(self, 'pad_shortcuts', True)
        d['mouse_stick'] = getattr(self, 'mouse_stick', False)
        d['gun_style'] = getattr(self, 'gun_style', 'steer')
        d['gun_profiles'] = getattr(self, 'gun_profiles', {})
        d['usb_hid'] = getattr(self, 'usb_hid', True)
        d['uvm2_mode'] = getattr(self, 'uvm2_mode', 'exact')
        d['imager_note'] = getattr(self, 'imager_note', True)
        d['imager_view'] = getattr(self, 'imager_eye', 'centre')
        d['smooth_motion'] = getattr(self, 'smooth', False)
        d['quality'] = self.current_profile() if self.ren else 'ultra'
        d['hdr'] = getattr(self, 'hdr_mode', 'auto'); d['hdr_frac'] = getattr(self, 'hdr_frac', 1.0)
        d['palette'] = PALETTE_SET
        d['lib_on'] = bool(getattr(self, 'lib_on', True))
        if getattr(self, 'lib', None) is not None:
            self.lib.save(d)
        else:
            d.update(getattr(self, 'lib_keep', {}))
        d['settings_epoch'] = SETTINGS_EPOCH
        if getattr(self, 'setup_done', False): d['setup_done'] = True
        if hasattr(self, 'unit'):
            d['unit'] = {k: v for k, v in self.unit.items() if k != 'gap'}; d['unit_name'] = self.unit_name
            d['unit_fix'] = getattr(self, 'unit_fix', 3)
        d['ultra_rate'] = getattr(self, 'ultra_rate', None)
        d['skip_boot'] = getattr(self, 'skip_boot', False)
        d['run_ahead'] = getattr(self, 'run_ahead', False)
        d['p2_auto'] = getattr(self, 'p2_auto', True)
        d['knob'] = getattr(self, 'knob_on', True)
        d['cart'] = getattr(self, 'cart_on', True)
        if getattr(self, 'deck_pos', None):
            d['deck_pos'] = list(self.deck_pos)
        if getattr(self, 'ctl_pos', None):
            d['ctl_pos'] = list(self.ctl_pos)
        if getattr(self, 'help_geo', None):
            d['help_geo'] = self.help_geo
        if getattr(self, 'win_pos', None):
            d['win_pos'] = {k: list(v) for k, v in self.win_pos.items()}
        if getattr(self, 'deck_strip', None):
            d['deck_strip'] = self.deck_strip
        if getattr(self, 'deck_focus', None):
            d['deck_focus'] = dict(self.deck_focus)
        if getattr(self, 'browse_last', None):
            d['browse_last'] = list(self.browse_last)
        if getattr(self, 'full_scale', None):
            d['full_scale'] = round(self.full_scale, 4)
        if self.look_keys:
            d['display'] = dict(g['look']) if g else {k: getattr(self.ren, k) for k in self.look_keys}
        d.setdefault('display', {}).update({k: getattr(self.run.crt, k) for k in self.sound_keys})
        d['defaults'] = {'display': dict(getattr(self, 'look_default', {}), **getattr(self, 'sound_default', {})),
                         'unit': dict(UNIT_PRESETS['owner'])}   # (this version's defaults: new_defaults, at the next one)
        try:
            json.dump(d, open(self.settings_f, 'w'))
        except OSError:
            pass
    def toggle_full(self, e=None):
        shown = []                                              # (the open windows - Config, Online, Help ...: Windows
        for w in self.root.winfo_children():                    #  hides them with the main window's full-screen switch)
            try:
                if (isinstance(w, tk.Toplevel) and w.state() == 'normal' and not w.overrideredirect()
                        and w.winfo_x() > -10000):              # (not the parked cover, menus or tips)
                    shown.append(w)
            except tk.TclError:
                pass
        if not self.full:                                       # the picture height in the window, now
            self.win_pic_h = (ALG_MAX_Y * self.ren.map[0] / self.px() if self.ren and hasattr(self.ren, 'map') else
                              min(self.screen.winfo_height(), self.screen.winfo_width() / vecrender.VIEW_AW))
        self.full = not self.full
        if DARK_MENU:                                           # (full screen: the menu bar only when wanted, over the
            self.full_menu(False)                               #  picture - full_menu)
            if self.full:
                self.menubar.pack_forget(); self.menu_line.pack_forget()
            else:
                self.menubar.pack(side='top', fill='x', before=self.screen)
                self.menu_line.pack(side='top', fill='x', before=self.screen)
        else:
            self.root.config(menu='' if self.full else self.menubar)
        self.root.attributes('-fullscreen', self.full)
        self.show_bar()
        if self.full and not self.full_scale:                   # first time: as big as it was in the window
            self.full_scale = self.win_fit()
        self.root.update_idletasks()
        if self.real_on:                                        # (Real size: the same size in full screen and back)
            self.real_size(quiet=True)
        self.apply_scale()
        self.pointer_moved()
        self.full_share()
        for ms in (150, 600):                                   # (they are shown again: above the full-screen picture, on
            for w in shown:                                     #  its screen - or ordinary windows again; twice: once
                self.root.after(ms, lambda w=w: deck.over_full(w, self))   # Windows has settled the main window)

    def full_share(self):
        """full screen: while a window (Config, Online, a menu ...) is open the picture stops 1 pixel short of the
        screen's bottom edge (black - not seen). A picture covering the whole monitor is shown by the graphics driver
        directly, past Windows' compositor ("independent flip"): a window opened over it later is drawn but never
        reaches the monitor (the owner, 2026-10-27: F11, then Tab - no Config). With no window open the picture has
        the whole screen again (G-Sync, the shortest delay)"""
        want = 0
        if self.full:
            for w in self.root.winfo_children():
                try:
                    if (isinstance(w, tk.Toplevel) and w.state() == 'normal' and w.winfo_x() > -10000
                            and w.winfo_width() > 1):
                        want = 1; break
                except tk.TclError:
                    pass
        if want != getattr(self, 'full_gap', 0):
            self.full_gap = want
            try:
                self.screen.pack_configure(pady=(0, want))
            except tk.TclError:
                pass
        if getattr(self, 'full_share_job', None):              # (one check running at a time)
            try: self.root.after_cancel(self.full_share_job)
            except tk.TclError: pass
        self.full_share_job = self.root.after(200, self.full_share) if self.full else None

    def pen_cursor(self):
        """the mouse pointer while the light pen is in port 2: the pen of its pictogram (vecrender LPEN_ICON), small,
        green with a dark edge, its tip the hot spot - a Windows .cur drawn once into the cache folder at the screen's
        scaling; elsewhere (or if that fails) Tk's own pencil"""
        if getattr(self, 'pen_cur', None):
            return self.pen_cur
        self.pen_cur = 'pencil'
        if not IS_WIN:
            return self.pen_cur
        try:
            from PIL import Image, ImageDraw
            n = max(32, min(96, int(round(32 * self.root.winfo_fpixels('1i') / 96.0))))   # (the pointer's size)
            ss = 4; N = n * ss
            img = Image.new('RGBA', (N, N), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
            k = N / 104.0                                   # (the icon's 0..100 square, its tip near the corner)
            pts = lambda pl: [(x * k, (102 - y) * k) for x, y in pl]   # (turned up: the tip top left, the wire bottom right)
            for col, wid in (((5, 8, 10, 255), 3.2), ((102, 170, 136, 255), 1.3)):   # (the dark edge, then the green)
                for pl in vecrender.LPEN_ICON:
                    d.line(pts(pl), fill=col, width=max(1, int(round(wid * ss * n / 32.0))), joint='curve')
            img = img.resize((n, n), Image.LANCZOS)
            hx, hy = int(round(12 * k / ss)), int(round((102 - 88) * k / ss))   # (the hot spot: the pen's tip)
            px = img.tobytes('raw', 'BGRA')
            rows = [px[(n - 1 - y) * n * 4:(n - y) * n * 4] for y in range(n)]          # (bottom-up)
            mask_row = ((n + 31) // 32) * 4
            dib = struct.pack('<IiiHHIIiiII', 40, n, 2 * n, 1, 32, 0, n * n * 4 + mask_row * n, 0, 0, 0, 0)
            body = dib + b''.join(rows) + bytes(mask_row * n)
            head = struct.pack('<HHH', 0, 2, 1) + struct.pack('<BBBBHHII', n % 256, n % 256, 0, 0, hx, hy, len(body), 22)
            os.makedirs(CACHE_DIR, exist_ok=True)
            fn = os.path.join(CACHE_DIR, 'light_pen.cur')
            with open(fn, 'wb') as f:
                f.write(head + body)
            spec = '{@%s}' % fn.replace('\\', '/')
            self.root.configure(cursor=spec)                # (Tk can read it: else the pencil)
            self.pen_cur = spec
        except Exception:   # noqa
            self.pen_cur = 'pencil'
        return self.pen_cur
    def set_cursor(self, c):
        """the pointer over the window - set only when it changes (a configure() makes Tk redraw the frame)"""
        if getattr(self, 'cursor_now', '') != c:
            self.cursor_now = c
            for w in (self.root, self.screen):
                w.configure(cursor=c)

    def gun_mode(self):
        """the lightgun's mode for the core (gun.c): 0 off, 1 steer, 2 place - never online"""
        if not self.gun_on or getattr(self, 'net_game', None) or getattr(self, 'net_pending', None):
            return 0
        return 2 if self.gun_style == 'place' else 1
    def gun_send(self):
        """the lightgun to the Runner: the mode and where the pointer is (the lines' units, as the light pen's)"""
        mode = self.gun_mode()
        xy = getattr(self, 'gun_xy', None)
        self.run.gun = (float(mode), xy[0], xy[1], self.gun_profile()) if mode and xy else None
    GUN_BUILTIN = ((b'starwars.zip', 'Star Wars', (16560.0, 23640.0, 141.0, 142.0, 145.0, 142.5, 16.5, 2.0)),)   # (measured 2026-11-29,
                                                                #  the stick's whole range shown first - gun.c; its dead zone: 16 steps; speed-up 2)
    def gun_game(self):
        """the running game's key for its calibration (the file's md5) and its built-in profile ((name, values) or None) -
        a UVMC2 game by the arcade ROM its .um2 loads"""
        rom = getattr(self.args, 'rom', None) or ''
        if getattr(self, 'gun_game_rom', None) != rom:
            key, bi = None, None
            if rom and os.path.isfile(rom):
                try:
                    with open(rom, 'rb') as f: data = f.read()
                except OSError:
                    data = b''
                import hashlib
                key = hashlib.md5(data).hexdigest() if data else None
                if rom.lower().endswith('.um2'):
                    bi = next(((n, v) for tag, n, v in self.GUN_BUILTIN if tag in data), None)
            self.gun_game_rom, self.gun_game_info = rom, (key, bi)
        return self.gun_game_info
    def gun_profile(self):
        """a position game's lightgun (gun.c 34-40): the calibration window's values, this game's saved ones, the built-in
        ones - or None (the sight follows the stick's speed: Star Hawk, gun.c's own table)"""
        if getattr(self, 'gun_cal', None) is not None:
            return tuple(self.gun_cal)
        key, bi = self.gun_game()
        v = self.gun_profiles.get(key) if key else None
        return tuple(float(x) for x in v) if v else (bi[1] if bi else None)   # (7th: the dead zone, 8th: the speed-up)
    def gun_cal_pick(self, e):
        """Lightgun calibration: a click on the picture while a step waits - where the sight is"""
        cw = getattr(self, 'gun_cal_wait', None)
        if not cw:
            return False
        pl, pt, pr, pb = self.pic_rect()
        if not (pl <= e.x <= pr and pt <= e.y <= pb):
            return False
        x, y = self.ren.window_to_vectrex(e.x, e.y)
        if getattr(self.core, 'picture', None) is not None:
            x, y = picture_undo(self.core.picture, x, y)
        cw(x, y)
        return True
    def gun_cal_window(self):
        """Controls > Lightgun calibration: for a game whose sight sits where the stick is (Star Wars, Empire) - where
        the sight is with the stick centred and how far a stick step moves it each way. Calibrate holds the stick still
        five times (centre, left, right, up, down) and the player clicks on the sight; the sliders fine-tune; kept per game"""
        if getattr(self, 'gcal_win', None):
            try: self.gcal_win.lift(); return
            except tk.TclError: pass
        if getattr(self, 'net_game', None) or getattr(self, 'net_pending', None):
            self.flash('LIGHTGUN', 'NOT IN ONLINE PLAY'); return
        key, bi = self.gun_game()
        if not key:
            self.flash('LIGHTGUN CALIBRATION', 'START A GAME FIRST'); return
        g, bg, f9 = deck.G, deck.PANEL, (MONO, 9)
        t = tk.Toplevel(self.root, bg=bg, highlightthickness=1, highlightbackground=deck.EDGE2); self.gcal_win = t
        t.withdraw(); t.title('Lightgun calibration'); t.transient(self.root); t.resizable(False, False)
        name = os.path.splitext(os.path.basename(self.args.rom))[0]
        tk.Label(t, text='Lightgun calibration   ' + name, fg=g, bg=bg, font=(MONO, 10, 'bold'), anchor='w').pack(fill='x', padx=10, pady=(8, 0))
        tk.Label(t, text="For games whose sight sits where the stick is (Star Wars). Calibrate: the stick is held still\n"
                         "five times - click on the middle of the sight each time.",
                 fg=deck.DIM, bg=bg, font=f9, anchor='w', justify='left').pack(fill='x', padx=10, pady=(2, 4))
        status = tk.Label(t, fg=deck.DIM, bg=bg, font=f9, anchor='w'); status.pack(fill='x', padx=10)
        step = tk.Label(t, text='', fg=g, bg=bg, font=(MONO, 10, 'bold'), anchor='w'); step.pack(fill='x', padx=10, pady=(2, 4))
        DEF = (16500.0, 20500.0, 150.0, 150.0, 150.0, 150.0, 0.0, 1.0)
        def shown():                                            # (what the sliders show: the live values, else the profile)
            return list(self.gun_cal if self.gun_cal is not None else (self.gun_profile() or DEF))
        def from_where():
            if self.gun_cal is not None: return 'changed - not saved yet'
            if key in self.gun_profiles: return 'saved for this game'
            if bi: return 'built in: ' + bi[0]
            return 'not set: the lightgun works as without it (Star Hawk aims by itself)'
        self.gun_cal = None
        if not self.gun_on:                                     # (the lightgun in: the sight follows the pointer as it is set)
            self.toggle_gun()
        rows = tk.Frame(t, bg=bg); rows.pack(anchor='w', padx=10, pady=2)
        busy, scs = [False], []
        fmt = lambda i, v: '%.1f' % v if i >= 6 else '%d' % round(v)
        def moved(i, lab, res):
            def f(p):
                if busy[0] or abs(float(p) - shown()[i]) < res: return   # (Tk's late echo of sync's set: no change)
                if self.gun_cal is None: self.gun_cal = shown()
                self.gun_cal[i] = float(p); lab.configure(text=fmt(i, float(p)))
                status.configure(text=from_where()); self.gun_send()
            return f
        for r, (lbl, i, lo, hi, res) in enumerate((('Centre X', 0, 0, 33000, 10), ('Centre Y', 1, 0, 41000, 10),
                                                    ('Left', 2, 20, 600, 1), ('Right', 3, 20, 600, 1),
                                                    ('Up', 4, 20, 600, 1), ('Down', 5, 20, 600, 1), ('Dead zone', 6, 0, 40, 0.5),
                                                    ('Speed-up', 7, 1, 3, 0.1))):
            if r in (2, 6, 7):
                tk.Label(rows, text='how far one stick step moves the sight:' if r == 2 else
                         "the game's own dead zone (stick steps the sight ignores):" if r == 6 else
                         "a sight the game glides there: pushed on (1: off, 2: Star Wars):", fg=deck.DIM, bg=bg, font=f9,
                         anchor='w').grid(row=r * 2 - 1, column=0, columnspan=3, sticky='w', pady=(6, 0))
            tk.Label(rows, text=lbl, fg=g, bg=bg, font=f9, width=9, anchor='w').grid(row=r * 2, column=0, sticky='w')
            lab = tk.Label(rows, fg=g, bg=bg, font=f9, width=6, anchor='e')
            sc = tk.Scale(rows, from_=lo, to=hi, resolution=res, orient='horizontal', length=320, showvalue=0, bg=g, fg=g,
                          troughcolor='#123', highlightthickness=0, activebackground='#8cb', sliderrelief='flat', bd=0,
                          width=14, sliderlength=20, command=moved(i, lab, res))
            sc.grid(row=r * 2, column=1, pady=2); lab.grid(row=r * 2, column=2, sticky='e')
            scs.append((sc, lab))
        def sync():
            busy[0] = True
            for i, (sc, lab) in enumerate(scs):
                v = shown()[i]; sc.set(v); lab.configure(text=fmt(i, v))
            busy[0] = False; status.configure(text=from_where())
        STEPS = (('stick centred', 0, 0), ('stick left', -48, 0), ('stick right', 48, 0), ('stick up', 0, 48), ('stick down', 0, -48))
        cal = dict(n=None, pts=[])
        def show_step():                                        # (the game glides its sight over (Star Wars: some 0.8 s) -
            s_ = STEPS[cal['n']]                                #  clicks before it is there are not taken)
            self.run.cal_stick = (s_[1], s_[2])
            cal['at'] = time.perf_counter() + 1.5
            step.configure(text='%d / 5   %s: wait...' % (cal['n'] + 1, s_[0]))
            n = cal['n']
            t.after(1500, lambda: cal['n'] == n and step.winfo_exists() and
                    step.configure(text='%d / 5   %s: click on the sight   (Esc: stop)' % (n + 1, s_[0])))
        def picked(x, y):
            if time.perf_counter() < cal.get('at', 0):
                return
            cal['pts'].append((x, y)); cal['n'] += 1
            if cal['n'] < len(STEPS):
                return show_step()
            stop()
            (cx, cy), l, r_, u, d = cal['pts']
            v = [cx, cy, (cx - l[0]) / 48.0, (r_[0] - cx) / 48.0, (cy - u[1]) / 48.0, (d[1] - cy) / 48.0]
            if min(v[2:]) < 5:
                step.configure(text='the sight did not follow the stick - not a game for this'); return
            self.gun_cal = [round(x_, 1) for x_ in v[:2]] + [round(max(20.0, min(600.0, x_)), 1) for x_ in v[2:]] + shown()[6:8]
            sync(); self.gun_send()
            step.configure(text='done - try it with the mouse, then save')
        def calibrate():
            if not self.run.power:
                step.configure(text='switch the Vectrex on first'); return
            cal['n'], cal['pts'] = 0, []
            self.gun_cal_wait = picked
            self.run.cal_stick = (127, 127)                     # (first the stick's whole range: a game that learns it -
            t.after(150, lambda: cal['n'] == 0 and setattr(self.run, 'cal_stick', (-127, -127)))   #  Star Wars - is
            t.after(300, lambda: cal['n'] == 0 and show_step()) #  measured as it plays)
            cal['at'] = time.perf_counter() + 9
        def stop():
            cal['n'] = None; self.gun_cal_wait = None; self.run.cal_stick = None
        def save():
            self.gun_profiles[key] = list(shown()); self.gun_cal = None
            self.save_settings(); sync(); self.gun_send()
            step.configure(text='saved for this game')
        def reset():
            stop(); self.gun_profiles.pop(key, None); self.gun_cal = None
            self.save_settings(); sync(); self.gun_send()
            step.configure(text='back to ' + ('the built-in values' if bi else 'no calibration'))
        def close(e=None):
            stop(); self.gun_cal = None; self.gun_send()
            self.gcal_win = None
            try: t.destroy()
            except tk.TclError: pass
            return 'break'
        def esc(e=None):
            if cal['n'] is not None:
                stop(); step.configure(text='stopped'); return 'break'
            return close()
        bf = tk.Frame(t, bg=bg); bf.pack(fill='x', padx=10, pady=(6, 10))
        deck._button(bf, 'Calibrate', calibrate, self, on=True).pack(side='left')
        deck._button(bf, 'Save for this game', save, self).pack(side='left', padx=(8, 0))
        deck._button(bf, 'Reset', reset, self).pack(side='left', padx=(8, 0))
        deck._button(bf, 'Close', close, self).pack(side='right')
        t.bind('<Escape>', esc); t.protocol('WM_DELETE_WINDOW', close)
        sync()
        deck.place(t, 'gun_cal', self)
    def toggle_gun(self):
        """G: the lightgun on / off - the mouse aims the game's own sight (Tony via the owner, 2026-11-29)"""
        if getattr(self, 'net_game', None) or getattr(self, 'net_pending', None):
            self.gun_on = False; self.gun_send()
            self.flash('LIGHTGUN', 'NOT IN ONLINE PLAY')
            return
        self.gun_on = not self.gun_on
        self.mouse_btn = 0; self.inp.mouse = None
        self.gun_send()
        self.flash(*(('LIGHTGUN: %s' % self.gun_style.upper(), 'G: THE STICK AGAIN') if self.gun_on else ('STICK', 'G: THE LIGHTGUN')))
        self.pointer_moved()
    def set_gun_style(self, k):
        self.gun_style = k
        self.save_settings()
        self.gun_send()
        if self.gun_on:
            self.flash('LIGHTGUN: %s' % k.upper(), 'G: THE STICK AGAIN')
    def toggle_mouse_stick(self):
        """Vectrex > Mouse / touchpad steers player 1: the pointer's place on the picture is the stick (from the
        middle; a third of the picture's width away = all the way), left button = button 4, right = button 1"""
        self.mouse_stick = not self.mouse_stick
        self.mouse_btn = 0; self.inp.mouse = None
        self.save_settings()
        self.show_look('mouse / touchpad: ' + ('steers player 1 (left button: 4, right: 1)' if self.mouse_stick else 'off'))
    def usb_cart(self):
        """a cartridge with a USB port in the slot: a UVMC2 game or a PiTrex program"""
        return (self.args.rom or '').lower().endswith(('.um2', '.img', '.pit'))
    def usb_live(self):
        """the PC's mouse / keyboard go to the cartridge's USB port now (a UVMC2, a PiTrex; not in an online game)"""
        return (self.usb_hid and self.run.power and not self.browser and not self.run.paused and self.usb_cart()
                and not getattr(self, 'net_game', None))
    def card_dir(self, rom):
        """the SD card folder of a UVMC2 game / PiTrex program (None for other cartridges)"""
        r = (rom or '').lower()
        return self.sd_dir if r.endswith('.um2') else self.px_dir if r.endswith(('.img', '.pit')) else None
    # Tk key names -> USB HID usages (the base key: shifted symbols map to their key)
    HID_KEYS = dict(Return=0x28, KP_Enter=0x58, Escape=0x29, BackSpace=0x2A, Tab=0x2B, space=0x2C, minus=0x2D, underscore=0x2D,
                    equal=0x2E, plus=0x2E, bracketleft=0x2F, braceleft=0x2F, bracketright=0x30, braceright=0x30, backslash=0x31,
                    bar=0x31, semicolon=0x33, colon=0x33, apostrophe=0x34, quotedbl=0x34, grave=0x35, asciitilde=0x35,
                    comma=0x36, less=0x36, period=0x37, greater=0x37, slash=0x38, question=0x38, Caps_Lock=0x39,
                    Insert=0x49, Home=0x4A, Prior=0x4B, Delete=0x4C, End=0x4D, Next=0x4E, Right=0x4F, Left=0x50, Down=0x51, Up=0x52,
                    exclam=0x1E, at=0x1F, numbersign=0x20, dollar=0x21, percent=0x22, asciicircum=0x23, ampersand=0x24,
                    asterisk=0x25, parenleft=0x26, parenright=0x27)
    HID_MODS = dict(Control_L=1, Shift_L=2, Alt_L=4, Super_L=8, Win_L=8, Control_R=16, Shift_R=32, Alt_R=64, Super_R=128, Win_R=128)
    def hid_usage(self, ks):
        if len(ks) == 1 and ks.isalpha():
            return 0x04 + ord(ks.lower()) - ord('a')
        if len(ks) == 1 and ks.isdigit():
            return 0x27 if ks == '0' else 0x1E + int(ks) - 1
        if re.match(r'F([1-9]|1[0-2])$', ks):
            return 0x3A + int(ks[1:]) - 1
        return self.HID_KEYS.get(ks, 0)
    def toggle_usb_typing(self, e=None):
        """Ctrl+K (a UVMC2 game, a PiTrex program): the keyboard types on the cartridge's USB keyboard - the
        emulator's own keys and the controller keys rest until Ctrl+K again"""
        if not self.usb_typing and not (self.usb_hid and self.usb_cart()):
            self.show_look('Ctrl+K: only for a UVMC2 game or a PiTrex program (Ports tab: the USB keyboard and mouse)')
            return 'break'
        self.usb_typing = not self.usb_typing
        for w in (self.root, self.screen):
            tags = [x for x in w.bindtags() if x != 'usbtype']
            w.bindtags(tuple((['usbtype'] if self.usb_typing else []) + tags))
        self.inp.kbd_off = self.usb_typing
        self.usb_down = []; self.usb_mods = 0
        if not self.usb_typing:
            self.core.usb_key_report(0, [])
        what = 'the PiTrex' if (self.args.rom or '').lower().endswith(('.img', '.pit')) else 'the UVMC2'
        self.show_look('USB keyboard: ' + ('typing on %s (Ctrl+K: back to the controller keys)' % what if self.usb_typing else 'off'))
        return 'break'
    def toggle_usb_hid(self):
        """the control deck: a UVMC2 game or a PiTrex program gets the PC's mouse and keyboard as its USB devices
        (plugged in at the start: the cartridge in the slot starts again)"""
        self.usb_hid = not self.usb_hid
        self.save_settings()
        if self.usb_cart():
            self.restart(self.args.rom)
        self.show_look('USB keyboard and mouse (UVMC2, PiTrex): ' + ('plugged in' if self.usb_hid else 'unplugged'))
    def usb_typing_off(self):
        if getattr(self, 'usb_typing', False):
            self.toggle_usb_typing()
    def usb_key(self, e, down):
        """a key while typing on the UVMC2's USB keyboard: its report (modifiers and the last 3 keys held);
        Ctrl+K, F11 and Tab stay the emulator's"""
        ks = e.keysym
        if ks in ('F11',) or (ks.lower() == 'k' and e.state & 4):
            return None
        mod = self.HID_MODS.get(ks, 0)
        if mod:
            self.usb_mods = (self.usb_mods | mod) if down else (self.usb_mods & ~mod)
        else:
            u = self.hid_usage(ks)
            if not u:
                return 'break'
            if down and u not in self.usb_down:
                self.usb_down.append(u)
            elif not down and u in self.usb_down:
                self.usb_down.remove(u)
        if self.usb_live():
            self.core.usb_key_report(self.usb_mods, self.usb_down[-3:])
        return 'break'
    # Smooth motion (the control deck's Display tab): on a screen that is not 50 Hz (most are 60 Hz, without
    # G-Sync / FreeSync) every refresh gets a picture of its own - the vectors where they are between the two game
    # frames around that moment (one game frame later: ~20 ms more delay). The game runs at its own speed. Where
    # two frames do not match line for line (other lines, objects appearing), the earlier one is shown as is.
    SMOOTH_EXW = 96                                     # (Smooth motion: a line that moves on by this or more a frame starts its
                                                        #  afterglow as soon as the gliding line is that far past its place - the core's SM_EXW)
    SMOOTH_MATCH = 2500                                 # (a line moved by more: not the same line - 7 % of the screen)
    # (a stroke glides only when its partner in the next frame is certain: found by place - each the other's nearest of the
    #  strokes alike - and moved SM_NEAR at most, or no other stroke alike lies within SM_OTHER[0] x its move + SM_OTHER[1]
    #  of either, in the other frame or in its own. Identical shapes in a formation, a row of them left out of a frame -
    #  Vectrexians' aliens: paired with the same alien a row away they were drawn between the rows (the owner's recording,
    #  2026-11-23) - sm_align; handed to the C version, vxs_frame)
    SM_NEAR = 400
    SM_OTHER = (2.0, 300.0)
    def smooth_on(self):
        return getattr(self, 'smooth', False) and not self.vrr and bool(self.ren) and hasattr(self.ren, 'present')
    def sm_moment(self, now):
        """Smooth motion on a fixed refresh (vsync): the moment of this refresh's picture - the refresh it goes out with
        (the one after the last, vbl - as tick_timed counts them; the next one when the tick began after it: that one is
        gone), not when the tick's work began. That moment moved with the work before it - the sleep's margin follows the
        drawing time - and the glide went in uneven steps (the Ship Test while recording: 7 2 7 2 px). A refresh apart:
        even steps. The refresh not known, or far from now (a stall, just switched): now"""
        per = self.vsync / float(self.refresh if getattr(self, 'refresh', 0) >= 50 else 60)
        due = self.vbl + per
        if not now - per < due < now + 2 * per:
            return now
        return due if due > now else due + per
    def toggle_smooth(self):
        self.smooth = not self.smooth
        self.sm_buf = []
        self.save_settings()
        self.show_look('smooth motion: ' + ('on (vectors between game frames, every refresh)' if self.smooth else 'off'))
    def sm_lib(self):
        """Smooth motion's array work in C (native/vxsmooth.c, in the line build's library vxbuild.dll), or None: numpy"""
        if getattr(self, 'sm_c_off', False): return None
        lib = vecrender._vxb_get()
        return lib if lib and getattr(lib, 'vxs', False) else None
    def sm_c_stop(self, why):
        """.. switched off, said once"""
        self.sm_c_off = True; print('smooth motion: numpy (%s)' % why)
    def sm_frame_c(self, A, a, b, alpha, k, per):
        """smooth_frame's array work in C (native/vxsmooth.c vxs_frame: sm_align, the in-between picture, the lines whose
        afterglow starts now, the frame squeezed into the refresh - the same arithmetic, the same results).
        Returns the picture's lines, those of a starting their afterglow, k - or None: the numpy way"""
        lib = self.sm_lib()
        if lib is None or A.shape[1] < 7: return None
        try:
            np = _np
            A = np.ascontiguousarray(A); na, cols = A.shape; B = None
            if b is not None and alpha > 0:
                lb = b[0]; lb = lb.np if getattr(lb, 'np', None) is not None and len(lb.np) == len(lb) else lb
                B = np.ascontiguousarray(lb, dtype=np.float64)
                if not (B.ndim == 2 and len(B) and B.shape[1] == cols): B = None
            if getattr(self, 'sm_exf_for', None) is not a or len(getattr(self, 'sm_exf', ())) != na:
                self.sm_exfp_for, self.sm_exfp = getattr(self, 'sm_exf_for', None), getattr(self, 'sm_exf', None)
                self.sm_exf_for, self.sm_exf = a, np.zeros(na, dtype=bool)
            kma = kmb = None; kept = getattr(self, '_al_keep', None)   # (the pairing: kept here, as sm_align's)
            if B is not None and kept is not None and kept[0] is a and kept[1] is b:
                kma = np.ascontiguousarray(kept[2], dtype=np.int64); kmb = np.ascontiguousarray(kept[3], dtype=np.int64)
            R = np.empty((len(B) if B is not None and alpha >= 0.5 else na, cols)); now_ = np.zeros(na, dtype=bool)
            kc = ctypes.c_double(k); info = (ctypes.c_int * 5)()
            with vecrender._vxb_lock:                   # (the library keeps its work between calls)
                if lib.vxs_frame(A.ctypes.data, na, B.ctypes.data if B is not None else None, len(B) if B is not None else 0, cols,
                                 alpha, float(self.SMOOTH_MATCH), float(self.SMOOTH_EXW), 0.97 * per * 1.5e6, ctypes.byref(kc),
                                 kma.ctypes.data if kma is not None else None, len(kma) if kma is not None else 0,
                                 kmb.ctypes.data if kmb is not None else None, len(kmb) if kmb is not None else 0,
                                 R.ctypes.data, self.sm_exf.ctypes.data, now_.ctypes.data, info,
                                 float(self.SM_NEAR), float(self.SM_OTHER[0]), float(self.SM_OTHER[1])) < 0 or info[0] != len(R):
                    return None
                if info[4] == 0:                        # (two frames newly paired: the pairing, for every refresh between them)
                    ma = np.empty(info[2], dtype=np.int64); mb = np.empty(info[3], dtype=np.int64)
                    lib.vxs_pair(ma.ctypes.data, mb.ctypes.data); self._al_keep = (a, b, ma, mb)
            return R, (A[now_] if info[1] else A[:0].copy()), kc.value
        except Exception as e:   # noqa
            self.sm_c_stop(e)
            return None
    def sm_merge(self, X):
        """Smooth motion's afterglow: the pieces of one straight line as one line (a copy) - joined end to start, one brightness,
        one direction; their drawing time together. Where an afterglow starts, how a line was cut in time shows nothing, and a
        picture of 1200 moving pieces (Mine Storm's mothership) is about a hundred lines: built a second time piece by piece,
        each game frame, it cost 2.5 ms - the screen's 60 pictures a second became 57 (the owner, 2026-11-22)"""
        n = len(X)
        if n < 2: return X.copy()
        lib = self.sm_lib()                              # (in C: native/vxsmooth.c vxs_merge - the same lines)
        if lib is not None and X.ndim == 2 and X.shape[1] >= 7:
            try:
                Xc = _np.ascontiguousarray(X, dtype=_np.float64); R = _np.empty_like(Xc)
                with vecrender._vxb_lock:
                    m = lib.vxs_merge(Xc.ctypes.data, n, Xc.shape[1], R.ctypes.data)
                if m > 0: return R[:m]
            except Exception as e:   # noqa
                self.sm_c_stop(e)
        dx = X[:, 2] - X[:, 0]; dy = X[:, 3] - X[:, 1]; ln = _np.hypot(dx, dy); ok = ln > 0
        ux = _np.where(ok, dx / _np.maximum(ln, 1e-9), 0.0); uy = _np.where(ok, dy / _np.maximum(ln, 1e-9), 0.0)
        new = _np.ones(n, dtype=bool)
        new[1:] = ~((X[1:, 0] == X[:-1, 2]) & (X[1:, 1] == X[:-1, 3]) & (X[1:, 4] == X[:-1, 4]) & ok[1:] & ok[:-1]
                    & (_np.abs(ux[1:] * uy[:-1] - uy[1:] * ux[:-1]) < 0.02) & ((ux[1:] * ux[:-1] + uy[1:] * uy[:-1]) > 0))
        if X.shape[1] > 7: new[1:] |= X[1:, 7] != X[:-1, 7]         # (the 3D Imager's colour)
        first = _np.nonzero(new)[0]; last = _np.append(first[1:], n) - 1
        R = X[first].copy(); R[:, 2] = X[last, 2]; R[:, 3] = X[last, 3]; R[:, 5] = _np.add.reduceat(X[:, 5], first)
        return R
    def sm_align(self, A, B, key=None):
        """Smooth motion: where each of frame A's line pieces lies in frame B, and the other way round.
        Returns TA (A's pieces' ends as B draws them), va (which of A's pieces have a partner), TB, vb.

        The beam draws a stroke - pieces joined end to start, one brightness - and the core cuts it into pieces by time, a
        little differently each frame (16 24 40 200 8 8 ... cycles in one, 16 16 24 40 192 8 8 ... in the next): the pieces of
        two frames do not pair up, the strokes do. So strokes are matched (their ends near, their brightness the same, the
        partner certain: SM_NEAR), and a piece's ends are looked up along the other frame's stroke at the same share of its
        drawing time. Matching piece to piece (2026-11-22, a day) paired neighbours wherever a frame had a piece more: shapes
        broke into dashes - the owner's recording of Mine Storm's mothership"""
        M = self.SMOOTH_MATCH
        def strokes(X):
            n = len(X); st = _np.ones(n, dtype=bool)
            st[1:] = ~((X[1:, 0] == X[:-1, 2]) & (X[1:, 1] == X[:-1, 3]) & (X[1:, 4] == X[:-1, 4]))
            sid = _np.cumsum(st) - 1; first = _np.nonzero(st)[0]; last = _np.append(first[1:], n) - 1
            cyc = _np.maximum(X[:, 5], 1e-3); c = _np.cumsum(cyc); base = (c - cyc)[first]; tot = c[last] - base
            f0 = (c - cyc - base[sid]) / tot[sid]; f1 = (c - base[sid]) / tot[sid]
            u0 = sid + 0.999 * f0; u1 = sid + 0.999 * f1
            pu = _np.empty(2 * n); pu[0::2] = u0; pu[1::2] = u1
            px = _np.empty(2 * n); px[0::2] = X[:, 0]; px[1::2] = X[:, 2]
            py = _np.empty(2 * n); py[0::2] = X[:, 1]; py[1::2] = X[:, 3]
            S = _np.stack([X[first, 0], X[first, 1], X[last, 2], X[last, 3], X[first, 4], tot], 1)   # (a stroke: its ends, brightness, time)
            return sid, f0, f1, pu, px, py, S
        sa, fa0, fa1, pua, pxa, pya, SA = strokes(A); sb, fb0, fb1, pub, pxb, pyb, SB = strokes(B)
        # (the same stroke a frame on: its ends near, its brightness the same, about as long to draw - and going the same way
        #  about as far: a line and the one next to it, a side of the same shape, are near each other too. The Ship Test,
        #  2026-11-22: as its scale steps, two frames have as many strokes grouped differently - a line was paired with its
        #  neighbour and slid between the two for some pictures)
        def same(X, Y, R=M):
            ex = (X[:, 2] - X[:, 0]) - (Y[:, 2] - Y[:, 0]); ey = (X[:, 3] - X[:, 1]) - (Y[:, 3] - Y[:, 1])
            lx = _np.maximum(_np.maximum(_np.abs(X[:, 2] - X[:, 0]), _np.abs(X[:, 3] - X[:, 1])), _np.maximum(_np.abs(Y[:, 2] - Y[:, 0]), _np.abs(Y[:, 3] - Y[:, 1])))
            return ((_np.abs(Y[:, :4] - X[:, :4]).max(1) < R) & (Y[:, 4] == X[:, 4])
                    & (_np.abs(Y[:, 5] - X[:, 5]) <= 0.35 * _np.maximum(X[:, 5], Y[:, 5]) + 16.0)
                    & (_np.maximum(_np.abs(ex), _np.abs(ey)) <= 0.35 * lx + 200.0))
        ma = _np.full(len(SA), -1, dtype=int); mb = _np.full(len(SB), -1, dtype=int)
        kept = getattr(self, '_al_keep', None)           # (the pairing: worked out once for the two frames, asked for every refresh)
        if key is not None and kept is not None and kept[0] is key[0] and kept[1] is key[1] and len(kept[2]) == len(SA) and len(kept[3]) == len(SB):
            ma, mb = kept[2], kept[3]
        else:
            # (each stroke with the stroke of the other frame nearest to it of those alike, where each is the other's nearest
            #  and the pair is certain - SM_NEAR, above; the others stand where the game drew them, a's until halfway and b's
            #  after. By place, not by the place in the list: a frame with a stroke more or less - a mine laid, a row left
            #  out - leaves the rest gliding. Paired by the list (2026-11-23) such a frame stood still as a whole; laid along
            #  each other for the least total distance (2026-11-22), Vectrexians' aliens were paired with the alien a row away)
            OFF, W, s1 = 1 << 21, 1 << 23, M / 4.0
            def dist(X, Y):
                # (how far apart, for the nearest: its ends moved + the stroke itself changed. By its ends alone a short line
                #  was nearer to the short line across it next to it a frame on than to itself - the Ship Test's small parts;
                #  'moved SM_NEAR at most' is by its ends: a shrinking shape's lines change more than they move)
                ex = (X[:, 2] - X[:, 0]) - (Y[:, 2] - Y[:, 0]); ey = (X[:, 3] - X[:, 1]) - (Y[:, 3] - Y[:, 1])
                return _np.abs(Y[:, :4] - X[:, :4]).max(1) + _np.maximum(_np.abs(ex), _np.abs(ey))
            def grid(S, s):                              # (strokes by their square of side s, by their start; far off: none)
                v = (_np.abs(S[:, 0]) <= 1e9) & (_np.abs(S[:, 1]) <= 1e9)
                cx = _np.zeros(len(S), dtype=_np.int64); cy = _np.zeros(len(S), dtype=_np.int64)
                cx[v] = _np.floor(S[v, 0] / s).astype(_np.int64); cy[v] = _np.floor(S[v, 1] / s).astype(_np.int64)
                ix = _np.nonzero(v)[0]; k = (cy[ix] + OFF) * W + cx[ix] + OFF; o = _np.argsort(k, kind='stable')
                return v, cx, cy, ix[o], k[o]
            def around(P, gp, gq, R):
                # (each of P's strokes with each of the other's in the (2R + 1)^2 squares around it: P's, the other's)
                v, cx, cy = gp[:3]; P = P[v[P]]; iq, kq = gq[3], gq[4]; I_, J_ = [], []
                for dy in range(-R, R + 1):
                    k0 = (cy[P] + dy + OFF) * W + cx[P] - R + OFF
                    lo = _np.searchsorted(kq, k0, 'left'); cnt = _np.searchsorted(kq, k0 + 2 * R, 'right') - lo; tot = int(cnt.sum())
                    if tot:
                        I_.append(_np.repeat(P, cnt)); J_.append(iq[_np.arange(tot) - _np.repeat(_np.cumsum(cnt) - cnt - lo, cnt)])
                return (_np.concatenate(I_), _np.concatenate(J_)) if I_ else (_np.zeros(0, dtype=int), _np.zeros(0, dtype=int))
            def side(SP, SQ, P, gp, gq, bq, d1, d2, f1):
                # (for P's strokes: the nearest of SQ's strokes alike in the 3 x 3 squares around each - between equals the one
                #  nearer its place in the list -, its distance, the next nearest's distance, how far its ends are from the
                #  nearest's)
                I, J = around(P, gp, gq, 1); X = SP[I]; Y = SQ[J]; m = same(X, Y)
                if not m.any(): return
                I = I[m]; J = J[m]; X = X[m]; Y = Y[m]; d = dist(X, Y); e = _np.abs(Y[:, :4] - X[:, :4]).max(1)
                o = _np.lexsort((J, _np.abs(J - I), d, I)); I = I[o]; J = J[o]; d = d[o]; e = e[o]
                f = _np.ones(len(I), dtype=bool); f[1:] = I[1:] != I[:-1]; fi = _np.nonzero(f)[0]
                bq[I[fi]] = J[fi]; d1[I[fi]] = d[fi]; f1[I[fi]] = e[fi]
                s_ = fi + 1; h = s_ < len(I); h[h] = I[s_[h]] == I[fi[h]]; d2[I[fi[h]]] = d[s_[h]]
            def open_(d1, d2, f1):
                # (those the squares of side s1 did not settle: their nearest, or whether the next nearest is far enough,
                #  could lie further off - any stroke outside the 3 x 3 squares is more than s1 away)
                need = _np.where(f1 <= self.SM_NEAR, d1, _np.minimum(d2, self.SM_OTHER[0] * d1 + self.SM_OTHER[1]))
                return _np.nonzero(s1 - 1.0 < need)[0]
            NA, NB = [(_np.full(n_, -1, dtype=int), _np.full(n_, _np.inf), _np.full(n_, _np.inf), _np.full(n_, _np.inf)) for n_ in (len(SA), len(SB))]
            ga, gb = grid(SA, s1), grid(SB, s1)
            side(SA, SB, _np.arange(len(SA)), ga, gb, *NA); side(SB, SA, _np.arange(len(SB)), gb, ga, *NB)
            ua, ub = open_(*NA[1:]), open_(*NB[1:]); gM = None
            if len(ua) or len(ub):                       # (those: among all within SMOOTH_MATCH)
                gM = ga, gb = grid(SA, M), grid(SB, M)
                for U, N_, SP, SQ, gp, gq in ((ua, NA, SA, SB, ga, gb), (ub, NB, SB, SA, gb, ga)):
                    if len(U):
                        N_[0][U] = -1; N_[1][U] = _np.inf; N_[2][U] = _np.inf; N_[3][U] = _np.inf; side(SP, SQ, U, gp, gq, *N_)
            (ba, da1, da2, ea1), (bb, db1, db2, eb1) = NA, NB
            k = _np.nonzero(ba >= 0)[0]; j = ba[k]; d = da1[k]; lim = self.SM_OTHER[0] * d + self.SM_OTHER[1]
            p = (bb[j] == k) & ((ea1[k] <= self.SM_NEAR) | ((da2[k] >= lim) & (db2[j] >= lim)))
            f = _np.nonzero(p & (ea1[k] > self.SM_NEAR))[0]
            if len(f):                                   # (moved further: another like it that near in its own frame?)
                if gM is None: gM = grid(SA, M), grid(SB, M)
                R = int(self.SM_OTHER[0] + self.SM_OTHER[1] / M) + 1
                for S, P_, g in ((SA, k, gM[0]), (SB, j, gM[1])):
                    w, q = around(_np.arange(len(f)), (g[0][P_[f]], g[1][P_[f]], g[2][P_[f]]), g, R)
                    X = S[P_[f][w]]; Y = S[q]; L = lim[f][w]
                    m = (q != P_[f][w]) & same(X, Y, L) & (dist(X, Y) < L)
                    p[f[w[m]]] = False
            ma[k[p]] = j[p]; mb[j[p]] = k[p]
        if key is not None: self._al_keep = (key[0], key[1], ma, mb)
        def look(sid, f0, f1, mp, pu, px, py, n):
            v = mp[sid] >= 0; q0 = mp[sid] + 0.999 * f0; q1 = mp[sid] + 0.999 * f1
            T = _np.zeros((n, 4))
            T[:, 0] = _np.interp(q0, pu, px); T[:, 1] = _np.interp(q0, pu, py); T[:, 2] = _np.interp(q1, pu, px); T[:, 3] = _np.interp(q1, pu, py)
            return T, v
        TA, va = look(sa, fa0, fa1, ma, pub, pxb, pyb, len(A)); TB, vb = look(sb, fb0, fb1, mb, pua, pxa, pya, len(B))
        return TA, va, TB, vb
    def sm_pair(self, A, B):
        """sm_align's pairing of two frames' strokes alone: a's strokes' partners in b (-1: none) - in C (vxs_frame, the
        in-between at a, nothing used but the pairing) or numpy (sm_align); the same pairs. None: not paired"""
        lib = self.sm_lib()
        if lib is not None:
            try:
                np = _np
                A = np.ascontiguousarray(A, dtype=np.float64); B = np.ascontiguousarray(B, dtype=np.float64)
                na, cols = A.shape
                R = np.empty((na, cols)); exf = np.zeros(na, dtype=bool); now_ = np.zeros(na, dtype=bool)
                kc = ctypes.c_double(1.0); info = (ctypes.c_int * 5)()
                with vecrender._vxb_lock:
                    if lib.vxs_frame(A.ctypes.data, na, B.ctypes.data, len(B), cols, 0.0, float(self.SMOOTH_MATCH),
                                     float(self.SMOOTH_EXW), 1e30, ctypes.byref(kc), None, 0, None, 0, R.ctypes.data,
                                     exf.ctypes.data, now_.ctypes.data, info, float(self.SM_NEAR), float(self.SM_OTHER[0]),
                                     float(self.SM_OTHER[1])) < 0 or info[4] != 0:
                        return None
                    ma = np.empty(info[2], dtype=np.int64); mb = np.empty(info[3], dtype=np.int64)
                    if lib.vxs_pair(ma.ctypes.data, mb.ctypes.data) < 0:
                        return None
                return ma
            except Exception as e:   # noqa
                self.sm_c_stop(e)
        kept = getattr(self, '_al_keep', None)           # (Smooth motion's kept pairing: left as it was)
        try:
            self.sm_align(A, B, key=(object(), object()))
            return self._al_keep[2]
        finally:
            self._al_keep = kept
    def hold_pairs(self, A, B, dmin):
        """the hand-over (vecrender _hand_build: the screen's own rate, Smooth motion off): frame a's lines that are drawn again in
        frame b somewhere else - dmin units or more away -, and how much later (cycles: b's moment against a's, each in its own
        frame) b draws each one's place on its partner stroke: (lines, shifts), or None. Paired as Smooth motion pairs strokes
        (sm_pair: certain partners only - a row of identical aliens left out of a frame is not paired with the row next to it)"""
        np = _np
        if np is None or A.ndim != 2 or B.ndim != 2 or A.shape[1] != B.shape[1] or A.shape[1] < 7 or not len(A) or not len(B):
            return None
        lib = self.sm_lib()                              # (in C: native/vxsmooth.c vxs_hold - the pairing as sm_pair's, the
        if lib is not None and getattr(lib, 'vxs_hold_ok', False):   #  rest as below, the same numbers; 1.7 ms -> 0.4 a
            try:                                                      #  game frame, Vectrexians' 13000 pieces)
                Ac = np.ascontiguousarray(A, dtype=np.float64); Bc = np.ascontiguousarray(B, dtype=np.float64)
                sel = np.empty(len(Ac), dtype=np.int64); sh = np.empty(len(Ac))
                with vecrender._vxb_lock:
                    n = lib.vxs_hold(Ac.ctypes.data, len(Ac), Bc.ctypes.data, len(Bc), Ac.shape[1], float(dmin), float(self.SMOOTH_MATCH),
                                     float(self.SM_NEAR), float(self.SM_OTHER[0]), float(self.SM_OTHER[1]), sel.ctypes.data, sh.ctypes.data)
                return (A[sel[:n]], sh[:n]) if n > 0 else None
            except Exception as e:   # noqa
                self.sm_c_stop(e)
        ma = self.sm_pair(A, B)
        if ma is None:
            return None
        def strokes(X):                                  # (as sm_align's: a piece's stroke, its ends' shares of its time, the path)
            n = len(X); st = np.ones(n, dtype=bool)
            st[1:] = ~((X[1:, 0] == X[:-1, 2]) & (X[1:, 1] == X[:-1, 3]) & (X[1:, 4] == X[:-1, 4]))
            sid = np.cumsum(st) - 1; first = np.nonzero(st)[0]; last = np.append(first[1:], n) - 1
            cyc = np.maximum(X[:, 5], 1e-3); c = np.cumsum(cyc); base = (c - cyc)[first]; tot = c[last] - base
            f0 = (c - cyc - base[sid]) / tot[sid]; f1 = (c - base[sid]) / tot[sid]
            pu = np.empty(2 * n); pu[0::2] = sid + 0.999 * f0; pu[1::2] = sid + 0.999 * f1
            return sid, f0, f1, pu
        sa, fa0, fa1, _ = strokes(A); sb, _, _, pub = strokes(B)
        if len(ma) != sa[-1] + 1:
            return None
        m = ma[sa]; v = m >= 0
        q0 = m + 0.999 * fa0; q1 = m + 0.999 * fa1
        px = np.empty(2 * len(B)); px[0::2] = B[:, 0]; px[1::2] = B[:, 2]
        py = np.empty(2 * len(B)); py[0::2] = B[:, 1]; py[1::2] = B[:, 3]
        pt = np.empty(2 * len(B)); pt[0::2] = B[:, 6]; pt[1::2] = B[:, 6] + B[:, 5] / 8.0   # (a piece's start and end, cycles)
        d = np.maximum(np.maximum(np.abs(np.interp(q0, pub, px) - A[:, 0]), np.abs(np.interp(q0, pub, py) - A[:, 1])),
                       np.maximum(np.abs(np.interp(q1, pub, px) - A[:, 2]), np.abs(np.interp(q1, pub, py) - A[:, 3])))
        sel = v & (d >= dmin) & ((A[:, 4].astype(np.int64) & 127) > 0)
        if not sel.any():
            return None
        # (piece by piece, not joined into whole lines as sm_merge: a joined line's piece goes out at once, at its first moment - the
        #  beam drawing the new copy at the picture's moment, the old one's rest went before the new one was there: a gap, the
        #  Ship Test's lines in one picture of six)
        return A[sel], np.interp(q0[sel], pub, pt) - A[sel, 6]
    def smooth_frame(self, r, T):
        """this refresh's picture: the game frames a and b around the moment shown, the vectors in between"""
        buf = self.sm_buf
        if len(buf) < 1:
            return
        per = (buf[-1][1] - buf[0][1]) / (len(buf) - 1) if len(buf) > 1 else 0.02
        per = min(0.1, max(0.01, per))
        D = T - self.pause_acc - per - 1.0 / max(1.0, self.hz)     # (one game frame and one refresh back)
        popped = []                                      # (the frames that leave the two shown now: their afterglow starts)
        while len(buf) > 2 and buf[1][1] <= D:
            self.sm_prev = buf.pop(0); popped.append(self.sm_prev)
        a = buf[0]
        if D < a[1] - 0.25:                              # (far behind: after a pause or a stall, start again)
            del buf[:-1]; a = buf[0]
        b = buf[1] if len(buf) > 1 and buf[1][1] > a[1] else None
        alpha = 0.0 if b is None else max(0.0, min(1.0, (D - a[1]) / (b[1] - a[1])))
        k = (1.0 / max(1.0, self.hz)) / per             # (the light of one refresh: the frame's timeline squeezed)
        la = a[0]
        if _np is not None:
            arr = lambda ls: ls.np if getattr(ls, 'np', None) is not None and len(ls.np) == len(ls) else ls   # (with the 3D
            A = _np.asarray(arr(la), dtype=_np.float64)                                                       #  Imager's colours)
            if A.ndim != 2 or not len(A):
                return
            cw = self.sm_frame_c(A, a, b, alpha, k, per)   # (the arrays' work in C: native/vxsmooth.c; None: numpy, below)
            if cw is not None:
                lines, ex_now, k = cw
            else:
                A = A.copy(); A0 = A.copy(); still = None; dA = _np.zeros(len(A))   # (a's own lines; how far each moves on to b's)
                # (line for line, as the core's since 2026-11-22: a line that jumped - a thing gone round the screen's edge - stands in
                #  a's place until halfway and in b's after, the others still move; and the two frames need not have as many lines
                #  (the beam's path is cut a little differently each frame): the lines alike from the front and from the back move,
                #  those between stand. One such line took the in-between away from the whole picture before - that refresh every
                #  moving thing stood at a game frame's place: gaps and pairs in the trails)
                if b is not None and alpha > 0:
                    B = _np.asarray(arr(b[0]), dtype=_np.float64)
                    if B.ndim == 2 and len(B) and B.shape[1] == A.shape[1]:
                        try:
                            TA, va, TB, vb = self.sm_align(A, B, key=(a, b))
                            dA = _np.where(va, _np.abs(TA - A[:, :4]).max(1), 0.0); still = va & (dA < 1.5)
                            if alpha < 0.5:
                                R = A.copy(); R[va, :4] += (TA[va] - A[va, :4]) * alpha
                            else:
                                R = B.copy(); R[vb, :4] += (TB[vb] - B[vb, :4]) * (1.0 - alpha)
                            A = R
                        except Exception as e:   # noqa
                            if not getattr(self, '_al_said', False): self._al_said = True; print('smooth motion: %s' % e)
                # (the whole frame inside the refresh it is shown in: its lines' times are squeezed by the average frame's length,
                #  and a frame a little longer than that - or a line drawn right at its end - reached past the refresh: that line
                #  came in pieces, a part now and the rest a picture later - the Ship Test's last line, a dash sliding along its
                #  place, 2026-11-22)
                span_ = float((A0[:, 6] + A0[:, 5]).max())
                if b is not None and alpha > 0 and len(A) and A.shape[1] > 6: span_ = max(span_, float((A[:, 6] + A[:, 5]).max()))
                if span_ > 0.97 * per * 1.5e6: k *= 0.97 * per * 1.5e6 / span_
                A[:, 5] *= k; A[:, 6] *= k
                lines = A
                # (the lines of a the gliding ones have just cleared: their afterglow starts now - see below)
                if getattr(self, 'sm_exf_for', None) is not a or len(getattr(self, 'sm_exf', ())) != len(A0):
                    self.sm_exfp_for, self.sm_exfp = getattr(self, 'sm_exf_for', None), getattr(self, 'sm_exf', None)
                    self.sm_exf_for, self.sm_exf = a, _np.zeros(len(A0), dtype=bool)
                # (a line the next frame draws in the same place stays lit: no afterglow to start - and nothing to build for it;
                #  building a whole frame of Mine Storm again each game frame cost 2.6 ms, the screen's 60 pictures became 57)
                if still is not None and len(still) == len(self.sm_exf): self.sm_exf |= still
                W_ = self.SMOOTH_EXW; now_ = (~self.sm_exf) & (dA >= W_) & (alpha * dA >= W_)
                self.sm_exf |= now_; ex_now = A0[now_]
        else:
            match = b is not None and alpha > 0 and len(b[0]) == len(la) and all(
                p[4] == q[4] and max(abs(p[j] - q[j]) for j in range(4)) < self.SMOOTH_MATCH for p, q in zip(la, b[0]))
            lines = [((p[0] + (q[0] - p[0]) * alpha, p[1] + (q[1] - p[1]) * alpha, p[2] + (q[2] - p[2]) * alpha,
                       p[3] + (q[3] - p[3]) * alpha) if match else tuple(p[:4])) + (p[4], p[5] * k, p[6] * k)
                     for p, q in zip(la, b[0] if match else la)]
        # (the brightness bending's load: this game frame's lines as the core drew them - not squeezed into the refresh, not
        #  with the other half below)
        ld_pic = vecrender.beam_load(lines, k)
        # (a game that draws its picture in halves on alternate frames: both halves, as the tube shows them)
        if getattr(self, 'sm_alt_for', None) is not a:
            self.sm_alt_for = a
            self.sm_alt = vecrender.frame_alternates(self.sm_st, a[0])
        if self.sm_alt and getattr(self, 'sm_prev', None):
            pv = self.sm_prev[0]
            pv = pv.np if getattr(pv, 'np', None) is not None and len(pv.np) == len(pv) else pv     # (with its colours)
            P = _np.asarray(pv, dtype=_np.float64).copy() if _np is not None else None
            if P is not None and not isinstance(lines, list) and P.ndim == 2 and P.shape[1] != lines.shape[1]:
                w_ = min(P.shape[1], lines.shape[1]); P = P[:, :w_]; lines = lines[:, :w_]   # (the Imager plugged in or out)
            if P is not None and P.ndim == 2 and len(P):
                P[:, 5] *= k; P[:, 6] *= k
                lines = _np.concatenate([P, lines]) if _np is not None and not isinstance(lines, list) else lines
        r.frame_t0 = b[2] if (b is not None and alpha >= 0.5) else a[2]   # (the mains wobble at the nearest real frame's
        # moment: the beam draws only when the game draws - in between, the 50 Hz hum went through all its phase, and the
        # in-between pictures swept the whole picture with it, a 10 Hz shake (the owner, 2026-10-29); the lines' places
        # are still in between)
        # (the afterglow starts only where the game itself drew - vecrender.py _present, ex_mode: once a game frame, as a frame
        #  leaves the two shown, its own lines; a whole step behind the moving line by then)
        if _np is not None and hasattr(r, 'E'):
            r.ex_mode = True
            if popped or len(ex_now):
                try:
                    pv = popped[-1] if popped else a; Ps = []
                    for q_ in popped[-3:]:               # (a late refresh: more than one - each one's lines)
                        pl_ = q_[0]; pl_ = pl_.np if getattr(pl_, 'np', None) is not None and len(pl_.np) == len(pl_) else pl_
                        X_ = _np.asarray(pl_, dtype=_np.float64)
                        fl_ = getattr(self, 'sm_exfp', None) if getattr(self, 'sm_exfp_for', None) is q_ else (self.sm_exf if self.sm_exf_for is q_ else None)
                        if X_.ndim == 2 and fl_ is not None and len(fl_) == len(X_): X_ = X_[~fl_]   # (not those started already)
                        if X_.ndim == 2 and len(X_) and (not Ps or X_.shape[1] == Ps[0].shape[1]): Ps.append(X_)
                    # (two batches, each frame's lines at their own age at the shown picture's moment - the frame before, and a's
                    #  lines the gliding ones have just cleared: the afterglow starts as old as at 50 Hz, vecrender AG_MODEL)
                    r.ex_built = r.ex_built2 = None
                    for P_, fr_, key in ((_np.concatenate(Ps) if Ps else None, pv, 'ex_built'), (ex_now if len(ex_now) else None, a, 'ex_built2')):
                        if P_ is None or P_.ndim != 2 or not len(P_):
                            continue
                        P_ = self.sm_merge(_np.array(P_, dtype=_np.float64)); P_[:, 5] *= k; P_[:, 6] *= k
                        f0 = r.frame_t0; r.frame_t0 = fr_[2]; r.dwell_k = 1.0 / k
                        setattr(r, key.replace('built', 'age'), max(0.0, D - fr_[1]))   # (fr_[1]: the frame's start)
                        try: setattr(r, key, r._build(P_, load=False))
                        finally: r.frame_t0 = f0; r.dwell_k = 1.0
                except Exception as e:   # noqa
                    if not getattr(self, '_ex_said', False): self._ex_said = True; print('smooth afterglow: %s' % e)
        r.load_pic = ld_pic                              # (the brightness bending: the game frame's own load - see above)
        # (the frame's light as the beam drew it: its times and cycles are squeezed into the refresh, x k, and the beam's light
        #  a place grows with its time there - built so, a moving line was dimmer than the game frame shown whole (G-Sync, or
        #  Smooth motion off): Test Cart page 1's bars' heads 0.791 against 0.814. The dwell x 1 / k: vecrender bt2_prepare)
        r.dwell_k = 1.0 / k if k > 0 else 1.0
        try:
            r.add_frame(lines, T - self.pause_acc - 1.0 / max(1.0, self.hz), 1.0 / max(1.0, self.hz), period=1.0 / max(1.0, self.hz))
        finally:
            r.load_pic = None; r.dwell_k = 1.0
    def pen_live(self):
        """the light pen in port 2, the game running: the mouse is the pen"""
        return (getattr(self, 'speech', 'off') == 'lightpen' and self.run.power and not self.browser
                and not self.run.paused and self.ren is not None and hasattr(self.ren, 'window_to_vectrex'))
    def pen_update(self, e=None, down=None):
        """the light pen to the core (imager.c lp_set): where the mouse points on the picture - held to the screen
        while the pointer is over the picture, as the manuals say (the buttons are the controller's: mouse_button)"""
        if e is not None:
            self.pen_xy = (e.x, e.y)
        xy = getattr(self, 'pen_xy', None)
        if not self.pen_live() or xy is None:
            if getattr(self, 'pen_sent', None) != 'off':
                self.core.set_analog(26, 0.0); self.pen_sent = 'off'
            return
        pl, pt, pr, pb = self.pic_rect()
        on = pl <= xy[0] <= pr and pt <= xy[1] <= pb
        x, y = self.ren.window_to_vectrex(xy[0], xy[1])
        if getattr(self.core, 'picture', None) is not None:     # (the size / centring pots moved the picture: the pen
            x, y = picture_undo(self.core.picture, x, y)        #  sees the spot where it is drawn)
        touch = 1.0 if on else 0.0
        self.core.set_analog(24, x); self.core.set_analog(25, y); self.core.set_analog(26, touch)
        self.pen_sent = touch
        self.pen_over = on
    def mouse_moved(self, e):
        if e is not None and not (self.mouse_stick or self.gun_mode()) and self.usb_live():     # (a UVMC2: the USB mouse moves)
            p = (e.x_root, e.y_root)
            if self.usb_last:
                # (VecOS moves its pointer ~0.0015 picture heights per mouse step: scaled so it follows the PC's
                # pointer one to one, the fractions carried over)
                pl, pt, pr, pb = self.pic_rect()
                k = 1.0 / max(0.2, 0.0015 * (pb - pt))
                fx, fy = getattr(self, 'usb_frac', (0.0, 0.0))
                fx += (p[0] - self.usb_last[0]) * k; fy += (p[1] - self.usb_last[1]) * k
                dx, dy = int(fx), int(fy)
                self.usb_frac = (fx - dx, fy - dy)
                if dx or dy:
                    self.core.usb_mouse_move(self.usb_btn, dx, dy)
            self.usb_last = p
        elif e is None:
            self.usb_last = None
        if getattr(self, 'speech', 'off') == 'lightpen':        # (the light pen: the mouse is the pen)
            if e is None:
                self.pen_xy = None
            self.pen_update(self.px_event(e) if e is not None else None)
            return
        steer = self.mouse_stick or self.gun_mode()             # (the lightgun: the pointer steers the stick too - menus,
        if not steer or not self.run.power or self.browser or e is None:   #  games without a sight it knows)
            self.inp.mouse = None if not getattr(self, 'mouse_btn', 0) else (0, 0, self.mouse_btn)
            return
        e = self.px_event(e)
        if self.gun_mode():                                     # (the lightgun: where the pointer is, as the light pen sees it)
            x, y = self.ren.window_to_vectrex(e.x, e.y)
            if getattr(self.core, 'picture', None) is not None:
                x, y = picture_undo(self.core.picture, x, y)
            self.gun_xy = (x, y); self.gun_send()
        pl, pt, pr, pb = self.pic_rect()
        rad = (pr - pl) / 3.0
        f = lambda d: int(max(-127, min(127, 0 if abs(d) < 0.08 else d * 127)))
        self.inp.mouse = (f((e.x - (pl + pr) / 2.0) / rad), f(-(e.y - (pt + pb) / 2.0) / rad), getattr(self, 'mouse_btn', 0))
    def mouse_button(self, b, down):
        """a mouse button steering player 1: 1 = the Vectrex's button 4 (fire), 3 = button 1 - or, a UVMC2
        game, its USB mouse's buttons"""
        if getattr(self, 'speech', 'off') == 'lightpen':        # (the light pen: the mouse buttons are player 1's buttons
            bit = {1: 1, 3: 2, 2: 4}.get(b, 0)                  #  1, 2, 3 - Art Master: draw, straight line, menu)
            pb_ = getattr(self, 'pen_btn', 0)
            pb_ = (pb_ | bit) if (down and self.pen_live()) else (pb_ & ~bit)
            self.pen_btn = pb_
            self.inp.mouse = (0, 0, pb_) if pb_ else None
            return None
        if not (self.mouse_stick or self.gun_mode()) and self.usb_live():
            bit = {1: 1, 3: 2, 2: 4}.get(b, 0)
            self.usb_btn = (self.usb_btn | bit) if down else (self.usb_btn & ~bit)
            self.core.usb_mouse_move(self.usb_btn)
            return None
        if not (self.mouse_stick or self.gun_mode()) or not self.run.power or self.browser:
            return None
        bit = (8 if b == 1 else 4 if b == 3 else 2) if self.gun_mode() else (8 if b == 1 else 1)   # (the lightgun: left 4 - fire, right 3,
                                                                #  middle 2 - the owner, 2026-11-29)
        self.mouse_btn = (getattr(self, 'mouse_btn', 0) | bit) if down else (getattr(self, 'mouse_btn', 0) & ~bit)
        ms = self.inp.mouse or (0, 0, 0)
        self.inp.mouse = (ms[0], ms[1], self.mouse_btn)
        return None
    def full_menu(self, on):
        """full screen: the menu bar laid over the top of the picture (the mouse at the screen's top edge, or Alt) -
        hidden again when the mouse leaves it and no menu is open. The picture does not move"""
        if not (DARK_MENU and getattr(self, 'menubar', None)):
            return
        if on and self.full:
            if not getattr(self, 'full_menu_on', False):
                self.menubar.place(in_=self.root, x=0, y=0, relwidth=1.0)
                self.menu_line.place(in_=self.root, x=0, y=self.menubar.winfo_reqheight(), relwidth=1.0)
                self.menubar.lift(); self.menu_line.lift()
                self.full_menu_on = True
                self.root.after(400, self.full_menu_watch)
        elif getattr(self, 'full_menu_on', False):
            self.menubar.place_forget(); self.menu_line.place_forget()
            self.full_menu_on = False
    def full_menu_watch(self):
        """the full-screen menu bar: away once the mouse is well below it and no menu is open"""
        if not getattr(self, 'full_menu_on', False):
            return
        try:
            y = self.root.winfo_pointery() - self.root.winfo_rooty()
            away = y > self.menubar.winfo_height() + 40 and getattr(self.menubar, 'open', None) is None
        except tk.TclError:
            away = True
        if away or not self.full:
            self.full_menu(False)
        else:
            self.root.after(300, self.full_menu_watch)
    def pointer_moved(self, e=None):
        """the mouse pointer: in full screen it hides 2 s after it last moved (a hand on the volume knob)"""
        if self.full and e is not None and DARK_MENU:            # (full screen: the menu bar at the top edge)
            try:
                if e.y_root - self.root.winfo_rooty() <= 4:
                    self.full_menu(True)
            except (tk.TclError, AttributeError):
                pass
        self.set_cursor('hand2' if getattr(self, 'hand_hover', False) or getattr(self, 'kdrag', None) else
                        self.pen_cursor() if self.pen_live() else 'crosshair' if self.gun_mode() else '')   # (the light pen: a pen,
                                                                #  its tip the hot spot; the lightgun: a thin cross)
        if getattr(self, 'hide_job', None):
            self.root.after_cancel(self.hide_job); self.hide_job = None
        if self.full:
            self.hide_job = self.root.after(2000, self.hide_pointer)
    def hide_pointer(self):
        self.hide_job = None
        if self.full and not self.pen_live():               # (the light pen: its pointer stays)
            self.set_cursor('none')

    def draw(self, lines):
        self.lines = lines
        if self.ren:
            if self.run.power:
                self.crt_fx()
            self.ren.frame_no = self.run.frames
            self.ren.frame_t0 = getattr(self.run, 'latest_t0', 0)
            return self.ren.draw(lines)
        # Tk canvas fallback: one Tcl script per frame (hundreds of single Tk calls from Python are too slow)
        sx, sy = self.W / ALG_MAX_X, self.H / ALG_MAX_Y
        cv = self.cv; w = cv._w
        while len(self.items) < len(lines):
            self.items.append(cv.create_line(0, 0, 0, 0, fill='#000', width=max(1, round(self.k * 1.3)),
                                             capstyle='round'))
            self.item_col.append(None)
        cmd = []
        col = self.item_col; colors = self.colors; items = self.items
        for i, ln in enumerate(lines):
            x0, y0, x1, y1, c = ln[:5]                          # (a line: also its energy and start cycle)
            X0, Y0, X1, Y1 = x0 * sx, y0 * sy, x1 * sx, y1 * sy
            if abs(X1 - X0) < 1 and abs(Y1 - Y0) < 1:
                X1 += 1.5; Y1 += 0.5          # a dot
            it = items[i]
            cmd.append('%s coords %d %.1f %.1f %.1f %.1f' % (w, it, X0, Y0, X1, Y1))
            if col[i] != c:
                cmd.append('%s itemconfigure %d -fill %s -state normal' % (w, it, colors[min(127, c)]))
                col[i] = c
        for i in range(len(lines), self.shown):
            cmd.append('%s itemconfigure %d -state hidden' % (w, items[i]))
            col[i] = None
        self.shown = len(lines)
        cv.tk.eval('\n'.join(cmd))

    def gc_tick(self):
        """the cycle collector, every 2 s on the Tk thread (see gc.disable above): young objects each time, all every
        30 s"""
        self.gc_n = getattr(self, 'gc_n', 0) + 1
        gc.collect(2 if self.gc_n % 15 == 0 else 1)
        try:
            self.perf_tick()
        except Exception:   # noqa: a diagnostic must never stop the display loop
            pass
        self.root.after(2000, self.gc_tick)
    def perf_tick(self):
        """every 2 s: the graphics card's and the processor's time per picture. Over 25 ms (or the emulation below
        90 %) for 6 s while a game runs (not on Low): said once - the PC may not carry these effects (Quality >
        Optimize). Every 10 s a line in cache/render_log.txt:
        the graphics card, the picture's size, the quality, pictures a second, the card's and the processor's time
        per picture - to send along when the picture is slow"""
        now = time.perf_counter()
        n = sum(1 for t_ in self.presents if t_ > now - 2.0)
        fps = n / 2.0
        r = self.ren
        running = self.run.power and not self.run.paused and not self.browser
        # slow: this PC's own time per picture, not the pictures a second - a game drawing 25 frames a second (Web
        # Wars; with G-Sync every game frame is one picture) is not a slow PC (the owner's RTX 5090, 2026-10-26)
        g_ms, c_ms = getattr(r, 'gpu_ms', None) or 0.0, getattr(r, 'cpu_ms', None) or 0.0
        heavy = g_ms > 25.0 or c_ms > 25.0 or getattr(self, 'speed', 100.0) < 90.0
        slow = running and heavy and r is not None and self.current_profile() not in ('low', 'basic')
        self.slow_n = getattr(self, 'slow_n', 0) + 1 if slow else 0
        if self.slow_n == 3 and not getattr(self, 'slow_told', False):
            self.slow_told = True
            self.flash('SLOW PICTURE: %d FPS' % round(fps), 'QUALITY > OPTIMIZE', secs=6.0)
            self.show_look('this PC needs %.0f ms a picture (%d FPS): View > Quality > Optimize finds what it can carry '
                           '(or choose Low)' % (max(g_ms, c_ms), round(fps)))
        self.perf_n = getattr(self, 'perf_n', 0) + 1
        if self.perf_n % 5 == 1 and r is not None:
            try:
                os.makedirs(CACHE_DIR, exist_ok=True)
                fn = os.path.join(CACHE_DIR, 'render_log.txt')
                new = not getattr(self, 'perf_log_started', False)
                self.perf_log_started = True
                with open(fn, 'w' if new else 'a', encoding='utf-8') as f:
                    if new:
                        gpu = '?'
                        try:
                            gl = r.gl; gl.glGetString.restype = ctypes.c_char_p
                            gpu = ' / '.join((gl.glGetString(k) or b'?').decode(errors='replace') for k in (0x1F00, 0x1F01, 0x1F02))
                        except Exception:   # noqa
                            pass
                        f.write('%s  %s\ngraphics: %s\n' % (datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), platform.platform(), gpu))
                    sz = getattr(r, 'size', (0, 0))
                    on = [k for k in getattr(r, 'PROFILE_KEYS', ()) if getattr(r, k, None)]
                    pw_, self.pf_work = sorted(getattr(self, 'pf_work', [])), []; pl_, self.pf_late = getattr(self, 'pf_late', 0), 0
                    scr_ = 'G-Sync' if self.vrr else '%s Hz%s' % (getattr(self, 'refresh', '?'), ' Smooth motion' if self.smooth_on() else '')
                    wk_ = ('work %.1f / %.1f / %.1f ms (half / 99 %% / worst), late %d of %d' % (
                        1000 * pw_[len(pw_) // 2], 1000 * pw_[int(len(pw_) * 0.99)], 1000 * pw_[-1], pl_, len(pw_))) if pw_ else 'work -'
                    f.write('%s  %s  picture %dx%d  quality %s  overlay %s  %.0f fps  card %s ms  processor %s ms  emu %.0f %%  screen %s  %s  on: %s' % (
                        datetime.datetime.now().strftime('%H:%M:%S'), os.path.basename(self.args.rom or 'Mine Storm'),
                        sz[0], sz[1], self.current_profile(), 'on' if (getattr(r, 'art_on', False) and getattr(r, 'art', None)) else 'off',
                        fps, ('%.1f' % r.gpu_ms) if getattr(r, 'gpu_ms', None) else '-',
                        ('%.1f' % r.cpu_ms) if getattr(r, 'cpu_ms', None) else '-', getattr(self, 'speed', 0.0), scr_, wk_, ' '.join(on)) + chr(10))
            except OSError:
                pass
    def tick(self):
        if self.win_q and self.win_events():
            return                                              # (closed)
        if getattr(self.core, 'msgs', None):                    # (the cartridge's own messages: shown once)
            m = self.core.msgs.pop(0)
            self.root.after(0, lambda m=m: self.cart_message(m))
        if self.run.error:
            self.status.configure(text='ERROR: ' + self.run.error, fg='#f66'); self.status.pack(side='top', fill='x')
            self.show_bar()
            if 'core stopped' in self.run.error and not getattr(self.run, 'crash_told', False):
                self.run.crash_told = True                      # (once per run: the crash window)
                self.root.after(0, self.crash_window)
            return
        if self.ren and hasattr(self.ren, 'present'):
            if bool(getattr(self.ren, 'half_rate', False)) != getattr(self, '_hr_applied', False):
                self.apply_rate()                               # (half_rate changed by hand: the rate follows)
            try:
                return self.tick_timed()
            except Exception:   # noqa: one bad screen frame must not stop the display loop - logged, on with the next
                import traceback
                if not getattr(self, 'tick_errs', 0) or TEST_LOG:
                    traceback.print_exc()
                self.tick_errs = getattr(self, 'tick_errs', 0) + 1
                self.root.after(5, self.tick)
                return None
        with self.run.lock:
            lines, self.run.latest = self.run.latest, None
        if not self.run.power:                                  # power off: the tube collapses, fades
            now = time.perf_counter()
            if now - getattr(self, 'off_t', 0) >= 1 / 60.0 - 0.001:   # (60 Hz: no game frames to follow)
                self.off_t = now
                if self.ren:
                    self.ren.draw(self.crt_fx() or [])
        if lines is not None:
            self.draw(lines)
        self.status_line()
        self.root.after(1, self.tick)

    def tick_timed(self):
        """one display frame: take the new game frames, show the phosphor as it is now - at a fixed
        60 Hz, or (G-Sync / FreeSync) once per game frame, the moment it is drawn"""
        r = self.ren
        vrr = self.vrr
        idle = self.run.paused or (vrr and not self.run.power)  # (no game frames to wait for)
        if idle or (not self.vsync and not vrr):                # paced by the clock: wait for the moment
            wait = self.next_present - time.perf_counter()
            if wait > 0.0025:
                self.root.after(max(1, int(wait * 1000) - 2), self.tick)
                return
            while time.perf_counter() < self.next_present:
                pass
        elif self.vsync and not vrr and getattr(self, 'vbl', 0.0):
            # vsync: sleep until shortly before the refresh this picture goes out with, instead of waiting in the
            # graphics driver (glFinish spins a whole core until the refresh); the margin is the drawing time seen
            # lately x1.5 plus 2.5 ms (measured: no refresh missed in 830 frames, Doom too)
            due = self.vbl + self.vsync / float(self.refresh if getattr(self, 'refresh', 0) >= 50 else 60)
            wait = due - time.perf_counter() - 0.0025 - 1.5 * getattr(self, 'draw_cost', 0.002)
            if wait > 0.0015:
                self.root.after(max(1, int(wait * 1000)), self.tick)
                return
        t_work = time.perf_counter()                            # (the work before the refresh: frames + drawing)
        with self.run.lock:
            frames = list(self.run.queue); self.run.queue.clear()
            self.run.latest = None
        smooth = self.smooth_on()
        # (the screen's own rate without Smooth motion: a moved line's old copy goes out as its new copy is drawn - vecrender
        #  _hand_build; G-Sync and Smooth motion show whole pictures, the hold does not show there)
        r.hand_pairs = self.hold_pairs if (getattr(self, 'hand_on', True) and not smooth and not vrr and self.run.power) else None
        for lines, t_start, t0, ln in frames:
            self.lines = lines
            if self.run.power:
                self.crt_fx()
            r.frame_no = self.run.frames; r.frame_t0 = t0
            if smooth:
                self.sm_buf.append((lines, t_start - self.pause_acc, t0))
                continue
            r.add_frame(lines, t_start - self.pause_acc, ln)
        now = time.perf_counter()
        if self.run.paused:
            # paused: the picture stands still (the phosphor clock stopped when it was paused), redrawn
            # PAUSE_HZ times a second - a window that was covered is painted again, the knob turns
            show = now >= self.next_present
            T = getattr(self, 'pause_t', now)
        elif vrr:
            # a game frame: shown at once, its lines all drawn (the phosphor clock at the frame's end);
            # switched off, or no game frame for 50 ms (the intro skipped at power on: ~0.8 s without frames): 60 Hz
            # by the clock - the knob, the OSD keep moving
            stalled = not self.presents or now - self.presents[-1] > 0.05
            show = bool(frames) or ((not self.run.power or stalled) and now >= self.next_present)
            if (show and frames and getattr(r, 'half_rate', False) and self.run.power and self.presents
                    and now - self.presents[-1] < 0.034):
                show = False                                    # (Quality Low: every 2nd game frame a picture - 25 a
                                                                #  second; its lines are in the phosphor already)
            T = frames[-1][1] + frames[-1][3] if frames else now
            if frames:
                self.frame_due = T                              # (the next game frame: about then)
                # the picture holds the frame's last line too: a frame's length is its sound's (whole samples, 22.02 or
                # 22.36 ms for a 22.22 ms frame) - shorter than the moment of a line drawn right at its end (22.17 ms),
                # that line missed this picture and stood in the next one only: one picture in three without it at 45
                # and 35 frames a second (Glow Test, 2026-11-22). At most 2 ms on
                if not smooth and r.young:
                    T = min(max(T, r.young[-1][2] + self.pause_acc), T + 0.002)
        else:
            show = True
            T = now
            if smooth and self.vsync and getattr(self, 'vbl', 0.0):
                T = self.sm_moment(now)                         # (Smooth motion off: now, as before - the game's
                                                                #  lines light at their own moments)
        if show:
            imm = None
            if not self.run.power:                              # power off: the tube collapses, fades
                imm = self.crt_fx() or []
            r.hud = None                                        # (the OSD: below the picture, osd_state)
            r.knob = self.knob_state()
            r.osd = self.osd_state()
            r.cart = self.cart_state()
            r.port2 = self.port2_state()
            r.port1 = self.port1_state()
            r.browser = self.browser_state()
            r.hint = self.hint_state()
            r.ex_mode = False; r.ex_built = r.ex_built2 = None       # (Smooth motion's afterglow: set by smooth_frame)
            if smooth and not self.run.paused:
                self.smooth_frame(r, T)
            flush, self.flush = getattr(self, 'flush', False), False
            if flush:
                self.sm_buf = []
            self.rec_tick()                                     # (Record: the part recorded, the window's size)
            r.frozen = bool(self.run.paused and self.run.power and not getattr(self, 'snap_job', None))   # (paused: the picture last shown stays - vecrender keep_picture)
            r.frozen_box = None if (not r.frozen or self.browser or getattr(r, 'rot', 0)) else self.rec_box(False)   # (its tube part; the ROM browser lies over it: all drawn anew)
            r.whole_pictures = bool(smooth or (vrr and frames)) and self.run.power and not self.run.paused   # (each picture complete: what
            r.present(T - self.pause_acc, imm, flush)                                          #  it does not draw fades)
            self.snap_tick()
            if not getattr(self, 'gl_shown', False):            # (the first picture: OpenGL paints it all now)
                self.gl_shown = True
                self.screen.configure(bg='')
                self.root.after(30, self.root_visible)
            if self.vsync and not vrr:
                t_fin = time.perf_counter()
                self.draw_cost = max(t_fin - t_work, 0.9 * getattr(self, 'draw_cost', 0.002) + 0.1 * (t_fin - t_work))
                self.pf_work = getattr(self, 'pf_work', []); self.pf_work.append(t_fin - t_work)   # (the log: the work for a picture)
                # the picture is handed in; the refresh it goes out with is about `due`: sleep until just before it
                # (glFinish spins a whole core while it waits - 3.5 ms of every 16.7 on this PC's driver, measured
                # 2026-10-27, and on a slow laptop that spin starves the emulation thread and the core), then
                # glFinish for the last fraction of a millisecond
                if getattr(self, 'vbl', 0.0):
                    due = self.vbl + self.vsync / float(self.refresh if getattr(self, 'refresh', 0) >= 50 else 60)
                    while True:
                        rem = due - time.perf_counter() - self.VBL_MARGIN
                        if rem <= 0.0002:
                            break
                        time.sleep(min(rem, 0.001))
                    t_fin = time.perf_counter()
                r.gl.glFinish()                                 # (wait for the refresh: the pace. Tried instead 2026-10-27:
                # DwmFlush - a little less CPU on light games in a window, but 13-16 refreshes missed in 15 s of VecDoom and
                # 2-3 in full screen; D3DKMTWaitForVerticalBlankEvent then glFinish - 80-100 missed; neither saved CPU
                # under load. This sleep-then-glFinish keeps every refresh: 0-2 missed in 900)
                now_f = time.perf_counter()
                if now_f - t_fin <= 0.0005: self.pf_late = getattr(self, 'pf_late', 0) + 1   # (the log: came back at once - its refresh was gone)
                # (the refresh: when glFinish came back after a wait - a frame that came back at once missed it)
                self.vbl = now_f if now_f - t_fin > 0.0005 or not getattr(self, 'vbl', 0.0) else                     self.vbl + self.vsync / float(self.refresh if getattr(self, 'refresh', 0) >= 50 else 60)
            self.presents.append(time.perf_counter())
            if self.run.paused:
                self.next_present += 1.0 / PAUSE_HZ
            elif not vrr or not frames:
                self.next_present += 1.0 / self.hz
        now = time.perf_counter()
        if self.next_present < now - 0.05:
            self.next_present = now
        self.status_line()
        # G-Sync, running: sleep until just before the next game frame is due (the emulation thread
        # hands it over at about the end of the last one), then look every millisecond - not a
        # thousand wake-ups a second for ~50 frames; late (a stalled game): every 5 ms
        due = getattr(self, 'frame_due', 0.0) if vrr and not idle else 0.0
        if due and due - now > 0.004:
            self.root.after(int((due - now) * 1000) - 2, self.tick)
        else:
            self.root.after(5 if vrr and not idle and now - due > 0.05 else 1, self.tick)

    # the emulation speed: emulated time against real time (100 % = as fast as a real Vectrex)
    VBL_MARGIN = 0.0007              # s before the expected refresh at which glFinish takes over from sleeping (tick_timed)
    SPEED_COLORS = ((99.0, '#6a8', (0.40, 0.667, 0.533)), (90.0, '#e93', (0.93, 0.60, 0.20)), (-1.0, '#f44', (1.0, 0.27, 0.27)))
    def speed_color(self, k):
        return next(c[k] for c in self.SPEED_COLORS if self.speed >= c[0])
    OSD_CHARS_MIN = 17          # (the OSD closed up: the widest name, 2 spaces, the widest usual value - 8 + 2 + 7)
    def hud_text(self, cols=None):
        """the OSD, one value per row (cols: its width in characters, OSD_CHARS unless a low window closes it up): the game's frame rate, the monitor's refresh, the emulation rate
        (coloured) and, online, the connection (in the row the volume had: the OSD keeps its height over the overlay;
        the volume shows on the knob and on the status line when it is turned)"""
        g = (0.40, 0.667, 0.533)
        idle = self.run.paused or not self.run.power or self.run.frames < 50   # (a new game's first second: --)
        rate = ('0%' if self.run.paused and self.run.power else '--') if idle else '%d%%' % self.speed_shown()   # (paused: 0 %, green)
        vals = [('INTERNAL', '%d FPS' % round(self.fps), g), ('OUTPUT', '%d FPS' % round(self.disp_fps), g),
                ('EMU RATE', rate, g if idle else self.speed_color(2))]
        # (the same rows for every system - a UVMC2 or a PiTrex too: the CPU / GPU meters below them tell the load)
        if getattr(self, 'net_osd', True) and self.net_busy():  # (online: the other player's state)
            ng, net = getattr(self, 'net_game', None), getattr(self, 'net', None)
            if ng and net is not None:
                vals.append(('ONLINE', '%s%d MS' % ('RELAY ' if getattr(net, 'relay', False) else '', ng.get('rtt_ms', 0)), g))
            else:
                vals.append(('ONLINE', 'WAITING', (0.93, 0.60, 0.20)))
        width = max([cols or OSD_CHARS] + [len(n) + 2 + len(v) for n, v, _ in vals])   # (the values end in one column -
                                                                #  OSD_CHARS wide: the OSD never changes width)
        return [[(n + ':' + ' ' * (width - len(n) - 1 - len(v)), g), (v, c)] for n, v, c in vals]
    def speed_shown(self):
        return 100 if 99.5 <= self.speed < 150 else int(self.speed)   # (fast forward: the real figure, ~400 %)

    def status_line(self):
        now = time.perf_counter()
        if now - self.last_t > 1:
            self.fps = (self.run.dframes - self.last_f) / (now - self.last_t)
            self.game_fps = (self.run.gframes - getattr(self, 'last_g', 0)) / (now - self.last_t)
            p = [t for t in self.presents if t > self.last_t]
            self.disp_fps = len(p) / (now - self.last_t)
            self.last_t, self.last_f, self.last_g = now, self.run.dframes, self.run.gframes
            m, m0 = self.run.emu_mark, getattr(self, 'emu_mark0', None)
            if self.run.paused or not self.run.power:           # (paused or switched off: no speed to measure - kept
                m = m0 = None                                   #  as it was, the debug report marks these seconds;
                                                                #  the second after starts afresh. Measured across the
                                                                #  pause it read 40 % for every paused second and 2 %
                                                                #  after it: debug report R-GRUNGU, 2026-11-01)
            if self.run.frames < 50:                            # (a new game's first second: the core starting - and a
                m = m0 = None; self.speed = 100.0               #  UVMC2's SD card - is not the emulation falling behind;
                                                                #  measured from the second second on)
            if m and m0 and m[0] > m0[0] and m[1] >= m0[1]:      # (frame completions a second apart)
                self.speed = 100.0 * (m[1] - m0[1]) / (now - m0[0]) if now - m[0] > 0.25 else \
                             100.0 * (m[1] - m0[1]) / (m[0] - m0[0])
            elif m0 and (not m or m[0] <= m0[0]) and self.run.power and not self.run.paused:
                self.speed = 0.0                                # (no frame for a second: stalled)
            self.emu_mark0 = m
            self.slow_watch()
            for name, v in zip(('CPU', 'GPU'), self.headroom()):    # (the OSD meters: a value a second, 10 seconds)
                h = self.head_hist[name]
                h.append(None if v is None or self.run.paused or not self.run.power else v)
                del h[:-10]
            if TEST_LOG: print('speed %.2f %%  game %.1f fps  screen %.1f Hz' % (self.speed, self.fps, self.disp_fps), flush=True)
            idle = self.run.paused or not self.run.power
            self.num_a.configure(text='%d INT  %d FPS  G-SYNC %s  ' % (round(self.fps), round(self.disp_fps),
                                                                      'ON' if self.vrr else 'OFF'))
            self.num_speed.configure(text=('0%' if self.run.paused and self.run.power else '--') if idle else '%d%%' % self.speed_shown(),
                                     fg='#6a8' if idle else self.speed_color(1))
            vol = '' if self.knob_on else ('  VOL %d%%' % round(self.run.crt.volume * 100) if self.run.power else '  OFF')
            self.num_b.configure(text=vol)
            items = re.split(r'\s{2,}', 'look: ' + self.look_text().strip())   # (wraps between items only:
            self.look_lbl.configure(text='   '.join(i.replace(' ', '\u00a0') for i in items))   #  no-break spaces inside)

    def quit(self):
        self.quitting = True
        if self.veclink_on() and not self.veclink_b():          # (VecLink: Vectrex B closes with A)
            self.veclink_stop()
        if getattr(self, 'net', None) is not None:              # (online: the other side told; a frame waiting for it ends)
            self.net.lost = True; self.net.close()
        self.run.stop = True
        self.run.join(timeout=2)
        self.save_settings()
        size = self.ren.size if self.ren else None
        if TEST_LOG and self.ren and hasattr(self.ren, 'map'):  # (test: the layout)
            print('layout: window %s  picture %s  knob %s  osd %s' % (self.ren.size, tuple(round(v) for v in self.pic_rect()),
                  tuple(round(v) for v in self.knob_geom()), tuple(round(v) for v in self.osd_state()['area']) if self.osd_state() else None))
        if self.ren:
            self.ren.close(); self.ren = None
        self.core.close()
        if getattr(self.run, 'core2', None) is not None:        # (online VecLink: the other console)
            self.run.core2.close()
        self.audio.close()
        self.root.destroy()
        p = list(self.presents)
        if len(p) > 60:
            dt = sorted((b - a) * 1000 for a, b in zip(p, p[1:]))
            print('screen frames %d (vsync %d, refresh %s Hz): spacing ms median %.2f  p1 %.2f  p99 %.2f  max %.2f'
                  % (len(p), self.vsync, getattr(self, 'refresh', '?'), dt[len(dt) // 2], dt[len(dt) // 100],
                     dt[len(dt) * 99 // 100], dt[-1]))
        print('render size', size, 'full screen', self.full)
        print('game frames %d, late %d, audio %s, underruns %d'
              % (self.run.frames, self.run.slow, self.audio.ok, self.audio.underruns))

def _events():
    """the debug report's timeline: these App methods, after they ran, add a line (note_event)"""
    def wrap(name, desc):
        fn = getattr(App, name, None)
        if fn is None:
            return
        def w(self, *a, **k):
            r = fn(self, *a, **k)
            try:
                if hasattr(self, 'events'):
                    self.note_event(desc(self, a))
            except Exception:   # noqa
                pass
            return r
        w.__name__ = fn.__name__; w.__doc__ = fn.__doc__
        setattr(App, name, w)
    wrap('restart', lambda s, a: 'game: %s' % (os.path.basename(a[0]) if a and a[0] else '(built-in)'))
    wrap('toggle_vrr', lambda s, a: 'G-Sync / FreeSync %s' % ('on' if s.vrr else 'off'))
    wrap('toggle_full', lambda s, a: 'full screen %s' % ('on' if s.full else 'off'))
    wrap('set_profile', lambda s, a: 'quality: %s' % (a[0] if a else '?'))
    wrap('set_quality', lambda s, a: 'quality: %s' % (a[0] if a else '?'))
    wrap('set_power', lambda s, a: 'power %s' % ('on' if a and a[0] else 'off'))
    wrap('set_paused', lambda s, a: 'paused' if s.run.paused else 'going on')   # (the speed rows say 'paused' meanwhile)
    wrap('apply_rate', lambda s, a: 'screen: %.1f Hz, a picture every %d refresh(es)' % (getattr(s, 'hz', 0), getattr(s, 'vsync', 0)))
_events()


def main():
    if ARGS is None: read_args()                               # (imported by a test: tools/snapshot_test.py)
    args = ARGS                                                # (cmdline.py; --help shows the options)
    if args.veclink and ',' in args.veclink:                   # (Vectrex B of a VecLink pair: its side of the cable)
        Core.veclink = tuple(args.veclink.rsplit(',', 1))
    vecrender.set_dpi_aware()
    # 1 ms Windows timer resolution while playing (Tk's polling and the sleeps would otherwise wake
    # up on the 15.6 ms default tick, and frames would reach the screen unevenly: with G-Sync each
    # frame is shown the moment it is handed over)
    try:
        ctypes.windll.winmm.timeBeginPeriod(1)
    except Exception:       # noqa
        pass
    try:
        if not (os.path.exists(CORE) and os.path.exists(BIOS)):
            from tkinter import messagebox
            r = tk.Tk(); r.withdraw()
            missing = [f for f in (CORE, BIOS) if not os.path.exists(f)]
            msg = 'Missing:\n' + '\n'.join(missing)
            if BIOS in missing:
                msg += '\n\nThe Vectrex BIOS goes in a folder called system next to the program: system/bios.bin.'
                if not IS_WIN and osdep.translocated(ROOT):
                    msg += ('\n\nmacOS runs this downloaded app from a hidden copy, which can not see that folder. '
                            'In Finder, drag Vectrex_EMU.app out of its folder and back in, then start it again '
                            '(macOS then runs it where it is).')
            if args.no_dialogs:
                import cmdline
                cmdline.say('Vectrex_EMU: ' + msg, err=True)
            else: messagebox.showerror('Vectrex_EMU', msg)
            return 3
        app = App(args); app.root.mainloop()
        return getattr(app, 'exit_code', 0)
    finally:
        import cmdline
        cmdline.finish(args)                                    # (this run's own settings: gone, or kept where asked)
        try:
            ctypes.windll.winmm.timeEndPeriod(1)
        except Exception:   # noqa
            pass

if __name__ == '__main__':
    sys.exit(main())
