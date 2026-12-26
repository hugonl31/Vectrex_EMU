#!/bin/bash
# build_image.sh STAGE - the SD card image, made on a Raspberry Pi 5 with Raspberry Pi OS (root needed; 12 GB free in $W).
# stages: root (the official system copied out), packages, setup, image, or: all. W=work folder, with base.img (Raspberry Pi OS Lite
# 64-bit, unpacked) and files/ (vxbox, the core, system/, roms/, overlays/, uvmc2/, first_saves/ (a first run's shaders/ and settings_epoch note: no wait at the first start), and this folder's vxbox.service vxoverlay settings.txt README.txt)
set -eu
W=${W:-/home/vectrex/img}; R=$W/root; B=$W/boot; F=$W/files; OUT=$W/Vectrex_EMU_RaspberryPi5.img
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
	mounts; mkdir -p "$W/keep"
	# (this Pi's package lists and store: nothing downloaded)
	cp -a "$R/var/lib/apt/lists" "$W/keep/lists" 2>/dev/null || true; rm -rf "$R/var/lib/apt/lists"; cp -a /var/lib/apt/lists "$R/var/lib/apt/lists"; mkdir -p "$R/var/cache/apt/archives/partial"; cp /var/cache/apt/archives/*.deb "$R/var/cache/apt/archives/"
	in_root apt-get install -y --no-download --no-install-recommends libsdl2-2.0-0 libgles2 libegl1 libegl-mesa0 libgl1-mesa-dri libasound2t64 dosfstools
	in_root apt-get purge -y --autoremove cloud-init rpi-cloud-init-mods userconf-pi 'linux-image*-rpi-v8' firmware-atheros firmware-libertas firmware-mediatek firmware-realtek man-db avahi-daemon bluez modemmanager udisks2 rpi-swap || echo "(not all of them removed)"
	rm -rf "$R"/var/cache/apt/archives/*.deb "$R"/var/lib/apt/lists; mkdir -p "$R/var/lib/apt/lists/partial"
}
setup() {
	mounts
	in_root id vectrex >/dev/null 2>&1 || in_root useradd -m -s /usr/sbin/nologin -G video,render,audio,input vectrex
	for u in apt-daily.timer apt-daily-upgrade.timer dpkg-db-backup.timer e2scrub_all.timer fstrim.timer logrotate.timer man-db.timer NetworkManager-wait-online.service rpi-eeprom-update.service rpi-resize.service regenerate_ssh_host_keys.service \
		userconfig.service sshswitch.service ssh.service e2scrub_reap.service bluetooth.service hciuart.service avahi-daemon.service avahi-daemon.socket udisks2.service cron.service getty@tty1.service systemd-pstore.service console-setup.service keyboard-setup.service; do in_root systemctl disable "$u" >/dev/null 2>&1 || true; done
	in_root systemctl mask systemd-remount-fs.service getty@tty1.service systemd-rfkill.socket >/dev/null 2>&1 || true
	rm -rf "$R"/lib/modules/*-v8
	mkdir -p "$R/opt/vectrex/system/vectrex_emu" "$R/games/roms" "$R/saves"; : > "$R/games/roms/Mine Storm.bin"; in_root chown vectrex:vectrex /saves   # (under the mounts: a damaged games or saves part - the box still starts, Mine Storm built in)
	install -m 755 "$F/vxbox" "$F/vectrex_emu_libretro.so" "$R/opt/vectrex/"; cp -a "$F/system/." "$R/opt/vectrex/system/vectrex_emu/"; rm -rf "$R/opt/vectrex/system/vectrex_emu/overlays" "$R/opt/vectrex/system/vectrex_emu/uvmc2"
	for t in settings_epoch power_off; do ln -sfn /saves/vectrex_emu_$t.txt "$R/opt/vectrex/system/vectrex_emu_$t.txt"; done   # (the core's notes beside its system folder: kept)
	ln -s /games/overlays "$R/opt/vectrex/system/vectrex_emu/overlays"; ln -s /saves/uvmc2 "$R/opt/vectrex/system/vectrex_emu/uvmc2"; chown -R 0:0 "$R/opt/vectrex"; in_root chown -R vectrex:vectrex /opt/vectrex/system
	install -m 644 "$F/vxbox.service" "$R/etc/systemd/system/vxbox.service"; in_root systemctl enable vxbox.service >/dev/null 2>&1; in_root systemctl set-default multi-user.target >/dev/null 2>&1
	install -m 755 "$F/vxoverlay" "$R/etc/initramfs-tools/scripts/init-bottom/vxoverlay"; grep -qx overlay "$R/etc/initramfs-tools/modules" || echo overlay >> "$R/etc/initramfs-tools/modules"; echo MODULES=most > "$R/etc/initramfs-tools/conf.d/vectrex"
	mkdir -p "$R/etc/systemd/journald.conf.d" "$R/etc/systemd/system.conf.d"; printf '[Journal]\nStorage=volatile\nRuntimeMaxUse=16M\n' > "$R/etc/systemd/journald.conf.d/vectrex.conf"
	printf '[Manager]\nRuntimeWatchdogSec=15\nRebootWatchdogSec=30\nDefaultTimeoutStopSec=5s\n' > "$R/etc/systemd/system.conf.d/vectrex.conf"   # (the Pi's own watchdog: a system that stands still starts again)
	echo vectrex > "$R/etc/hostname"; sed -i 's/127.0.1.1.*/127.0.1.1\tvectrex/' "$R/etc/hosts"; : > "$R/etc/machine-id"; rm -f "$R"/etc/ssh/ssh_host_*
	printf 'proc /proc proc defaults 0 0\nLABEL=VECTREX /games vfat ro,nofail,x-systemd.device-timeout=5s,uid=vectrex,gid=vectrex,umask=022,utf8 0 0\nLABEL=vxsaves /saves ext4 rw,noatime,nofail,data=journal,commit=1,errors=continue,x-systemd.device-timeout=5s 0 2\n' > "$R/etc/fstab"
	in_root update-initramfs -c -k "$(ls "$R/lib/modules" | grep 2712 | tail -1)"
	sed -i 's/^camera_auto_detect=1/#&/' "$B/config.txt"; grep -q '# Vectrex_EMU' "$B/config.txt" || cat >> "$B/config.txt" <<'C'

# Vectrex_EMU
[all]
disable_splash=1
boot_delay=0
# a power button of your own between GPIO 3 and ground (low battery signals too):
#dtoverlay=gpio-shutdown,gpio_pin=3
C
	rm -f "$B"/meta-data "$B"/network-config "$B"/user-data "$B"/kernel8.img "$B"/initramfs8 "$B"/bcm2710* "$B"/bcm2711* "$B"/start*.elf "$B"/fixup*.dat "$B"/bootcode.bin; ls "$B"
}
image() {
	unmounts; rm -f "$OUT"; local RS=$(( $(du -sm "$R" | cut -f1) * 115 / 100 + 200 ))
	truncate -s $(( 4 + 256 + RS + 128 + 1024 + 4 ))M "$OUT"
	printf 'label: dos\nlabel-id: 0x56455852\nunit: sectors\nstart=8192, size=%d, type=c, bootable\nsize=%d, type=83\nsize=%d, type=83\nsize=%d, type=c\n' $((256*2048)) $((RS*2048)) $((128*2048)) $((1024*2048)) | sfdisk -q "$OUT"
	L=$(losetup -Pf --show "$OUT"); mkfs.vfat -F 32 -n bootfs "${L}p1" >/dev/null; mkfs.ext4 -q -L vxsystem -m 0 "${L}p2"; mkfs.ext4 -q -L vxsaves -m 1 "${L}p3"; mkfs.vfat -F 32 -n VECTREX "${L}p4" >/dev/null
	mkdir -p "$W/m"; mount "${L}p2" "$W/m"; cp -a "$R/." "$W/m/"; umount "$W/m"
	mount "${L}p1" "$W/m"; cp -r "$B/." "$W/m/"; echo "console=tty3 root=PARTUUID=56455852-02 rootfstype=ext4 ro fsck.mode=skip rootwait quiet loglevel=0 logo.nologo vt.global_cursor_default=0" > "$W/m/cmdline.txt"; umount "$W/m"
	mount "${L}p3" "$W/m"; cp -r "$F/uvmc2" "$W/m/uvmc2"; [ ! -d "$F/first_saves" ] || cp -r "$F/first_saves/." "$W/m/"; chown -R "$(stat -c %u:%g "$R/home/vectrex")" "$W/m"; umount "$W/m"
	mount "${L}p4" "$W/m"; mkdir "$W/m/roms" "$W/m/overlays"; cp "$F"/roms/* "$W/m/roms/"; cp "$F"/overlays/* "$W/m/overlays/"; : > "$W/m/roms/Mine Storm.bin"; for t in settings.txt README.txt; do sed 's/\r*$/\r/' "$F/$t" > "$W/m/$t"; done; umount "$W/m"
	rmdir "$W/m"; e2fsck -fn "${L}p2" | tail -1; losetup -d "$L"; ls -l "$OUT"
}
for s in "$@"; do case $s in root|packages|setup|image) echo "== $s"; $s;; all) root; packages; setup; image;; *) echo "stages: root packages setup image all"; exit 2;; esac; done
