Vectrex_EMU for the Raspberry Pi 5
==================================

This part of the card is yours, it opens on any PC:
  roms\         your games (.bin .vec .um2 ...)
  overlays\     the overlays (.art), named like the games
  settings.txt  the settings, each explained there

At the first start it grows to the size of the card; games copied here before that stay.

The box only reads it. The system is write protected: switch the power off whenever you like.
High scores and saved games are kept on a part of their own.

Controller: stick or d-pad; Y X B A = Vectrex buttons 1 2 3 4; SELECT: the games; START: overlay on / off.
Any USB controller, arcade encoder or keyboard works, plugged in at any time.
The power button of the Pi shuts it down.

A small screen on the Pi's DSI socket or HDMI is found by itself. Screens that need a line of their own:
config.txt on the card's other part (bootfs).

https://github.com/hugonl31/Vectrex_EMU
