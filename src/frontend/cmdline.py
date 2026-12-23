#!/usr/bin/env python3
"""The command line - for launchers (LaunchBox, Playnite, EmulationStation, Steam ...), arcade cabinets and scripts.

The same on Windows, macOS and Linux. Read before anything else starts: options that change a setting (and --settings,
a file of them) go into a copy of the settings for this run, next to the settings file - the player's own settings stay
as they are, however the program ends. No window is opened here, so all of it can be tested without one
(tools/cmdline_test.py).

Exit codes: 0 - fine; 2 - the command line: an option, a file or a game that is not right; 3 - the program is not
complete (the core or the BIOS missing).

Copyright (c) 2026 Hugo Bokhorst. Part of Vectrex_EMU; see LICENSE.md."""
import argparse, difflib, json, os, re, sys, tempfile, time, zipfile, zlib

IS_WIN, IS_MAC = sys.platform == 'win32', sys.platform == 'darwin'
GAMES = ('.bin', '.vec', '.gam', '.rom', '.um2', '.uvp', '.v4e', '.img', '.pit')
PORT2 = ('joystick', 'vecvoice', 'vecvox', 'imager', 'lightpen')
QUALITY = ('basic', 'low', 'medium', 'high', 'ultra')
# what --set and a settings file can change: every setting with one plain value (settings.json has the same names), and its
# kind - display: the picture and the sound, unit: the Vectrex itself (its trim pots). A name without its group is found too
TOP = {'fps_counter': bool, 'on_top': bool, 'osd_meters': bool, 'net_osd': bool, 'update_check': bool, 'chat_sound': bool,
       'slow_skip': bool, 'gsync': bool, 'screen_rate': str, 'cart_hw': str, 'speech': str, 'show_um2': bool,
       'uvm2_sd_dir': str, 'pitrex_sd_dir': str, 'art_auto': bool, 'rotate': int, 'monitor_inch': float, 'scratch_seed': int,
       'real_size': bool, 'start_on': bool, 'pad_shortcuts': bool, 'mouse_stick': bool, 'usb_hid': bool, 'uvm2_mode': str,
       'imager_note': bool, 'imager_view': str, 'smooth_motion': bool, 'hdr': str, 'hdr_frac': float, 'skip_boot': bool,
       'run_ahead': bool, 'p2_auto': bool, 'knob': bool, 'cart': bool, 'full_scale': float, 'palette': str, 'lib_on': bool,
       'lib_look': str, 'lib_cols': int, 'gun_style': str, 'geometry': str, 'rec_dir': str, 'rec_quality': str,
       'rec_size': str, 'rec_snap': str, 'rec_sound': bool, 'rec_deck': bool, 'net_server': str}
DISPLAY = {'phosphor': bool, 'trail_on': bool, 'trail': float, 'trail_k': float, 'wob_on': bool, 'wob_strength': float,
           'mains_hz': int, 'bend_on': bool, 'bend_strength': float, 'bend_type': int, 'curve_on': bool, 'geom_k': float,
           'glass_curve': float, 'glass_on': bool, 'glass_room': bool, 'light_on': bool, 'light_k': float, 'light_x': float,
           'light_y': float, 'light_ov': bool, 'art_on': bool, 'art_tint': float, 'art_room': float, 'art_print': float,
           'art_parallax': bool, 'art_glow': bool, 'art_glow_k': float, 'scr_on': bool, 'scr_wear': float, 'scr_fine': float,
           'scr_medium': float, 'scr_large': float, 'scr_glint': float, 'scr_reach': float, 'scr_scrib': float,
           'case_on': bool, 'case_refl': float, 'case_wear': float, 'dither_on': bool, 'phos_scale': float,
           'half_rate': bool, 'phos_full': bool, 'line_half': bool, 'head_on': bool, 'head_tilt': float,
           'buzz_on': bool, 'buzz_vol': float, 'speaker_on': bool, 'volume': float, 'voice_vol': float, 'voice_full': bool,
           'jack_mode': str, 'jack_vol': float, 'motor_on': bool, 'motor_vol': float}
UNIT = {k: float for k in ('zhold zcal drift_x drift_y dacofs zofs ysettle beamoff gap knob zerotx zeroty ofsk lagx lagy dac0 dac1 '
                           'dac2 dac3 xrate yrate sizex sizey hv ring cenx ceny rot skew keyx keyy pinx piny linx liny').split()}
NAMES = dict(TOP, **{'display.' + k: v for k, v in DISPLAY.items()}, **{'unit.' + k: v for k, v in UNIT.items()})
CHOICES = {'rotate': (0, 90, 180, 270), 'cart_hw': ('auto', 'off', 'pb6', 'vb', 'hb512', 'multi', 'ram'),
           'speech': ('off', 'vecvoice', 'vecvox', 'imager', 'lightpen'), 'uvm2_mode': ('exact', 'fast', 'dev'),
           'imager_view': ('both', 'left', 'right', 'centre'), 'palette': ('blue', 'green'), 'hdr': ('auto', 'on', 'off'),
           'gun_style': ('steer', 'place')}
MINE = ('gamer_name', 'gamer_ok', 'player_key', 'report_email', 'downloads_agreed')   # (the player's, not this run's: back into the
SESSION = 'settings_session_'                                                         #  own settings when they changed in it)

class Wrong(Exception):
    """what is not right on the command line, said to the player"""

# ------------------------------------------------------------------ text into the terminal
def _parents(pid):
    """Windows: the processes above this one (the one-file program runs under its own starter, that under the terminal)"""
    import ctypes, ctypes.wintypes as W
    class PE(ctypes.Structure):
        _fields_ = [('dwSize', W.DWORD), ('cntUsage', W.DWORD), ('pid', W.DWORD), ('heap', ctypes.c_size_t), ('module', W.DWORD),
                    ('threads', W.DWORD), ('ppid', W.DWORD), ('pri', W.LONG), ('flags', W.DWORD), ('exe', W.WCHAR * 260)]
    k = ctypes.WinDLL('kernel32', use_last_error=True); k.CreateToolhelp32Snapshot.restype = W.HANDLE
    h = k.CreateToolhelp32Snapshot(2, 0); up, e = {}, PE(); e.dwSize = ctypes.sizeof(e)
    ok = k.Process32FirstW(W.HANDLE(h), ctypes.byref(e))
    while ok:
        up[e.pid] = e.ppid; ok = k.Process32NextW(W.HANDLE(h), ctypes.byref(e))
    k.CloseHandle(W.HANDLE(h)); out = []
    while pid in up and up[pid] and up[pid] not in out and len(out) < 6:
        pid = up[pid]; out.append(pid)
    return out
def say(text, err=False):
    """text for whoever started the program: the terminal, or the file or program its output goes to; False: nobody there.
    Windows: the program has no console of its own - the starting terminal's is used"""
    text = text.rstrip('\n') + '\n'
    f = getattr(sys, '__stderr__' if err else '__stdout__', None)
    if f is not None:
        try: f.write(text); f.flush(); return True
        except (OSError, ValueError): return False
    if not IS_WIN:
        return False
    try:
        import ctypes, ctypes.wintypes as W
        k = ctypes.WinDLL('kernel32', use_last_error=True); k.GetStdHandle.restype = W.HANDLE; k.GetStdHandle.argtypes = [W.DWORD]
        k.GetFileType.argtypes = [W.HANDLE]
        k.WriteFile.argtypes = [W.HANDLE, ctypes.c_char_p, W.DWORD, ctypes.POINTER(W.DWORD), ctypes.c_void_p]
        h = k.GetStdHandle((-12 if err else -11) & 0xffffffff)
        if h and h != ctypes.c_void_p(-1).value and k.GetFileType(h) in (1, 3):   # (a file, a pipe)
            b, n = text.replace('\n', '\r\n').encode('utf-8'), W.DWORD(); return bool(k.WriteFile(h, b, len(b), ctypes.byref(n), None))
        for p in _parents(os.getpid()):
            if k.AttachConsole(p) or ctypes.get_last_error() == 5:   # (5: attached already)
                with open('CONOUT$', 'w', encoding='utf-8', errors='replace') as c: c.write('\n' + text)
                return True
    except Exception:   # noqa: no console, nothing said
        pass
    return False
def stop(text, code=2, quiet=False):
    """the program ends here, and why: in the terminal, else (started from a shortcut) in a window"""
    if not say('Vectrex_EMU: ' + text, err=True) and not quiet:
        try:
            import tkinter as tk
            from tkinter import messagebox
            r = tk.Tk(); r.withdraw(); messagebox.showerror('Vectrex_EMU', text); r.destroy()
        except Exception:   # noqa: no screen
            pass
    sys.exit(code)

# ------------------------------------------------------------------ settings by name
def full_name(name):
    """a setting's full name ('volume' -> 'display.volume'); Wrong: none of that name"""
    n = name.strip().lower().replace('-', '_')
    if n in NAMES: return n
    for g in ('display.', 'unit.'):
        if g + n in NAMES: return g + n
    near = difflib.get_close_matches(n.split('.')[-1], [k.split('.')[-1] for k in NAMES], 1)
    raise Wrong("no setting is called '%s'%s (--list-settings shows them all)" % (name.strip(), " - did you mean '%s'?" % near[0] if near else ''))
def value(name, text):
    """text as that setting's kind"""
    t, s = NAMES[name], str(text).strip()
    if len(s) > 1 and s[0] == s[-1] and s[0] in '"\'': s = s[1:-1]
    try:
        if t is bool:
            v = {'on': True, 'true': True, 'yes': True, '1': True, 'off': False, 'false': False, 'no': False, '0': False}[s.lower()]
        else:
            v = t(s.replace(',', '.') if t is float else s)
            if t is float and v != v: raise ValueError
    except (KeyError, ValueError):
        raise Wrong("%s: '%s' is not %s" % (name, s, {bool: 'on or off', int: 'a whole number', float: 'a number'}[t]))
    if name in CHOICES and v not in CHOICES[name]:
        raise Wrong("%s: '%s' - it can be %s" % (name, s, ', '.join(str(c) for c in CHOICES[name])))
    return v
def assign(text):
    """'name=value' -> (full name, value)"""
    if '=' not in text:
        raise Wrong("--set wants name=value, not '%s'" % text)
    n, v = text.split('=', 1); n = full_name(n); return n, value(n, v)
def put(d, name, v):
    """into settings as settings.json has them"""
    g, _, k = name.rpartition('.')
    if not g: d[k] = v; return
    if not isinstance(d.get(g), dict): d[g] = {}
    d[g][k] = v
def merge(d, new):
    for k, v in new.items():
        if isinstance(v, dict) and isinstance(d.get(k), dict): merge(d[k], v)
        else: d[k] = v
    return d
def read_settings(path):
    """a settings file: JSON - all of settings.json or only some of it - or plain lines, name = value (an INI; # and ;
    comments; [display] and [unit] sections or none). -> settings as settings.json has them"""
    try:
        text = open(path, encoding='utf-8-sig').read()
    except (OSError, UnicodeDecodeError) as e:
        raise Wrong('the settings file could not be read: %s (%s)' % (path, getattr(e, 'strerror', None) or 'not a text file'))
    if text.lstrip().startswith('{'):
        try: d = json.loads(text)
        except ValueError as e: raise Wrong('%s: not right JSON - %s' % (path, e))
        return d
    d, sect = {}, ''
    for i, ln in enumerate(text.splitlines(), 1):
        ln = ln.strip()
        if not ln or ln[0] in '#;': continue
        if ln[0] == '[' and ln[-1] == ']':
            s = ln[1:-1].strip().lower(); sect = s + '.' if s in ('display', 'unit') else ''; continue
        ln = re.split(r'\s[#;]', ln, maxsplit=1)[0]
        try:
            if '=' not in ln: raise Wrong("'%s' is not name = value" % ln)
            n, v = ln.split('=', 1); n = full_name(sect + n.strip() if sect and '.' not in n else n); put(d, n, value(n, v))
        except Wrong as e:
            raise Wrong('%s, line %d: %s' % (path, i, e))
    return d

# ------------------------------------------------------------------ the game
def _inside(path, inner, folder):
    """a game in a zip: unpacked into folder (kept: its saves lie beside it), its path"""
    try:
        with zipfile.ZipFile(path) as z:
            all_ = [i for i in z.infolist() if not i.is_dir() and i.filename.lower().endswith(GAMES)
                    and not os.path.basename(i.filename).startswith('.') and not i.filename.startswith('__MACOSX/')]
            if inner:
                w = inner.replace('\\', '/').lower()
                hit = [i for i in all_ if i.filename.lower() == w] or [i for i in all_ if os.path.basename(i.filename).lower() == w]
                if not hit: raise Wrong("no '%s' in %s" % (inner, path))
            else:
                hit = all_
                if not hit: raise Wrong('no Vectrex game in %s' % path)
                if len(hit) > 1:
                    raise Wrong('%d games in %s - say which: "%s#%s"' % (len(hit), path, path, hit[0].filename))
            data, name = z.read(hit[0]), os.path.basename(hit[0].filename.replace('\\', '/'))
    except (OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError, zlib.error) as e:
        raise Wrong('the zip could not be read: %s (%s)' % (path, e))
    out = os.path.join(folder, re.sub(r'[\\/:*?"<>|]', '_', name))
    try:
        if not (os.path.isfile(out) and open(out, 'rb').read() == data):
            os.makedirs(folder, exist_ok=True)
            with open(out, 'wb') as f: f.write(data)
    except OSError as e:
        raise Wrong('%s could not be unpacked: %s' % (name, e))
    return out
def find_game(name, root, unzip):
    """the game asked for: a path (from here, or from the program's folder), or just a name in the roms folder, with or
    without its ending; a zip with one game, or file.zip#game"""
    zname, _, inner = name.partition('#') if '.zip#' in name.lower() else (name, '', '')
    zname = os.path.expanduser(zname)
    for base in (os.getcwd(), root, os.path.join(root, 'roms')):
        p = os.path.abspath(os.path.join(base, zname))
        if os.path.isfile(p):
            return _inside(p, inner, unzip) if p.lower().endswith('.zip') else p
    want, best = os.path.basename(zname.replace('\\', '/')).lower(), None
    if want and not os.path.isabs(zname):
        for d, _, fs in os.walk(os.path.join(root, 'roms')):
            for f in sorted(fs):
                stem, ext = os.path.splitext(f.lower())
                if f.lower() == want or (stem == want and ext in GAMES + ('.zip',)):
                    p = os.path.join(d, f)
                    if best is None or p.count(os.sep) < best.count(os.sep): best = p
    if best: return _inside(best, inner, unzip) if best.lower().endswith('.zip') else best
    raise Wrong('the game was not found: %s' % name)

# ------------------------------------------------------------------ monitors
def monitors():
    """[(x, y, width, height, name)], the main one first"""
    out = []
    try:
        if IS_WIN:
            import ctypes, ctypes.wintypes as W
            class MI(ctypes.Structure):
                _fields_ = [('cb', W.DWORD), ('m', W.RECT), ('w', W.RECT), ('flags', W.DWORD), ('dev', W.WCHAR * 32)]
            try: ctypes.windll.shcore.SetProcessDpiAwareness(2)   # (real pixels, as the program's window)
            except Exception: pass   # noqa: set already, an old Windows
            u = ctypes.WinDLL('user32')
            CB = ctypes.WINFUNCTYPE(ctypes.c_int, W.HMONITOR, W.HDC, ctypes.POINTER(W.RECT), W.LPARAM)
            u.GetMonitorInfoW.argtypes = [W.HMONITOR, ctypes.c_void_p]; u.EnumDisplayMonitors.argtypes = [W.HDC, ctypes.c_void_p, CB, W.LPARAM]
            def one(h, dc, r, p):
                i = MI(); i.cb = ctypes.sizeof(i)
                if u.GetMonitorInfoW(h, ctypes.byref(i)):
                    out.append((not i.flags & 1, i.m.left, i.m.top, i.m.right - i.m.left, i.m.bottom - i.m.top, i.dev.replace('\\\\.\\', '')))
                return 1
            u.EnumDisplayMonitors(None, None, CB(one), 0)
        elif IS_MAC:
            from AppKit import NSScreen
            sc = NSScreen.screens(); h0 = sc[0].frame().size.height   # (the main one first; from the bottom up)
            for i, s in enumerate(sc):
                f = s.frame(); nm = s.localizedName() if hasattr(s, 'localizedName') else 'screen %d' % (i + 1)
                out.append((i > 0, int(f.origin.x), int(h0 - f.origin.y - f.size.height), int(f.size.width), int(f.size.height), str(nm)))
        else:
            import subprocess
            t = subprocess.run(['xrandr', '--listmonitors'], capture_output=True, text=True, timeout=5).stdout
            for m in re.finditer(r'^\s*\d+:\s+\+(\*?)(\S+)\s+(\d+)/\d+x(\d+)/\d+\+(-?\d+)\+(-?\d+)', t, re.M):
                out.append((not m[1], int(m[5]), int(m[6]), int(m[3]), int(m[4]), m[2]))
    except Exception:   # noqa: not known
        return []
    return [m[1:] for m in sorted(out)]

# ------------------------------------------------------------------ the options
EXAMPLES = r'''examples:
  Vectrex_EMU "roms/Berzerk.bin" --fullscreen --power on
  Vectrex_EMU berzerk --kiosk                          (a name from the roms folder; everything for a cabinet)
  Vectrex_EMU "C:\Games\Spike.zip" --kiosk --no-overlay
  Vectrex_EMU --settings arcade.ini "roms/Scramble.bin"

A settings file (--settings) holds only what should differ, one a line:   overlay is display.art_on
  volume = 0.8
  art_on = off
  smooth_motion = on
--list-settings shows every name with its value now. A copy of system/settings.json works too.'''
class _Parser(argparse.ArgumentParser):
    def error(self, message): raise Wrong(message + ' (--help shows the options)')
def parser():
    ap = _Parser(prog='Vectrex_EMU', usage='Vectrex_EMU [GAME] [options]', description='Vectrex_EMU - a Vectrex emulator. '
                 'Options that change a setting hold for this run only.', epilog=EXAMPLES, allow_abbrev=False, add_help=False,
                 formatter_class=lambda prog: argparse.RawDescriptionHelpFormatter(prog, max_help_position=30, width=110))
    ap.add_argument('rom', nargs='?', default=None, metavar='GAME', help='a game file, a zip with one (or file.zip#game), or a name from '
                    'the roms folder; none: the one played last')
    g = ap.add_argument_group('starting')
    g.add_argument('--kiosk', action='store_true', help='for launchers and cabinets: --fullscreen --power on --exit-on-esc --no-dialogs --no-deck, the picture as tall as the screen')
    g.add_argument('--no-cartridge', action='store_true', help='start without a game: the built-in Mine Storm')
    g.add_argument('--power', choices=('on', 'off'), help='the Vectrex switched on at the start, or off (turn its knob)')
    g.add_argument('--skip-intro', choices=('on', 'off'), nargs='?', const='on', help='straight into the game, without the Vectrex screen')
    g.add_argument('--port2', choices=PORT2, help='what is plugged into controller port 2')
    g.add_argument('--exit-on-esc', action='store_true', help='Esc closes the program (else: back to the window, then pause)')
    g.add_argument('--exit-after', type=float, metavar='SECONDS', help='close by itself')
    g.add_argument('--no-dialogs', action='store_true', help='no setup, update or other notes at the start; errors: in the terminal, and the exit code')
    g = ap.add_argument_group('window')
    g.add_argument('-f', '--fullscreen', action='store_true', default=None, help='full screen')
    g.add_argument('-w', '--window', action='store_true', help='in a window (with --kiosk)')
    g.add_argument('--monitor', type=int, metavar='N', help='on this monitor (1: the main one; --list-monitors)')
    g.add_argument('--geometry', metavar='WxH[+X+Y]', help='the window\'s size and place, in pixels')
    g.add_argument('--rotate', type=int, choices=(0, 90, 180, 270), help='the picture turned (a monitor on its side)')
    g.add_argument('--on-top', action='store_true', help='above other windows')
    g.add_argument('--no-deck', action='store_true', help='without the strip below the picture (knob, cartridge, figures)')
    g.add_argument('--height-mm', type=float, default=0, metavar='MM', help='the picture this tall on your monitor (190: as on the real Vectrex)')
    g.add_argument('--scale', type=float, default=1.0, metavar='X', help='the window this much larger or smaller than usual')
    g = ap.add_argument_group('picture and sound')
    g.add_argument('--overlay', metavar='on|off|FILE', help='the game\'s overlay, none, or this picture (.png, .art)')
    g.add_argument('--no-overlay', action='store_true', help='the same as --overlay off')
    g.add_argument('--quality', choices=QUALITY, help='a quality profile')
    g.add_argument('--volume', type=float, metavar='0-100', help='the volume knob, in percent (and switched on)')
    g.add_argument('--mute', action='store_true', help='no sound')
    g = ap.add_argument_group('settings')
    g.add_argument('--settings', metavar='FILE', help='these settings over yours: .ini lines (name = value) or JSON')
    g.add_argument('--set', action='append', default=[], metavar='NAME=VALUE', help='one setting; may be repeated')
    g.add_argument('--save-settings', action='store_true', help='keep them: in the --settings FILE (.json) as it is when you close, else in your own')
    g = ap.add_argument_group('online play')
    g.add_argument('--net-online', action='store_true', help='host this game through the meeting point: you get a code for player 2')
    g.add_argument('--net-join', default=None, metavar='CODE|ADDRESS[:PORT]', help='join as player 2')
    g.add_argument('--net-host', nargs='?', type=int, const=7744, default=None, metavar='PORT', help='host without the meeting point (UDP, 7744)')
    g.add_argument('--net-veclink', action='store_true', help='host a VecLink game (two consoles, a screen each)')
    g = ap.add_argument_group('information (shown in the terminal)')
    g.add_argument('-h', '--help', action='store_true', help='this')
    g.add_argument('--version', action='store_true', help='the version')
    g.add_argument('--list-settings', action='store_true', help='every setting --set knows, with its value now')
    g.add_argument('--list-monitors', action='store_true', help='the monitors, for --monitor')
    for a, k in (('--tk', dict(action='store_true')), ('--ideal', dict(action='store_true')), ('--demo', dict(type=float, default=0)),
                 ('--veclink', dict(default=None)), ('--veclink-partner', dict(type=int, default=0)), ('--session', dict(default=None))):
        ap.add_argument(a, help=argparse.SUPPRESS, **k)         # (tests, and Vectrex B of a VecLink pair - started by A)
    return ap
ALIAS = {'nooverlay': 'no-overlay', 'windowed': 'window', 'full-screen': 'fullscreen', 'config': 'settings', 'v': 'version', '?': 'help'}
def tidy(argv, ap):
    """-fullscreen and /? as people type them; what macOS adds itself (-psn_...) dropped"""
    known, out = {o for a in ap._actions for o in a.option_strings}, []
    for i, a in enumerate(argv):
        if a == '--': return out + argv[i:]
        if a.startswith('-psn_'): continue
        if a == '/?': a = '--help'
        m = re.match(r'^--?([A-Za-z?][A-Za-z0-9?-]*)(=.*)?$', a)
        if m and a not in known:
            n = m[1].lower(); n = ALIAS.get(n, n)
            if '--' + n in known: a = '--' + n + (m[2] or '')
        out.append(a)
    return out
def parse(argv):
    ap = parser(); a = ap.parse_args(tidy(argv, ap))
    if a.kiosk:
        a.power = a.power or 'on'; a.exit_on_esc = a.no_dialogs = a.no_deck = True
        if a.fullscreen is None: a.fullscreen = not a.window
    if a.window and a.fullscreen: raise Wrong('--window and --fullscreen together')
    a.fullscreen = bool(a.fullscreen)
    if a.no_overlay:
        if a.overlay not in (None, 'off'): raise Wrong('--no-overlay and --overlay together')
        a.overlay = 'off'
    if a.volume is not None and not 0 <= a.volume <= 100: raise Wrong('--volume goes from 0 to 100')
    if a.geometry and not re.match(r'^\d+x\d+([+-]-?\d+[+-]-?\d+)?$', a.geometry): raise Wrong("--geometry wants 1280x960 or 1280x960+100+50, not '%s'" % a.geometry)
    if a.exit_after is not None and a.exit_after <= 0: raise Wrong('--exit-after wants seconds')
    if a.no_cartridge and a.rom: raise Wrong('--no-cartridge and a game together')
    return a

# ------------------------------------------------------------------ this run's settings
def changes(a):
    """what the options change, as [(full name, value)]"""
    c = []
    if a.power: c.append(('start_on', a.power == 'on'))
    if a.skip_intro: c.append(('skip_boot', a.skip_intro == 'on'))
    if a.volume is not None:
        c.append(('display.volume', a.volume / 100.0))
        if not a.power: c.append(('start_on', a.volume > 0))
    if a.rotate is not None: c.append(('rotate', a.rotate))
    if a.on_top: c.append(('on_top', True))
    if a.geometry: c.append(('geometry', a.geometry))
    if a.no_deck: c += [('knob', False), ('cart', False), ('fps_counter', False)]
    if a.overlay: c.append(('display.art_on', a.overlay.lower() != 'off'))
    if a.overlay and a.overlay.lower() == 'on': c.append(('art_auto', True))
    return c + [assign(s) for s in a.set]
def session(a, own, epoch=2):
    """the settings file of this run: the player's own, or a copy with what the command line changes. (Settings kept for one
    game give way to it: asked for here and now)"""
    a.settings_own, a.settings_out = own, None
    ch, extra = changes(a), None
    if a.settings:
        p = os.path.abspath(os.path.expanduser(a.settings))
        if a.save_settings:
            if p.lower().endswith('.ini'): raise Wrong('--save-settings writes JSON: give the --settings file a .json name')
            a.settings_out = p
        extra = read_settings(p) if os.path.isfile(p) or not a.save_settings else {}
        if not isinstance(extra, dict): raise Wrong('%s: not a settings file' % p)
    a.over_display = {}
    if not (ch or extra is not None or a.quality or a.overlay or a.kiosk or a.port2):
        return own
    try: d = json.load(open(own, encoding='utf-8'))
    except (OSError, ValueError): d = {}
    if not isinstance(d, dict): d = {}
    new = {}
    for n, v in ch: put(new, n, v)
    kept = [x.get('display') for x in (extra or {}, new) if isinstance(x.get('display'), dict)]
    merge(merge(d, extra or {}), new)
    for k in kept: a.over_display.update(k)
    if a.port2:                                                 # (for this game, whatever it needs or had; else for every one)
        k, rom = 'off' if a.port2 == 'joystick' else a.port2, a.rom or d.get('last_rom')
        d['speech'] = k
        if rom: d['p2_games'] = dict(d.get('p2_games') or {}, **{os.path.basename(rom): k})
    if a.overlay and a.overlay.lower() == 'on':
        d['overlay_for'] = {k: v for k, v in (d.get('overlay_for') or {}).items() if v != 'none'}
    for g in (d.get('per_game') or {}).values():
        if isinstance(g, dict) and isinstance(g.get('look'), dict):
            if a.quality: g['look'] = {}
            for k in kept: g['look'].update(k)
    for g in ('display', 'unit'):                               # (not taken for an older version's defaults, renewed at a start)
        was = (d.get('defaults') or {}).get(g)
        if isinstance(was, dict):
            for x in (extra or {}, new):
                for k in (x.get(g) or {}): was.pop(k, None)
    if a.kiosk and not any('full_scale' in x for x in (extra or {}, new)): d['full_scale'] = 1.0   # (the whole height of the screen)
    d['settings_epoch'] = epoch
    if a.save_settings and not a.settings:                      # (kept: straight into the player's own)
        _write(own, d); return own
    folder = os.path.dirname(own); os.makedirs(folder, exist_ok=True)
    for f in os.listdir(folder):                                # (one that a crash left behind)
        p = os.path.join(folder, f)
        try:
            if f.startswith(SESSION) and time.time() - os.path.getmtime(p) > 2 * 86400: os.remove(p)
        except OSError: pass
    p = os.path.join(folder, '%s%d.json' % (SESSION, os.getpid())); _write(p, d); return p
def _write(path, d):
    try:
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True); t = path + '.tmp'
        with open(t, 'w', encoding='utf-8') as f: json.dump(d, f)
        os.replace(t, path)
    except OSError as e: raise Wrong('the settings could not be written: %s (%s)' % (path, e.strerror))
def finish(a):
    """the run is over: its settings kept where asked, the player's name online back into their own, the copy gone"""
    p, own = a.settings_f, a.settings_own
    if p == own or a.session: return
    try:
        d = json.load(open(p, encoding='utf-8'))
        if a.settings_out: _write(a.settings_out, {k: v for k, v in d.items() if k not in ('player_key', 'gamer_name', 'gamer_ok', 'report_email', 'recent', 'last_rom')})
        try: o = json.load(open(own, encoding='utf-8'))
        except (OSError, ValueError): o = {}
        new = {k: d[k] for k in MINE if d.get(k) and d[k] != o.get(k)}
        if new: o.update(new); _write(own, o)
    except (OSError, ValueError, Wrong) as e: say('Vectrex_EMU: %s' % e, err=True)
    try: os.remove(p)
    except OSError: pass

def listing(own):
    try: d = json.load(open(own, encoding='utf-8'))
    except (OSError, ValueError): d = {}
    out = []
    for n, t in NAMES.items():
        g, _, k = n.rpartition('.'); v = (d.get(g) or {} if g else d).get(k)
        s = '' if v is None else ('on' if v else 'off') if t is bool else ('%g' % v if t is float and isinstance(v, (int, float)) else str(v))
        k = {bool: 'on, off', int: 'whole number', float: 'number', str: 'text'}[t]
        out.append('%-24s = %-14s  %s' % (n, s, ', '.join(str(c) for c in CHOICES[n]) if n in CHOICES else k))
    return '\n'.join(out)
def start(own, root, folder, version, argv=None, epoch=2):
    """the command line read (sys.argv), the game found, this run's settings made -> the options; ends the program itself
    when something is not right, or when only information was asked for"""
    argv = sys.argv[1:] if argv is None else argv; quiet = any(x in ('--no-dialogs', '--kiosk', '-kiosk') for x in argv)
    try:
        a = parse(argv)
        if a.help: say(parser().format_help()); sys.exit(0)
        if a.version: say('Vectrex_EMU ' + version); sys.exit(0)
        if a.list_settings: say(listing(own)); sys.exit(0)
        if a.list_monitors:
            say('\n'.join('%d  %s  %d x %d at %d,%d%s' % (i, m[4], m[2], m[3], m[0], m[1], '  (main)' if i == 1 else '') for i, m in enumerate(monitors(), 1))
                or 'the monitors are not known here'); sys.exit(0)
        a.place = None
        if a.monitor is not None:
            ms = monitors()
            if ms and not 1 <= a.monitor <= len(ms): raise Wrong('there is no monitor %d: %d found (--list-monitors)' % (a.monitor, len(ms)))
            a.place = ms[a.monitor - 1][:4] if ms else None
        a.overlay_file = None
        if a.overlay and a.overlay.lower() not in ('on', 'off'):
            o = os.path.expanduser(a.overlay)
            a.overlay_file = next((os.path.abspath(p) for p in (o, os.path.join(root, o), os.path.join(root, 'overlays', o)) if os.path.isfile(p)), None)
            if not a.overlay_file: raise Wrong('the overlay was not found: %s' % a.overlay)
            if not a.overlay_file.lower().endswith(('.png', '.art')): raise Wrong('an overlay is a .png or .art file, not %s' % a.overlay)
        if a.rom: a.rom = find_game(a.rom, root, os.path.join(folder, 'unzipped'))
        a.settings_own, a.settings_out, a.over_display = own, None, {}
        a.settings_f = a.session or session(a, own, epoch)
        return a
    except Wrong as e:
        stop(str(e), 2, quiet)
