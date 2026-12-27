# pi5box: Vectrex_EMU straight on the screen of a Raspberry Pi 5

- `vxbox.c` - the program: loads the libretro core, draws with KMSDRM / OpenGL ES 3 (no X, no Python), sound, controllers, `settings.txt`, systemd's watchdog.
  On the Pi, beside `libretro.h`: `gcc -O2 -rdynamic -o vxbox vxbox.c -ldl -lm -l:libSDL2-2.0.so.0 -l:libGLESv2.so.2`
- `build_core.sh SOURCE_DIR OUT.so` - the core, built under WSL with the NDK's clang (`~/pi5root`: the Pi's own headers and libraries).
- `image/build_image.sh all` - the SD card image, made on a Pi 5 as root; what it needs is at its top.
- `bench/` - the timing scripts.

The card: bootfs (config.txt) | the system, read only, writes go to memory | saves, ext4 with a journal | VECTREX, FAT: roms, overlays, settings.txt.
At the first start `vxgrow` makes VECTREX as large as the card (no restart; tried on a pretend 8 GB card, the power cut in between too).
The screen: its own size at the rate nearest 60 (over 1920 x 1200: its largest up to that); the picture at most 800 lines, larger screens get it enlarged.
`vxrw` in cmdline.txt: the system written to as usual. No account can log in, except over SFTP while that is switched on (the games drive only).

Tried on a Pi 5 from a card (2026-12-26): the start, an HDMI screen, a USB controller, the setup menu. Not tried yet: joining a real Wi-Fi network, a DSI screen, the power button.

## Since 2026-12-26

- **Setup menu** (`menu.c`): stick left + all four buttons for a second, F10, or the four buttons held at the start (safe picture settings). Button 4 is OK, button 1 back, as in every menu. Tabs with buttons 2 / 3: SCREEN, LOOK, VECTREX (`menu.c`, table `MI`), BUTTONS, NETWORK, ONLINE (`net.c`). It opens with nothing chosen, and stick and buttons count only once they have been let go: the stick is still held to the left then. A change in LOOK shows on the free picture for a moment. Switch off: asked twice, done by `vxnet` (`poweroff`).
- **Buttons** (`buttons.c`; the tab in `net.c`, the box's own functions in `vxbox.c`): each button of a controller has one function, kept in `<saves>/buttons.txt`, a line a model (a letter a button). The core always gets the same RetroPad (SELECT the games list, L3 reset, L2 pause, R3 eject, START the overlay; L and R as they are, for the list's tabs); `btn_...` in settings.txt is where these are at first. The four Vectrex buttons are never without one. Player 1's controller has the functions, the others the four buttons and the directions.
- **Saved states**: `<saves>/states/GAME.state`, one a game, by the core's `retro_serialize`; none for UVMC2 and PiTrex games, none online. **Fast forward**: as many undrawn runs as fit into the refresh (about 2 x), silent.
- **Network** (`image/vxnet`, root; `net.c`, the menu's side): the cable by systemd-networkd, after the game is on the screen; Wi-Fi by wpa_supplicant (WPA2, WPA3-only networks as SAE: untried; no company networks), kept in `/saves/net`; SFTP with a password each box makes itself, shut in the games drive, off until switched on - the drive is writable only then. `net.c` writes to `/run/vxnet/cmd` and reads `/run/vxnet/state`.
- **Online play** (`net.c`, `net_api.c`): the core's own (`libretro/netvx.c`), as in the phone apps - this network, a code, the game room; a game picked in the list by the host changes it for both.
- **Network tests** (`bench/`): `wifi.sh` (a pretend access point: found, wrong and right password, again by itself), `sftp.sh`, `online.sh lan|code GAME FRAMES` (two vxboxes on one Pi), `start_inside.sh` (the image's own system started in namespaces, with a pretend cable, Wi-Fi and router), `menu_tabs.sh` (pictures).
- **UVMC2 and PiTrex cards** (`cards.c`): the player's files on the VECTREX part (`uvmc2`, `pitrex`), which is only read; what a game writes is kept on the saves part.
- **The core** is built with a profile of real games: `build_core_pgo.sh use SOURCE OUT.so pi5.profdata`. With `VX_EARLY=1` (set by vxbox) a UVMC2 / PiTrex refresh is emulated while the lines of the one before are built. Doom: 50 steps a second before, 60 now; sound, lines and picture the same to the byte (`bench/same.sh`).
- **A card with games of one's own**: `OUT=... MY_GAMES=folder SAVES_MB=560 GAMES_MB=470 build_image.sh image` (folder: `roms uvmc2 pitrex speech overlays`). Not to be given away.
- **Flashing**: Raspberry Pi Imager ("Use custom") takes the `.img.xz` as it is; Win32 Disk Imager needs it unpacked first.
- **The red screen at power on** is the Pi's own (network install, in its boot chip, not on the card): `NET_INSTALL_AT_POWER_ON=0` with `rpi-eeprom-config`.
