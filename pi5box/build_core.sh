#!/bin/bash
# build_core.sh SOURCE_DIR OUT.so - the libretro core for the Raspberry Pi 5, built under WSL with the NDK's clang against the Pi's own libraries
set -e
SR=$HOME/pi5root; BIN=$HOME/android-ndk-r27c/toolchains/llvm/prebuilt/linux-x86_64/bin
PB=$(cd "$(dirname "$0")"; pwd)
cd "$1/libretro"; C=../src/core
SRC="libretro_vx.c $PB/net_api.c $C/state/state_vecx.c $C/state/state_e6809.c $C/state/state_e8910.c $C/state/state_core.c $C/cm33.c $C/rp2350.c $C/host.c $C/arm11.c $C/usbhost.c"
G=$(ls -d $SR/usr/lib/gcc/aarch64-linux-gnu/*/)
mkdir -p $HOME/pi5obj; cd "$1/libretro"
for f in $SRC; do o=$HOME/pi5obj/$(basename $f .c).o
  $BIN/clang --target=aarch64-linux-gnu --sysroot=$SR -mcpu=cortex-a76 -O3 -fPIC -w -ffp-contract=off -fgnu89-inline -fvisibility=hidden -I$C -I. -DVX_RETROARCH $EXTRA -c $f -o $o & done; wait
$BIN/clang --target=aarch64-linux-gnu --sysroot=$SR -B$G -L$G -fuse-ld=lld -shared -o $HOME/pi5obj/core.so $HOME/pi5obj/*.o -Wl,--version-script=$PB/exports.map -lm -Wl,--unresolved-symbols=ignore-all
cp $HOME/pi5obj/core.so "$2"; ls -l "$2"
