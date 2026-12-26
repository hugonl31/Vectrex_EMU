# wt1.sh: vxnet's Wi-Fi against a pretend access point
exec 2>&1; export PATH=$PATH:/usr/sbin:/sbin; cd ~/nw; D=/run/vxtest1; T=/tmp/vxtest1; sudo rm -rf $T; mkdir -p $T/saves; for d in /sys/class/rfkill/*; do [ "$(cat $d/type)" = wlan ] && echo 0 | sudo tee $d/soft >/dev/null; done
sudo modprobe mac80211_hwsim radios=2; sleep 0.7; H=($(for d in /sys/class/net/*/phy80211; do readlink -f $d/device | grep -q hwsim && echo $(basename $(dirname $d)):$(cat $d/name); done)); A=${H[0]%%:*} B=${H[1]%%:*} BP=${H[1]##*:}; for d in /sys/class/rfkill/*; do [ "$(cat $d/type)" = wlan ] && echo 0 | sudo tee $d/soft >/dev/null; done
sudo nmcli dev set $A managed no; sudo nmcli dev set $B managed no; sudo ip netns add vxap; sudo iw phy $BP set netns name vxap
cat > $T/ap.conf <<'C'
ctrl_interface=/tmp/vxtest1/ap
network={
 ssid="Bo's "Net" $x"
 mode=2
 frequency=2412
 key_mgmt=WPA-PSK
 proto=RSN
 pairwise=CCMP
PSKLINE
}
C
sed -i "s/^PSKLINE/ psk=$(python3 -c "import hashlib;print(hashlib.pbkdf2_hmac(\"sha1\",b\"pa ss\\x22w\\x24rd#1\",b\"Bo\\x27s \\x22Net\\x22 \\x24x\",4096,32).hex())")/" $T/ap.conf; grep -c "psk=[0-9a-f]\{64\}" $T/ap.conf
sudo ip netns exec vxap ip link set $B up; sudo ip netns exec vxap wpa_supplicant -B -i $B -D nl80211 -c $T/ap.conf -f $T/ap.log | tail -1; for i in $(seq 40); do sudo ip netns exec vxap iw dev $B info | grep -q "type AP" && break; sleep 0.25; done; sudo ip netns exec vxap iw dev $B info | grep type; T0=$SECONDS
sudo env VXNET_DIR=$D VXNET_SAVES=$T/saves VXNET_GAMES=/nothing VXNET_WLAN=$A bash ~/nw/vxnet > $T/log 2>&1 & sleep 1
c() { echo "$*" | sudo tee $D/cmd >/dev/null; }; s() { echo "-- $(( SECONDS - T0 )) s, $1: $(sudo cat $D/state | grep -vE '^(port|games|sftp)' | paste -sd'|')"; }; hx() { printf %s "$1" | od -An -tx1 | tr -d ' \n'; }; w() { for i in $(seq ${2:-12}); do c watch; sleep 0.5; sudo grep -qE "$1" $D/state && break; done; }
s start; c wifi on; w "^net"; s "searched ($i)"; N=$(hx "Bo's \"Net\" \$x"); echo "expected name $N"
c join $N psk $(hx 'wrong password'); w "^join (wrong|failed|ok)" 18; s "wrong password ($i)"
c join $N psk $(hx 'pa ss"w$rd#1'); w "^join (wrong|failed|ok)" 18; s "right password ($i)"; sudo ls -l $T/saves/net | awk '{print $1,$3,$9}' | paste -sd'|'
c wifi off; sleep 1; s "off"; c wifi on; w "^ssid"; s "on again, by itself ($i)"; c forget $N; sleep 1; w "^net"; s "forgotten"; cat $T/log; sudo tail -3 $T/ap.log
sudo pkill -TERM -f "nw/vxnet.*" -x 2>/dev/null; sudo pkill -TERM -P $(pgrep -f "sudo env VXNET_DIR=$D" | head -1); sleep 0.8; sudo ip netns pids vxap | xargs -r sudo kill; sleep 0.4; sudo ip netns del vxap; sudo modprobe -r mac80211_hwsim; for d in /sys/class/rfkill/*; do [ "$(cat $d/type)" = wlan ] && echo 1 | sudo tee $d/soft >/dev/null; done; echo "left: $(pgrep -fa vxtest1 | grep -v wt1.sh | wc -l)"; echo finished
