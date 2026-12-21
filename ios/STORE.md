# Vec EMU on the App Store - what to fill in

The texts and answers for App Store Connect (com.hugob.vectrexemu). Submit only a build from the branch **ios-store**
(the App Store build: Vec EMU, no test token); the `ios` branch's builds are the private test builds.

## App information

| Field | Value |
|---|---|
| Name | Vec EMU |
| Subtitle (30) | Vectrex console emulator |
| Category | Entertainment (secondary: Games) |
| Content rights | Contains third-party content, with the rights to use it (see Review notes) |
| Age rating | Questionnaire: mild/infrequent cartoon or fantasy violence (Mine Storm, shooters); messaging - chat with the other player in a private online game only; no web browser, no gambling, no user-generated content shared publicly |
| Price | Free, no in-app purchases (keep it so: the Vectrex BIOS and the original games are free for non-commercial use only) |
| Availability | All countries except China mainland (games there need a government licence) |
| Support URL | https://github.com/hugonl31/Vectrex_EMU/issues |
| Marketing URL | https://github.com/hugonl31/Vectrex_EMU |
| Privacy policy URL | https://github.com/hugonl31/Vectrex_EMU/blob/main/PRIVACY.md |
| Copyright | 2026 Hugo Bokhorst |
| EU trader status | Not a trader (a free hobby project, no income) - the owner's own declaration |
| Export compliance | No non-exempt encryption (Info.plist ITSAppUsesNonExemptEncryption = NO) |

## App Privacy (the "nutrition label")

- **Data used to track you:** none.
- **Data linked to you:** Identifiers > User ID - the online player name, kept by the meeting-point server with a hash
  of the player's key (PRIVACY.md), for App Functionality. Nothing else: chat is not stored, addresses are used only
  while a game is set up or played.
- (If you would rather answer "Data Not Collected", the server would have to stop keeping names - then change
  ios/App/PrivacyInfo.xcprivacy to match.)

## Promotional text (170)

The Vectrex as it looks on a real tube: the beam, the phosphor's afterglow and glow, the overlays. Mine Storm built in;
add your own games, or download the originals.

## Description

Vec EMU emulates the 1982 vector-graphics console the way it looks on its own tube: the beam drawn as an analog beam,
the phosphor's afterglow, the glow, the screen overlays, the glass and the case.

- Mine Storm is built in, as on the console. Last Human - a new arena shooter written for this emulator - and the
  UVMC2 Movie Player with Bad Apple come with the app.
- The original games: download them from the app (free for non-commercial use by Smith Engineering's permission), or
  add your own game files from Files. Homebrew too: Moon Lander, Telengard and Vectorblade, shared with their makers'
  permission.
- Overlays for the original games, box art and cartridge labels for over 100 games.
- The Ultimate Vectrex Multicart 2 (UVMC2): its games run on an emulated RP2350, its SD card a folder of the app.
  UVP packages (.uvp) install and play as they are.
- The 3D Imager's games and the speech cartridges (VecVox).
- Touch controls, game controllers and keyboards; save states.
- Play online with a friend: with a code, on the same Wi-Fi, or with an iPhone or iPad nearby - also with the PC and
  Android versions.

Free and open source (GNU GPL v3): github.com/hugonl31/Vectrex_EMU. Vectrex is a trademark of its owners; this app is
an independent emulator and not affiliated with them.

## Keywords (100)

vector,emulator,retro,arcade,classic,console,phosphor,crt,mine storm,overlay,uvmc2,homebrew,8-bit

## Review notes (App Review Information)

Vec EMU is a free emulator of a 1982 home console with a vector screen. No sign-in is needed.

To test: at the first start the app offers to download the original games (Get games & extras - "Close" skips it), then
measures the device for a few seconds and starts Mine Storm, the console's built-in game (touch controls or a
controller). MENU (top bar) > Games: Last Human and the UVMC2 Movie Player (Bad Apple) come with the app.

Third-party content and rights:
- The console's system ROM with Mine Storm, and the original games offered under Get games & extras: Smith Engineering
  (the rights holder of the original Vectrex software) allows them to be copied freely for non-commercial use. The app
  is free and sells nothing.
- The three homebrew games offered under Get games & extras, each with its maker's written permission: Moon Lander
  (Clay Cowgill), Telengard and Vectorblade (Christopher Salomon, "Malban").
- Last Human: written by the app's developer. Bad Apple (vector movie): by Malban, included with his permission.
- Overlays: the Libretro overlay-borders collection (MIT licence, included in the app), Vectorblade's (Jacek Selanski's
  design, whose licence grants Vectorblade overlays) and the developer's own designs (Pole Position, Telengard).
- Box art and labels: the developer's own remakes; title artwork by Simon Quincey, used with his permission.
- No other games are included or downloaded; users can add their own files with Files.
- The list of homebrew games and extras the app offers is a small file in the project's GitHub
  (github.com/hugonl31/Vectrex_EMU/tree/catalog), so a newly approved game can be added without an update. Only
  items whose makers gave written permission are ever put there.

Online play (Menu > Online) is private only: a player hosts with a code that they give to a friend, or plays on the
same Wi-Fi or with a device nearby. There is no public lobby. Chat goes only between the two players of a game.
The meeting-point server (the developer's) only connects the two devices.
