# The Vec EMU catalog

What the App Store version of the iPhone / iPad app (Vec EMU) offers under Get games & extras beyond the original GCE
games - only what its makers allowed (the permissions: ios/PERMISSIONS.md, kept privately). The app reads
`catalog.json` from this branch each time the page opens and keeps the last one it read; a change here reaches the
app without an update. This branch has nothing else: changing it starts no build.

- `homebrew`: the homebrew games offered, by the names the app knows (Moon Lander, Nebula Commander, Thrust,
  Vectrexians, Telengard, Vectorblade, Neon Hawk (Demo)). Their files come from the app's usual sources.
- `files`: anything else, each `{"title", "url", "sha256", "path"}` - `url` https only, the file kept only when its
  SHA-256 matches, `path` where it goes in the app's folder: under `roms/` (a game, a .um2, a .uvp),
  `system/vectrex_emu/overlays/` (an overlay) or `system/vectrex_emu/uvmc2/` (the UVMC2's card). For example:

```json
{"title": "Tony Holcomb's overlays: Spike (red)", "url": "https://raw.githubusercontent.com/hugonl31/Vectrex_EMU/catalog/files/Spike%20(red).art",
 "sha256": "...", "path": "system/vectrex_emu/overlays/Spike (red).art"}
```
