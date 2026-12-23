#!/usr/bin/env python3
"""tools/cmdline_test.py - the command line (src/frontend/cmdline.py) tested without a window: options, settings files, the game
search, zips, this run's settings. With a built program as argument (python tools/cmdline_test.py <Vectrex_EMU[.exe]>) that
one's too: its texts, its exit codes - the release builds run it on Windows, macOS and Linux (build.yml)."""
import json, os, shutil, subprocess, sys, tempfile, zipfile
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); sys.path.insert(0, os.path.join(R, 'src', 'frontend'))
import cmdline as C
bad = 0
def ok(what, got, want=True):
    global bad
    if got != want: bad += 1; print('FAIL %s\n     got  %r\n     want %r' % (what, got, want))
def wrong(what, f, part):
    try: r = f()
    except C.Wrong as e: ok(what, part.lower() in str(e).lower() or str(e))
    else: ok(what, r, 'an error with "%s"' % part)
T = tempfile.mkdtemp(prefix='vxcmd_'); root = os.path.join(T, 'prog'); w = lambda p, b: (os.makedirs(os.path.dirname(p), exist_ok=True), open(p, 'wb').write(b), p)[2]
J = lambda p: json.load(open(p, encoding='utf-8'))
try:
    own = os.path.join(root, 'system', 'settings.json')
    OWN = dict(display=dict(volume=0.5, art_on=True, trail=1.1), unit=dict(hv=5.8), start_on=False, knob=True, rotate=0, last_rom='x', player_key='KEY', gamer_name='',
               per_game={'Spike': dict(look=dict(volume=0.2, art_on=False, trail=1.3), controls={})}, overlay_for={'Spike': 'none', 'Bedlam': 'b.png'},
               defaults=dict(display=dict(volume=1.0, art_on=True), unit=dict(hv=5.8)), settings_epoch=2)
    w(own, json.dumps(OWN).encode())
    g1 = w(os.path.join(root, 'roms', 'Berzerk.bin'), b'g GCE 1'); g2 = w(os.path.join(root, 'roms', 'Homebrew', 'My Game.vec'), b'g GCE 2')
    # the options
    P = C.parse
    a = P(['x.bin']); ok('plain', (a.rom, a.fullscreen, a.power, a.exit_on_esc, a.settings), ('x.bin', False, None, False, None))
    for f in ('--fullscreen', '-f', '-fullscreen', '--full-screen', '-FULLSCREEN'): ok(f, P(['x.bin', f]).fullscreen)
    ok('/?', P(['/?']).help); ok('-nooverlay', P(['-nooverlay']).overlay, 'off'); ok('mac extra', P(['-psn_0_123', 'x.bin']).rom, 'x.bin')
    a = P(['x', '--kiosk']); ok('kiosk', (a.fullscreen, a.power, a.exit_on_esc, a.no_dialogs, a.no_deck), (True, 'on', True, True, True))
    a = P(['x', '--kiosk', '--window', '--power', 'off']); ok('kiosk, but', (a.fullscreen, a.power), (False, 'off'))
    ok('skip intro', [P(['x', '--skip-intro']).skip_intro, P(['x', '--skip-intro', 'off']).skip_intro], ['on', 'off'])
    ok('online', (P(['a.bin', '--net-online']).net_online, P(['--net-join', 'KRAVE']).net_join, P(['a.bin', '--net-host']).net_host), (True, 'KRAVE', 7744))
    wrong('unknown', lambda: P(['--fulscreen']), 'unrecognized'); wrong('both', lambda: P(['-f', '-w']), 'together'); wrong('volume', lambda: P(['--volume', '120']), '0 to 100')
    wrong('geometry', lambda: P(['--geometry', 'big']), '1280x960'); ok('geometry', P(['--geometry', '800x600+10-20']).geometry, '800x600+10-20')
    # settings by name
    ok('names', [C.full_name(n) for n in ('volume', 'Display.Volume', 'smooth-motion', 'hv')], ['display.volume', 'display.volume', 'smooth_motion', 'unit.hv'])
    wrong('a slip', lambda: C.full_name('volum'), "did you mean 'volume'"); wrong('no number', lambda: C.assign('volume=loud'), 'number'); wrong('no choice', lambda: C.assign('rotate=45'), '0, 90')
    ok('values', [C.assign(x)[1] for x in ('art_on=off', 'volume=0,8', 'rotate=90', 'jack_mode="clean"', 'phosphor=1')], [False, 0.8, 90, 'clean', True])
    ini = w(os.path.join(T, 'arcade.ini'), b'\xef\xbb\xbf# cabinet\r\n[display]\r\nvolume = 0.8  ; loud\r\nart_on=off\r\n[other]\r\nsmooth_motion = on\r\nunit.hv = 6\r\n')
    ok('ini', C.read_settings(ini), dict(display=dict(volume=0.8, art_on=False), smooth_motion=True, unit=dict(hv=6.0)))
    wrong('ini line', lambda: C.read_settings(w(os.path.join(T, 'b.ini'), b'volume=1\nvolumee=2\n')), 'line 2'); wrong('json', lambda: C.read_settings(w(os.path.join(T, 'b.json'), b'{"a":')), 'JSON')
    wrong('no file', lambda: C.read_settings(os.path.join(T, 'none.ini')), 'could not be read')
    # the game
    find = lambda n: C.find_game(n, root, os.path.join(T, 'unz')); here = os.getcwd(); os.chdir(T)
    ok('by name', find('berzerk'), g1); ok('by file', find('Berzerk.bin'), g1); ok('from the folder', find('roms/Berzerk.bin'), g1); ok('deeper', find('my game'), g2); ok('whole path', find(g2), g2)
    wrong('no game', lambda: find('nothing'), 'not found'); wrong('no path', lambda: find(os.path.join(T, 'no', 'Berzerk.bin')), 'not found')
    z = os.path.join(T, 'one.zip')
    with zipfile.ZipFile(z, 'w') as f: f.writestr('dir/One.bin', b'g GCE one'); f.writestr('__MACOSX/dir/._One.bin', b'x'); f.writestr('read.txt', b'x')
    p = find(z); ok('zip', (os.path.basename(p), open(p, 'rb').read()), ('One.bin', b'g GCE one')); open(p + '.sav', 'w').close(); find(z); ok('its save stays', os.path.exists(p + '.sav'))
    z2 = os.path.join(T, 'two.zip')
    with zipfile.ZipFile(z2, 'w') as f: f.writestr('A.bin', b'a'); f.writestr('B.bin', b'b')
    wrong('zip of two', lambda: find(z2), 'say which'); ok('zip#game', os.path.basename(find(z2 + '#b.bin')), 'B.bin'); wrong('zip#none', lambda: find(z2 + '#c.bin'), "no 'c.bin'")
    wrong('broken zip', lambda: find(w(os.path.join(T, 'br.zip'), b'PK nonsense')), 'could not be read'); os.chdir(here)
    # this run's settings
    def run(*v):
        a = C.start(own, root, T, 'v9', list(v)); return a, J(a.settings_f)
    a, d = run('berzerk', '--fullscreen'); ok('nothing changed: the own ones', a.settings_f, own)
    a, d = run('berzerk', '--overlay', 'off', '--volume', '80', '--set', 'smooth_motion=off')
    ok('a copy', a.settings_f != own and os.path.dirname(a.settings_f) == os.path.dirname(own)); ok('changed', (d['display'], d['start_on'], d['smooth_motion']), (dict(volume=0.8, art_on=False, trail=1.1), True, False))
    ok("over a game's own", d['per_game']['Spike']['look'], dict(volume=0.8, art_on=False, trail=1.3)); ok('own ones untouched', J(own), OWN)
    d['player_key'] = 'NEW'; d['display']['volume'] = 0.1; w(a.settings_f, json.dumps(d).encode()); C.finish(a)
    ok('after it', (os.path.exists(a.settings_f), J(own)['player_key'], J(own)['display']['volume']), (False, 'NEW', 0.5)); w(own, json.dumps(OWN).encode())
    a, d = run('--settings', ini, '--volume', '30'); ok('a file, then the options', (d['display']['volume'], d['unit']['hv'], d['display']['trail']), (0.3, 6.0, 1.1)); C.finish(a)
    a, d = run('Spike', '--overlay', 'on') if w(os.path.join(root, 'roms', 'Spike.bin'), b'g GCE') else None; ok('overlay on', (d['overlay_for'], d['per_game']['Spike']['look']['art_on']), ({'Bedlam': 'b.png'}, True)); C.finish(a)
    a, d = run('berzerk', '--port2', 'lightpen'); ok('port 2', (d['p2_games'], d['speech']), ({'Berzerk.bin': 'lightpen'}, 'lightpen')); C.finish(a)
    ov = w(os.path.join(root, 'overlays', 'Mine.png'), b'x'); a, d = run('berzerk', '--overlay', 'Mine.png'); ok('overlay file', (a.overlay_file, d['display']['art_on']), (ov, True)); C.finish(a)
    keep = os.path.join(T, 'cab.json'); a, d = run('--settings', keep, '--save-settings', '--mute', '--rotate', '90'); C.finish(a); k = J(keep); ok('kept in a new file', (k['rotate'], 'player_key' in k, J(own) == OWN), (90, False, True))
    a, d = run('--rotate', '270', '--save-settings'); ok('kept in the own', (a.settings_f, J(own)['rotate']), (own, 270)); w(own, json.dumps(OWN).encode())
    a, d = run('--kiosk'); ok('kiosk', (d['knob'], d['cart'], d['fps_counter'], d['start_on']), (False, False, False, True)); C.finish(a)
    os.remove(own); a, d = run('--volume', '50'); ok('the first start of all', d['display'], dict(volume=0.5)); C.finish(a); ok('no settings left behind', [f for f in os.listdir(os.path.dirname(own))], [])
    ok('every choice is a setting', [n for n in C.CHOICES if n not in C.NAMES], []); ok('help', all(x in C.parser().format_help() for x in ('--kiosk', '--settings', 'examples:')))
    # the program itself
    if len(sys.argv) > 1:
        exe = [os.path.abspath(sys.argv[1])] if not sys.argv[1].endswith('.py') else [sys.executable, os.path.abspath(sys.argv[1])]
        def prog(*v):
            r = subprocess.run(exe + list(v), stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, timeout=90, cwd=T); return r.returncode, r.stdout.decode('utf-8', 'replace'), r.stderr.decode('utf-8', 'replace')
        c, o, e = prog('--version'); ok('program: --version', (c, o.strip()), (0, 'Vectrex_EMU ' + open(os.path.join(R, 'VERSION')).read().strip()))
        c, o, e = prog('--help'); ok('program: --help', (c, '--kiosk' in o), (0, True)); c, o, e = prog('--list-settings'); ok('program: --list-settings', (c, 'display.volume' in o), (0, True))
        c, o, e = prog('--no-dialogs', 'no such game'); ok('program: no such game', (c, 'not found' in e), (2, True)); c, o, e = prog('--no-dialogs', '--bogus'); ok('program: a wrong option', (c, 'unrecognized' in e), (2, True))
        print('the program: ' + ' '.join(exe))
finally:
    os.chdir(R); shutil.rmtree(T, ignore_errors=True)
print('FAILED: %d' % bad if bad else 'all passed'); sys.exit(1 if bad else 0)
