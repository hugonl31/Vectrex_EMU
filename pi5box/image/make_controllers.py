#!/usr/bin/env python3
"""make_controllers.py SDL_DB RETROARCH_UDEV_DIR OUT - the box's list of controllers, in SDL's form: SDL_GameControllerDB's Linux lines, then
RetroArch's Linux presets (retroarch-joypad-autoconfig/udev) for the USB controllers that list does not have. Both number buttons and axes from the
kernel's codes; for a controller whose codes begin at BTN_JOYSTICK (0x120) or above - all but a few - the numbers are the same."""
import glob, os, re, sys
db, ra, out = sys.argv[1:4]
lines = [l.strip() for l in open(db, encoding='utf8') if 'platform:Linux' in l and not l.startswith('#')]
have = {l[8:12] + l[16:20] for l in lines}                    # (vendor, product; as the GUID has them, low byte first)
B = {'b': 'a', 'a': 'b', 'y': 'x', 'x': 'y', 'select': 'back', 'start': 'start', 'l': 'leftshoulder', 'r': 'rightshoulder', 'l2': 'lefttrigger', 'r2': 'righttrigger',
     'l3': 'leftstick', 'r3': 'rightstick', 'up': 'dpup', 'down': 'dpdown', 'left': 'dpleft', 'right': 'dpright', 'menu_toggle': 'guide'}
HAT = {'up': 1, 'right': 2, 'down': 4, 'left': 8}
def le(n): return '%02x%02x' % (n & 255, n >> 8)
def one(v):
    m = re.fullmatch(r'h(\d+)(up|down|left|right)', v)
    return 'h%s.%d' % (m[1], HAT[m[2]]) if m else 'b' + v if v.isdigit() else None
# (ours: a Vectrex's own controller through the Vectrex_USB adapter - github.com/hugonl31/Vectrex_USB, an Arduino Micro: buttons 1 2 3 4 = Y X B A)
OWN = ['03000000412300003780000000000000,Vectrex controller (Vectrex_USB),x:b0,y:b1,a:b2,b:b3,leftx:a0,lefty:a1,platform:Linux,']
lines = [l for l in lines if l[8:12] + l[16:20] != '41233780']; have.add('41233780')
new = []; skipped = 0
for fn in sorted(glob.glob(os.path.join(ra, '*.cfg'))):
    c = {}
    for l in open(fn, encoding='utf8', errors='replace'):
        m = re.match(r'\s*(input_\w+)\s*=\s*"([^"]*)"', l)
        if m: c[m[1]] = m[2]
    try: ids = [(int(c['input_vendor_id' + s]), int(c['input_product_id' + s])) for s in ('', '_alt1', '_alt2', '_alt3') if 'input_vendor_id' + s in c and 'input_product_id' + s in c]
    except ValueError: ids = []
    f = {}
    for r, s in B.items():
        v = one(c.get('input_%s_btn' % r, '')); a = c.get('input_%s_axis' % r, '')
        if not v and re.fullmatch(r'[+-]\d+', a): v = 'a' + a[1:] if r in ('l2', 'r2') else a[0] + 'a' + a[1:]
        if v: f[s] = v
    for r, s in (('l_x', 'leftx'), ('l_y', 'lefty'), ('r_x', 'rightx'), ('r_y', 'righty')):
        p, m = c.get('input_%s_plus_axis' % r, ''), c.get('input_%s_minus_axis' % r, '')
        if re.fullmatch(r'[+-]\d+', p) and re.fullmatch(r'[+-]\d+', m) and p[1:] == m[1:] and p[0] != m[0]: f[s] = 'a' + p[1:] + ('~' if p[0] == '-' else '')
    # (a direction's axis that is the stick's too: the stick alone)
    for d in ('dpup', 'dpdown', 'dpleft', 'dpright'):
        if f.get(d, 'b')[0] in '+-' and any(f.get(s, '').rstrip('~') == f[d][1:] for s in ('leftx', 'lefty')): del f[d]
    if 'a' not in f or 'b' not in f or not ids: skipped += 1; continue
    name = re.sub(r'[,\r\n]', ' ', c.get('input_device_display_name') or c.get('input_device') or os.path.basename(fn)[:-4]).strip()
    for v, p in ids:
        if not 0 < v < 65536 or not 0 <= p < 65536: continue
        k = le(v) + le(p)
        if k in have: continue
        have.add(k); new.append('03000000%s0000%s000000000000,%s,%s,platform:Linux,' % (le(v), le(p), name, ','.join('%s:%s' % x for x in sorted(f.items()))))
with open(out, 'w', encoding='utf8', newline='\n') as o:
    o.write('# Vectrex_EMU\'s own\n' + '\n'.join(OWN) + '\n# SDL_GameControllerDB (zlib licence, (C) Sam Lantinga), the Linux lines\n' + '\n'.join(lines) + '\n# from RetroArch\'s presets (retroarch-joypad-autoconfig, MIT licence, (C) 2019 The RetroArch team)\n' + '\n'.join(new) + '\n')
print('%d from SDL\'s list, %d more from RetroArch\'s (%d presets without a USB number or buttons)' % (len(lines), len(new), skipped))
