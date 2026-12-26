# wt2.sh: vxnet's SFTP with a pretend games drive and a user of its own
exec 2>&1; export PATH=$PATH:/usr/sbin:/sbin; cd ~/nw; D=/run/vxtest2; T=/tmp/vxtest2; sudo rm -rf $T; mkdir -p $T/saves $T/games
truncate -s 64M $T/fat; mkfs.vfat -F 32 $T/fat >/dev/null; id vxguest >/dev/null 2>&1 || sudo useradd -M -s /usr/sbin/nologin vxguest; L=$(sudo losetup -f --show $T/fat); sudo mount -t vfat -o ro,uid=vxguest,gid=vxguest,umask=022,utf8,quiet $L $T/games
sudo env VXNET_DIR=$D VXNET_SAVES=$T/saves VXNET_GAMES=$T/games VXNET_WLAN=none0 VXNET_PORT=2222 VXNET_USER=vxguest bash ~/nw/vxnet > $T/log 2>&1 & sleep 1
c() { echo "$*" | sudo tee $D/cmd >/dev/null; }; s() { echo "-- $1: $(sudo cat $D/state | grep -v '^pass' | paste -sd'|')"; }
c sftp now; sleep 1.2; s on; P=$(sudo sed -n 's/^pass //p' $D/state); echo "password: ${#P} letters"; echo "vxguest:$P" | sudo chpasswd
printf '#!/bin/sh\necho "$VXP"\n' > $T/ask; chmod 700 $T/ask; export SSH_ASKPASS=$T/ask SSH_ASKPASS_REQUIRE=force; O="-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o PubkeyAuthentication=no -o LogLevel=ERROR"
head -c 3000000 /dev/urandom > $T/new.um2; printf 'pwd\nmkdir roms\nput -p %s "roms/New Game.um2"\nls -l roms\nls /\n-ls /saves\ncd /..\npwd\n' $T/new.um2 > $T/b
VXP=$P timeout 15 sftp $O -P 2222 vxguest@127.0.0.1 < $T/b | grep -v "^$"; cmp $T/new.um2 "$T/games/roms/New Game.um2" && echo "the file arrived whole"
echo "-- a shell:"; VXP=$P timeout 5 ssh $O -p 2222 vxguest@127.0.0.1 'cat /etc/passwd' < /dev/null | head -3; echo "-- a tunnel:"; VXP=$P timeout 4 ssh $O -N -o ExitOnForwardFailure=yes -R 2399:127.0.0.1:22 -p 2222 vxguest@127.0.0.1 | head -2; echo "-- wrong password:"; VXP=nonsense timeout 8 sftp $O -o NumberOfPasswordPrompts=1 -P 2222 vxguest@127.0.0.1 < /dev/null | head -2
sleep 5; s "after the visits"; mount | grep "$T/games " | grep -o "(r[ow]"; c sftp off; sleep 1.5; s off; mount | grep "$T/games " | grep -o "(r[ow]"; echo "port open: $(ss -ltn | grep -c 2222)"; cat $T/log
sudo pkill -TERM -P $(pgrep -f "sudo env VXNET_DIR=$D" | head -1); sleep 0.8; sudo umount $T/games; sudo losetup -d $L; sudo userdel vxguest; echo "left: $(mount | grep -c vxtest2) $(pgrep -fa vxtest2 | grep -v wt2.sh | wc -l)"; echo finished
