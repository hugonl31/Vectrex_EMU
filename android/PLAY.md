# Vec EMU on Google Play - what to fill in

The Google Play version of the Android app: `VX_PLAY=1 sh android/build.sh` -> `android/out/Vec_EMU_play.aab` (the app
bundle to upload; `Vec_EMU_play.apk` beside it is the same app to try on a phone). Package `com.hugob.vectrexemu`, the
same as the APK on GitHub, signed with the same key (`C:\Android\vxapp_private\debug.keystore`, alias `vx` - back it up).
It follows the App Store version's rules (Flavor.PLAY): the name Vec EMU, the original games and the approved homebrew
to download (the catalog), the free overlays only, online play private only, no all-files access, target Android 16.

## The developer account (once)

1. play.google.com/console/signup, signed in with the Google account that will own the app.
2. Account type **Yourself** (a personal account). An organization account skips the testers rule below, but needs a
   registered business and a D-U-N-S number.
3. Developer name (shown on Play), contact email and phone (both verified), your legal name and address, an ID
   document for the identity check, the one-time US$25 fee. Google also asks you to confirm an Android phone with the
   Play Console app on it.
4. Verification takes a few days. Then: Create app.

**Personal accounts: 12 testers for 14 days.** Before the app can go public, a closed test must have at least 12
testers opted in for 14 days in a row (Play Console > Testing > Closed testing: a list of their Gmail addresses or a
Google Group; they join with the link and install from Play). Then "Apply for production" (Dashboard).

## Create app

| Field | Value |
|---|---|
| App name (30) | Vec EMU |
| Default language | English (United States) |
| App or game | Game |
| Free or paid | Free (keep it so: the Vectrex BIOS and the original games are free for non-commercial use only) |
| Category | Arcade |
| Tags | Retro, Arcade, Emulator (as Play offers them) |
| Contact email | (the account's) |
| Website | https://github.com/hugonl31/Vectrex_EMU |
| Privacy policy | https://github.com/hugonl31/Vectrex_EMU/blob/main/PRIVACY.md |

## Store listing

**Short description (80):** The Vectrex as on its own tube: beam, afterglow, overlays. Mine Storm built in.

**Full description (4000):** as ios/STORE.md's Description, with "iPhone or iPad nearby" changed to "an Android phone
nearby (Wi-Fi Direct)" and "add your own game files from Files" to "add your own game files (Get games & extras >
Add files)".

**Graphics:** icon 512 x 512 (icons/ios_icon_1024.png scaled), feature graphic 1024 x 500, phone screenshots (2-8,
portrait 9:16 or taller), 7" and 10" tablet screenshots (optional, needed to be featured for tablets).

## App content (Policy > App content)

- **Privacy policy:** the URL above.
- **Ads:** No.
- **App access:** All functionality is available without special access (no login).
- **Content rating (IARC questionnaire):** category Game; violence: mild fantasy/cartoon violence (shooting at
  spaceships, mines); users can interact/communicate: yes - chat with the other player of a private online game;
  shares location: no; digital purchases: no; gambling: no; everything else no. (Expected: PEGI 7 / ESRB Everyone 10+.)
- **Target audience:** 13 and over (not designed for children: keeps it out of the Families policy).
- **Data safety:**
  - Collects data: Yes - Personal info > **User IDs**: the online player name (kept by the meeting-point server with a
    hash of the player's key). Collected, not shared; not processed ephemerally; optional (only when you play
    online); purpose: App functionality.
  - Encrypted in transit: **No** (online play goes over plain TCP to the meeting-point server and between the players).
  - Deletion: names unused for 365 days are deleted; no account to delete.
  - No location, no contacts, no files, no device IDs, no crash logs are collected (the Play build sends no reports).
- **Government app, financial features, health, news:** No.
- **Permissions declarations:** none needed (no all-files access, no location on Android 13+; Wi-Fi Direct uses
  NEARBY_WIFI_DEVICES without location).

## Releases

Internal testing (up to 100 testers, no review wait) for a first look; Closed testing for the 12-tester rule;
Production after "Apply for production". Each new version: a higher `versionCode` (build.sh: the date and hour) and the
VERSION file's name. Play App Signing: choose **Use my own key** (export it with Play's PEPK tool) so the Play app and
the GitHub APK keep one signature and update each other; otherwise Google makes a new key and the two cannot replace
each other without an uninstall.
