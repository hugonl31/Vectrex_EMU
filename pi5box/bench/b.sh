#!/bin/bash
# b.sh CORE SCREEN PROFILE FRAMES [more options] - one timing on the Pi: ms a picture, the GPU's steps
cd /home/vectrex/vx209/libretro; mkdir -p /tmp/h
export HOME=/tmp/h EGL_PLATFORM=surfaceless VXH_GPU=1 VXH_SAVEDIR=/home/vectrex/vxsave VXH_SCREEN=$2 VXH_FINISH=${FIN-1}
VXH_OPT="vectrex_emu_profile=$3${5:+,$5}" timeout 40 ./vxhost_pi ./$1 /home/vectrex/vxsys "/home/vectrex/vx209/roms/${GAME:-Mine Storm}.bin" bench $4 2>&1 | grep -E "ms per|phprof|phstat|Picture [0-9]|picture size|rror" | cut -c1-420
