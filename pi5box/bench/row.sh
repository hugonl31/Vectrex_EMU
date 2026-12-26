#!/bin/bash
# row.sh "14 switches ps" - the quality used on auto: passes curve glass groom light lov aglow scr par crefl sbend dith half lh ps
r=$(EGL_PLATFORM=surfaceless true; echo "V3D 7.1.10.2")
for hz in 60 50; do echo "b3 $r $hz Hz 9000000 px|$1"; done > /home/vectrex/vxsave/vectrex_emu_optimized.txt
