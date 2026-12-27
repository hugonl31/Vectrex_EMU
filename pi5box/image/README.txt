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
  Stick or d-pad; Y X B A = the Vectrex's buttons 1 2 3 4; SELECT: the games; START: overlay on / off;
  L: the reset button; L2: pause; HOME: the setup menu.
  Other buttons for these, and more jobs for buttons: the setup menu, tab Buttons.
  In every menu button 4 is OK and button 1 is back.
  A Vectrex's own controller (Vectrex_USB adapter), or any other with four buttons:
  hold the stick one way AND all four buttons for a second:
    up      the games list (hold button 4 on a UVMC2 game for more)
    right   the overlay on / off
    down    the reset button
    left    the setup menu  (F10 on a keyboard)

THE SETUP MENU - the stick chooses and changes, 4 is OK, 1 is back, 2 and 3 go through the tabs
  Screen     rotation, the picture's size and place, how fast it runs
  Look       lines, afterglow, the overlay's colour and artwork, room light. A change shows on the free picture
  Vectrex    volume, buzz, the small speaker's sound, the game to start with, skip the intro, the games list,
             save and load state (one a game; not UVMC2 and PiTrex games), the reset button, switch off
  Buttons    what each button of the controller does. Choose a line, press 4, then the button you want for it;
             the stick to the left instead: none. There are also: save and load state, fast forward (up to twice
             as fast), half speed, louder, quieter, sound on / off. Kept for each model of controller
  Network and Online: below

NETWORK (a tab of the setup menu; the box needs none to play)
  Cable      plugged in is enough: its address is shown there.
  Wi-Fi      switch it on, choose your network, enter the password: with a USB keyboard, or letter by letter with
             the stick (4 takes the letter, 1 deletes, 2 other letters, 3 done). From then on it connects by itself.
             "Wi-Fi country" is needed only if your network is not found.
  Add games  over the network, without taking the card out: "Add games (SFTP)" to "on" (until the box is switched off)
             or "always". Server, user and password are shown there; use a program such as WinSCP or FileZilla
             (SFTP, port 22). You see this drive in the folder games. New games are in the list at once.
             Switch it off again, or disconnect, before you cut the power.

ONLINE PLAY (the last tab) - with another box, the phone and tablet apps or a PC, in your home or over the internet
  Host       start a game, then: on this network, over the internet with a code, or in the public game room. Play on:
             the game starts for both when the other player joins.
  Join       pick a game from the list, or enter the host's code. You need the same game in your folder roms.

THE PICTURE DOES NOT FIT, OR IS TURNED
  The setup menu, Screen: "Rotation", "Picture size", "Move left / right", "Move up / down" - for a case that covers the edge.
  Nothing to be seen: hold all four buttons while it starts - safe picture settings and the setup menu.
  The controller's buttons are as at first then, too.
  Screens on HDMI or the Pi's DSI socket are found by themselves. One that needs a line of its own: config.txt on bootfs.

GOOD TO KNOW
  Switch the power off whenever you like: the system is write protected. The Pi's power button and the
  setup menu (Vectrex, "Switch off") shut it down too.
  High scores and saved games are kept on a part of their own, not on this drive.
  The first UVMC2 or PiTrex game takes longer to start: its SD card is made once from the folder.
  The games list's "PiTrex: get it" works once the box has a network; or copy the files into pitrex yourself.

LICENCES AND SOURCE
  Vectrex_EMU is free software (GPL): its source, also of this card, is on the page below, branch rpi5, folder pi5box.
  The system is Raspberry Pi OS Lite made smaller, its packages unchanged: each one's licence is on the card's system
  part in /usr/share/doc, with a list of the versions; their source: deb.debian.org and archive.raspberrypi.com.

https://github.com/hugonl31/Vectrex_EMU
