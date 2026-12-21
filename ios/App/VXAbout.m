/* VXAbout.m - Settings > About and help: the version, how to play, online play, your own games, the credits and the
 * licence. Copyright (c) 2026 Hugo Bokhorst. Part of Vectrex_EMU; see LICENSE.md. */
#import "VXApp.h"

@interface VXAbout : UIViewController
@property (nonatomic, copy) NSString *pageTitle;   /* (another page of text in the same look: nil - About and help) */
@property (nonatomic, copy) NSArray *pageParts;
@end
@implementation VXAbout
- (void) viewDidLoad
{
	[super viewDidLoad]; self.title = self.pageTitle ?: @"About and help"; self.view.backgroundColor = VX_BG;
	NSDictionary *ib = NSBundle.mainBundle.infoDictionary;
	NSString *ver = [NSString stringWithFormat:@"%@ (build %@)", ib[@"CFBundleShortVersionString"] ?: @"?", ib[@"CFBundleVersion"] ?: @"?"];
	NSArray *parts = self.pageParts ?: @[
		@[ VX_APP_NAME, [NSString stringWithFormat:@"Version %@. The Vectrex as it looks on a real tube: the beam, the phosphor's afterglow, the glow, the overlays, the glass and the case.", ver] ],
		@[ @"Playing", @"MENU (top bar) opens the game menu: save and load, games, RESET, overlay, room light, all settings. With a controller: Select + X; with a keyboard: M.\nThe knob below the picture: the volume; hold it to switch the Vectrex off and on.\nTouch a setting and hold: what it does, and back to its default." ] ,
		@[ @"Controls", @"The touch controls show while no controller or keyboard is connected (Settings > Controls: always, never, their size and side). Controller buttons 1-4 are chosen there too. In a menu or the games: button 4 picks, button 1 goes back.\nA UVMC2 game's calibration: hold buttons 2 + 3 while button 4 starts it, or touch and hold the game: Calibration (2 + 3 held)." ],
		#ifdef VX_APPSTORE
		@[ @"Online", @"Game menu > Online: host your game with a code (only who you tell), on this Wi-Fi (no internet needed) or for a device nearby; join with a code or from the list. Phones and PCs play together - both need the same game and the same version. A menu open pauses both players." ],
#else
		@[ @"Online", @"Game menu > Online: host your game in the game room (anyone can join), with a code (only who you tell), or on this Wi-Fi (no internet needed); join with a code or from the lists. Phones and PCs play together - both need the same game and the same version of Vectrex_EMU. A menu open pauses both players." ],
#endif
		@[ @"Your own games", @"Get games & extras > Add files adds ROMs from Files (.bin .vec .gam .um2 .uvp). Or use the Files app: On My iPhone > " VX_APP_NAME @" > roms. What else you can add (speech, the UVMC2's and the PiTrex's SD cards): Get games & extras > What you can add." ],
		@[ @"Credits", VX_APP_NAME @" (Vectrex_EMU on GitHub) by Hugo Bokhorst, started from vecx, the open-source Vectrex emulator. Overlays: the libretro overlay-borders collection and their creators (the full list: overlays/CREDITS.md in the app's files). Last Human and the UVMC2 games with their makers' permission. Title artwork and pictures: Simon Quincey (his Vectrex 2D Front Cover Box Art pack), used with permission. Box and label design, label art and reconstructions by Hugo Bokhorst.\nVectrex is a trademark of its owners; this app is not affiliated with them." ],
		@[ @"Licence", @"Free software: GNU General Public License version 3. The source code: github.com/hugonl31/Vectrex_EMU" ] ];
	UIStackView *st = [UIStackView new]; st.axis = UILayoutConstraintAxisVertical; st.spacing = 18; st.translatesAutoresizingMaskIntoConstraints = NO;
	for (NSArray *p in parts) {
		UILabel *h = [UILabel new]; h.text = [p[0] uppercaseString]; h.font = [UIFont monospacedSystemFontOfSize:13 weight:UIFontWeightSemibold]; h.textColor = VX_HI;
		UILabel *b = [UILabel new]; b.text = p[1]; b.font = [UIFont systemFontOfSize:15]; b.textColor = VX_FG; b.numberOfLines = 0;
		UIStackView *g = [[UIStackView alloc] initWithArrangedSubviews:@[ h, b ]]; g.axis = UILayoutConstraintAxisVertical; g.spacing = 6; [st addArrangedSubview:g]; }
	UIScrollView *sc = [UIScrollView new]; sc.translatesAutoresizingMaskIntoConstraints = NO; [sc addSubview:st]; [self.view addSubview:sc];
	[NSLayoutConstraint activateConstraints:@[ [sc.topAnchor constraintEqualToAnchor:self.view.safeAreaLayoutGuide.topAnchor], [sc.bottomAnchor constraintEqualToAnchor:self.view.bottomAnchor],
		[sc.leadingAnchor constraintEqualToAnchor:self.view.leadingAnchor], [sc.trailingAnchor constraintEqualToAnchor:self.view.trailingAnchor],
		[st.topAnchor constraintEqualToAnchor:sc.contentLayoutGuide.topAnchor constant:16], [st.bottomAnchor constraintEqualToAnchor:sc.contentLayoutGuide.bottomAnchor constant:-32],
		[st.leadingAnchor constraintEqualToAnchor:sc.frameLayoutGuide.leadingAnchor constant:20], [st.trailingAnchor constraintEqualToAnchor:sc.frameLayoutGuide.trailingAnchor constant:-20] ]];
}
@end
UIViewController *vxa_about_vc (void) { return [VXAbout new]; }
/* (Get games & extras > What you can add: the files the player may add and where they go - no download places for
 *  files that are others': what it is, its name, and that Add files puts it in place) */
UIViewController *vxa_addhelp_vc (void)
{
	VXAbout *a = [VXAbout new]; a.pageTitle = @"What you can add";
	a.pageParts = @[
		@[ @"Your games", @"Vectrex games as .bin, .vec or .gam files, or a zip of them. Add files puts them in your games list (roms > Imported). Use your own copies." ],
		@[ @"UVMC2 games", @"Games for the Ultimate Vectrex Multicart 2: .um2 files, and UVP packages (.uvp) - a game with its music and data in one file, from the game's maker. Add files puts them with your games. A .uvp installs itself on the UVMC2's SD card when you start it." ],
		@[ @"The UVMC2's SD card", @"Some UVMC2 games need files of their own on the cartridge's SD card: Doom needs DOOM1.WAD (the shareware Doom works) in a folder doom, Quake its pak0.pak in a folder quake, vector movies go in movies. A game that misses a file says which. Copy them with the Files app to: On My iPhone > " VX_APP_NAME @" > system > vectrex_emu > uvmc2. Have a real UVMC2? Its card's files can go there as they are." ],
		@[ @"Speech", @"The speech cartridges (VecVox, VecVoice) need the speech chip's ROM: al2.bin, 2 KB, from the SP0256-AL2. Add files recognises it and puts it in place. Without it those games play without their voice." ],
		@[ @"PiTrex", @"The PiTrex, a cartridge with a Raspberry Pi in it, runs from its own SD card. Add files takes a zip of a PiTrex SD card (with pitrex.img in it) and unpacks it; the games list then shows the PiTrex." ],
		@[ @"Your own copies", @"Add only files you have the right to use. " VX_APP_NAME @" comes with Mine Storm, Last Human and the UVMC2 Movie Player; Get games & extras downloads the original GCE games, and homebrew games shared with their makers' permission." ] ];
	return a;
}
