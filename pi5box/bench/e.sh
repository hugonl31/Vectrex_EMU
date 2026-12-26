# e.sh EDID GAME FRAMES [settings lines]: a pretend screen
D=$(sudo sh -c 'ls -d /sys/kernel/debug/dri/*/HDMI-A-1 | head -1'); N=$1; G=$2; F=$3; shift 3; printf 'case = off\nkeys = on\n' > /tmp/e.txt; for o in "$@"; do echo "$o" >> /tmp/e.txt; done
sudo sh -c "cat /home/vectrex/edid/$N.bin > $D/edid_override; echo on > /sys/class/drm/card1-HDMI-A-1/status"; sleep 0.4; mkdir -p /tmp/es; echo "== $N $G $*"
SDL_VIDEODRIVER=kmsdrm SDL_AUDIODRIVER=dummy VXBOX_FRAMES=$F VXBOX_SHOT=/tmp/$N.ppm timeout 25 ~/vx209/libretro/vxbox ~/vx209/libretro/c8.so ~/vxsys /tmp/es /tmp/e.txt "$HOME/vx209/roms/$G.bin" 2>&1 | grep -E "^screen:|own:|no such|ready|pictures/s|rror|window|Picture [0-9]" | tail -7
sudo sh -c "echo reset > $D/edid_override; echo detect > /sys/class/drm/card1-HDMI-A-1/status"
