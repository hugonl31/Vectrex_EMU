#!/bin/bash
# build_image.sh STAGE - the SD card image, made on a Raspberry Pi 5 with Raspberry Pi OS (root needed; 12 GB free in $W).
# stages: root (the official system copied out), packages, trim, setup, image, or: all. W=work folder, with base.img (Raspberry Pi OS Lite
# 64-bit, unpacked) and files/ (vxbox, the core, system/, roms/, overlays/, uvmc2/, first_saves/ (a first run's shaders/ and settings_epoch note: no wait at the first start), and this folder's vxbox.service vxoverlay vxgrow vxgrow.service vxnet vxnet.service 20-cable.network 30-wifi.network settings.txt README.txt)
set -eu
W=${W:-/home/vectrex/img}; R=$W/root; B=$W/boot; F=$W/files; OUT=${OUT:-$W/Vectrex_EMU_RaspberryPi5.img}; SV=${SAVES_MB:-96}; GM=${GAMES_MB:-64}; MY=${MY_GAMES:-}   # (MY_GAMES: a folder of one's own - roms/ uvmc2/ pitrex/ speech/ overlays/ - for a card of one's own, with SAVES_MB and GAMES_MB)
in_root() { chroot "$R" /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root LC_ALL=C DEBIAN_FRONTEND=noninteractive "$@"; }
mounts() { for d in proc sys dev; do mountpoint -q "$R/$d" || mount --rbind --make-rslave /$d "$R/$d"; done; mountpoint -q "$R/boot/firmware" || mount --bind "$B" "$R/boot/firmware"; }
unmounts() { umount "$R/boot/firmware" 2>/dev/null || true; for d in dev sys proc; do umount -R "$R/$d" 2>/dev/null || true; done; }
trap unmounts EXIT
root() {
	[ ! -e "$R" ] || { echo "$R is there already"; exit 1; }
	L=$(losetup -rPf --show "$W/base.img"); mkdir -p "$W/m1" "$W/m2" "$B" "$R"; mount -o ro "${L}p1" "$W/m1"; mount -o ro,noload "${L}p2" "$W/m2"
	cp -a "$W/m2/." "$R/"; cp -a "$W/m1/." "$B/"; umount "$W/m1" "$W/m2"; losetup -d "$L"; rmdir "$W/m1" "$W/m2"
}
packages() {
	mounts; mkdir -p "$W/keep" "$R/etc/initramfs-tools/conf.d"; echo MODULES=most > "$R/etc/initramfs-tools/conf.d/vectrex"   # (first: a package's own rebuild of the start-up files fails without it)
	# (this Pi's package lists and store: nothing downloaded)
	cp -a "$R/var/lib/apt/lists" "$W/keep/lists" 2>/dev/null || true; rm -rf "$R/var/lib/apt/lists"; cp -a /var/lib/apt/lists "$R/var/lib/apt/lists"; mkdir -p "$R/var/cache/apt/archives/partial"; cp /var/cache/apt/archives/*.deb "$R/var/cache/apt/archives/"
	in_root apt-get install -y --no-download --no-install-recommends libsdl2-2.0-0 libgles2 libegl1 libegl-mesa0 libgl1-mesa-dri libasound2t64 dosfstools
	in_root apt-get purge -y --autoremove cloud-init rpi-cloud-init-mods userconf-pi 'linux-image*-rpi-v8' firmware-atheros firmware-libertas firmware-mediatek firmware-realtek man-db avahi-daemon bluez modemmanager udisks2 rpi-swap || echo "(not all of them removed)"
	rm -rf "$R"/var/cache/apt/archives/*.deb "$R"/var/lib/apt/lists; mkdir -p "$R/var/lib/apt/lists/partial"
}
trim() {   # (what a box with one program never uses; the check at the end: what must still be there)
	mounts
	# (only what is there: apt stops at a name it does not know)
	# (kept for the network: Wi-Fi's program, its firmware for this board, SFTP - marked, or they go with what brought them)
	in_root apt-mark manual wpasupplicant wireless-regdb iw firmware-brcm80211 openssh-server openssh-client openssh-sftp-server procps iproute2 >/dev/null
	local L; L=$(in_root dpkg-query -W -f '${Package}\n' | grep -E '^(gcc-|g\+\+|cpp|build-essential|gdb|binutils|linux-headers-|linux-kbuild-|libc6-dev|linux-libc-dev|.*-dev$|mkvtoolnix|rpi-connect|rpi-eeprom|sq$|sq-|iso-codes|locales|strace|v4l-utils|python3|rpicam|apt-listchanges|triggerhappy|vim|nano|7zip|p7zip|ssh-import-id|raspi-config|manpages|pciutils|usb-modeswitch|ed$|ntfs-3g|cifs-utils|nfs-common|rpi-update|htop|lua5|pkexec|polkitd|unattended|cloud|firmware-|bluez|network-manager|dnsmasq|ppp$|flashrom)' | grep -vE '^(gcc-[0-9]+-base|firmware-brcm80211)$' || true)
	in_root dpkg --configure -a; [ -z "$L" ] || in_root apt-get purge -y --autoremove $L
	in_root apt-get clean; rm -rf "$R"/var/cache/apt/* "$R"/var/lib/apt/lists/* "$R"/usr/share/{doc,man,info,locale,i18n,lintian,bug,gtk-doc} "$R"/usr/include "$R"/usr/src/* "$R"/var/cache/debconf/*-old "$R"/var/log/apt "$R"/var/log/*.log "$R"/usr/lib/python3*
	mkdir -p "$R/var/cache/apt/archives/partial" "$R/var/lib/apt/lists/partial"; find "$R/usr/lib/firmware" -name 'STLC2500*' -delete; find "$R/usr/lib/firmware/brcm" "$R/usr/lib/firmware/cypress" ! -type d ! -name '*43455*' -delete   # (the Pi 5's radio: 43455)
	for p in libsdl2-2.0-0 libgl1-mesa-dri libegl-mesa0 libgles2 libasound2t64 linux-image-rpi-2712 raspi-firmware systemd udev dbus initramfs-tools dosfstools e2fsprogs fdisk mount tar wpasupplicant iw wireless-regdb firmware-brcm80211 openssh-server openssh-client procps iproute2 passwd; do in_root dpkg-query -W -f '${Status}\n' "$p" 2>/dev/null | grep -q '^install ok installed' || { echo "MISSING: $p"; exit 1; }; done
	[ -z "$(in_root ldd /usr/lib/aarch64-linux-gnu/libSDL2-2.0.so.0 /usr/lib/aarch64-linux-gnu/libgallium*.so | grep 'not found')" ] || { echo "a library is missing"; exit 1; }
	unmounts; du -sm "$R"
}
setup() {
	mounts
	in_root id vectrex >/dev/null 2>&1 || in_root useradd -m -s /usr/sbin/nologin -G video,render,audio,input vectrex
	for u in apt-daily.timer apt-daily-upgrade.timer dpkg-db-backup.timer e2scrub_all.timer fstrim.timer logrotate.timer man-db.timer NetworkManager-wait-online.service rpi-eeprom-update.service rpi-resize.service regenerate_ssh_host_keys.service \
		userconfig.service sshswitch.service ssh.service ssh.socket e2scrub_reap.service bluetooth.service hciuart.service avahi-daemon.service avahi-daemon.socket udisks2.service cron.service getty@tty1.service systemd-pstore.service systemd-timesyncd.service apparmor.service sshd-keygen.service wpa_supplicant.service remote-fs.target console-setup.service keyboard-setup.service; do in_root systemctl disable "$u" >/dev/null 2>&1 || true; done
	in_root systemctl mask apparmor.service systemd-timesyncd.service systemd-binfmt.service systemd-hwdb-update.service ldconfig.service systemd-update-done.service systemd-journal-catalog-update.service systemd-remount-fs.service getty@tty1.service systemd-rfkill.socket >/dev/null 2>&1 || true
	rm -rf "$R"/lib/modules/*-v8
	mkdir -p "$R/opt/vectrex/system/vectrex_emu" "$R/games/roms" "$R/saves"; : > "$R/games/roms/Mine Storm.bin"; in_root chown vectrex:vectrex /saves   # (under the mounts: a damaged games or saves part - the box still starts, Mine Storm built in)
	install -m 755 "$F/vxbox" "$F/vectrex_emu_libretro.so" "$R/opt/vectrex/"; cp -a "$F/system/." "$R/opt/vectrex/system/vectrex_emu/"; rm -rf "$R/opt/vectrex/system/vectrex_emu/overlays" "$R/opt/vectrex/system/vectrex_emu/uvmc2"
	for t in settings_epoch power_off; do ln -sfn /saves/vectrex_emu_$t.txt "$R/opt/vectrex/system/vectrex_emu_$t.txt"; done   # (the core's notes beside its system folder: kept)
	install -m 644 "$F/gamecontrollerdb.txt" "$F/gamecontrollerdb-licences.txt" "$R/opt/vectrex/system/"
	ln -sfn /games/overlays "$R/opt/vectrex/system/vectrex_emu/overlays"; ln -sfn /saves/uvmc2 "$R/opt/vectrex/system/vectrex_emu/uvmc2"; ln -sfn /saves/pitrex "$R/opt/vectrex/system/vectrex_emu/pitrex"; ln -sfn /games/speech/sp0256-al2.bin "$R/opt/vectrex/system/vectrex_emu/sp0256-al2.bin"; ln -sfn /games/speech/al2.bin "$R/opt/vectrex/system/vectrex_emu/al2.bin"; chown -R 0:0 "$R/opt/vectrex"; in_root chown -R vectrex:vectrex /opt/vectrex/system
	install -m 755 "$F/vxgrow" "$R/opt/vectrex/vxgrow"; install -m 644 "$F/vxbox.service" "$F/vxgrow.service" "$R/etc/systemd/system/"; in_root systemctl enable vxbox.service vxgrow.service >/dev/null 2>&1; in_root systemctl set-default multi-user.target >/dev/null 2>&1
	# the network: after the game is on the screen; the cable by itself, Wi-Fi and SFTP from the setup menu (vxnet)
	install -m 755 "$F/vxnet" "$R/opt/vectrex/vxnet"; install -m 644 "$F/vxnet.service" "$R/etc/systemd/system/"; mkdir -p "$R/etc/systemd/network" "$R/etc/systemd/system/systemd-networkd.service.d"; install -m 644 "$F/20-cable.network" "$F/30-wifi.network" "$R/etc/systemd/network/"
	rm -f "$R/etc/resolv.conf"; : > "$R/etc/resolv.conf"   # (vxnet writes the network's own)
	printf '[Unit]\nAfter=vxbox.service\n' > "$R/etc/systemd/system/systemd-networkd.service.d/vectrex.conf"; in_root systemctl enable systemd-networkd.service vxnet.service >/dev/null 2>&1; in_root systemctl mask systemd-networkd-wait-online.service >/dev/null 2>&1
	install -m 755 "$F/vxoverlay" "$R/etc/initramfs-tools/scripts/init-bottom/vxoverlay"; grep -qx overlay "$R/etc/initramfs-tools/modules" || echo overlay >> "$R/etc/initramfs-tools/modules"
	mkdir -p "$R/etc/systemd/journald.conf.d" "$R/etc/systemd/system.conf.d"; printf '[Journal]\nStorage=volatile\nRuntimeMaxUse=16M\n' > "$R/etc/systemd/journald.conf.d/vectrex.conf"
	printf '[Manager]\nRuntimeWatchdogSec=15\nRebootWatchdogSec=30\nDefaultTimeoutStopSec=5s\n' > "$R/etc/systemd/system.conf.d/vectrex.conf"   # (the Pi's own watchdog: a system that stands still starts again)
	# the licence text of every package that is in it (trim takes /usr/share/doc away): from the official system, else this Pi's; a list with the versions
	local D="$R/usr/share/doc" LB p v miss=""; rm -rf "$D"; mkdir -p "$D" "$W/m2"; LB=$(losetup -rPf --show "$W/base.img"); mount -o ro,noload "${LB}p2" "$W/m2"
	in_root dpkg-query -W -f '${Package} ${Version} ${source:Package} ${source:Version}\n' > "$D/packages.txt"
	while read -r p v _; do mkdir -p "$D/$p"; cp -L "$W/m2/usr/share/doc/$p/copyright" "$D/$p/" 2>/dev/null || cp -L "/usr/share/doc/$p/copyright" "$D/$p/" 2>/dev/null || miss="$miss $p"; done < "$D/packages.txt"
	umount "$W/m2"; losetup -d "$LB"; rmdir "$W/m2"; echo "licence texts: $(ls "$D"/*/copyright | wc -l) of $(wc -l < "$D/packages.txt") packages; without:$miss"
	echo vectrex > "$R/etc/hostname"; sed -i 's/127.0.1.1.*/127.0.1.1\tvectrex/' "$R/etc/hosts"; : > "$R/etc/machine-id"; rm -f "$R"/etc/ssh/ssh_host_*
	printf 'proc /proc proc defaults 0 0\nLABEL=VECTREX /games vfat ro,nofail,x-systemd.device-timeout=5s,uid=vectrex,gid=vectrex,umask=022,utf8,quiet 0 0\nLABEL=vxsaves /saves ext4 rw,noatime,nofail,commit=1,errors=continue,x-systemd.device-timeout=5s 0 2\n' > "$R/etc/fstab"
	in_root update-initramfs -c -k "$(ls "$R/lib/modules" | grep 2712 | tail -1)"
	sed -i 's/^camera_auto_detect=1/#&/' "$B/config.txt"; grep -q '# Vectrex_EMU' "$B/config.txt" || cat >> "$B/config.txt" <<'C'

# Vectrex_EMU
[all]
disable_splash=1
boot_delay=0
initial_turbo=30
# a power button of your own between GPIO 3 and ground (low battery signals too):
#dtoverlay=gpio-shutdown,gpio_pin=3
C
	rm -f "$B"/meta-data "$B"/network-config "$B"/user-data "$B"/kernel8.img "$B"/initramfs8 "$B"/bcm2710* "$B"/bcm2711* "$B"/start*.elf "$B"/fixup*.dat "$B"/bootcode.bin; ls "$B"
}
image() {
	unmounts; rm -f "$OUT"; local RS=$(( $(du -sm "$R" | cut -f1) * 108 / 100 + 60 ))
	truncate -s $(( 4 + 96 + RS + SV + GM ))M "$OUT"
	printf 'label: dos\nlabel-id: 0x56455852\nunit: sectors\nstart=8192, size=%d, type=c, bootable\nsize=%d, type=83\nsize=%d, type=83\nsize=%d, type=c\n' $((96*2048)) $((RS*2048)) $((SV*2048)) $((GM*2048)) | sfdisk -q "$OUT"
	L=$(losetup -Pf --show "$OUT"); mkfs.vfat -F 32 -n bootfs "${L}p1" >/dev/null; mkfs.ext4 -q -L vxsystem -m 0 -O ^has_journal "${L}p2"; mkfs.ext4 -q -L vxsaves -m 1 "${L}p3"; mkfs.vfat -F 32 -n VECTREX "${L}p4" >/dev/null
	mkdir -p "$W/m"; mount "${L}p2" "$W/m"; cp -a "$R/." "$W/m/"; umount "$W/m"
	mount "${L}p1" "$W/m"; cp -r "$B/." "$W/m/"; echo "console=tty3 root=PARTUUID=56455852-02 rootfstype=ext4 ro fsck.mode=skip rootwait quiet loglevel=0 logo.nologo vt.global_cursor_default=0" > "$W/m/cmdline.txt"; printf 'This small drive is the system of Vectrex_EMU for the Raspberry Pi 5: leave it as it is.\r\nYour games and settings: the drive VECTREX, its README.txt.\r\nWindows may offer to format a drive of this card: always say no (Cancel).\r\n' > "$W/m/READ ME FIRST.txt"; umount "$W/m"
	mount "${L}p3" "$W/m"; [ ! -d "$F/first_saves" ] || cp -r "$F/first_saves/." "$W/m/"; chown -R "$(stat -c %u:%g "$R/home/vectrex")" "$W/m"; umount "$W/m"
	mount "${L}p4" "$W/m"; mkdir "$W/m/roms" "$W/m/overlays" "$W/m/pitrex" "$W/m/speech"; cp "$F"/roms/* "$W/m/roms/"; cp "$F"/overlays/* "$W/m/overlays/"; cp -r "$F/uvmc2" "$W/m/uvmc2"; [ -z "$MY" ] || cp -rL --no-preserve=mode,ownership "$MY/." "$W/m/"; : > "$W/m/roms/Mine Storm.bin"; for t in roms overlays uvmc2 pitrex speech; do sed 's/\r*$/\r/' "$F/card/$t/README.txt" > "$W/m/$t/README.txt"; done; for t in settings.txt README.txt; do sed 's/\r*$/\r/' "$F/$t" > "$W/m/$t"; done; umount "$W/m"
	rmdir "$W/m"; e2fsck -fn "${L}p2" | tail -1; losetup -d "$L"; ls -l "$OUT"
}
for s in "$@"; do case $s in root|packages|trim|setup|image) echo "== $s"; $s;; all) root; packages; trim; setup; image;; *) echo "stages: root packages trim setup image all"; exit 2;; esac; done
