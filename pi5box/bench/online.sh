# on.sh WHAT GAME FRAMES: two vxboxes on this Pi - the host on the screen, the other without one
exec 2>&1; cd ~/nw; T=/tmp/vxon; rm -rf $T; mkdir -p $T/a $T/b; cp ~/box.txt $T/m.txt; ln -s ~/box/roms $T/roms; ln -s ~/vxsys/vectrex_emu/pitrex $T/pitrex; printf 'name = PIA\nkey = %032d\nkept = yes\n' 1 > $T/a/online.txt; printf 'name = PIB\nkey = %032d\nkept = yes\n' 2 > $T/b/online.txt
export SDL_AUDIODRIVER=dummy MESA_SHADER_CACHE_DIR=$HOME/boxsave/shaders VXNET_DIR=/nothing; G=$HOME/box/roms/$2; [ -f "$G" ] || G=$(find ~/box/roms -name "$2" | head -1)
M=2; [ "$1" = code ] && M=1
VXBOX_NET=host:$M SDL_VIDEODRIVER=kmsdrm VXBOX_FRAMES=$3 VXBOX_SHOT=$T/a.ppm timeout 45 ./vxbox ./cn.so ~/vxsys $T/a $T/m.txt "$G" > $T/a.log 2>&1 & A=$!
W=127.0.0.1:7744; if [ $M = 1 ]; then for i in $(seq 40); do W=$(sed -n 's/^online: the code is //p' $T/a.log); [ -n "$W" ] && break; sleep 0.25; done; else sleep 2.5; fi
VXBOX_NET=join:$W SDL_VIDEODRIVER=offscreen VXBOX_FRAMES=$(( $3 - 500 )) VXBOX_SHOT=$T/b.ppm timeout 45 ./vxbox ./cn.so ~/vxsys $T/b $T/m.txt "$HOME/box/roms/Mine Storm.bin" > $T/b.log 2>&1; wait $A
for x in a b; do echo "== $x"; grep -vE "stats:|^core: O|Compil|shader" $T/$x.log | grep -E "online|ONLINE|PLAYER|JOIN|LEFT|HAVE|CONNECT|pictures/s|ends|rror|screen:|switching" | cut -c1-170 | tail -22; done; echo finished
