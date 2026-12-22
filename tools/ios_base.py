"""ios_base.py [OUT] - the files the App Store build of the iPhone / iPad app carries inside it (ios/Base, a folder in its
bundle; VXApp.m vxa_base_install copies it into the app's folder once a version), as the Android app's base.zip
(libretro/package_android.sh's package): the Vectrex's BIOS, the GPU pictures, the UVMC2's folder (Bad Apple, Malban's,
with his permission), the included games (Last Human, its UVMC2 edition, the UVMC2 Movie Player) and the overlays.

The overlays: only those the App Store build may carry (2026-12-20) - Libretro's overlay-borders (MIT, its licence
beside them), this project's adaptations of them and its own designs. The others (Tony Holcomb's, Mike Chambers',
Sean Kelly's, Duimon's, Alan Steremberg's conversions...) are their makers': not in it without their permission.
Copyright (c) 2026 Hugo Bokhorst. Part of Vectrex_EMU; see LICENSE.md."""
import glob
import os
import shutil
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(R, 'ios', 'Base')
J = os.path.join('system', 'vectrex_emu')

# (overlays/CREDITS.md: Libretro, or this project's adaptation of a Libretro design, or this project's own)
STORE_OVERLAYS = (
    'Armor Attack.art', 'Armor Attack (alt).art', 'Bedlam.art', 'Berzerk.art', 'Blitz! Action Football.art',
    'Clean Sweep.art', 'Cosmic Chasm.art', 'Dark Tower.art', 'Flipper Pinball.art', 'Fortress of Narzod.art',
    'Heads-Up Action Soccer.art', 'HyperChase Auto Race.art', 'Mine Storm (built in).art', 'Mine Storm (blue).art',
    'Mine Storm (blue grid).art', 'Mine Storm (cyan grid).art', 'Mine Storm (strategy).art', 'Mine Storm II.art',
    'Narrow Escape 2D.art', "Pitcher's Duel.art", 'Polar Rescue.art', 'Rip Off.art', 'Scramble.art', 'Solar Quest.art',
    'Space Wars.art', 'Spike.art', 'Spike (purple).art', 'Spinball.art', 'Star Castle.art', 'StarHawk.art', 'Star Ship.art',
    'Star Trek - The Motion Picture.art', 'Telengard.art', 'Tour De France.art', 'Web Wars.art',
    'Vectorblade.art',                              # (Jacek Selanski's design: its licence grants Vectorblade overlays)
    # (Spike (purple): Duimon's, his yes 2026-12-21 - GitHub Duimon/Duimon-Mega-Bezel#20)
    'CREDITS.md', 'LICENSE-libretro-overlay-borders.txt')


def put(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    sysd = os.path.join(OUT, J)
    put(os.path.join(R, 'system', 'bios.bin'), os.path.join(sysd, 'bios.bin'))
    put(os.path.join(R, 'package', 'system', 'README-speech.txt'), os.path.join(sysd, 'README-speech.txt'))
    for f in ('case_scratch.png', 'glass_light.bin'):
        put(os.path.join(R, 'libretro', 'gpu', f), os.path.join(sysd, 'gpu', f))
    missing = [f for f in STORE_OVERLAYS if not os.path.isfile(os.path.join(R, 'overlays', f))]
    if missing:
        sys.exit('ios_base: overlays not found (renamed?): %s' % ', '.join(missing))
    for f in STORE_OVERLAYS:
        put(os.path.join(R, 'overlays', f), os.path.join(sysd, 'overlays', f))
    for p in glob.glob(os.path.join(R, 'package', 'overlays', '*.png')):      # (Last Human's own)
        put(p, os.path.join(sysd, 'overlays', os.path.basename(p)))
    for p in glob.glob(os.path.join(R, 'ios', 'overlays', '*.png')):          # (this project's own: tools/make_store_overlays.py)
        put(p, os.path.join(sysd, 'overlays', os.path.basename(p)))
    shutil.copytree(os.path.join(R, 'package', 'uvmc2'), os.path.join(sysd, 'uvmc2'))
    for p in glob.glob(os.path.join(R, 'package', 'roms', '*.bin')) + glob.glob(os.path.join(R, 'package', 'roms', '*.um2')):
        put(p, os.path.join(OUT, 'roms', os.path.basename(p)))
    n = sum(len(fs) for _, _, fs in os.walk(OUT))
    size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(OUT) for f in fs)
    print('ios_base: %d files, %.1f MB in %s' % (n, size / 1e6, OUT))


if __name__ == '__main__':
    main()
