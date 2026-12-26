Vectrex_EMU for the Raspberry Pi 5
==================================

QUICK START
  1. Put the card in the Pi 5, connect a screen and a USB controller or keyboard, switch it on. Mine Storm starts.
  2. Switch it off, put the card in a PC. The drive VECTREX is yours: copy your games into its folder roms.
     (Start the box once BEFORE you copy a lot: at its first start this drive grows to the size of the card.)
  3. Card back in the Pi: SELECT on the controller (L on a keyboard) opens the games list.

  Windows may offer to FORMAT a drive of this card: always say no (Cancel). Those are the system's own parts,
  which Windows can not read. The small drive bootfs is the system's too: leave it as it is.

WHERE THINGS GO - each folder has a README.txt of its own
  roms\         your games: .bin .vec .um2 (UVMC2 games too), folders in it as you like
  overlays\     overlays: .art or .png, named like the game
  uvmc2\        the UVMC2's SD card: the data its games need (Doom's and Quake's files, movies)
  pitrex\       the PiTrex's SD card: all its files, pitrex.img at the top
  speech\       the speech chip's ROM, for games that talk
  settings.txt  the settings, each explained there

CONTROLLERS
  Any USB controller, arcade encoder or keyboard, plugged in at any time.
  Stick or d-pad; Y X B A = the Vectrex's buttons 1 2 3 4; SELECT: the games; START: overlay on / off.
  In every menu button 4 is OK and button 1 is back.
  A Vectrex's own controller (Vectrex_USB adapter), or any other with four buttons:
  hold the stick one way AND all four buttons for a second:
    up      the games list (hold button 4 on a UVMC2 game for more)
    right   the overlay on / off
    down    the reset button
    left    the setup menu: rotation, the picture's size and place, lines, volume ...  (F10 on a keyboard)

THE PICTURE DOES NOT FIT, OR IS TURNED
  The setup menu: "Rotation", "Picture size", "Move left / right", "Move up / down" - for a case that covers the edge.
  Nothing to be seen: hold all four buttons while it starts - safe picture settings and the setup menu.
  Screens on HDMI or the Pi's DSI socket are found by themselves. One that needs a line of its own: config.txt on bootfs.

GOOD TO KNOW
  Switch the power off whenever you like: the system is write protected. The Pi's power button shuts it down too.
  High scores and saved games are kept on a part of their own, not on this drive.
  The first UVMC2 or PiTrex game takes longer to start: its SD card is made once from the folder.
  The box has no network: what the games list offers to download has to be copied here by hand.

https://github.com/hugonl31/Vectrex_EMU
