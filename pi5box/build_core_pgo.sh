#!/bin/bash
# build_core_pgo.sh gen|use SOURCE_DIR OUT.so PROFILE [flags] - as build_core.sh, with a profile of real games (Mine Storm, Vectrexians, Vectorblade, Doom, Quake, PiTrex on the Pi 5,
# 2026-12-26): "gen" builds a core that writes one (LLVM_PROFILE_FILE=x.profraw, then llvm-profdata merge), "use" the fast one. A sixth less time a refresh, the same output to the byte
PB=$(cd "$(dirname "$0")"; pwd); U=; [ "$1" = gen ] && U="-Wl,-u,__llvm_profile_runtime"; M=$1; S=$2; O=$3; PR=$4; shift 4; SR=$HOME/pi5root; T=$HOME/android-ndk-r27c/toolchains/llvm/prebuilt/linux-x86_64; BIN=$T/bin; D=$HOME/pi5pgo_$M; mkdir -p $D; rm -f $D/*.o; cd "$S/libretro"; C=../src/core
G=$(ls -d $SR/usr/lib/gcc/aarch64-linux-gnu/*/); L=
if [ $M = gen ]; then P="-fprofile-generate -fprofile-update=atomic"; L=$(find $T -name "libclang_rt.profile-aarch64-android.a" | head -1); echo "runtime: $L"; printf 'extern int *__errno_location (void); int *__errno (void) { return __errno_location (); } char __sF[4096];\n' > $D/sh.c; $BIN/clang --target=aarch64-linux-gnu --sysroot=$SR -fPIC -c $D/sh.c -o $D/sh.o; fi
[ $M = use ] && P="-fprofile-use=$PR -Wno-profile-instr-unprofiled"
for f in libretro_vx.c $PB/net_api.c $C/state/state_vecx.c $C/state/state_e6809.c $C/state/state_e8910.c $C/state/state_core.c $C/cm33.c $C/rp2350.c $C/host.c $C/arm11.c $C/usbhost.c; do
  $BIN/clang --target=aarch64-linux-gnu --sysroot=$SR -mcpu=cortex-a76 -O3 -fPIC -w -ffp-contract=off -fgnu89-inline -fvisibility=hidden -I$C -I. -DVX_RETROARCH $P "$@" -c $f -o $D/$(basename $f .c).o & done; wait
[ $(ls $D/*.o | grep -vc sh.o) = 11 ] || { echo "error: not all compiled"; exit 1; }
$BIN/clang --target=aarch64-linux-gnu --sysroot=$SR -B$G -L$G -fuse-ld=lld $U -shared "$@" -o $D/core.so $D/*.o $L -Wl,--version-script=$PB/exports.map -lm -Wl,--unresolved-symbols=ignore-all && cp $D/core.so "$O" && ls -l "$O"; $BIN/llvm-nm -D --undefined-only $D/core.so | grep -vE "@GLIBC|GLIBCXX" | head -20
