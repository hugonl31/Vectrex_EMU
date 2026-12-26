Vectrex_EMU for the Raspberry Pi 5
==================================

This part of the card is yours, it opens on any PC:
  roms\         your games (.bin .vec .um2 ...)
  overlays\     the overlays (.art), named like the games
  settings.txt  the settings, each explained there
  uvmc2\        the UVMC2's SD card        pitrex\  the PiTrex's SD card
  speech\       the speech chip's ROM (sp0256-al2.bin)

Start the box once before you copy large things here: at the first start this part grows to the size of the card
(what is here already stays).

The box only reads it. The system is write protected: switch the power off whenever you like.
High scores and saved games are kept on a part of their own.

Controller: stick or d-pad; Y X B A = Vectrex buttons 1 2 3 4; SELECT: the games; START: overlay on / off.
A Vectrex's own controller (with the Vectrex_USB adapter), or any other, without extra buttons:
  hold the stick one way AND all four buttons for a second:
    up      the games      (there: the stick chooses, button 4 plays - held: more -, button 1 goes back)
    right   the overlay on / off
    down    the reset button
    left    the setup menu: rotation, the picture's size and place, lines, volume ...  (F10 on a keyboard)
  All four buttons held while it starts: safe picture settings and the setup menu.
Any USB controller, arcade encoder or keyboard works, plugged in at any time.
The power button of the Pi shuts it down.

A small screen on the Pi's DSI socket or HDMI is found by itself. Screens that need a line of their own:
config.txt on the card's other part (bootfs).

https://github.com/hugonl31/Vectrex_EMU
