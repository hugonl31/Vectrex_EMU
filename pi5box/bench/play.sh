#!/bin/bash
# play.sh CORE SCREEN GAME [options] - the last 240 of 840 refreshes of a game being played, no waiting for the GPU
cd /home/vectrex/vx209/libretro; mkdir -p /tmp/h
export HOME=/tmp/h EGL_PLATFORM=surfaceless VXH_GPU=1 VXH_SAVEDIR=/home/vectrex/vxsave VXH_SCREEN=$2 VXH_TRACE=/tmp/tr_$$.txt
export VXH_PRESS="${PRESS:-240:8,270:8,300:8,330:8,400:8,440:8,480:8,520:8,560:8,600:8}"
VXH_OPT="vectrex_emu_profile=auto,vectrex_emu_skip_intro=on${4:+,$4}" timeout 45 ./vxhost_pi ./$1 /home/vectrex/vxsys "/home/vectrex/vx209/roms/$3.bin" bench 720 > /tmp/o_$$.txt 2>&1
python3 - "$3" $VXH_TRACE /tmp/o_$$.txt <<'P'
import sys,re
v=[float(re.findall(r'[\d.]+',l)[-1]) for l in open(sys.argv[2]) if re.findall(r'[\d.]+',l)]
w=sorted(v[-240:]); k=1 if w and w[len(w)//2]>.5 else 1000
print(f"{sys.argv[1]:16s} mean {sum(w)/len(w)*k:6.2f}  95% {w[227]*k:6.2f}  worst {w[-1]*k:6.2f} ms", *[l.strip()[:200] for l in open(sys.argv[3]) if 'phprof' in l][-1:])
P
