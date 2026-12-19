"""uvp.py - a Universal Vectrex Package (.uvp: tullulah's uvmc2-sdk, MIT - docs/uvp.md) played as it is: loading one
installs it on the UVMC2's card folder the way the card's own installer (installer.um2, uvm2-sdk/uvm2_uvp.c) does -
uvmc2/<name>.um2 and gamedata/<path> at the card's top, roms/<path> in roms/, the record .uvp/<id>.toml (the
manifest without its [[file]] list, then [installed] files / bytes) - and the installed .um2 is what runs. So the
installer's list and its uninstall know the game, and the card is the one a real cartridge would have.

Unlike the installer, the package stays where it is (the player's library), and a file already on the card as the
package has it is not written again: a second load changes nothing, and the card's image is not built anew. A new
version takes away what the old one had and this one does not (as the installer's reinstall) - never roms/ (the
romset is the card's, not the game's). libretro/uvp.c is the same in C, for the core (RetroArch, the apps, EmuVR)."""
import os
import re
import shutil
import zipfile
import zlib

MAP = (('uvmc2/', ''), ('gamedata/', ''), ('roms/', 'roms/'))   # (the UVMC2's - uvm2_uvp.c's MAP)
RECORDS = '.uvp'


def _dest(inner):
    for a, b in MAP:
        if inner.startswith(a) and len(inner) > len(a):
            return b + inner[len(a):]
    return None


def _safe(rel):
    """a path on the card: relative, '/' between, no '..' (a package cannot write outside the card)"""
    return bool(rel) and not rel.startswith('/') and '\\' not in rel and ':' not in rel and \
        all(p not in ('', '.', '..') for p in rel.split('/'))


def _toml(text):
    """the manifest's string keys, {table: {key: value}} ([[file]] / [[entry]] tables skipped)"""
    out, t = {}, ''
    for ln in text.splitlines():
        s = ln.strip()
        if not s or s.startswith('#'):
            continue
        if s.startswith('[['):
            t = None
            continue
        if s.startswith('['):
            t = s.strip('[]').strip()
            out.setdefault(t, {})
            continue
        if t is None:
            continue
        m = re.match(r'''([A-Za-z0-9_-]+)\s*=\s*(?:"((?:[^"\\]|\\.)*)"|'([^']*)')''', s)
        if m:
            v = m.group(2)
            v = v.replace('\\"', '"').replace('\\\\', '\\') if v is not None else m.group(3)
            out.setdefault(t, {})[m.group(1)] = v
    return out


def _crc(path):
    c = 0
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            c = zlib.crc32(b, c)
    return c & 0xFFFFFFFF


def _remove(card, rel):
    """a file of an old version, and the folders that leaves empty (not the card's top)"""
    try:
        os.remove(os.path.join(card, *rel.split('/')))
    except OSError:
        return
    parts = rel.split('/')[:-1]
    while parts:
        try:
            os.rmdir(os.path.join(card, *parts))
        except OSError:
            break
        parts.pop()


def install(pkg, card):
    """the .uvp onto the card folder -> the installed .um2's path; ValueError (a message) when it cannot be played"""
    try:
        z = zipfile.ZipFile(pkg)
    except (zipfile.BadZipFile, OSError) as e:
        raise ValueError('not a readable .uvp package (%s)' % e)
    with z:
        try:
            man = z.read('manifest.toml').decode('utf-8', 'replace')
        except KeyError:
            raise ValueError('no manifest.toml in it: not a .uvp package')
        m = _toml(man)
        pid = m.get('package', {}).get('id', '')
        tg = m.get('targets', {}).get('uvmc2')
        if not pid or not _safe(pid) or '/' in pid:
            raise ValueError('a package without an id')
        if not tg:
            has = ', '.join(sorted(m.get('targets', {})))
            raise ValueError('this package has no UVMC2 game' + (' (only %s)' % has if has else ''))
        files = []                                              # (the zip's entry, its path on the card)
        for zi in z.infolist():
            if zi.is_dir():
                continue
            d = _dest(zi.filename)
            if d is None:
                continue
            if not _safe(d):
                raise ValueError('a file with a bad path in it: %s' % zi.filename)
            files.append((zi, d))
        game = _dest(tg)
        if game is None or game not in [d for _, d in files]:
            raise ValueError('its UVMC2 game (%s) is not in it' % tg)
        i = man.find('\n[[file]]')
        rec = (man[:i + 1] if i >= 0 else man) + '\n[installed]\nfiles = [' + ', '.join('"%s"' % d for _, d in files) + \
            ']\nbytes = %d\n' % sum(zi.file_size for zi, _ in files)
        rp = os.path.join(card, RECORDS, pid + '.toml')
        try:
            old = open(rp, encoding='utf-8', errors='replace').read()
        except OSError:
            old = None
        if old:                                                 # (a new version: the old one's files it no longer has)
            k = old.find('\n[installed]')
            f = re.search(r'files\s*=\s*\[(.*?)\]', old[k:], re.S) if k >= 0 else None
            now = {d.lower() for _, d in files}
            for o in re.findall(r'"((?:[^"\\]|\\.)*)"', f.group(1)) if f else []:
                o = o.lstrip('/')
                if _safe(o) and o.lower() not in now and not o.lower().startswith('roms/'):
                    _remove(card, o)
        for zi, d in files:
            dst = os.path.join(card, *d.split('/'))
            try:
                if os.path.getsize(dst) == zi.file_size and _crc(dst) == zi.CRC:
                    continue                                    # (there as the package has it: not written again)
            except OSError:
                pass
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            tmp = dst + '.uvp-part'
            try:
                with z.open(zi) as s, open(tmp, 'wb') as o:     # (zipfile checks the CRC)
                    shutil.copyfileobj(s, o, 1 << 20)
                os.replace(tmp, dst)
            except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError) as e:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
                raise ValueError('%s could not be installed (%s)' % (d, e))
        if old is None or not old.startswith(rec):              # (the installer's own record: timings after it - kept)
            os.makedirs(os.path.dirname(rp), exist_ok=True)
            with open(rp, 'w', encoding='utf-8', newline='\n') as o:
                o.write(rec)
    return os.path.join(card, *game.split('/'))
