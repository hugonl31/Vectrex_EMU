# Vectrex_EMU release notes

The newest version is at the top. `VERSION` holds the version every push to GitHub publishes: the
build workflow replaces that release (title = the version, marked Latest) with the new build.

## v2.1.0

All systems: the PC program, RetroArch and the apps.

* **No more blue patches where lines cross or run close together.** Every line has a white core and a blue edge. Where a
  faint line met a brighter one, the emulator took the faint line's core for the bright one's edge and coloured it blue.
  You saw it on a large screen, for example in Veccy Road, Vectrexians, VecDoom and the web of Web Wars. Now each line's
  colour comes from the line itself. The brightness, the width of the lines and the colour of a single line are as
  before. The speed is the same.
* The 3D Imager's colours are unchanged.
* Online play works with 2.0.8 and 2.0.9.

New: **an SD card image for the Raspberry Pi 5** (Vectrex_EMU_RaspberryPi5.img.xz).

* It turns the Pi into a Vectrex: switch it on and Mine Storm starts. A stick and four buttons are enough for everything.
* The picture turns, shrinks and moves to fit a built-in screen. The power can be switched off at any time.
* Its setup menu has the screen, the look (lines, afterglow, overlay, room light), the sound with the buzz's volume, the
  network, online play and "switch off".
* Every button of a controller can be given another job: the Vectrex's four, pause, reset, overlay, save and load state,
  fast forward, volume and more. Kept for each model of controller.
* Your games go on the card's drive VECTREX, from a PC or over the network. UVMC2, PiTrex and online play work too.
* To write it: Raspberry Pi Imager, *Use custom*, the file as it is. Win32 Disk Imager needs it unpacked first.
* Only for the Pi 5, and tested on one so far. Not tested yet: a real Wi-Fi network, DSI screens, the power button.
* [The guide](https://github.com/hugonl31/Vectrex_EMU#raspberry-pi-5-the-sd-card)

## v2.0.9

The iPhone/iPad and Android apps. The PC program and RetroArch are the same as 2.0.8.

* **Your own groups in the games list**: every folder you make in `roms` with games in it is a tab with the folder's
  name. All, Games and UVMC2 show the games in folders too, as before. Tony Silveira's idea.
* The row of tabs scrolls when it does not fit; names were cut off on narrower phones.
* A game that comes with the app and that you moved into a folder stays there at an update. Before, it came back in
  `roms` as well.
* **8BitDo FlipPad**: when one is attached, the app asks once how you want the picture: whole, above the FlipPad, with
  the top menu hiding itself; as big as possible; or as it is.
* **Screen size** (Settings > App): make the picture smaller or larger over the running game, by touch or with left and
  right on the controller, so that nothing of it is behind a controller that covers part of the screen. Kept for each
  controller. For the upright picture.
* iPhone and iPad: Even sound is off by default again, it made the sound too quiet. It is in Settings > Audio.
* Online play works between 2.0.8 and 2.0.9.

## v2.0.8

All systems:

* **Last Human (UVMC2)**: GAME OVER and the other texts of its animations are whole. The emulator lost the top left of
  the letters; a photo of a real Vectrex showed it draws them complete. The emulator now sends a byte that is written
  shortly after the last one as the real shift register does.
* **Last Human v1.5.2**, both editions: the level label is clear of the time bar on a real Vectrex, the score and the
  lives are in the middle of the overlay's boxes.
* **Online play: both players need 2.0.8.** The timing above is part of the game, so an older version cannot connect.
* Buzz volume: 1x is the default again (0.75x since 2.0.4). A volume you chose yourself stays. RetroArch keeps the
  0.75x it has saved: Core options > Audio > Buzz volume.
* The apps and RetroArch: overlays let the light's own colour through, as the PC program does. White lines keep their
  blue edge; before, they looked grey through the clear parts.

The iPhone/iPad and Android apps:

* **Controls in one place**: tap a function, then press the button for it on your controller - any button of any
  controller. A button that already does something else changes places with it.
* More than buttons 1-4: RESET, pause, overlay, game menu, games list, eject, save and load.
* Controls is in the game menu too. The first time a controller connects, one small line shows its buttons for a few
  seconds; the game goes on.
* Buttons you had chosen before are kept.
* Android: a controller that drops out and comes back is the same player again. Before, it came back as player 2.
* iPhone and iPad: 2.0.7 did not start on iOS 27; this version does. Games and saves are kept.
* iPhone and iPad: Even sound (Settings > Audio, on by default) asks iOS for less of its own volume levelling, which
  raised the buzz in quiet moments. A little quieter, and the sound also plays with the silent switch on; switch Even
  sound off for the sound as before.

## v2.0.7

Windows, Mac and Linux:

* **A full command line**, for launchers (LaunchBox, Playnite, EmulationStation, Steam), arcade cabinets and scripts.
  `Vectrex_EMU "roms/Berzerk.bin" --kiosk` starts the game in full screen, switched on, with nothing asked; Esc closes it.
* Options for the overlay (on, off or your own picture), full screen, the monitor, the window's size, a turned screen,
  quality, volume, the intro and what is in port 2. They hold for that run only: your own settings stay as they are.
* `--settings arcade.ini`: a settings file of your own - lines like an INI, or JSON; `--save-settings` keeps a profile.
* A game can be a path, a zip, or just its name from the roms folder. `--help` shows everything; the README has a
  section with examples.
* Closed by a launcher or the system, the program ends properly on Mac and Linux too: settings and saves are written.
* Flash cartridges (Vectorblade, Telengard...): a new build of a game under the same file name runs here too. Before,
  the old build's save brought the old program back; it is now kept beside it as .old.

The iPhone / iPad app (with its next App Store version):

* Controllers without sticks that iOS does not list as a full gamepad are read too.

## v2.0.6

The iPhone/iPad and Android apps, Get games & extras > Add files:

* Your games go straight into the roms folder, with the file name you gave them. The Imported folder is gone: what is
  in it moves to roms at the first start, save states and all.
* Versions of a game stay side by side ("Thrust v1.2", "Thrust v1.3"), each with the game's box and overlay. The list
  shows the proper name of a game it knows by its contents, whatever its file is called.
* The same file name with other contents: the app asks - replace the old one, or keep both.
* The message says what became of each file: added, replaced, already in the app, not a Vectrex game, could not be
  read. Before, all of these were "0 games added". The game list opens at the game you added.
* A game is recognised by its contents: one sent to you as .txt works too. Left out: BIOS files, other files, the hidden
  files in a zip made on a Mac. In a zip with folders for versions, each version is added with its folder's name.
* Letters big or small, two files of one name, damaged zips, games that come with the app: nothing is overwritten
  unasked.

All systems:

* Flash cartridges (Vectorblade, Telengard...; the apps and RetroArch): a new build of a game under the same file name
  runs. Before, the save of the old build brought the old program back; that save is now kept beside it as .old.
* Get games & extras knows more versions of Berzerk, Blitz!, Dark Tower, Pole Position and Star Trek.

## v2.0.5

* Vec EMU (the iPhone/iPad app on the App Store): the Spike (purple) overlay is in it now - Duimon's, from his Mega
  Bezel set, with his permission. The PC version, RetroArch and the Android app already had it.
* Vec EMU's App Store page lists everything it does: 120 Hz, HDR, every cartridge from 4 KB to 512 KB and VecFever,
  the UVMC2 and the PiTrex, the 3D Imager and the light pen, VecVoice and VecVox speech, overlays, box art and labels.

## v2.0.4

* The Android and iPhone/iPad apps: when the game played last has been removed, the app no longer hangs on its
  start screen. It starts Mine Storm instead, wherever it is among your games; with no Mine Storm either, the
  Vectrex runs its built-in Mine Storm (no cartridge) and Get games & extras opens. A game that will not start
  is handled the same way. (The PC version already fell back to the built-in Mine Storm.)
* The Vectrex buzz is a little quieter by default: 0.75x (Settings > Audio > Buzz volume) - PC, RetroArch, the
  Android and iPhone/iPad apps, EmuVR. If you changed it yourself, your setting stays.

## v2.0.3

* Get games & extras: one version of each game - the North American one. Star Ship (the European name of Star Trek:
  The Motion Picture, renamed) and Web Warp (the European Web Wars, the very same game) are no longer offered. Copies
  you already have stay where they are.

## v2.0.2

* UVMC2: the game that runs is on the cartridge's SD card too, at its top - as on a real UVMC2, where every game is on
  the card. Some games read their own file from the card: Tensor Valley (Brandon Yates) keeps its 3D models in its
  .um2 and showed LOAD ERROR when started from the roms folder; it now plays on every system (PC, RetroArch, the
  Android and iPhone apps, EmuVR). Nothing is copied into your card folder; a file of the same name in it is used
  instead.

## v2.0.1

* Linux and Mac: the program's C helper for drawing the lines (and Smooth motion) is now in the app. It was missing
  there, so the slower numpy way drew every picture - about ten times slower, enough to miss frames at 120 Hz. Found by
  Klaus (wolfsoftgmbh) on GitHub, thanks!
* Get games & extras: Omega Chase, Patriots and Spike Hoppin' are no longer offered. They were listed as free to share,
  but they are not: Omega Chase's author does not allow it, and Patriots and Spike Hoppin' are still sold as
  cartridges. Copies you already have stay where they are.

## v2.0.0

* **UVP packages play as they are**: load a `.uvp` (a Universal Vectrex Package - tullulah's UVMC2 SDK packs a game, its
  music and its data in one file) like any game, on the PC, in RetroArch and in the Android app. The emulator first
  installs it on the UVMC2's SD card folder exactly as the cartridge's own installer would - the game, its files, and
  its record in `.uvp` - then starts the game. The package stays where it is; loading it again starts the game at once,
  and a newer version of the package replaces the old one's files. Put `.uvp` files in `roms` and the library lists them
  under UVMC2. A package without a UVMC2 game in it (PiTrex only) is refused with a message.
* The UVP installer (`installer.um2`, from the SDK) works too: `.uvp` files at the top of the card folder are installed
  when you run it, and it can uninstall games again.
* UVMC2 / PiTrex SD card: a file a game deletes on the card is now deleted in the card folder too (only a file that is
  still the one the card was made with - one you changed since is kept). Before, deleted files came back.
* RetroArch and the apps: a file you delete from the card folder yourself no longer comes back at the next game start.

## v1.9.9

* **The Android app is out**: `Vectrex_EMU-android.apk` on this release (Android 9 or later, 64-bit; not in the Play
  Store - open the APK to install it). The same core and picture as the PC, touch controls or a controller, the games
  list with box art, save states, online play with PCs and phones, and Get games & extras as on the PC. Included, as in
  the PC's zip: the BIOS with Mine Storm, Last Human and its UVMC2 edition, the overlays, box art for 112 games, the
  UVMC2 Movie Player with Bad Apple.
* EmuVR core 0.41 (the core of the Vectrex EmuVR mod, built from this version's source with VX_EMUVR; not in this
  release's zips): VR brightness is now a soft lift - the faint light brighter, white stays white, the dots and corners
  still the brightest - instead of a plain gain that turned half the picture flat white at 2x.
* EmuVR core: the mod's look.txt (EmuVR\UserData\VectrexStereo\look.txt) may set vrlift (1 - 4) and trailbright
  (0.25 - 6), read live while a game runs; a value there wins over the core option, an invalid one falls back to it.
* Test cartridges: GPU LOAD TEST (a heavy picture to measure the GPU path), and 64 KB images of it and of the 3D Imager
  flat test.

## v1.9.8

* PC: a lightgun. Press G (or click P1 PORT, which then shows an Atari XG-1) and the mouse aims the game's own sight:
  left button = button 4 (fire), right = button 3, middle = button 2. G again gives the normal stick back for menus. Not
  in online play.
* Star Hawk: Controls > Lightgun: steer moves the sight to the pointer as fast as the game allows; Lightgun: place puts
  it under the pointer at once, as a real lightgun.
* Star Wars (UVMC2) works without setting anything up. The game ignores small stick movements around the centre, learns
  how far the stick goes as you play and glides its sight after the stick; the lightgun allows for all three, so the
  sight lands under the pointer and gets there about twice as fast.
* Controls > Lightgun calibration: for other games whose sight sits where the stick is (The Empire Strikes Back): click
  on the sight five times, fine-tune the centre, the reach each way, the game's dead zone and the speed-up, and save it
  for that game.

## v1.9.7

* 3D Imager: a new view, Centre eye, now the default on every system (the PC, RetroArch, the apps). It shows one picture
  as from between the eyes, so you can aim: in 3D Narrow Escape the ship no longer jumps sideways between the left and
  right eye's pictures, and its shots fly where it aims. The emulator pairs each line of the two eyes by the game code
  that drew it, so near objects, shots, walls that run off the screen and lines drawn the other way all merge whole,
  with no stray lines or dots. Colour, left eye and right eye are still there (PC: Controls > 3D Imager view).
* 3D Imager: while the disc spins up, RetroArch and the apps show "3D IMAGER / DISC SPINNING UP" with its speed, instead
  of a still picture.
* 3D Narrow Escape: the far walls no longer flash red in the left eye. The game draws that eye's walls late, just as the
  red filter comes round; the disc's green now leaves room for them.
* PC: the 3D Imager's colours as saturated as on the phones.

## v1.9.6

* UVMC2: Dragon's Lair and Mach 3 (Nigel Harrison's ports) run. Dragon's Lair drew garbage lines: the cartridge's chip
  wrote zeros into its extra memory where the game only cleared its cache, so every room it loaded was damaged. Mach 3
  stood still after its DISC INITIALIZATION page: the emulator skipped ahead through a loop of the game and missed where
  it ends. The other UVMC2 games give the same pictures as before, at the same speed.

## v1.9.5

* Tube > Look Medium and Bright lift only the lines now: the afterglow and the glass's glow stay as in the Vectrex look, so
  on a dimmer screen the vectors are brighter while the trails and the glow keep their real level. Before, Medium's
  afterglow was 1.9 x and Bright's 3.2 x the Vectrex look's (their lines 1.4 x and 1.8 x), the glass's glow 1.6 x and
  2.8 x. On every system: the PC, RetroArch, EmuVR and the apps.

## v1.9.4

* The afterglow behind moving shapes without dark bars: on the PC with G-Sync, a line the game draws early in a frame
  left a dark bar in the trail behind it (the Ship Test), and with Smooth motion at a high refresh rate the lines shown
  between two game frames did the same. With G-Sync the trails now also match the photos of the real tube (the fastest
  lines' trails were about 1.6 x too bright).

## v1.9.3

* Afterglow length: 1.1x the new default on every system (was 0.6x) - fitted to photos of a real Vectrex's tube (the Test
  Cartridge's trail page): with it the trails fade as on the tube. A length left at the old default moves to the new one
  once; one chosen by hand stays.

## v1.9.2

* The afterglow fitted to photos of a real Vectrex's tube (the Test Cartridge's trail page): a slow line leaves the long,
  even trail the tube shows, the faint ends stay visible, and the trail is the same at 50, 60, 120 or 144 Hz (at 120 Hz the
  slowest trails were wiped out before). One model on the PC, in RetroArch and in the phone apps.
* Tube > Look: a new Medium look, halfway between Vectrex and Bright - the default on the PC and in desktop RetroArch
  (Bright stays the default on phones and mobile RetroArch). EmuVR: the look switchable, Medium the default.
* No vector colour options any more: every system draws the vectors in the one measured colour (the white core with the
  blue glow); the White balance / tint choices are gone.
* The afterglow keeps the vector's colour at any Afterglow / Afterglow brightness setting (both at the top turned it
  reddish), and Afterglow and Afterglow brightness act again in RetroArch (since v1.9.1 they did nothing there).
* PC: Afterglow length in the core's steps (0.05x - 1.2x, 0.6x the default) and a new Afterglow brightness setting
  (0.5x - 3x) - the same settings on every system.
* Reset all settings now resets everything, the look, HDR and brightness included, as a new install.
* Faster on the GPU, the same picture: the overlay sheet's lasting parts drawn once, and games that draw round shapes
  (Vectrexians) far cheaper to light.
* RetroArch core: a search field in the game browser; saved options move to the new defaults once; the CPU picture
  (EmuVR's) in the same vector colour.

## v1.9.1

* A new vector colour on every system: each vector by its own light profile - a neutral white core and a blue glow where
  its light falls off, twice as strong and extra wide - matched to Test Cartridge Rev. 4 on a real Vectrex. The brightest
  lines and dots are now white (the old 12000 K colour held red down everywhere): about 1.9 x the light in the Full Grid.
* More shine round the brightest dots and corner dots (the glow round a resting beam about 3.6 x as bright and 2.7 x as
  wide), as on the tube; Config > Tube > Corner glow strength still sets it.
* The beam's up / down difference as a real Vectrex has it, measured with the new Updown Test cart: no difference at half
  speed, at full speed the beam comes down about 1.1 % short of where it went up, adding up over long runs, and the Y
  integrator ends at its rail. The Full Grid Test's lower right and the Test Cartridge Rev. 4 grid's middle now look as on
  the tube. The Vectrex unit's setting is now "Y down-speed limit" (the measured unit: 1.1 %).
* RetroArch (and EmuVR): with run-ahead, long stray lines no longer appear (Vectrexians) and pictures keep all their lines
  after each reload. Save states from older builds do not load in this one; joining a running online game needs the same
  version on both sides.
* PC: Controls > 3D Imager view (both eyes / left / right), under the ports and always shown.
* New test cart (Tests): Updown Test - the beam up and down N times, eight pages, every page at 50 fps.

## v1.9.0

* The Full Grid Test drawn whole: the owner's Vectrex's Y rate difference (up faster than down) now leaks away in a long run of
  moves, as both of his grid photos show - the plain and the 25 fps grids lost their lower right before. Smooth motion leaves a
  picture drawn in thirds alone (the 50 fps grid showed double lines); each third flickers as on the tube.
* Long frames (slower than the BIOS's 50 a second - the Full Grid Test, 25 a second): each line at the light it averages over the
  frame, as the eye sees the flickering tube; with G-Sync the first-drawn part of such a frame (the grid's lower left) had faded out.
* PiTrex calibration shipped on every system (PC, Mac, Linux, RetroArch, the apps), as the UVMC2's: the card's
  vectrexInterface.ini gets the emulator's tuned values once (the file before kept beside it); later calibrations stay.
* Shift+F12 (Record > High-res snapshot): the screen drawn again at up to four times the window's size. F12 is the
  instant snapshot, exactly the picture shown, at the window's size.
* Online > Find LAN games... (PC, Mac, Linux): the games hosted on this network, one click joins (the list was
  only in the window behind Join with a code).
* Get games & extras (PC): the PiTrex's SD card from the project's own copy when Malban's site offers that same
  version - his site is slow for its 190 MB; a newer version still comes from his site.
* Glass curvature 0 is always a flat picture: with Tube geometry off it no longer stretches the picture's edges (it
  took a curve out that was not there). The curvature comes with Tube geometry; without it the picture is flat.

## v1.8.9

* Android: less input delay - each picture is drawn just before the display takes it, at most one waiting in
  Android's queue (it drew ahead until the queue was full: 29 ms at 120 Hz, 45 ms at 60 Hz from the swap to the glass
  on the Nova).
* Android: the input delay measured - with the new Input Delay Test cart (Tests: a square while a button is held) every
  press shows its time from the button to the glass, the log has the details and averages.
* Threaded emulation for Vectrex games (Settings / Core Options > System, off by default): the 6809 emulated while the
  picture is drawn - steadier on a busy game at 120 Hz (Vectrexians), one refresh more input delay. Not during online
  play.

## v1.8.8

* iPhone / iPad and Android: Max brightness is Gameplay by default (the screen at its brightest while a game plays,
  yours in the menus); Off or Whole app in Settings > App.
* iPhone / iPad and Android: UVMC2 and PiTrex programs run at 60 Hz when 120 Hz is only the default (a rate you chose
  stays): their emulation is a processor of its own, and at 120 Hz the refreshes waited for it (VecDoom: about 50
  pictures a second on the Nova); back to 120 Hz at the next Vectrex game.
* Android: the UVMC2 / PiTrex emulation thread put on the fastest core from its own thread (moved from outside,
  Android refused it); the log splits each run's time (emulation, Smooth motion, lines, afterglow, GPU) as on iOS.

## v1.8.7

* Quality auto: the device is tested once and never in the middle of a game. The iPhone / iPad and Android apps ask
  first ("Device test": Test now / Later), show each step on the start screen, and then say what came out: every
  effect on at full quality, or which effects this device runs without at each screen rate. The test measures every
  screen rate at the largest picture the screen can show, with the overlay on; it runs again only after an update
  that changes the drawing, or for a bigger screen (asked again). So switching the
  overlay on, turning the device or changing the deck never holds a game up (on the Nova it held Last Human up for
  14 s the first time the overlay went on). The RetroArch core tunes at a game's start, never later in it.
* Quality auto, the rule: the costliest effects go off first; drawing only every second picture is the last resort.
  It used to go first, because it always saves the most: the Nova at 120 Hz with an overlay showed 60 pictures a
  second for it. On the PC the same rule, and Optimize measures with an overlay on.
* Android: one emulator run every refresh when the screen runs at the emulator's rate (as on iOS since 1.7.6): the
  deck's FPS holds 120 at 120 Hz.
* 3D Imager: one eye's pictures only, left or right - no double image without the goggles (RetroArch: Core Options >
  System > 3D Imager; the apps: the same in the settings; PC: Add-ons > 3D Imager > View). Colour, both eyes at once,
  stays the default.
* Overlays for UVMC2 programs (.um2): a Vectrex game's overlay only for that game's UVMC2 edition (Last Human
  (UVMC2)); any other UVMC2 program only gets an overlay named for the UVMC2 (Armor Attack (UVMC2).png). The card's
  arcade games renamed to a Vectrex game's name showed that cartridge's overlay, made for another screen. Every
  platform alike.
* Android, as the iPhone app: the screen is asked for the game's rate (choosing 120 Hz switches the display, no system
  setting needed); the first start asks what to download (everything on, the size shown, mobile data said); 120 Hz
  the GPU cannot hold falls back to 60 for the session (the default rate only); HDR's headroom read every second
  (Android 14).

## v1.8.6

* Cartridge labels: the plain area round the small print is a whole number of grid squares, the same on both sides,
  with at least half a square beside the text (half to one and a half squares, one on average) - as the real GCE
  labels, centred. Some labels had only a sliver of a square beside it. The drawn cartridges, the PiTrex's label and
  the full set (artwork-1) alike.
* iPhone / iPad and Android: Max brightness (Settings > App): Off, Gameplay (the screen at its brightest while a game
  plays, your own brightness in the menus) or Whole app - whatever the brightness slider or auto-brightness says, for
  the thin lines through an overlay in a dark room. Your own brightness back when you leave the app.
* iPhone / iPad: the deck's GPU bar works (iOS's OpenGL ES has no GPU timer: the app's own timing of each picture).

## v1.8.5

* Real box art in the games list: box fronts and cartridge labels for the 112 games with real artwork in Simon
  Quincey's Vectrex 2D Front Cover Box Art pack come with the emulator on every platform
  (system/vectrex_emu/thumbs/shipped). Each one remade on our own box and label design - the silver paper with its
  sheen and wear, the real boxes' layout, the real labels' small print (TeX Gyre Heros, fitted to photographs of real
  labels: "(c) GCE 1982. All Rights Reserved. MADE IN HONG KONG", the licensed games' trademark line, a homebrew's
  author and year) - with the game's title artwork and picture from his pack (used with permission). Matched to your
  ROMs by name (case, punctuation and "(...)" parts don't matter; other known spellings in its index.txt); the other
  games keep the drawn cartridge and box. The full set (all 280 games, remade the same way) is a separate download,
  the GitHub release artwork-1.
* Last Human's and Robot Arena's labels and boxes (Hugo Bokhorst's) come with the emulator too; the full set has an
  extras folder with his labels (PNG), his SVG label reconstructions and the Vectrex logo (SVG).
* Drawn cartridges and boxes: the print has the paper's gloss too, and the label's small print is set as on the real
  labels (on a plain two-row area of the grid).
* The PiTrex's cartridge and box in the same design: its new title logo, its picture in the boxes' frame.
* Your own pictures may be JPEG as well as PNG, and still come first.
* The games list's pictures at 80 % brightness on every platform (70 % since v1.8.2).
* The Test Cartridge Rev. 4's grid steady, and other games that time their own frames (Polar Rescue, Spinball, Tour
  De France, the Zero Test): a piece of a frame the emulator had to cut is joined to the rest of the game's frame (PC,
  phones and RetroArch alike). With Smooth motion off (phones, RetroArch) a held line ends at its own copy.
* Vectrex unit: the beam's rate one way against the other - 'Y rate up vs down', 'X rate right vs left', -3..+3 %. The
  Owner's Vectrex preset has Y up 1.16 % faster (measured on a photo of the Full Grid Test); the tube map is refitted
  with it, so the default look stays as it was.
* Get games & extras: every download checked before it is unpacked; the project's archive.org mirror as a fallback.
* Cartridges in the games list drawn at up to 840 px (sharp at 2 a row on a big tablet).

## v1.8.4

* Drawn boxes: the picture now portrait, in the place and shape of the real boxes' pictures, one of 12 vector scenes
  (grid and mountains, ringed planet, asteroids, city, tunnel, wireframe object, sunset, space station, hills,
  corridor, comet, moonscape) with its own frame and accent colour per game - the title only in the pill.
* Your own labels: put just the label in system/vectrex_emu/thumbs/labels (PNG, the game's name; 1000 x 545, 1.835:1)
  and the emulator puts it on the cartridge itself, on every platform. A picture of the whole cartridge in carts still
  comes first. The README's "Your own pictures for the games list" has the sizes and templates for labels and boxes.
* The games list's pictures are made at the size they are shown (256 to 840 px): faster to open, much less memory -
  on the PC 360 -> 43 ms and 98 -> 9 MB for a full list at 6 a row.
* iPhone / iPad: the content download runs over a normal connection at full speed while the app is open, and goes on
  in the background (from where it was) when you leave the app.

## v1.8.3

* Games list (PC, iPhone / iPad, Android, RetroArch): a game without a picture of its own gets a cartridge with its
  title in a blue pill on the label and a box with its title, drawn by the emulator - the same on every platform. The
  title is the file's name without brackets and version marks; libretro/genart_titles.txt sets a title by hand. Your own
  pictures in system/vectrex_emu/thumbs (boxes, carts, PNG, the game's name) come first; overlays have no stand-in.
* The PiTrex's box on its own grid paper.
* Fonts: Archivo Black (SIL Open Font License 1.1); stb_truetype (public domain).

## v1.8.2

* UVMC2: a new default calibration - the one shipped before was wrong; this one is hand-tuned (scale 150, tail 1016,
  brightness 100, aspect 278, window 13250 x 16750). It is written once to every UVMC2 SD card the emulator uses, on
  every platform (PC: at the start; RetroArch, iPhone / iPad, Android: at the first UVMC2 game), also over a
  calibration of your own: your old file is kept beside it as uvm2.cfg.before_20261123. A calibration made after that
  stays. Please check the new look of your UVMC2 games; to calibrate again, start the game with buttons 2 + 3 held.
* The calibration is now also in .conf/uvm2.cfg on the card, where games built with the newer UVMC2 SDK read it
  (config/uvm2.cfg stays for older games).
* Games list (PC, iPhone / iPad, Android, RetroArch): button 1 goes back, button 3 no longer - buttons 2 + 3 can be held
  while button 4 starts a game, which opens a UVMC2 game's calibration, as on the real cartridge. In the phone apps
  button 1 is back on every screen.
* UVMC2 games: Calibration (2 + 3 held) in the games list - PC: right click; RetroArch: hold button 4 or the game's
  tile; iPhone / iPad and Android: touch and hold the game.
* The UVMC2 Demo is no longer included.

## v1.8.1

* Look (PC: Tube > Look; iPhone / iPad and the Android app: Settings > Look): Vectrex - the measured picture, the default
  on the PC. Bright is the default on phones and tablets.
  Bright - for a small screen, whose thin lines give little light: the tube's light lifted and the beam 30 % wider.
  On an ordinary screen the faint lines come up and the top is pressed into white; on an HDR screen the whole
  ordinary picture moves up to the screen's peak.
* The afterglow on iPhone / iPad, Android and RetroArch as on the PC: its faint end was a little too bright there, and
  the phone apps dimmed the whole trail with the screen's brightness (to half at full brightness).
* Brighter afterglow (iPhone / iPad and the Android app, below the Look): the trail 20 % brighter - on a phone's small
  picture it is lost. Off by default.
* The Bright look lifts the afterglow with the lines, on the PC too (there the bright lines' trail stayed as it was).
* The overlay's plastic glow and glints follow the picture at once: they were smoothed over 0.15 s and trailed behind
  moving things.
* iPhone / iPad and the Android app: the afterglow matched by eye to the PC's - its bright start 1.5 times as long, its
  faint end twice as long at three quarters of its level. The PC and RetroArch keep the measured afterglow.
* Android app: on / off settings show a switch, as the iPhone app's.
* Colours: the deck, the on-screen controls, the menus and the window in a deeper blue - the default - or green (PC:
  Display > Colours; phones and RetroArch: Video > Colours). Next to a real Vectrex the green made the vectors look
  greenish. The PC's and the apps' own menus change at the next start.
* The glow round the vectors bluer than their bright core, and beside a line three times as bright at the line, falling
  to black at the same distance as before - next to a real Vectrex the vectors looked greenish.
* PC: the game library, as the phone apps' (L, the deck's cartridge) - tiles as cartridges, boxes or overlays, 2 to 6 a
  row or titles only, a search, the categories All / Recent / Games / UVMC2 / PiTrex / Tests; it fills the picture's
  place above the deck. The pictures: your own, in system/vectrex_emu/thumbs/boxes, carts, overlays (PNG, the game's
  name). Display > Game list switches back to the simple list. The PiTrex is first in it, with a cartridge and a box of
  its own; in the titles-only view it and the UVMC2 / PiTrex programs are marked as in the simple list.
* iPhone / iPad and Android: the PiTrex first in the library too, with the same cartridge and box; in the titles-only
  view it has its raspberry and UVMC2 games their own colour, as on the PC.
* The library's pictures 30 % less bright on every platform: the eyes stay used to the vectors' level.
* PC, Pause: the picture stands exactly as it was shown - the bloom no longer fades away while paused.
* PC, Snapshot (F12): the picture on the screen at that moment, at the window's size - not drawn again some frames
  later.
* PC, Authentic size (9): the overlay really 162 x 207 mm (it came out 191 mm).
* Test Cart, a cartridge to compare the picture between platforms (trail, levels, dots, corners; buttons 1-4): the
  phone apps carry it (Library > Tests), `tools/testcart_compare.py` measures snapshots of it.
* A new test cartridge, Glow Test: two full-length lines, still or moving at three speeds, the refresh rate from 50
  down to 25 a second.

## v1.8.0

* A new picture, the same on every platform (PC, iPhone / iPad, Android, RetroArch): the simulated beam lights a simulated
  phosphor. The light of every place follows from the time the beam spends there, by one law measured on photos of a real
  Vectrex - a slow line is brighter, a resting dot grows wider, a line's start shows its dot, crossings and repeats add
  up, the glass round a bright spot glows a little. No separate rules for dots, corners or glow any more.
* The timing as measured on a real Vectrex (five hand-timed test cartridges, photographed): the spot settles in three
  stages (lag 13.3 cycles), RAMP's and the beam's delays, the shift register's clock. Corners, joins and small text come
  out as on the tube.
* One look. Tube > Look (Bright / Vectrex) is gone, with the line renderer's switches that no longer do anything:
  bloom and its second pass, Corner glow, Corner dots, Dwell spots, Fast sweeps fainter, Smooth curves at bends, Beam
  width, Brightness, Even beam.
* HDR (PC with an HDR monitor, iPhone / iPad, Android 14): the same picture from black to the middle; where an ordinary
  screen rolls off towards white, the brightest lines and dots go above it, softly up to the screen's peak.
* The picture's and the Vectrex unit's settings go back to their defaults once with this version (sound, controls,
  games and overlays stay). A saved deflection lag of 6 becomes 13.3.
* Online: version 13 - both players need this version.
* Not yet on the new picture: the EmuVR flavour and the core without a GPU (they draw on the processor).

## v1.7.6

* Look (PC: Tube > Look; RetroArch: Tube > Look): Bright, the default - all lines pushed up to white, bright vectors on a
  dim screen. Vectrex - as a real Vectrex, measured on photos of one: dots and slow lines stand out with a glow, the
  other lines lower; wants a bright screen.
* Dots and the beam's resting spots glow more, as on a real Vectrex (Test Cartridge Rev. 4's INTENSITY screen).
* The case's glossy walls as on a real Vectrex: flat, the picture mirrored straight and evenly, fainter and sharper.
* Online (PC): rollback for Vectrex games - smooth over real networks; card games (UVMC2, PiTrex) streamed from the
  host. The host can switch between Vectrex and card games mid-game. Take port 1 / Take port 2; the host's saves
  (Vectorblade's calibration, Last Human's save chip) go to player 2; chat also while a game is streamed.
* RetroArch: the control deck on Auto - a slim pop-up deck on a real 4:3 screen, none elsewhere.
* UVMC2 and PiTrex games use the unit's zero hold; every game starts with its unit's settings (Last Human calibrated
  right after a UVMC2 game).
* RESET as on a real Vectrex: the BIOS decides between the title screen and a cold start.
* PC: F12 and recording in full screen take the case only.
* The core no longer uses more memory with every game switch.
* Online: joining a game always starts both players' games anew. Joining a running game sent its state - up to 2 MB
  - which stalled a phone's own network (Wi-Fi Direct) and parted the two games at once (an iPad with an Android
  handheld). A fresh start for both is quick and plays the same on every device.
* The test builds: the iPhone / iPad app keeps its log while it has no internet (on a phone's own network) and sends
  it later; the Android app writes its log next to the core's as well.

## v1.7.5

* iPhone and iPad together with no network at all: Online > Nearby - iPhone and iPad > Host for an iPhone / iPad
  nearby. The other device sees the game in the same list and joins with a tap - through Apple's peer-to-peer Wi-Fi
  (as AirDrop): no router, no hotspot, no internet, also where a hotel's Wi-Fi keeps its guests apart. Wi-Fi must be
  switched on (connected or not). Between Apple devices only; with Android and PCs: the Android app's or the PC's own
  network (Nearby), which an iPhone joins in its Wi-Fi settings.

## v1.7.4

* Online through the meeting point (relayed - a hotel's Wi-Fi, two routers that do not connect): the round trip is
  measured properly. Its test pings had to come back within 0.5 s; through a hotel's relay none did, 100 ms was
  guessed, the input delay was far too short and the game ran at a third of its speed. An answer now counts whenever it
  comes (each ping carries its send time), up to 24 pings until 4 have answered, and a relayed game gets 2 frames more
  room. The PC version measures the same way.
* The iPhone / iPad and Android apps: while an online game waits for the other player, no extra runs to fill the
  sound - they drew pictures nobody saw (115 runs, no pictures a second).
* Join the nearby host goes only to a host's own network (a phone's hotspot or Wi-Fi Direct group, a PC's); on a
  hotel's Wi-Fi its address was the hotel's router. On the iPhone, Host on your Personal Hotspot checks that the
  hotspot is on and says how otherwise (an app can not switch it on).

## v1.7.3

* Player names are tied to the device: its secret key for the meeting point is made from the device (Windows'
  machine id, Linux's machine-id, Android's id for the app; on an iPhone / iPad kept in the Keychain), hashed with the
  program's own salt - the meeting point never sees the id. A fresh install on the same device asks the meeting point
  and gets its name back ("Welcome back") instead of asking for one. Names chosen before keep their key.
* The iPhone / iPad and Android apps ask for the name once, at the first start, and reserve it at the meeting point
  (taken: another one is asked for; no connection: kept on the device and reserved at the next online game). A name
  changed in Online is reserved anew and the old one set free.
* The meeting point answers which name a key holds (tools/vxrelay.py, 'W'); the core can reserve and look up names
  (vx_net_claim, vx_net_whoami) for the apps.

## v1.7.2

* The PC version shows HDR on an HDR monitor (Windows with HDR on; View > HDR, on by itself): the picture goes
  through DirectX in Windows' extended colour space, and the brightest light - what the tone curve's shoulder takes
  away on an ordinary screen - rises above white, up to the monitor's peak. Ordinary pictures stay at the brightness
  Windows gives them. The iPhone / iPad and Android apps already had HDR; the RetroArch cores keep RetroArch's.
* Online player names are capitals and digits only (A-Z, 0-9; letters typed in lower case become capitals, other
  characters are left out). An earlier name with _ or - loses them and is reserved again. Hosting and joining need a
  name: the apps say so when it is missing.
* iPhone / iPad and Android: Settings > Reset all settings (every setting back to its default, after a question); a
  long press on one setting sets that one back. On the iPhone a slider opens where its value - or its default - is,
  and a double tap on it gives the default.

## v1.7.1

**Online: Nearby - no router, no internet**
* Online > Nearby > Make a network and host: the host makes a Wi-Fi network of its own and hosts the game in the slot
  on it. On Windows a Wi-Fi Direct access point that phones and PCs join as any network (VECTREX-EMU-xxxx), on Linux
  NetworkManager's hotspot; on a Mac use Internet Sharing, then Host on local network. The Android app makes a Wi-Fi
  Direct group (DIRECT-VX-VECTREX-xxxx); on an iPhone or iPad turn on Personal Hotspot and host there.
* The network's name and password ("vectrex" and four digits) are made once and kept on the device: the second time,
  the other phone or PC knows the network and joins it by itself.
* The other players join that network in their Wi-Fi settings; the game is then under Games on this network, or
  Join the nearby host goes straight to it (an ad-hoc network's host is its router).
* A host's game is announced on every network the device is on, not only the one with the internet: an ad-hoc
  network's games show in the list too.
* Joining a running game through the meeting point (relayed) now starts both anew: the running game's state - about
  2 MB - took some 15 seconds through the meeting point while the host's game stood still. Direct and on a network it
  is still joined as it runs (well under a second).

**The Android app (a test build)**
* Our own app around the core, no RetroArch - as the iPhone / iPad app: the picture with HDR where the screen has it,
  touch controls, controllers (button 3 back, button 4 picks), the core's modern control deck, the library (cartridges,
  boxes, overlays, 1-5 per row or titles only), the settings, save states and online play with phones and PCs. It
  reads the Vectrex's files and games from its own folder or from RetroArch's (BIOS/vectrex_emu, ROMs/vectrex).

## v1.7.0

**Online play**
* The host can change the game while connected: the game picked in the browser starts for both players at the same
  moment, player 2's copy found by its MD5 (a player without the game is told, and the game goes on). This works
  between PCs and with the iPhone / iPad app; UVMC2, PiTrex and VecLink games still start a new session.
* A dropout no longer ends a game: both wait for the connection to come back ("No connection - waiting"), and only
  Leave ends it. The host's game goes on after the other player leaves, and it is hosted again.
* The power-on is the same on both sides whatever each machine played before: the RAM's random seed counted the
  machine's own power-ons, and two machines with a different history powered the same game on differently - out of
  step soon after the start or after a game change.

**The RetroArch core**
* A modern control deck (Control deck look; the default on Android and iOS, the classic strip on the PC): rounded
  panels of one width whatever they show - the figures (PAUSED, OFF), port 2's device, the cartridge (OUT), RESET -
  and the volume as a knob, or as a bar on the slim deck; the pop-up deck has a tab under the picture.
* The overlay is drawn with fewer texture reads (the afterglow read once per pixel instead of six times): the same
  picture (x1.0000 in light, at most 8 of 255 apart in a few pixels), less work for a phone's or handheld's GPU.
* For the iPhone / iPad app: joining a running game without a reset (app to app), RESET and another game for both
  players, the deck's states.

## v1.6.9

* The phosphor trail on black now looks as it did through an overlay: its faint end is lifted, so a moving object's
  afterglow stays visible as long as it does behind an overlay (measured on Armor Attack's jeep and Mine Storm's
  mothership, overlay on and off at the same moment). Lines, dots and the overlay's own look are unchanged.

**The RetroArch core**
* The same trail on black. And through an overlay the sheet's own light - the plastic glow, the scratches' glints, the
  ceiling light's reflection - no longer lifts the trail it lies over: it was added to the picture as a screen value,
  which brightened the faint trail 1.4-1.8x; the trail now gets the sheet's colour and light as light, and the
  plastic glows from the lines and dots as they are drawn. Lines, dots, the sheet and its glow measure as before.
* New for frontends without their own netplay (the coming iPhone / iPad app): online play the PC version's way, in
  the core - it plays the PC version (the meeting point, codes, the game room, a game on a network without the
  internet, UVMC2 and PiTrex games with their SD cards). RetroArch keeps its own netplay.

## v1.6.8

* Last Human, the newest builds of both editions: 16 shots (above 8 at half rate, as the game draws them), shield
  bots that turn slower, centipedes that start in cages, and misaligned vectors with many shots fixed - with the
  owner's list of ten changes.

**The RetroArch core**
* A game slower than the screen no longer flickers: Vectrexians (45 frames a second on a 60 Hz screen) showed one
  game frame per refresh, and what a frame left out went dark for one or two whole refreshes. Now each line stays lit
  until the game draws it again - as the PC version's phosphor holds it - with Smooth motion on or off.
* New: Core Options > Video > Fill skipped lines (off by default). Some games leave lines out of a frame on purpose -
  Vectrexians skips one row of aliens each frame, Last Human half its shots when more than 8 are flying. A real
  Vectrex shows those dimmer for a moment, and so does the core by default; on, they stay lit until drawn again.
* Fixed: Last Human could flash black for a tenth of a second with many shots: a game that ends its frame twice in
  a row made a very short empty frame, shown on its own. Pieces shorter than 15 ms now join the next one, as on the
  PC.
* The control deck: a GPU meter (the graphics chip's own time for each picture, as on the PC). EMU RATE is measured
  over the last 4 seconds and shows a steady 100 % while every refresh comes on time - it wobbled 98..101 % before,
  and it still drops at once when the system falls behind. MONITOR no longer counts run-ahead's hidden runs (it said
  120 Hz on a 60 Hz screen).
* The ROM browser as on the PC: Recent (the last ten games played) and the PiTrex at the top of the first folder,
  the UVMC2 and PITREX tints named in its title band, and it opens again in the folder a game was loaded from - the
  PiTrex's too, not its SD card folder.
* The control deck on a touch screen: P2 PORT only shows the port 2 device (chosen in the core options), and RESET
  works on a short hold of its upper half, near its word. A thumb slipping off the right stick no longer switches
  port 2 or resets the game.
* A new icon: a render of our new 3D Vectrex model - black plastic, the grey glass tube, the Vectrex logo strip - on an
  off-white tile with rounded corners (Windows, macOS, Linux and the iOS app alike).
* The ROM browser: when the PiTrex's SD card files are not there, "PiTrex: get it" at the top fetches them from
  Malban's site (his newest, about 190 MB) and unpacks them into the core's folder - the progress on the entry.
* Controls > Keyboard as on the PC (off by default; on for iPhone / iPad): the arrows the stick (Shift: half), A W S D
  buttons 1-4, P pause, L the ROM browser, O the overlay, Ctrl+R RESET, Ctrl+E eject, Page Up / Down the volume knob,
  Ctrl+K typing to a UVMC2 / PiTrex. Turn off RetroArch's own keyboard binds for the letters it uses.
* Picture size auto: the biggest picture that fits the screen as it stands - an upright phone or tablet now gets its
  full width's sharpness too (a wide screen as before), measured again when the rotation changes.

## v1.6.7

* Fast forward: hold Space and the game runs 4x as fast, without sound; EMU RATE shows about 400 %. Every 4th frame
  is shown, so the picture stays as bright as at normal speed. Not online, with a VecLink cable or while recording
  (both consoles, or the video, run at normal speed). A player who has Space as a control keeps it - then Space plays.
* Fixed: View > Always on top, saved on, did not work after a start (the window came to the front once at the start
  and that switched it off again) - it took switching it off and on. Thanks to David for the report.

## v1.6.6

* The ROM browser pauses the game while it is open: PAUSED shows in the strip below the picture, and closing the
  browser goes on where the game was (it ran on unseen before). Online the game runs on - a pause there is both
  players'.
* Paused, EMU RATE shows 0 % in green - it showed -- (or, with the RetroArch core's browser open, a red 0 %, as if
  the emulation could not keep up).

**The RetroArch core**
* The ROM browser opens on the running game each time - its folder, the game chosen - even after it was closed in
  another folder.
* With the ROM browser open the control deck says PAUSED, EMU RATE 0 % in green.
* The buttons by default: RESET on L1, Pause on L2 (Quick Menu > Core Options > Controls).
* Fixed: with RetroArch's run-ahead on, a game switched in from the ROM browser could stop at once with one note
  held (Pole Position, then Scramble): run-ahead loads the state of the frame before, and that was the old game's.
  Each save state now names its cartridge; another cartridge's state is not loaded.
* Fixed: on Android, loading a game from the ROM browser could crash RetroArch after it had been in the background
  (its graphics are made anew then; the browser's picture kept the old one's name). A game switch also no longer
  makes RetroArch set its video up anew.
* Fixed: after a game switch from the ROM browser the last game's overlay could show faintly under the new one
  (Armor Attack's walls under Scramble's overlay) - its texture was made anew only when the overlay came at another
  memory address.
* Android: a crash or a hang (no refresh for 3 s) is written into the core's log (`system/vectrex_emu/vectrex_emu.log`)
  with where it happened.

## v1.6.5

* Fixed: the room's light (on an overlay's clear colours and print, on the glass without an overlay) was added to the
  picture as screen values, not as light - the faint light of the phosphor (the trail, the glow, the lines' soft
  edges) looked stronger the more room light lay under it. The two are now added as light: the phosphor looks the same
  on black, through an overlay and at any Room light.
* The phosphor trail is 1.5x brighter: on black it now looks as it did through an overlay before.
* Last Human keeps its calibration, difficulty, high scores and Arena 2 through a restart: the cartridge's DS2431 save
  chip is there, kept as `<rom>.ds2431` next to the ROM (not online: both players start alike).

**The RetroArch core** (`Vectrex_EMU_RetroArch_*.zip`: Windows, Linux x64 and arm64, Android, macOS)
* The emulator, the tube's look (on the GPU), overlays, the Vectrex unit, UVMC2 and PiTrex as a RetroArch core,
  with a ROM browser, a control deck and tate mode for handhelds. Each zip has RetroArch's folders (cores, info,
  system) and INSTALL.txt.
* Netplay: 6809 games through RetroArch's own (rollback - Windows, Android and Linux play together), UVMC2 and
  PiTrex games in lockstep as the desktop's online play. For the sticks the host sets Port 1 and Port 2 to
  "Vectrex controller" (Max Users 2). The macOS core is not tested yet.

## v1.6.4

* Get games & extras: each item downloads on its own, side by side - another one can be started while one
  is still coming in, and Download all fetches them all at once (the bar: their average). Only the item that is
  downloading has its buttons off.
* Setup: the window follows its rows - after Download everything missing the bottom (Keys and start, the buttons)
  was cut off; it grows (or scrolls, on a screen too small for it).

## v1.6.3

**VecLink: two Vectrexes, one cable**
* Online > Test VecLink on this PC starts a second window, Vectrex B, with the same game, its controller
  port 2 joined to this one's by Alex Herbert's VecLink cable (version 2: buttons 1-3 and ground straight through).
  Games made for two consoles run with their own screen each: Berzerk Arena's LINK GAME (Alex Herbert, 2005), the
  VecLink example in VIDE - and your own code, to test before two real consoles. Choosing it again unplugs the cable
  and closes Vectrex B. The two windows sit side by side (A left, B right, made smaller to fit when needed; A's window
  goes back to its size and place when the cable is out). Two controllers: each window has its own - player 1's
  drives A, player 2's drives B, both at once. One controller or the keyboard: the window in front; F8 brings the other
  Vectrex to the front.
* Exact: the two consoles run in step to the CPU cycle wherever the cable is read - the transfer (~9600 baud on the
  button lines) behaves as on two real consoles. A console that changes its game joins the running one, as when a
  cartridge is swapped on one of two linked consoles. While the cable is in, port 2 is the cable's (no speech module,
  light pen or 3D Imager) and online play is off.
* Online > Host VecLink game: a VecLink game over the internet - you are Vectrex A, player 2 (Join with a code, with the
  code) Vectrex B, each with their own screen. Each PC runs both consoles (its player's in the window, the other one
  unseen: no picture or sound, about 1-2 ms of one CPU core a frame); only the controllers travel, as in any online
  game. The two consoles run in 20 ms slices of the cable's clock, agreed between them, so both PCs compute exactly the
  same pair: tested Windows against Linux (this PC and a GEEKOM mini PC, 4000 frames, 160 sync checks, the same
  checksums at the end) and in two app windows on one PC.
* Checked: Alex Herbert's V2 example links and passes the stick from one console to the other; Berzerk Arena's link
  game starts on both consoles from either one's button.

**Online on a local network**
* Online > Host on local network (LAN): hosting directly on UDP 7744, no meeting point and no internet needed, and the game
  announced on the local network once a second (UDP 7743). On the other PC the Online window lists it under Games on
  this network (name, host's player name, address; VecLink games marked) - one click joins. Typing the host's address
  in the join box still works. Two PCs with one cable or a switch are enough (without a router Windows gives each an
  automatic address after a minute; the announcement reaches those too). The Online window's VecLink game box makes a
  LAN game a VecLink game.
* Names on a LAN: the joiner now sees the host's name too (it comes with the game; before: PLAYER 1). A player
  without a name yet and no internet - a LAN on its own - was stuck at the name window (the meeting point reserves the
  names): Use on this network takes the name for games on this network until it can be reserved.
* Tested: two app instances on one PC (found, joined, 1056 frames, no desync); a Linux PC's announcement listed on
  Windows; names both ways with no meeting point.

**The one-click update**
* A download that stalls (nothing for 15 s), breaks off or crawls (under 250 KB/s for 8 s) picks up where it stopped
  over a new connection (an HTTP Range request) - usually a faster GitHub server. The window shows MB, percent and
  speed.
* When the download is complete the same window says what Install & restart does and what happens to your files:
  ROMs, overlays, SD cards, saves, calibrations and all settings are kept, the settings backed up as
  system/settings_before_<version>.json, only the program and the included Last Human replaced. Later changes
  nothing (the download is removed).

**Menus and the strip below the picture**
* Online menu: clearer names, grouped - Host with a code, Host public game, Host on local network (LAN), Host VecLink
  game, Test VecLink on this PC | Join with a code, Find public games | Chat, Take port 1/2, Leave game | Online settings.
* P2 PORT: a click still plugs in the next device; held, a menu of them all opens above it (Joystick, VecVox,
  VecVoice, 3D Imager, Light pen, Port 2 settings) - slide to one and let go, or let go and click one.
* VecLink has its own pictogram, the cable with a plug at each end: on P2 PORT (labelled VECLINK) while Test VecLink
  on this PC is on, and on both ports, with the players' names, in an online or LAN VecLink game.
* While the VecLink cable is in no other port 2 device can be chosen (said so), and a game's own accessory (a 3D
  game's Imager...) is told unplugged; with the cable out it comes back.

**Fixed**
* The VIA's timer 1 started at $FFFF (the longest wait) ran out at once instead of after 65537 cycles - VecLink V2's
  transfer timeout used it. No other tested game changed (the state frame for frame on Last Human, Armor Attack,
  Vectorblade, Mine Storm, Berzerk, Clean Sweep).
* Online: the version number went up (11) for this fix, so both players need v1.6.3.

## v1.6.2

**Window and ROM browser**
* Full screen: the OSD, P2 PORT, the cartridge, RESET and the knob now sit where they do in the window, only
  bigger. The OSD's text was 20 % larger in full screen, which widened the strip and pushed its pieces outwards.
* A game loaded while the Vectrex is already on (the ROM browser, Recent games) starts as after RESET: the
  BIOS's warm start, no VECTREX logo and tune again - a 6809 game shows its title screen at once, a UVMC2 game
  its own start-up. Switching on still plays the whole intro.
* Buttons held while a game is loaded reach the game: hold buttons 2 + 3 and load Last Human (UVMC2) to open its
  calibration screen. Loading with the controller's button 4 keeps only that button (and the stick) from the
  game until it is let go. At a cold power-on the buttons must be held until the intro has ended.
* Fixed: after RESET (or a game loaded while the Vectrex is on) the sound chip kept its old registers in the part
  you hear, where a real Vectrex's reset clears them. A UVMC2 game, whose BIOS does not clear the chip again,
  could then play notes far too low - Last Human's title melody 256 periods low until the tune wrote that
  register itself (about 25 seconds). 6809 games were not affected (their BIOS clears the chip).
* Config > Ports > Reset calibration (UVMC2): puts the UVMC2 calibration that comes with the emulator back on the
  SD card (config/uvm2.cfg), for a card whose calibration went wrong; the old file is kept as uvm2.cfg.bak.
* UVMC2 games and the PiTrex now get the zero reference of a real Vectrex (as 6809 cartridges always did). The new zero test
  cartridge (testcart/zero_test) on the owner's Vectrex: Last Human's zero and the UVMC2 SDK's both draw sharp at
  0-8, best at 3 - the emulator's former UVMC2 model only drew clean with the SDK zero at 32-35, which no real
  console wants. The UVMC2 calibration that comes with the emulator has zero 3 now (was 34); a card calibrated
  before: Config > Ports > Reset calibration (UVMC2), or the UVMC2 calibration screen's ZERO to 3.
**Last Human v1.4.0 (both editions bundled)**
* The calibration screen starts at ZERO REF +03 and TEXT +00 on both editions: +03 is where the zero test
  cartridge drew sharpest on the owner's real Vectrex (for Last Human's zero and the UVMC2 SDK's alike), and the
  TEXT scale moved by one so +00 is straight (v1.3.9's -01). Saved calibrations stay as saved; button 1 on the
  calibration screen gives the new defaults.
* Checked: the UVMC2 edition still plays exactly like the 6809 cartridge (lockstep on every recorded run, 0
  differences; the same VIA writes).
* Online, Last Human needs the same game version on both sides.

* Online: v1.6.2 plays with v1.6.1 (NET_VER 10): these changes touch only the sound and the picture, the games run the same (checked frame by frame).

## v1.6.1

**Last Human v1.3.9 (both editions bundled)**
* Calibrated for a standard Vectrex: the default ZERO REF and TEXT now give closed ship outlines and straight
  text on a stock console (tested on a real Vectrex).
* Checked: the UVMC2 edition still plays exactly like the 6809 cartridge (lockstep, 0 differences).
* Only the bundled game changed: core and online code as v1.6.0. Online, Last Human needs the same game
  version on both sides.

## v1.6.0

**UVMC2 power-on like a real Vectrex**
* Switching on with a UVMC2 game now shows the Vectrex's own intro first: the VECTREX logo and its tune, then the
  "(c) GCE" screen, then the game - as a real UVMC2 does before its menu hands over (no title line: the emulator has
  no menu). "Skip the Vectrex intro" still goes straight into the game.
* RESET during the intro starts the game at once; RESET during play starts the game again, as before.
* Online: the version number went up (10), so both players need v1.6.0.

(v1.6.0 also replaces v1.5.10, which was withdrawn: the numbers go from .9 to the next .0.)

**Last Human v1.3.8 (both editions bundled)**
* UVMC2 edition: the title runs at a steady 50 frames a second on every page (the pages were redrawn to fit a
  Vectrex frame), so its music keeps its speed too.
* Title: stick left/right sets the difficulty, up/down the arena (shown on a line with arrows).
* TEXT calibration: a new calibration step straightens the small text; it defaults to straight on most
  consoles.
* High scores: co-op scores are marked 2P, and the page no longer slows down.
* Checked: the UVMC2 edition plays exactly like the 6809 cartridge (173,700 frames, 0 differences) and makes the
  same console writes at the same cycles (486,351 VIA writes).
* Online: Last Human needs the same game version on both sides.

## v1.5.9

**Console defaults (Config > Circuit)**
* Zero offset and X drift are 0 again, a typical Vectrex. v1.5.6 set them to 0.13 / +0.13 to fit the owner's own
  console's small BIOS text, but on other consoles long moves then land off: a player's homebrew put its figures
  into the platform. Settings still on 0.13 move to 0 by themselves; values a player chose stay. Owners whose
  console draws like the owner's can set the two values themselves.

**UVMC2 games and other programs**
* The cartridge's two busy threads now prefer a fast core each instead of being pinned to one. A pinned thread
  had to wait whenever another program (a browser, a second emulator) ran on its core while its partner spun:
  frames of up to 1.4 s and EMU RATE under 60 %. With two UVMC2 games running at once, 57-70 % of frames were
  late before, none now; one game alone runs as fast as before.
* Online: v1.5.9 plays with v1.5.0 to v1.5.8 (NET_VER 9): the game output is identical to v1.5.8's.

## v1.5.8

**Run-ahead (Display > Input lag)**
* New switch, off by default: each game frame is run, then one more unseen with the same input, and that one is
  shown. Games that answer a press one frame late (Armor Attack, Vectorblade, Web Wars, 3D Mine Storm) now show
  the answer ~20 ms sooner, nearer a real Vectrex, which draws while the game runs. Games that already answer in
  the same frame (Mine Storm, Last Human, Berzerk) are unchanged. The game runs exactly the same frames and
  sound (checked frame for frame on 8 games); the core does about twice the work (~2-4 ms a frame here).
* How: the core's files are compiled with all their data in two sections of their own (src/core/state), so the
  core can save and restore a running game whole (0.27 MB) - the same scheme as the EmuVR core's save states.
* Windows builds, 6809 games only: off for UVMC2 and PiTrex games, and always off in online play.
* Online: v1.5.8 plays with v1.5.0 to v1.5.7 (NET_VER 9): with run-ahead off the core's output is identical
  to v1.5.7's (8 games), and a v1.5.7 release exe played v1.5.8 online with 0 mismatches in 215 sync checks
  (Last Human, Armor Attack). Run-ahead is switched off by itself while online.

## v1.5.7

**Last Human v1.3.7 (both editions bundled)**
* UVMC2 edition: the game's own 6809 drawing code now runs on the cartridge, so the console gets exactly the
  register writes the 6809 cartridge makes, at the same cycles - text, boxes and shapes look as on the cartridge
  (checked write for write against the 6809 build). It reads the console's own BIOS at start-up (no BIOS in the
  file); where that read fails it draws the old way. Gameplay runs at a steady 50 frames a second.
* UVMC2 edition: the game's own CALIBRATION screen follows the cartridge's (buttons 2 + 3 held at launch).
* Both: the robot roster draws faster (cage sides in half the time), the arena's edges fit the overlay, the
  robots' names sit above their cages, co-op lives and player 2's icons fixed.
* Online: v1.5.7 plays with v1.5.0 to v1.5.6 (NET_VER 9, the core and online code unchanged); Last Human online
  needs the same game version on both sides.

## v1.5.6

**The Vectrex unit (Config > Circuit)**
* The owner's Vectrex, measured again with photos of Last Human's title: the BIOS's small raster text was
  35-40 % too flat in the emulator (its rows' tiny downward steps), which also made its lean look steeper. The
  console profile now has a zero offset of 0.13 and an X drift of +0.13: small text is as tall as on the real
  tube with the same lean, big text stays straight. The beam test, gap test and corner test pages are unchanged
  apart from their small labels. Everybody gets the new values once, whatever was set before (later changes
  are yours again); Reset to defaults gives them too.
* Online: v1.5.6 plays with v1.5.0 to v1.5.5 (NET_VER 9, the core and online code unchanged).

## v1.5.5

**Window**
* View > Always on top: the emulator's window stays above every other program's window, also when you click
  elsewhere. The emulator's own windows (ROM browser, settings) open above it while it is on. The choice is
  saved.
* Online: v1.5.5 plays with v1.5.0 to v1.5.4 (NET_VER 9, the core and online code unchanged).

## v1.5.4

**Last Human (UVMC2 edition)**
* The cinematics' text is drawn the same new way as the game's (whole bytes at the BIOS's 18-cycle cell, the
  way that is clean on a real console). Its letters keep their gaps as before, and the lines now sit in the
  middle of the screen (they were about two pixels left of centre).
* Online: v1.5.4 plays with v1.5.0 to v1.5.3 (NET_VER 9); Last Human UVMC2 online needs the same game version on
  both sides.

## v1.5.3

**Last Human (UVMC2 edition)**
* Text is drawn the way the UVMC2 beam test cartridge draws it, which came out clean on a real console: one byte of
  the BIOS font per letter, with the BIOS's own 18-cycle letter cell. Until now the letters were packed into one
  continuous bit stream that looked right in the emulator but lost pieces on a real Vectrex, even after
  calibration (a player's photo). Lines, boxes and the game itself are unchanged.
* Online: v1.5.3 plays with v1.5.0 to v1.5.2 (NET_VER 9); Last Human UVMC2 online needs the same game version on
  both sides.

## v1.5.2

**Last Human**
* Both editions start the way a real power-on does: the cartridge resets the VIA and the BIOS's variables itself
  (the BIOS's Init_OS). Started from a multicart menu (a VecMulti), the game kept the menu's settings and went
  blank for long stretches in the levels until RESET was pressed (a player's report).
* UVMC2 edition: on a card with no calibration yet (config/uvm2.cfg), the SDK's calibration screen opens before
  the title. Every console needs its own: with another console's values, or none, text and boxes can come out
  wrong on a real Vectrex. Set ZERO until the text rows are straight, then button 4 saves it; later starts go
  straight to the game, and buttons 2 + 3 held at launch still open it.

**UVMC2 card**
* `uvmc2/config/uvm2.cfg` now comes with the emulator: the calibration of the console it emulates, so UVMC2
  games made with the SDK draw as calibrated, and Last Human does not open its calibration screen here. An
  existing card keeps its own file.
* Online: v1.5.2 plays with v1.5.0 and v1.5.1 (NET_VER 9); Last Human online needs the same game version on both
  sides.

## v1.5.1

**Last Human**
* Both editions: with Arena 2 chosen on the title (left / right once it is open), the robot page shows Arena 2's
  robots - Splitter, Shield, Phaser, Sniper, Orbiter, Centipede - and the names sit centred over their boxes.
* Online: v1.5.0 and v1.5.1 play together (NET_VER 9); Last Human online needs the same game version on both sides.

## v1.5.0

**Online: a join that sometimes failed**
* When the direct way between two PCs is blocked (some routers), the game goes through the meeting point's relay.
  The joining PC tried the relay only in the first seconds after the two were paired; if the host was not ready to
  answer then, the join gave up with "No game from the host" (about 1 in 5 such joins in our tests). It now keeps
  trying both ways until one answers: 12 of 12 relay-only joins connected. The packets are unchanged: v1.4.8 and
  v1.4.9 still play with v1.5.0 (NET_VER 9).

## v1.4.9

**Last Human**
* UVMC2 edition, co-op: the cinematics show both ships while neither player is out of lives.
* Both editions: in the ending, the ship climbs to the middle of the screen and shrinks into the distance, instead of
  flying up through the closing text.
* Online: v1.4.8 and v1.4.9 still play together (NET_VER 9); Last Human itself online needs the same game version on
  both sides, so both players update.

## v1.4.8

**Last Human's UVMC2 edition is back**
* `roms/Last Human (UVMC2).um2` is included again and refreshed by every update. Its drawing is rewritten the
  UVMC2 SDK's way: clean, level text, closed boxes and cages, the same robots and HUD as the 6809 version, title
  and score screens centred, and no screen shown twice. Its saves in uvmc2/lasthuman/ are kept.
* Both editions: the Architect now shows in his own cage before the final fight of Arena 2 (it showed four
  copies of a robot).

**RESET and port 2**
* UVMC2 games: pressing RESET could crash the emulator or leave the screen black with the CPU load high. The
  emulated cartridge chip now forgets everything about the old run (its fast code, caches and cores) on RESET;
  checked by resetting in every kind of game (6809, UVMC2 Exact/Fast/Dev, PiTrex, with and without port 2
  devices), many times in a row.
* Changing the port 2 device (joystick, VecVox, VecVoice, 3D Imager, light pen) no longer restarts the game:
  as on a real Vectrex, the new device is plugged in while the game runs.
* If the emulator does crash, a window now offers to send a debug report (Help > Debug report), so the crash
  can be fixed.

## v1.4.7

**UVMC2 games: Fast and Dev modes for slower PCs**
* **Config > Ports > Ultimate Vectrex Multicart 2 > Emulation** has three choices. **Exact (as the cartridge)** stays
  the default: the cartridge's chip cycle for cycle, unchanged. **Fast (slower PCs)**: in games made with the UVMC2
  SDK, the emulator replays each frame's drawing list itself instead of through the chip's PIO and DMA; the game, its
  music and the controls run as before, and the picture is the same. **Dev (clean lines)**: the fastest, Fast plus an
  ideal Vectrex beam (no drift, lag or offsets, every stroke one clean line), for developing on weak PCs; not the
  real picture. Exact stays the default where Optimize has not run.
* **Optimize** (View > Quality, the Config window, the first-start setup) now also picks the UVMC2 mode: the core
  runs a UVMC2 test program (system/uvm2_probe.um2, not in the ROM list: a heavy frame made from our UVMC2 timing
  test, source in tools/uvm2_probe) for a few seconds in Exact (then Fast and Dev only if needed), and the highest mode the
  heaviest UVMC2 games (VecDoom, Moon Cresta, Galaga) would run in under 75 % of real time is chosen and shown with
  the results, e.g. "UVMC2 games: Fast mode (this PC is too slow for Exact in the heaviest games)". It can be changed
  after, as the quality choices. Nothing switches by itself while playing.
* **Online**, both players' modes are compared before the game starts and both play in the lower of the two (Dev <
  Fast < Exact): the slower PC decides. Both see who decided it, e.g. "Bob's PC is too slow for Exact, so UVMC2 games
  run in Fast mode for this game". This is for that game only: the faster PC's own setting is never changed.
  Fast and Dev give the same game on every PC (checked: x86 and ARM the same to the bit over 1500 frames; online,
  Exact against Fast, Fast against Dev and Windows against Linux, 0 desyncs).
* When a UVMC2 game runs slower than real time, the slow-PC window offers the next faster mode (one click, the game
  starts again in it).
* The window's title shows the mode while a UVMC2 game runs in Fast or Dev (`[UVMC2 Fast mode]`), and a change in
  Config restarts the game in the new mode at once. Fast and Dev run the chip on one host thread: with core 1's work
  gone, two threads waiting on each other cost more than they saved (VecDoom in the app, the OSD's CPU meter:
  Exact 0.78, Fast 0.53, Dev 0.32 of each frame's time on a Ryzen 7 9800X3D).
* Time per frame against real time (under 1 = full speed), Galaga / Moon Cresta / VecDoom, Exact -> Fast -> Dev:
  Ryzen 7 7840HS 0.52 / 0.66 / 0.71 -> 0.18 / 0.25 / 0.26 -> 0.15 / 0.22 / 0.23 (the same on two cores);
  Raspberry Pi 5 1.27 / 1.52 / 1.65 -> 0.48 / 0.62 / 0.69 -> 0.38 / 0.53 / 0.58, so all three now run at full
  speed on a Pi 5 in Fast and Dev (measured before the whole-frame fix below; with it, VecDoom on a Pi 5 measures
  1.07 / 0.83 / 0.73). Centipede 0.3a is not built on the SDK's list replay and stays as it is.

**UVMC2 and PiTrex: whole pictures**
* **A UVMC2 game's picture was cut every 30000 cycles** while its frames last about 32000 to 55000: each picture sent
  to the screen missed a moving slice. With afterglow off whole lines vanished at random moments (Last Human's roster
  boxes, high score table, controls page); with afterglow on they showed as moving dark bands. A frame now ends where
  the SDK starts its next list, as a 6809 game's ends at Wait_Recal.
* **A PiTrex frame (30006 cycles) came out empty about every 1.7 seconds**, when the 30000 cut came just before its
  own frame end. A PiTrex frame now ends only at its own timer restart.
* **Online play needs v1.4.7 on both sides** (NET_VER 9: the frames, and so when the inputs land, changed for
  UVMC2 and PiTrex games); an older version shows "update needed". 6809 games play the same as before.

**Debug report: paused time is marked as paused**
* **The speed meter and the debug report no longer show a made-up speed while the game is paused or switched off.**
  Measured across a pause, the meter read about 40 % for every paused second and about 2 % right after it, and the
  report logged those numbers as if the game had run slowly (a report from a Surface Pro looked like "the 30 Hz mode
  slows the game down"; it does not). Now those seconds read "paused or switched off", pausing and going on are
  events in the report's timeline, and the meter starts afresh after a pause.

**The picture's shape: now on the Unit tab**
* **Config > Unit > The picture's shape: yoke and tube** - the seven sliders from v1.4.5 (yoke skew, keystone X / Y,
  pincushion X / Y, linearity X / Y) moved from the Circuit tab to the Unit tab, next to the yoke's centring and
  rotation. The same settings, and Random unit and Cranky still pick them; the Unit tab's Reset now resets them too.

## v1.4.6

**Last Human's UVMC2 edition is out for now**
* `roms/Last Human (UVMC2).um2` is no longer included, and updates no longer refresh it: some of its text came out
  garbled or stepped on a real console's analog drift (a black line through the big title, stepped small lines).
  It comes back once that is fixed. The copy that v1.4.3 to v1.4.5 put in roms is removed at the first start (only
  that exact file); its saves in uvmc2/lasthuman/ stay. The 6809 Last Human is unchanged and still included.
* No core or online changes: NET_VER stays 8.

## v1.4.5

**UVMC2: Centipede 1.7x faster, Galaga a little (from two debug reports, thank you)**
* **Centipede 0.3a runs 1.72x faster.** Its cartridge program sets the Vectrex data bus direction in a tight loop,
  every clock; the emulator now skips such loops exactly instead of stepping every cycle. On a fast desktop it went
  from 79 % to full speed.
* **Galaga v1.0: about 8 % faster.** Moon Cresta: unchanged so far. Both spend their time elsewhere in the
  cartridge's emulation; a deeper speed-up for them is being worked on.
* **The emulation is unchanged, picture for picture:** every line drawn, the online checksum and the cartridge's
  memory were compared with v1.4.4 on the UVMC2 timing test, Centipede, Galaga, Moon Cresta, Last Human (UVMC2),
  the UVMC2 Demo and Movie Player, VecDoom and Veccy Road: all the same. Games played on a real cartridge and in
  the emulator behave alike, as before.

**Recording: REC where you can see it**
* **No more red dot in the picture** - on a red overlay (Armor Attack, Polar Rescue, Space Wars...) it was lost.
  While recording, the title bar now shows `REC` and the time (e.g. `REC 1:06 - F9 stops`) the whole time, and the
  control deck below the picture shows a red `REC` with the time where PAUSED goes. Neither is ever in the video,
  also when the control deck is recorded.

**Every Vectrex's own picture shape**
* **Config > Circuit > The picture's shape: yoke and tube** - seven new sliders: yoke skew (the coils not quite at
  right angles: the picture leans), keystone X / Y (the yoke not fully on the tube: a trapezoid), pincushion X / Y (the
  edges bow a little more or less than on the owner's Vectrex) and linearity X / Y (the yoke off-centre: one side
  stretched, the other squeezed). A real Vectrex has no circuit that corrects any of this, so no two pictures have
  quite the same shape.
* **Random unit and Cranky** now pick these too: a random unit up to about 0.4 deg skew, 0.6 % keystone, 0.4 %
  bow and 1 % linearity; a cranky one up to about 1.2 deg, 2.5 %, 1.2 % and 3 %. No measurements of many units are
  published: the ranges come from the service manual's circuit, the specifications of comparable tubes and the
  physics. 0 everywhere = the owner's measured Vectrex, as before.
* The picture only: the game itself is not changed, and the light pen still finds the spot it points at.

**Debug report: your email, if you like**
* **Help > Debug report** has an optional email field: filled in, the address goes with the report, so the author
  can tell you when a fix for it is out. Empty, the report is as before. The address is remembered for the next
  report (in your settings; it is left out of the settings copy in the report). Also from the slow-PC window's
  Debug report button.

* No online changes: online play with v1.4.4 still works.

## v1.4.4

**Fix: Mac SD card folders**
* **The Mac zips no longer carry a settings file.** Until v1.4.3 they shipped `system/settings.json` from the build
  machine's own test run, whose UVMC2 and PiTrex SD card folders named a folder on that machine
  (`/Users/runner/...`): on a new Mac install the UVMC2 games (Last Human's saves, Bad Apple, Doom) and the PiTrex
  found no card. Installs that already have such a folder in their settings now use the default one next to the
  program (`uvmc2`, `pitrex`).
* No core or online changes: NET_VER stays 8.

## v1.4.3

**Last Human: the UVMC2 edition is included, and a new ending line**
* **`roms/Last Human (UVMC2).um2`** - the UVMC2 edition of Last Human (https://github.com/hugonl31/Last_Human,
  release v1.2): the same game with story cinematics and 2-player co-op. Online, the other player is player 2 on
  port 2. Its saves stay on the emulated SD card (`uvmc2/lasthuman/`), which updates never overwrite.
* **`roms/Last Human.bin`** - a new closing line in the Arena 2 ending.
* **Updates replace both editions** (and the overlay) with the newest, as the ROM and overlay since v1.4.2; saves
  are kept.
* No core or online changes: NET_VER stays 8.

## v1.4.2

**The included game is now called Last Human**
* **New name, same game**: `roms/Last Human.bin` with its overlay `overlays/Last Human.png` (https://github.com/hugonl31/Last_Human).
* **Robots now burst out of their cages in all directions** (the new cage escape in the game).

**Updates bring the newest Last Human**
* **The one-click update now replaces `roms/Last Human.bin` and `overlays/Last Human.png`** with the new release's,
  so players always have the latest game; all other ROMs, overlays, SD cards and the BIOS are still only added when
  missing, and no save file is touched (the install script is written by the version being updated: this works for
  updates made from v1.4.2 on).
* **The included game's earlier names are moved over at the first start**: once `roms/Last Human.bin` is there,
  the old ROM and overlay files are removed, save files named after the game are renamed, and the game's own
  settings (look, controls, overlay, its place and size, recent games) carry on under Last Human.
* No core or online changes: NET_VER stays 8.

## v1.4.1

**6809 fix: DAA keeps the carry**
* **DAA (decimal adjust) now keeps the carry of the addition before it**, as on a real 6809. The core set the carry
  only from the adjust itself, so e.g. 0x98 + 0x75 (= 0x0D, carry set) became 0x73 with no carry, and the ADCA on
  the next BCD byte missed it: a score could lose 100, 10000, ... now and then. Found while porting Last Human to
  the UVMC2, where the port and the emulator parted on one score addition in 41,860 frames.
* **Online version 8**: games that add BCD scores can now run differently from older versions, so online play
  needs v1.4.1 (or newer) on both sides; an older version shows "update needed".

## v1.4.0

**Record: videos and snapshots**
* **Record > Start recording (F9)** - records the game with its sound as an MP4; F9 again stops it. A small red
  dot in the window's top right corner shows it is recording (it is not in the video). After Stop the video is
  finished in the background while you play on (SAVING VIDEO, then VIDEO SAVED). 50 pictures a second, the
  Vectrex's own rate, at the window's size.
* **Record > Snapshot (F12)** - the screen as a PNG, drawn again at up to four times the window's size (about 6000
  pixels tall): sharp lines, not a stretched screenshot. Paused games too.
* **One folder** - `Videos/Vectrex_EMU` (Mac: `Movies/Vectrex_EMU`) unless you pick another, each file named by the
  date and time, e.g. `2026-11-01_21-45-12.mp4`.
* **Record > Recording settings** - the folder, video quality (Very high, High, Smaller files), video size (the
  window's or half), snapshot size (window, 2x, 4x), sound on / off, and the control deck in or left out.
* **ffmpeg comes with it** (GPL, as the emulator): `system/ffmpeg.exe` (Linux: `system/ffmpeg`, Mac: inside the
  app). Updating adds it. The downloads are about 30 MB bigger.
* F9 and F12 can no longer be given to a player.
* No core or online changes: online play with v1.3.1 works as before.

## v1.3.1

**Robot Arena is now Last Human**
* **The included game has a new name** - `roms/Last Human.bin` with its overlay `overlays/Last Human.png`,
  the same game with the new title on its screen and overlay. Updating adds both; a `Robot Arena.bin` from v1.3.0
  stays where it is, so delete it (and `overlays/Robot Arena.png`) if you no longer want it.
* More about the game: [Last_Human](https://github.com/hugonl31/Last_Human).
* No core or online changes: online play with v1.3.0 and v1.2.9 works as before.

## v1.3.0

**Last Human is now included, for free**

<p align="center"><img src="https://raw.githubusercontent.com/hugonl31/Last_Human/main/img/art/box_front.png" width="420" alt="Last Human box art"></p>

Last Human is a new arena shooter for the Vectrex, written in 6809 assembly for the real console: two arenas,
70 levels, four bosses and twenty kinds of robot, filling a full 64 KB cartridge. It now comes with the emulator,
together with its screen overlay, ready to play.

<p align="center"><img src="https://raw.githubusercontent.com/hugonl31/Last_Human/main/img/gif/guardian.gif" width="420" alt="Last Human with its overlay: the fighter takes on the Guardian"></p>

* **Where:** `roms/Last Human.bin`, and its overlay `overlays/Last Human.png`. Pick it in the ROM browser (L).
* **Updating** from an older version adds both to your install; nothing else is touched.
* **More about the game**, the robots and the cartridge: [Last_Human](https://github.com/hugonl31/Last_Human).
* No core or online changes: online play with v1.2.9 works as before.

## v1.2.9

**A fuller debug report (a few KB more)**
* **The speed log splits the work** - emulation, drawing and graphics card each get their own column, plus late
  frames and sound dropouts per second, so it shows at once which part falls behind and when.
* **A timeline** - the game started, G-Sync, full screen, quality and screen rate changes appear between the speed
  lines, at the second they happened.
* **Longer history** - before the last two minutes (a line a second), up to 15 more minutes as 10-second averages.
* **A small picture of the emulator's screen** (about 20 KB), read from its own image - never the desktop.
* **More about the PC** - Windows' GPU choice for the program, hardware GPU scheduling, Game Mode; the versions of
  Python, numpy and the other libraries; whether the program was built by GitHub or locally. A build without numpy
  is named in the report's findings.
* No core or online changes: online play with v1.2.8 works as before.

## v1.2.8

**Full speed on busy screens**
* **The release builds include numpy** - the downloads were built without it, so the emulator handled each frame's
  lines and sound in plain Python. A busy screen, such as Vectorblade's entry in the PiTrex menu, then ran at
  about 60 % with one CPU core full, late frames and sound dropouts. With numpy the same screen runs at 100 % with a
  fifth of the CPU. Windows and Linux always have it now; the Mac app gets a merged Intel + Apple Silicon numpy
  (built without it, as before, if that merge ever fails).
* No core or online changes: online play with v1.2.7 works as before.

## v1.2.7

**Updates keep your settings**
* **Your own settings stay** - Update now used to start with fresh settings, keeping only the overlay places, the
  player name, the SD folders and the recent games. Now everything stays: controls, screen rate and G-Sync, the tube
  look, sound, calibration.
* **New defaults still arrive** - the settings file also records the defaults it was saved with. A setting you
  never changed whose default is new in an update moves to the new default; one you changed stays yours.
* **Settings lost by the v1.2.6 update come back** - an update run by v1.2.6 or older still resets them once (that
  version runs the update), but its backup, settings_before_v1.2.7.json, is read back on the first start.
* No core or online changes: online play with v1.2.6 works as before.

## v1.2.6

**Auto update: the restart works**
* **The new version starts after an update** - on Windows the restart after Update now could fail with "Failed to
  load Python DLL": the update script inherited the old program's PyInstaller settings, so the new program looked
  for its files in the old one's temporary folder, already removed. The update itself was installed; only the
  start failed. The script now starts with a clean environment. The fix is in the version that runs the update, so
  coming from v1.2.5 or older the message can still show once: start Vectrex_EMU again by hand.
* No core or online changes: online play with v1.2.5 works as before.

## v1.2.5

**Overlays: soft edges, one look for all games**
* **Custom overlays with a shaped edge** - an overlay whose border is clear (a PNG cut to a shape) gets black
  outside its shape, as the Vectrex's bezel, and its outline a 2-pixel soft edge into that black. A soft edge
  painted into the file (alpha rising towards the art) now fades to black too - before, it showed as a light,
  washed-out band (the half-clear pixels counted as colour filter). Classic overlays, which cover the whole screen,
  are unchanged.
* **Overlay on/off and its look are the same for every game** - on/off, printed art brightness, filter strength,
  room light on the overlay, parallax and glow are no longer saved per game; only where the overlay sits and its
  size stay per game (and which overlay a game uses). Older per-game saves keep their other settings.

## v1.2.4

**Online: compatible or update needed**
* The new-version message and the Online windows now say whether your version can still play online with the new
  one: *Online compatible* (white) or *Update needed to play with it* (orange). Before, the Online windows always
  said players on a newer version could not be joined - but v1.1.5 to v1.2.4 all play together. The emulator reads
  the new version's online number (NET_VER) from GitHub; it changes only when a version can no longer play with the
  one before.

## v1.2.3

**More in the debug report**
* **The program's own messages and errors** (app_log.txt) - the exe has no console, so an error in the picture or
  the sound was never seen anywhere; the last ones are now in the report.
* **The PC's model and memory, late frames, sound dropouts and how long it ran** - in the report's system.txt.
  Still no ROMs, files, online key or player name; the home folder is shown as `~`.

## v1.2.2

**Why is it slow? The emulator tells you - and a debug report in one click**
* **Running slower than real time** - when EMU RATE stays below 95 % for 5 seconds, a small window says so and
  lists what it finds on this PC: running on battery, battery saver, a power-saving power mode, the picture drawn on
  the built-in graphics chip while a faster one is in the PC, or the PiTrex / UVMC2 JIT blocked by a security tool -
  each with what to do. Once per run, never online, and "Don't show this again" turns it off.
* **Debug report** (Help > Debug report, or from that window) - one report with the program's version, the system,
  graphics chip and monitor, the power settings, the speed of the last two minutes, the emulator core's log and the
  settings. No ROMs, no files, no online key or player name, the home folder shown as `~`. **Send** puts it on the
  author's server and gives you a report number (R-XXXXXX, copied to the clipboard) - just tell the author that
  number. **Save as file** puts it in Downloads instead.
* **No background throttling** - Windows 11 can treat a program as background work and run it on slow cores at low
  clocks (EcoQoS), on laptops especially. The emulator and its core now ask Windows not to.

## v1.2.1

**Faster UVMC2 and PiTrex, same results**
* **UVMC2 games run 10 to 19 % faster** with one thread (online play), 10 to 17 % with two: the cart computer's
  code compiler handles more instructions itself. VecDoom on a Raspberry Pi 5: 0.52 -> 0.64 of real time.
* **PiTrex online play up to 30 % faster** - the exact mode the online game uses across different computers:
  Speedy -27 to -32 % (now real time on a Pi 5), Space Duel, Tempest and Battlezone -11 to -20 %.
* **Nothing changes in what you see or in online play**: every UVMC2 game and PiTrex program gives the same pictures
  and the same online checksums as before, checked frame by frame on Windows, Linux and a Raspberry Pi 5. Old and new
  versions can still play each other.
* **Fixes**: Basic quality with Beam trace on and the phosphor off drew the picture at the wrong size; the
  updater on Linux could wait forever for the old emulator to end.

## v1.2.0

**Everything new since v1.0.5** - v1.0.6 to v1.2.0 in one

**New in v1.2.0: updates in one click**
* **Updates in one click** - installs a new version, keeps your games: when a new version is out, the message
  that says so has an *Update now* button. The emulator downloads the new version for your system, closes, installs
  it over the old one and starts again. Your ROMs,
  overlays, SD cards and BIOS stay as they are (the new version only adds files that are missing), and so do where
  your overlays sit and how large, your player name and your recent games; the other settings start fresh (the old
  ones are kept as `system/settings_before_<version>.json`). Not when it runs from the sources or from a folder it
  cannot write to (Program Files): then the message links to the download. From v1.2.0 on - versions before it still
  need the download once.
* **What's new, in the message** - the main points of a new version: the message that tells you lists them, all
  the versions since yours, so you see what you get before you update.
* **Glass curvature** (Config > Tube) - now 1 is your Vectrex, 0 even squares: the slider counts the other way: 1, the default, is the curve as on a Vectrex, 0 takes
  it away (even squares). Saved settings are turned round once, so nothing changes on screen.

**New in v1.1.9: fast objects, the Head tab, Basic**
* **A new phosphor engine** - every flash of the beam is razor sharp and then fades on the measured afterglow on its
  own: a fast-turning rotor (Armor Attack's helicopter) lights up position after position as on a real tube, and
  overlapping trails add up instead of cutting each other. No more dotted trails, doubled copies held at full
  brightness, or a line's glow cut off where it crosses a trail. Best with G-Sync. Afterglow joining and smoothing
  are switches in Config > Tube now, off by default ([how it was done](https://github.com/hugonl31/Vectrex_EMU/blob/main/docs/images/phosphor_model/README.md)).
* **Smooth, rock-solid glow on moving lines** - a line sliding slowly across the screen keeps an even glow all along
  it: the bloom no longer pulses as the line crosses the pixels, several game frames in one picture no longer double
  the glow, and the plastic glow behind an overlay no longer flickers with the mains wobble or head tracking.
* **Head tracking has its own tab** (Config > Head): the room light's reflections on the glass and on the overlay
  move with your head too, leaning in and out follows the real-world rule, smoothing per direction, a setting for
  the phone's tilt. USB comes before Wi-Fi, and SmoothTrack's Calibrate keeps the USB connection.
* **Basic quality** - Low with the lines drawn at half size too, for a Raspberry Pi 5 with busy games (Vectrexians
  on a Pi 5: 17 pictures a second at Low, 21-25 at Basic). Ultra alone keeps the full-colour afterglow and averages
  several game frames per pixel; the other profiles use cheaper versions of both.
* **Settings survive a restart** - each game's settings are kept by themselves, the overlay's place and size too,
  with *Make global default* and *Reset*.
* **The Config window keeps out of the game's way** - the game keeps its controller and keys while it is open, and
  the emulator's shortcuts work inside it.
* **The window** resizes around its middle and stays on the screen; + stops at the largest size that fits, 0 in
  full screen fills it. In a small window the on-screen display stays under the frame (the CPU and GPU meters become
  thin lines when it runs out of room).
* **Fixes**: the room light no longer throws a shaft of light up the glass; Reset all resets the Head tab too; right-click on a
  slider goes back to the chosen profile's value.

**New in v1.1.7 and v1.1.8: head tracking**
* **Head tracking** (Config > Head) - a phone on your desk follows your head with the app SmoothTrack, and the
  game's picture slides against the overlay and the glass as you move, the way the glowing phosphor behind a real
  overlay does. Over Wi-Fi, or plugged in over USB - iPhone or Android, found by the emulator itself, no extra
  tools to start (v1.1.8); no OpenTrack needed. Only the picture moves, never the game, so it works online too ([Head tracking](https://github.com/hugonl31/Vectrex_EMU#head-tracking)).

**Online play, grown up**
* **Every game online** - UVMC2 games (VecDoom, Veccy Road, Tempest, Vectorblade...) and PiTrex programs play
  online too: the two PCs compare their SD cards file by file and play from the files they have the same. PiTrex
  programs run at full speed between two PCs of the same type. Windows, Linux, macOS and a Raspberry Pi all play
  with each other, and a **sync check** compares both machines twice a second
  ([Online play](https://github.com/hugonl31/Vectrex_EMU#online-play-two-vectrex_emus-one-game)).
* **The game room** - Online > **Host public game** puts your game in the meeting point's game room under your
  player name; Online > **Find players** lists the games waiting for a player 2 (who, what, how long, whether you
  have it), keeps itself up to date and joins with a click. The private five-letter code stays for friends.
* **Your player name** - asked once, reserved for you at the meeting point, at most 10 characters.
* **The ports below the picture** - online, **P1 PORT** appears right of the cartridge (as on a Vectrex: port 1
  right, port 2 left). Each port shows the player who holds it; **click a port to take it**. For games where two
  take turns on one controller there are **Take port 1 / Take port 2** in the chat too, and a note says how each
  original game is played by two.
* **The chat** - opens when you connect, in three colours (the emulator green, you white, the other player orange),
  scrolls, chimes on a new line (Ctrl+T).
* **Drops and pauses** - a connection drop pauses both games with a 30-second countdown and goes on where it was
  when the connection is back; P pauses both, for as long as you like. While you wait for a player 2 you can play
  alone, and change the cartridge.
* **A new version is told at start** - online, both players need the same one.

**The emulator**
* **The Vectrex's trim pots** - every adjustment of a real Vectrex in Config: the brightness knob, X and Y size, the
  high voltage, the yoke's centering magnets and rotation (Unit tab), the DAC offset, the integrator rate offsets
  and the high voltage's ringing (Circuit tab). **Random unit** and **Cranky** roll a believable other unit.
* **Smooth by default** - the monitor's full rate with Smooth motion: unchanged on 60 Hz, smoother on 120-240 Hz.
* **Config shows what changed** - a changed setting in orange, a slider with an orange stripe at its default.
* **Glass curvature** (Config > Tube) - the tube's face curves away towards its edges, so seen straight on the
  squares of a grid look narrower at the sides and lower at the top and bottom, as in the photo the tube was measured
  from. The slider sets how much of it shows, separate from the analog circuits' geometry: 1 = as seen on a Vectrex
  (the default, the overlays' fit), 0 = even squares.
* **Messages in the middle of the picture**, and none stays over a game you can play.
* **The strip below the picture** - centred, the on-screen display always the same width, PAUSED left of P2 PORT.

**Fixes** (many found by a night of stress tests: a million broken packets at the meeting point, random online
sessions of 20 minutes, every ROM with random input, cross-machine games between Windows and Linux)
* The meeting point can no longer be stopped by a malformed packet.
* Online, a setting that restarts the game is refused while connected (it restarted on one PC only).
* UVMC2 games draw the same random numbers on every system; the power-on seed is the same on 64-bit Linux and macOS.
* A pause longer than 30 seconds no longer ends the online game; a joiner whose host vanished gives up after 20 s.
* Windows that open by themselves no longer take the keyboard from other programs.
* The brightness knob turned down no longer slows the emulator to a crawl.

Online, it plays with v1.1.3 and later.

## v1.1.7

**Head tracking** (2026-10-29)
- Config > Overlay > Head tracking: SmoothTrack's head position (OpenTrack's UDP format, port 4242) slides the
  picture against the overlay and the glass. Largest shift (5 mm), Centre, Help > Head tracking (SmoothTrack) with
  the setup and every link, also a button in Config.

## v1.1.6

**Glass curvature** (2026-10-29)
- Config > Tube > Glass curvature: undoes the curved glass's look straight on (squares narrower at the sides, lower
  at the top and bottom), separate from the analog circuits' geometry. 0 = as seen on a Vectrex (default), 1 = even
  squares.

## v1.1.5

**Messages back in the middle of the picture** (2026-10-29)
- The emulator's messages are in the middle of the picture again; none stays over a game you can play (hosting: the
  code shows for 8 seconds, a click on a port shows it again).

## v1.1.4

**Fixed: the emulator crawled with the brightness knob turned down** (2026-10-29)
- With the brightness knob at the back (Config > Vectrex unit) turned below its middle mark, the emulator ran at a
  crawl - often a frozen first picture - from the next start on. Below the mark the knob's value is negative, and the
  core took that for "not read yet" and looked it up again on every cycle. Every knob position now runs at full
  speed; the game itself is the same at every position, so online play is unchanged.
- Plays online with v1.1.3.

## v1.1.3

**Fixed: a long pause ended the online game** (2026-10-29)
- A pause both players share, longer than 30 seconds, ended the link the moment it was over: the joiner counted the
  pause as time without input, and when the host's "go on" arrived a few milliseconds before its next input, that read
  as 30 seconds of silence. Paused time no longer counts (found by a 20-minute test that pauses at random; three
  40-second pauses in a row now go on as they should). It also showed a short false countdown after some pauses.
- Plays online with v1.1.1 and v1.1.2.

## v1.1.2

**The ports below the picture, online** (2026-10-29)
- Online (hosting, joining, playing) a **P1 PORT** pictogram appears right of the cartridge - as on a Vectrex, port 1
  right, port 2 left - in the room between the cartridge and RESET, so nothing in the strip moves.
- Each port shows the name of the player who holds it; P2 PORT while you wait for a player. **Click a port to take
  it**; the pointer on a port you do not hold shows TAKE PORT. The Take port buttons in the chat stay.
- Player names are 10 characters at most, so the longest fits above a port (a name of 10 is drawn a little smaller).
  A longer name chosen before is asked again, once.
- PAUSED is back between the OSD and P2 PORT.
- Plays online with v1.1.1.

## v1.1.1

**Fixes from a night of stress tests** (2026-10-29)
- The meeting point (the online server) could be stopped by one malformed packet - found by sending it a million
  random and broken ones. Every packet is now handled on its own; the live server was updated at once.
- Online, a setting that starts the game again (Cartridge hardware, PC mouse and keys on USB, a tab's reset) restarted
  it on one PC only, and the two games parted. It is refused while connected now, and kept for the next game.
- A new online game started with the last one's chat - its lines, and a Chat window that named the last player.
- The UVMC2's random number generator (the RP2350's TRNG) drew from each system's own C library: a Windows and a
  Linux PC got different numbers, and a game that used them parted online. It draws from the power-on seed now,
  the same everywhere (VecDoom and Veccy Road tested identical between Windows and Linux).
- A joiner whose host vanished before the game began waited up to 10 minutes; it gives up after 20 seconds now.
- A window that opens by itself (the chat when you connect, Find players after a drop) took the keyboard from
  whatever program you were in - typing in a browser could pause the game. It only takes the keyboard when the
  emulator has it.
- Find players: Join on a game of another version, or one you do not have, says so instead of trying.
- The emulator's messages sit 4/5 down the picture now, so the game stays playable while you wait for a player.
- Online, both need v1.1.1 (the online version number went up: the random numbers above).

**Tested**
- Every ROM (77, with UVMC2 and PiTrex programs) through 3,000 frames twice with random input: no crash, no hang, and
  the same state both times where online play needs it.
- The online code over a bad line: 40 % packet loss with duplicates, 120 ms of jitter (packets out of order), 2 s and
  6 s drops, random pauses, port takes and chat - the same inputs on both sides on every frame, every chat line once
  and in order.

## v1.1.0

**Online: drops, speed and the chat** (2026-10-29)
- **A connection drop** (Wi-Fi, the router): both games wait, CONNECTION LOST and a countdown on both screens; back
  within 30 seconds, the game goes on from the same frame (also when the router gives the PC another port - direct
  and through the meeting point). After 30 seconds the link ends: the host waits for a player again (in the game room
  when it was public; a host whose internet is not back yet tries again every 5 s for 2 minutes), the joiner plays on
  alone and Find players (or the Online window) opens again - as when the other player leaves.
- Fixed: after a drop, or a burst of lost packets, the side that had run a few frames ahead sent 'no input' for those
  frames again - the two games then differed (found with a real 8 s drop between two PCs). Its own inputs are kept now
  until they are out of the packets' window.
- **PiTrex programs online at full speed** when both PCs have the same type of processor (two Windows / Linux PCs, or
  two ARM machines): the PiTrex JIT runs as it does offline - its code blocks fall the same on both. Between different
  types (a PC and a Raspberry Pi or an Apple Silicon Mac) it stays in its exact mode, as before.
- **The chat** in three colours - the other player orange, you white, the emulator green - with room between messages,
  as tall as the screen allows (9-22 lines).
- Online, both need v1.1.0: v1.0.9 and v1.1.0 refuse each other (the online version number went up) - the update
  message tells v1.0.9 players there is a new version.
- Tested between Windows, a Linux mini PC and a Raspberry Pi 5, direct and through the meeting point, with a sync check
  every frame: Armor Attack, Mine Storm and PiTrex Space Duel identical on both sides, through 8 s and 40 s drops.

**The strip below the picture**
- The OSD as far from P2 PORT as the cartridge is from RESET, always the same width (its values in one column), and the
  whole strip centred - the same room left of the OSD as right of VOL, in a window and in full screen.
- Paused: a big orange PAUSED and ESC/P TO RESUME between the cartridge and RESET, halfway between the frame's bottom
  edge and the bottom of the window.

## v1.0.9

**Online: find a game, talk, take turns** (2026-10-29)
- **Player names**: asked once, the first time an online window opens, and reserved for you at the meeting point (a
  secret key in your settings; the server keeps only its SHA-256 and when the name was last used - no addresses), so
  nobody else can take it. The game room, the chat and the port messages show it. Online settings > Change name frees
  the old one; a name unused for a year is free again.
- **The chat** opens when the link is made (close it: a new line opens it again). It scrolls: at the bottom it follows
  the new lines, scrolled up it stays where you read and a blinking "new message" bar appears (a click: down). A soft
  chime when the other player writes and the Chat window is not the one you are in (Online settings: on / off).
- **Take port 1 / Take port 2** (the Chat window, the Online menu): your controller into that port, the other player's
  out of it - the last one to take a port has it; the chat and the screen say who. It goes with the controller input,
  so both PCs switch on the same frame. One player a port, always (a stick at rest still drifts).
- **Which games play how** (from their manuals), a note on the screen and in the chat:
  - two at once, player 2 on port 2: Armor Attack, Blitz, HeadsUp, Rip Off, Space Wars - just play;
  - two taking turns on the built-in controller: Mine Storm, Bedlam, Berzerk, Clean Sweep, Cosmic Chasm, Fortress of
    Narzod, HyperChase, Polar Rescue, Scramble, Solar Quest, Spike, Spinball, Web Wars - on your turn, Take port 1;
  - one player: Pole Position, Dark Tower; the 3D Imager's and the light pen's games (port 2 is player 2's joystick
    online). Any game can still be played - both see the same picture.
- Port 2 is player 2's joystick while online (hosting, joining, waiting or playing): it can not be changed until you
  leave, and starting online plugs the joystick back in. A game that talks plays without its speech module.
- **P pauses the game for both players**, P on either side goes on; the link stays alive while paused. The Vectrex
  stays switched on while connected.
- **Hosting**: waiting for player 2, change the cartridge and the new game is offered (and listed in the game room) at
  once; Host public game follows the slot while it is open. Leaving takes the game out of the room at once.
- **Find players** keeps its list up to date by itself (every 3 s while open) - no Refresh button.
- **A new version on GitHub** is told at start (a small window with the link; "Don't remind me" keeps it quiet until
  the next one) and always at the top of the Online, Find players and Host public game windows. Online settings:
  Check GitHub for a new version at start (on by default). The programs now know their own version.
- Online, both need v1.0.9: v1.0.8 and v1.0.9 refuse each other (the online version number went up).
- Tested between Windows, a Linux mini PC and a Raspberry Pi 5, direct and through the meeting point, with a sync check
  every frame and random port takes: Armor Attack, Mine Storm and PiTrex Space Duel identical on both sides.

**Config: what changed, in orange**
- A changed setting is marked in orange: a checkbox's text, a choice's or a menu's label (Mains, Bending type, Rotate,
  Phosphor size, Cartridge hardware...), a button's text (Light position...), and a slider shows an orange stripe where
  its default is - the Quality profile's value; on Unit and Circuit the owner's measured Vectrex (those sliders had no
  mark before). No more dots.
- One list: a tab is orange only when a row on it shows orange (before, Sound and Cartridge could be orange with nothing
  marked, and 30 pictures a second or the phosphor size marked nothing). Normal use never counts: the screen rate,
  G-Sync, Smooth motion, the volume, controller port 2, the monitor's size and the SD folders. The switches below the
  picture count when they are off.

**The on-screen display**
- Online, the ONLINE row (the round trip, RELAY through the meeting point, WAITING) takes the volume's row: the display
  keeps its height and stays below the overlay. The volume shows on the knob and on the status line.
## v1.0.8

**The game room: find someone to play with** (2026-10-28)
- **Online > Host public game...**: your game goes into the meeting point's game room under your gamer name (up to 12
  of A-Z, 0-9, _ and -, kept for next time). Anyone can see it and join as player 2. A name someone in the room already
  uses is refused ("That name is in use. Pick another."). The listing ends when someone joins.
- **Online > Find players...**: the public games waiting, with the gamer, the game, how long they have waited and
  whether you have that game (by its contents, any file name). Join starts it as a code would.
- Host this game stays the private way: a five-letter code only the player you tell can use.
- The meeting point keeps the room small and fast: at most 100 public games waiting, 400 codes and 150 games joined at
  once (a full room says so); a full room costs it well under 1 % of one processor core. The list is asked at most a few
  times a second per PC.
- Tested between Windows, a Linux mini PC and a Raspberry Pi 5 through the meeting point, direct and relayed, with a
  sync check every frame: Armor Attack and PiTrex Space Duel identical on both sides.

**Online play: safer and smoother**
- Both sides must have the same version: the joiner's hello and the host's game carry an online version number, and
  another one is refused at once ("The other player has another emulator version") - before, the two games could
  differ and only the sync check would notice. Find players marks such games "other ver".
- Game packets are taken only from the other player's addresses, the meeting point's only from the meeting point: a
  stranger can no longer end a game or send it input.
- Clock sync: each side tells the other how far ahead it runs; the PC whose clock is a little fast slows down by at most
  1 %, so the two never run into each other. Measured with a 0.3 % clock difference: the fast side's waits went from
  ~one every frame (up to 22 ms) to none.
- The meeting point holds 150 games joined at once (measured on it: 100 relayed games use 11 % of its core).

**Smooth by default**
- Reset all (and a new installation) gives the monitor's full rate with Smooth motion on: the same on a 60 Hz screen,
  smoother on 120 / 144 / 165 / 240 Hz - where a fixed 60 can only be paced by the clock. The first-time setup keeps
  Smooth motion on with the full rate too.

**Get games & extras**
- The first-time setup's "Download everything missing" opens the window with what is missing, and waits for Download
  all; nothing starts by itself.
- The Site column names where each set comes from (archive.org; archive.org and GitHub; vide.malban.de;
  spatula-city.org) - the downloads come from the project's own copies first.

## v1.0.7

**The Vectrex's trim pots** (2026-10-28)
- Every adjustment of a real Vectrex, from the service manual and the boards' parts lists, now in Config:
  - **Unit** tab (what an owner turns): **R509** the brightness knob at the back, **R401 / R408** the X and Y size
    (60-140 %), **R525** the high voltage (4.6-7.0 kV; higher: a smaller, brighter, sharper picture), the yoke's
    **centering magnets** and the **yoke rotation**.
  - **Circuit** tab (the service trim pots): **R302** the DAC offset on the logic board, which moves the picture on the
    diagonal, changes the dimmest lines and makes the joystick read a little off; **R335 / R333** the X / Y
    integrators' rate offset (the old Drift rows, now with the real range of +-0.585 DAC steps), which bends long
    lines; **R526** the high voltage's ringing (off its minimum the voltage drops by up to 8 %); and the existing zero
    reference, beam and DAC models.
- A real Vectrex has no focus or position pot: the picture is centred with the yoke's ring magnets. The defaults are every pot in
  its factory position (100 % size, 5.8 kV, R302 as the manual sets it), and there the core is bit-identical to v1.0.6
  (lines and state, tested on the Test Cartridge, Mine Storm, Armor Attack and HyperChase).
- **Random unit** and **Cranky** make a new unit on every press: Random is slightly off in every part, as real units
  differ; Cranky is a tired one. Both stay readable and playable. The brightness knob stays where you set it.

**Online play: fixes from tests between Windows, Linux and a Raspberry Pi 5**
- A Windows PC and a Linux or Mac computer went out of sync in about a quarter of all online games, plain cartridges
  too: the power-on seed was computed with 64-bit arithmetic on Linux and macOS. Now the same on every system
  (Windows exactly as before).
- PiTrex games through the meeting point's relay could not start: the SD card's file list arrived cut short. It is now
  sent in smaller pieces, a damaged list is collected again, and the relay passes longer packets (so v1.0.6 hosts work
  through it too).
- R302 moves the joystick comparator, so online both PCs use the host's R302 (it cannot be changed during an online
  game). The 512K cartridge's latch also powers up the same on both sides.
- An online UVMC2 / PiTrex game's card image (about 300 MB in the cache folder) is now deleted when the game ends.
- A Raspberry Pi starts at the Low quality profile the first time (at Ultra its graphics driver draws about 300 ms a
  picture and crashed now and then, which also ended online games).
- Tested this PC (Windows) against a Linux mini PC and a Raspberry Pi 5, direct on the LAN and relayed through the
  meeting point, with a sync check every frame: VecDoom, Veccy Road, Space Duel, Tempest, Vectorblade and Armor Attack
  all identical. On a Raspberry Pi 5 the PiTrex games run online; the UVMC2 games are too heavy for it on one thread.

## v1.0.6

**Online play for UVMC2 games and PiTrex programs** (2026-10-28)
- VecDoom, Veccy Road, Tempest, Space Duel, Vectorblade and the rest of the UVMC2 and PiTrex library can now be played
  online, like a plain cartridge: Online > Host this game... on the host, the code on player 2's side.
- The SD card: the host sends its card's file list (name, size, checksum) and player 2 answers which files it has the
  same. Both play from those files only, from an identical card image built on each PC (fixed file dates, nothing is
  copied between the PCs and nothing is written back to the card folder). When some files differ the chat says how
  many of the host's files both have.
- Identical to the bit on both PCs: while online the UVMC2's two cores run on one PC thread and the PiTrex's JIT in its
  exact mode (the threaded and fast modes can differ by a few instructions between two PCs); the PC's keyboard and
  mouse do not reach the cartridge. Measured on a desktop Ryzen 7 9800X3D: VecDoom 1.4x real time, Veccy Road 2.0x, the PiTrex
  games 3.6 to 6.6x - a much slower PC may not keep VecDoom at full speed online.
- A sync check for every game: twice a second both sides compare a checksum of the emulated machine (the Vectrex's
  RAM and cycle count, the UVMC2's or PiTrex's processor state). Should the two games ever part, ONLINE: OUT OF SYNC
  shows and the chat says at which frame. Tested two PCs on one machine with a check every frame: Space Duel (PiTrex)
  1017 checks, Veccy Road (UVMC2) 1486, Armor Attack 391 - all the same.
- Both players need v1.0.6 for UVMC2 and PiTrex games online (with v1.0.5 the host says the SD cards could not be
  compared); plain cartridges still play between v1.0.5 and v1.0.6.

## v1.0.5

**The real size of everything** (update, 2026-10-28)
- The front of a real Vectrex traced at three times real size (the matte frame, the edge of the glass, the Test
  Cartridge's grid, each line) and the emulator rebuilt from it. The overlay is the anchor: 162 x 207 mm, lying
  exactly on the case's matte frame.
- The frame: 162 x 207 mm outside with round corners (8.6 mm), 3.5 mm of matte; the opening 155 x 200 mm. The glass:
  the traced outline, 145.7 x 188.5 mm. The glossy walls keep their angle; the glass's reflections, the phosphor
  layer behind it and its soft edge keep their look.
- The picture: the emulator's grid warped onto the traced one (a smooth fit plus a mesh through every crossing),
  measured on the finished picture with brightness bending on: every line within 0.05 mm. Kept as a small table -
  as cheap as before.
- The drawing area is 1000 units wider on each side (35000): the grid's outer columns show, as on the tube. And the
  beam is drawn 6000 units past it on every side: with the measured glass the drawing area ended about 6 mm inside
  the glass's edge, so what a game drew there was missing; now it shows, as on a real Vectrex, up to the edge.
- Overlays lie exactly on the frame, 162 x 207 mm. Their position and size sliders move and size the picture behind
  the sheet instead; with the overlay off the picture is as measured. Earlier adjustments are reset. Parallax
  moves the picture (not the sheet) and is on in every quality.
- The black round the case is the same on every side and down to the on-screen display and the knob.

**Online play**
- Two PCs, one game: Online > Host this game... shows a five-letter code, Online > Join a game... takes it. A
  meeting-point server puts the PCs in touch directly (through most routers) or relays the packets; the input delay
  is set from the measured round trip. Also from the command line (`--net-online`, `--net-join CODE`; `--net-host`
  for a direct connection). The Online window shows the connection.
- Chat while you play (Online > Chat, Ctrl+T): Enter sends, Esc gives the keyboard back to the game; the window opens
  by itself when the other player writes, and their line shows in the picture for a moment (full screen too). Lines
  are resent until they arrive and shown in order.

**The Config window**
- Compact for 1080p laptops: short labels with an *i* for the details, two columns only when a tab is too tall;
  fits at 100, 125 and 150 %. The first-start setup is smaller too.
- Tabs with changed settings show their name in orange; the Quality row says what changed from (Low, Medium, High,
  Ultra or Optimal); hold H to compare with before. Reset this tab and Reset all reset everything, Start turned
  on included.
- Tabs switch at once, without white flashes or half-drawn controls; the window keeps the Display tab's width.
- Every window opens where it was last time (Online too).
- Full screen: the menu bar at the top edge of the screen or with Alt; the Config window and the other windows
  stay over the picture, also when full screen is switched while they are open.

**Picture and quality**
- Low quality for a Raspberry Pi 5 and old laptops: the phosphor at half size, 30 pictures a second; Medium at
  three quarters. Display > Phosphor size: Full, 3/4, Half. The bends' smoothing stays on in every quality.
- CPU and GPU meters below the on-screen display.
- White balance: 12000 K (the real Vectrex's cold white) is the default; the slider goes to 16000 K and to a warmer
  white past neutral.
- VecVox and VecVoice swapped their pictograms.

**Port 2**
- With Auto-select port 2 on, an accessory chosen by hand is kept for that game only; the 3D Imager and the light
  pen are never chosen for all games.

**Faster**
- The 6809 emulation about a third faster (bit-identical on 68 games); the PiTrex JIT faster (its floating point in
  the JIT) and now booting on Linux and macOS; ARM64 too.
- The display thread no longer spins while waiting for the screen; the sound filters and the line conversion
  cheaper.

**Fixes**
- Vectorblade (and others) no longer slow to a crawl after a game change.
- No false 999 % CPU or speed dips right after a game change; no false JIT note when starting VecDoom.
- A stopped core shows its exit code; garbage cartridges no longer hang the core.

**The 3D Imager**
- GCE's goggles on controller port 2 (click the P2 PORT pictogram, or Controls > Port 2): the disc's motor driven
  by the game through the AY's port A, spinning up and coasting as a motor with a flywheel does; the index hole
  pulses port 2's button 4 and the VIA's CA1 once a turn; each line coloured by the filter in front of the eye at
  that moment. 3D Mine Storm, 3D Narrow Escape and 3D Crazy Coaster in colour (both eyes together, no 3D yet).
- Smooth motion keeps the colours.
- The motor heard, on a channel of its own (not through the Vectrex's knob); Config > Sound and Config > Cartridge:
  on / off and its volume. Remade from recordings of real goggles (2026-10-28): not a whine but a soft rush
  (strongest at 500-1250 Hz) swelling once every turn of the disc, at the disc's own speed, about 23 dB under the
  game's sound.
- The game waits in the dark while the disc spins up: a note on the picture shows the disc's speed (can be
  switched off).

**Pausing**
- PAUSED is shown in the strip below the picture (large, orange), not on it: a paused game makes a clean
  screenshot. Without the strip it stays in the picture.

**The light pen**
- The mouse is the pen: it fires when the emulated beam's lit spot passes under it, once per pass (so Art Master's
  tracking circle is seen dot by dot and its cursor follows the pen). Over the picture the pen is held to the
  screen; the mouse buttons are player 1's buttons 1, 2 and 3 (Art Master: draw, straight line, menu).
- The pointer turns into a small green pen while the light pen is in port 2.
- Art Master, AnimAction and Melody Master run; AnimAction's cartridge RAM (8 KB at $2000) is found by its title.

## v1.0.4

**The beam, simulated**
- The spot itself follows the analog circuits: it runs about 6 cycles behind the integrators (the deflection's
  lag), which gives the gaps where lines join - growing with the scale as on the tube - and rounds fast corners.
- Rests by the spot's own speed: where the beam stops or slows, inside a stroke too, it lights a dot - a slight
  thickening at 12 cycles, a dot from 16 on, a blooming star for a long rest.
- Curves drawn smooth: a curve made of short lines bends as the spot does, without facets.
- Tube > Beam trace: the phosphor drawn from the spot's own path, the energy it leaves moving and resting.
- Fitted to new test cartridges photographed on a real Vectrex (in `testcart`): lag, corners, axes, gaps, the
  beam's ZERO and offset, and the DAC. The DAC turned out linear; lines meet the references placed by moves, as
  on the tube. Clean Sweep's maze lands within about a pixel of the real one.
- The Vectrex unit gained the ZERO circuit's timing, the offset, the lag and the DAC's bit errors (Config >
  Vectrex unit, in the presets too).
- The brightness knob at the back (Config > Vectrex unit): the tube's bias on the intensity drive, measured from
  black to a real Vectrex's brightest. Turned up, the blanked beam glows - the moves and returns to the middle
  become a faint "spider web".
- White balance: the slider's middle is neutral; towards cool or warm the glow takes the tint first, while the
  lines' bright cores stay the screen's full-bright white - they tint too only at the slider's far ends.

**The PiTrex**
- The Raspberry Pi cartridge emulated: the Pi Zero's ARM11 with a JIT compiler (x86-64 and ARM64), its timers,
  interrupts, the bus to the Vectrex and the SD card (a folder, `pitrex`). Its menu, the arcade emulators
  (Tempest, Battlezone, Black Widow, Asteroids, Space Duel, the Cinematronics games...), Vectorblade, Elite,
  GS BASIC and its own Vectrex emulators run.
- Vectrex > PiTrex: Start the PiTrex, Open PiTrex program..., SD card folder... The ROM browser lists it at the
  top; PiTrex programs are tinted red, UVMC2 games blue. Programs built for the Pi Zero 2 run their Pi Zero 1
  build.
- Arcade games need your own ROMs (MAME sets, non-merged or split, in `pitrex/roms`; AAE ones in
  `pitrex/roms/aae`).
- A USB keyboard and mouse on the PiTrex: the Pi's own USB controller emulated for the USPi library its programs
  use - Elite and GS BASIC find their keyboard. Ctrl+K types on it.
- Config > Cartridge: a PiTrex section (what is in the slot, start it, open a program, its SD card folder) and the USB
  keyboard and mouse setting of its own, for the UVMC2 and the PiTrex.
- `cache/core_log.txt`: the emulator core's messages of the last start, to send along when something is wrong (for
  the PiTrex it says whether its JIT runs; the window says so too when it cannot).

**Quality: profiles and Optimize**
- Low, Medium, High - and Custom, as in games: changing any picture setting under a profile makes it Custom;
  choosing a profile sets every picture setting to it.
- Optimize measures this PC once with a heavy scene, turns off only what it must for the full emulation speed
  (the costliest first, nothing that saves less than 2 %), says what it changed, and Undo puts it back. A new
  install runs it in the setup.
- Faster on weak PCs: the lines are drawn from display lists, the work measured on the graphics card itself.

**Get games & extras**
- The setup shows in red what is missing and gets it all in one click: the original GCE games, free homebrew
  games with overlays, the speech ROM and the PiTrex's SD card - from a chain of sources, newest first for the
  PiTrex; named as the ROM browser lists them, never overwriting what you have. A disclaimer is shown once.
- 65 overlays come with the emulator, named like the games (`overlays/CREDITS.md`: each design's author).

**Config and the strip below the picture**
- Reset all: every strip back to the chosen Quality profile (from Custom: High). The window's close button is
  back. Settings changed from their default are marked with a dot.
- Everything clickable below the picture shows a hand; a click on the on-screen display opens Config.
- The volume knob turns the moment the mouse moves; with the intro skipped, the power-on click and the knob's
  scratch play at once, and the picture keeps moving (G-Sync too).
- Recent games (the last ten, a clock in the ROM browser); a right click on the cartridge pulls it out of the
  slot (Ctrl+E), another puts it back.
- Messages appear in the middle of the picture.
- Fixed: the window could freeze while a Config slider was dragged (the brightness knob most often); the game
  went on underneath.
- Fixed: the setup, Config, Controls and Help windows ran off the bottom of smaller screens (1080p at 125 / 150 %);
  their middle now scrolls when needed, the buttons always in view.
- A PC too slow for the effects (over 25 ms a picture, weak graphics with every effect on) is pointed out once -
  Quality > Optimize - and `cache/render_log.txt` records the graphics card's time per picture, to send along.

## v1.0.3

**The picture**
- Tube geometry refitted to two real Vectrexes' grids ([issue #4](https://github.com/hugonl31/Vectrex_EMU/issues/4)):
  the outer columns are no longer pinched - they narrow gradually across the whole width, 85 % of the middle
  ones as on the real tubes (was 77 %, and more on the left than the right). The grid keeps its size and centre.
- The tube's glass traced from a real Vectrex: its rounded corners exactly as on the tube, the overlay centred on
  the glass, the picture placed so the overlays line up (Solar Quest's sun on its star).
- The plastic case round the tube, when there is no overlay: glossy black walls that mirror the picture - softly,
  a little warped, as moulded plastic does - fine scratches, and 5 mm of the case's matte front with the band
  where overlays were slid in. The room light and the ceiling light light it. View > Case (C), and the new
  Config > Case strip: Reflections and Wear.
- The screen is drawn in 16-bit colour and dithered to the monitor: the room light on overlays, the glass and the
  case falls off smoothly, without bands.

**Menus and windows: dark**
- Dark, like VS Code: the title bars, the menu bar, the drop-down menus, the Config window, Controls, the setup,
  Help, the messages, the ROM browser and Windows' own file dialogs.
- The menu bar is Vectrex, View, Controls, Config and Help. Alt (or F10) opens the menus, Alt + the underlined
  letter one of them; hover over an item for a short explanation of what it does.
- Vectrex: Recent games (the last ten, also games dropped onto the window). View: Fit screen, Authentic (as big as a real Vectrex), Choose
  overlay, Case, Control deck, Quality and Room light (Dark, Evening, Daylight). Controls: Keyboard and
  controllers, Mouse steers player 1, TV mode shortcuts, Port 2 (Joystick, VecVoice, VecVox). Config opens the
  Config window (Tab), the window that was called the control deck.
- The control deck is now the strip below the picture: the on-screen display, P2 PORT (a controller seen from
  above, the VecVox's speaker box or the VecVoice's speaking head - click it for the next one), the cartridge,
  RESET and the volume knob (with grip dots and a pointer). View > Control deck switches it all on or off at
  once; off, the window gets smaller. The window is cut evenly round the case and the strip.
- The Config window: settings in labelled boxes, what depends on a switch indented under it; it opens where you
  left it, on the strip you had open. Quality is Auto, Low, Medium or High (Ultra's full refresh rate is
  Config > Display's "Monitor's full rate").
- The Controls window and Help open where you left them; the ROM browser opens in the folder you were in, on the
  same game, scrolled as it was.

**Folders**
- Next to the program: `roms`, `overlays`, `system` (the BIOS, the speech ROM and the settings, now
  `settings.json`), `uvmc2` (the UVMC2's SD card, was `sd`) and `cache` (working files). Each has a note on
  what goes in it. An older folder layout is moved over by itself at the first start.
- A new icon: a little Vectrex.

**Bad Apple included**
- The Bad Apple vector movie comes with the emulator, in `uvmc2/movies`: load "UVMC2 Movie Player.um2" and it
  plays. By Malban (from his PiTrex SD card), bundled with his kind permission.

**Help**
- The help pages follow the new menus: Menu: Vectrex, Menu: View and Menu: Controls, then the Config window's
  strips.

## v1.0.2

**UVMC2 games** ([README](README.md#uvmc2-games-the-ultimate-vectrex-multicart-2))
- The Ultimate Vectrex Multicart 2 emulated: its RP2350 (two ARM Cortex-M33 cores, PIO, DMA, timers, PSRAM)
  runs `.um2` games that drive the Vectrex's bus themselves. Plug and play: `.um2` files in `roms` appear in
  the ROM browser; Vectrex > Open UVMC2 game... opens one from anywhere.
- The SD card is a folder, `sd` next to the program (made at the first start, with a note). A game that
  needs a file of its own (Doom's WAD, Quake's `pak0.pak`) and lacks it says which file and where, and opens
  the folder. Control deck > Cartridge: Open the SD folder, Choose SD folder...
- The headphone jack (clean, through the Vectrex's speaker, or off), and the PC's mouse and keyboard on the
  cartridge's USB port (Ctrl+K: type into it).
- The cartridge's two cores run on two of the PC's on four or more cores.
- Included, written from scratch for this emulator (MIT, sources in `testcart/`): **UVMC2 Demo** (a rotating
  cube drawn by the cartridge's chip) and **UVMC2 Movie Player** (the PiTrex / VecFever vector movies from
  `sd/movies`, with high-quality sound through the Vectrex's speaker or the jack; the movies are not included).

**The control deck and the setup** ([README](README.md#menus-and-the-control-deck))
- Tab opens the control deck over the running game: quality, this game's settings and seven strips (Tube,
  Room light, Overlay, Sound, Vectrex unit, Display, Cartridge). Hold H to compare with before; Reset this
  strip; a gamepad drives it too.
- The menu bar is now Vectrex, View and Help.
- Settings per game only when you ask: Save for this game, Revert, Remove game settings, Make default.
- The Vectrex unit: the analog parts that differ per Vectrex as sliders, with presets (Owner's Vectrex,
  Ideal, Cranky, Random unit), Export / Import.
- A setup at the first start (Vectrex > Setup wizard... runs it again): the folders found, the quality from a
  short test, the display mode explained with the best one chosen, player 1's keys, start switched on.

**Picture**
- Quality Low / Medium / High / Ultra or Auto (steps down by itself when the PC misses frames) - effects only.
- Smooth motion for 60 Hz screens: pictures drawn between the game's frames.
- G-Sync / FreeSync detected from the monitor's EDID, a G-Sync module too (it was missed before).
- No more flicker when a game runs below 50 frames a second, or draws half its lines each frame: the lines
  keep glowing between their redraws, as on the tube.
- No white block for a moment at the start.
- Linux: the program uses the system's own C++ runtime and X libraries (its older copies stopped Mesa's
  OpenGL from loading on new systems such as Fedora 44: no picture); without OpenGL the plain picture works
  (it crashed), says why, and starts switched on (issue #3).
- The screen's refresh is met by sleeping instead of spinning: much less CPU.

**Also**
- Esc never quits (in the window it pauses); a key or a click on the picture switches a Vectrex that is off on.
- Player 1's default buttons are a row, A S D F (W A S D in the setup); the mouse / touchpad can steer player 1.
- Touchpads scroll the menus and sliders.
- The ROM browser shows ROMs copied in while it is open, and follows links: a Finder alias (Mac) or a
  shortcut (Windows) of a folder in `roms` is a subfolder, of a ROM that ROM - no copying your own builds.
- The ROM browser with a controller: the stick chooses (left / right a page), button 4 loads a ROM or opens a
  folder, button 1 goes back to the roms folder (there it closes the browser).
- Controller shortcuts - the stick and all four buttons held for a second: up the ROM browser, down RESET,
  left port 2 VecVox / joystick, right the overlay on / off. Every game with a controller only; Vectrex >
  Controller shortcuts switches them off (one switch for all).
- Controller port 2 as a pictogram in the strip below the picture, next to the cartridge: P2 JOYSTICK, P2 VECVOX
  or P2 VECVOICE - click it for the next one. Every switch is announced in the middle of the picture.
- A controller button switches a Vectrex that is off on (a controller alone had no way to turn the knob).
- Steam Deck Game Mode: only one window is shown there, so the emulator skips the first-run setup and starts
  switched on (the game did not appear: the hidden setup window was waiting, the Vectrex switched off).
- Help > Copy system info, for a GitHub issue.
- Help updated for every new option.

## v1.0.1

**The tube's geometry, measured** ([README chapter 10](README.md#10-the-tubes-geometry-measured-not-invented))
- The generic barrel curve is gone: the picture now has a real Vectrex's own uneven shape, fitted to photos
  of the Test Cartridge grid, the start screen and Distortion 1 (a narrower top, a bowed bottom, leaning
  sides, the top right corner pulled up). A second Vectrex showed much the same shape.
- The vectors are bent line by line (long lines in pieces), so they stay sharp and the phosphor's glow and
  afterglow stay exact. Overlays are not bent - a flat sheet - only scaled onto the tube's picture.
- Tube > Tube geometry (on / off) and Tube geometry strength (x1 measured, 0 ideal); the picture keeps its
  size and place with the imperfections off.
- The glass: the screen opening's rounded shape with a soft edge (Tube > Glass edge), black above it as
  beside it; the on-screen display and the knob lined up with the glass.

**The room's light** ([README chapter 11](README.md#11-the-rooms-light-the-glass-the-phosphor-and-the-reflections))
- A new Light menu: an office ceiling light (a fluorescent fixture with white louvre cells, 5600 K) in the
  room, following Light > Room light.
- Its mirror image in the glass (a gentle dome: a little curved, in perspective, anti-aliased, slightly
  blurred); the glass turns slightly grey in a bright room without an overlay.
- A large soft glow on the phosphor layer behind the thick glass: enlarged, squarer, offset inwards by the
  glass's thickness, with a fine random grain.
- On an overlay: the lamp's reflection, the plastic brighter around it, and the scratches glinting around
  the whole lamp - every scratch close by, only the bigger ones further out.
- Light position... (a pad: drag the lamp), strengths for the glass and the overlay, each on / off, and
  Reset light settings to default.

**Also**
- VecFever `.v4e` files load like any ROM (ROM browser, Open ROM file): plain ROMs, a DS2431 save chip,
  2 x 48K and 4 x 48K banks; other VecFever types are refused with a message.
- The picture no longer flashes when the mouse moves over the window (seen on AMD drivers, issue #1).
- Help updated for every new option.

## v1.0.0

The first release for Windows, macOS and Linux - ready to run on all three: `Vectrex_EMU-windows.zip`,
`Vectrex_EMU-mac-app.zip` (Intel + Apple Silicon) and `Vectrex_EMU-linux-bin.zip`. Each has the emulator,
the same folders next to it on every system - `bios` (the Vectrex BIOS, with Mine Storm), `roms` (your
ROMs) and `overlays` (Mine Storm's overlay; MiSTer's `overlays.zip` goes here too) - each with a note on
what goes there; the speech ROM is a free download (see README.md). The PNG and log
files are the build's own checks.

- macOS: the picture at a Retina screen's full resolution; Command shortcuts (⌘E eject, ⌘R RESET, ⌃⌘F
  full screen, ⌘Q); runs from Gatekeeper's hidden copy of a downloaded app; 8-bit images on Apple's
  software renderer
- Linux: OpenGL through GLX (X11 / XWayland), controllers and sound through SDL2
- Windows: `build_exe.bat` builds the core and installs PyInstaller when missing

Updated 2026-10-22:

**Release**
- One layout on every system: the program, and next to it `bios` (`bios.bin`, also on Windows - no longer
  inside the exe), `roms` and `overlays`. Mine Storm's overlay is an ordinary file there,
  `Mine Storm (built in).art`: a `Mine Storm.art` of your own is chosen before it, or replace it. Overlays
  in `roms/overlays` are still found, and overlays chosen by hand are found again after a move.
- The ROM browser's "no ROMs" note in three short lines that fit.
- A new folder starts with the default settings: no settings are carried over from an early test version's
  file in %APPDATA% (it could set the buzz and the volume far too high).
- ROM browser: subfolders of `roms` as folders (a folder pictogram, above the games); inside one, BACK at
  the top (or Backspace) and the path in the title; it opens in the folder of the game in the slot.
- A speech module chosen without the speech ROM: a window says where to download it and where it goes,
  with buttons for the download page and the bios folder.
- Controller port 2 notes that a module holds player 2's button 2 (as a real one does): a game that will
  not start with a speech module (GCE's Berzerk) wants Joystick.
- A ready-to-run Windows build (`Vectrex_EMU-windows.zip`), built by the GitHub workflow like the Mac and
  Linux ones; the README restructured (download and play first, a contents list, the details in
  docs/TECHNICAL.md).

**Speech**
- VecVoice (SP0256-AL2, a C port of MAME's synthesizer; the MiSTer core's serial link) and VecVox
  (SpeakJet codes spoken with the SP0256's voice; its speed law fitted to a recording of VecVox X-Mas)
  on controller port 2. The speech ROM is a free download (README), not included.
- The speech on its own audio channel: its own volume (Ctrl+Page Up / Down, Sound > Speech module,
  SPEECH VOL on the on-screen display), full-range speakers (an arcade bass) or a small speaker; level as
  the MiSTer core's mix, 50 % louder; no extra delay against the game's sound.
- The modules' "ready" line on port 2's button 2 only; GCE's Berzerk waits for it to be released (choose
  Joystick for it), Berzerk Ultimate talks. README: the games that talk.

**Overlays**
- MiSTer's overlay files are found under their own names too (underscores as spaces, a trailing "Proto" or
  version ignored: `ArmorAttack.art`, `Dark_Tower_Proto.art`, `VectorbladeV1.13.art`).
- MiSTer `.art` overlays and PNGs (RGBA, the sheet or the whole MiSTer frame; any PNG kind and filter),
  in `overlays`, found by the ROM's name (also without its `(...)` parts and version
  number). Mine Storm's overlay comes with the emulator (`overlays/Mine Storm (built in).art`,
  credit and disclaimer in the README).
- Overlay menu: on / off (O), choose automatically / choose / none per game, tint, room light, printed
  art, parallax, position and size per overlay, scratches.
- Flat over the curved tube; the sheet in its real shape (162 x 207 mm).
- Room light lights the whole sheet: the plastic steeply, the print more gently.
- Scratches (on by default), modelled on photos of a real Mine Storm overlay in the dark: mostly short
  fine and medium scratches, a few scribbles, hardly any deep damage by default; a matte halo around the
  lit lines, and the scratches square to the light glint - rings around a bright dot, random hairlines along
  a line. Made on the graphics card when an overlay is loaded; each overlay its own pattern.
- Scratch settings: Wear (all of them), Wear type (fine / medium / damage, one window), Scribbles, Glint
  strength, Glint reach, New random scratches. Deep damage cuts through the colour layer: a little white
  light comes through.
- Plastic glow (on by default) and its strength: the sheet spreads a soft, wide glow in its own colour around
  bright lines.

**Games**
- Vectorblade paces itself without the BIOS's Wait_Recal: its frames now end at its own timer restart, so
  it runs at its 50 fps (the on-screen display showed 45) and the title banner rises smoothly instead of
  shaking.

**Display**
- Rotate screen: 0 / 90 / 180 / 270 degrees, the overlay and the panel included.
- Start size (0): as big as fits the desktop, above the task bar; it no longer changes when 0 is pressed
  again. Real size (9): the overlay 162 x 207 mm on any monitor, in the window and in full screen; the
  window centred vertically. Monitor size for monitors that do not report theirs.
- The on-screen display and the panel's labels lower, clear of an overlay's edge.
- The power-off flash stays inside the visible picture.

**Tube**
- Even beam (off by default): an ideal vector display - every point as bright and thin as a line, no corner
  glow, overlapping light not adding up; for those who want the perfect look instead of the tube's.
- Afterglow off no longer shows the last copy of a moving object next to the new one (it held 34 ms, now
  the game's frame + 2 ms).
- Line gaps: the integrators' stop delay (9.3 - 12.3 - 15.3 cycles), live.
- Afterglow softness taken out of the menu (it had no visible effect).

**Menus, keys, settings**
- Each menu has its own reset (Vectrex, display, tube, overlay, sound), resetting only that menu.
- Menu items greyed out while their feature is off (the afterglow's sliders with the afterglow off, the
  scratch sliders with the scratches off, Buzz volume with the buzz off, the speech module without one...).
- Sliders: the default in the middle, 0 to twice the default; buzz default 0.091.
- Keys: + / - / 0 window size, 9 real size, P pause, L ROM browser, O overlay - without Ctrl; only Ctrl+E
  (eject) and Ctrl+R (RESET) need Ctrl. These keys can not be given to a player.
- Player 1's buttons default to A W S D.
- Cartridge hardware: a 512 KB latch flash cartridge; the 1 MB multi-cart board.
- The Vectrex's DAC mixed as on MiSTer; a random seed at power-on.
