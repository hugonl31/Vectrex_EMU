#!/bin/sh
# Build dist-mac/Vectrex_EMU.app on macOS for Intel and Apple Silicon (universal2): the core with clang
# for both, the program with PyInstaller from the python.org universal2 Python
# (python3 -m pip install pyinstaller pyobjc-framework-Cocoa pysdl2 pysdl2-dll). The BIOS is not built
# in: it goes in a system folder next to the app (system/bios.bin).
set -e
cd "$(dirname "$0")"
PY=${PY:-python3}
mkdir -p core build
# SDL2 (controllers, sound) from pysdl2-dll, as build/sdllib/libSDL2.dylib: its own folder in the app (the
# pysdl2-dll package's SDL2 folder would clash with the sdl2 package on the Mac's case-insensitive disk)
mkdir -p build/sdllib
cp "$("$PY" -c "import sdl2dll, os; print(os.path.join(sdl2dll.get_dllpath(), 'SDL2.framework', 'Versions', 'A', 'SDL2'))")" build/sdllib/libSDL2.dylib
clang -O2 -w -ffp-contract=off -fgnu89-inline -arch arm64 -arch x86_64 -mmacosx-version-min=10.13 -o core/vectrex_core \
  src/core/vtest.c src/core/vecx.c src/core/e6809.c src/core/e8910.c src/core/cm33.c src/core/rp2350.c src/core/host.c src/core/arm11.c src/core/usbhost.c -lm -pthread
clang -O2 -w -shared -fPIC -arch arm64 -arch x86_64 -mmacosx-version-min=10.13 -Ilibretro -o build/libvxgenart.dylib libretro/genart.c   # (the library's drawn cartridges / boxes: genart.py)
# (the renderer's line build and Smooth motion in C - without it the numpy way, ~10 x slower: GitHub issue 6; no fused
#  multiply-add - Apple Silicon has it: numpy's results)
clang -O2 -w -shared -fPIC -ffp-contract=off -arch arm64 -arch x86_64 -mmacosx-version-min=10.13 -o build/libvxbuild.dylib src/frontend/native/vxbuild.c src/frontend/native/vxsmooth.c
"$PY" -c "import os;os.makedirs('build',exist_ok=True);open('build/BUILD_INFO','w').write(('GitHub '+os.environ['GITHUB_SHA'][:7]) if os.environ.get('GITHUB_ACTIONS') else 'local build')"   # (where it was built: the debug report)
[ -f build/ffmpeg/ffmpeg ] || "$PY" tools/get_ffmpeg.py mac build/ffmpeg/ffmpeg   # (Record: videos and snapshots - inside the app)
"$PY" -m PyInstaller --noconfirm --windowed --target-arch universal2 --name Vectrex_EMU \
  --osx-bundle-identifier io.github.hugonl31.vectrexemu --distpath dist-mac --workpath build/pyi-mac \
  --specpath build --paths src/frontend --exclude-module sdl2dll --exclude-module sdl2.test --exclude-module sdl2.examples --add-binary "$PWD/build/sdllib/libSDL2.dylib:sdllib" \
  --add-binary "$PWD/core/vectrex_core:core" --add-binary "$PWD/build/libvxgenart.dylib:native" --add-binary "$PWD/build/libvxbuild.dylib:native" --add-binary "$PWD/build/ffmpeg/ffmpeg:ffmpeg" --add-data "$PWD/sounds/on.wav:sounds" \
  --add-data "$PWD/sounds/off.wav:sounds" --add-data "$PWD/icons/vectrex_emu.png:icons" --add-data "$PWD/VERSION:." --add-data "$PWD/build/BUILD_INFO:." src/frontend/vectrex_emu.py
echo built dist-mac/Vectrex_EMU.app
