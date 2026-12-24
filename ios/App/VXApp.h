/* VXApp.h - what the app's screens (VXUI.m) use of its core host (VXApp.m). Copyright (c) 2026 Hugo Bokhorst. Part of
 * Vectrex_EMU; see LICENSE.md. */
#import <UIKit/UIKit.h>

/* VX_APPSTORE: the App Store build (.github/workflows/ios.yml, the branch ios-store) - its own name, Vec EMU (Vectrex is a
 * trademark of others), the original GCE games and this project's box art to download, online play private only (a
 * code, this Wi-Fi, nearby: no public game room, no strangers) */
#ifdef VX_APPSTORE
#define VX_APP_NAME @"Vec EMU"
#else
#define VX_APP_NAME @"Vectrex_EMU"
#endif

/* the core's settings, as its option definitions give them */
int vxa_nopts (void);
const char *vxa_okey (int i), *vxa_odesc (int i), *vxa_ocat (int i), *vxa_oinfo (int i), *vxa_ovals (int i), *vxa_oval (int i), *vxa_odef (int i);
int vxa_ofind (const char *key);
void vxa_oset (int i, const char *value);
int vxa_settings_changed (void);       /* Reset all settings: the core's options and the app's own not at their default */
int vxa_factory_reset (void);          /* every one as a new install has it, applied at once - the count changed */
int vxa_ncats (void);
int vxa_squarish (void);               /* the top bar and the full deck do not both fit: the slim deck pops up by default */
int vxa_popdef (void);                 /* the slim deck does not fit with the bar either: it pops up by default */
int vxa_tight (void);                  /* the top bar does not fit either: it hides itself by default */
const char *vxa_ckey (int i), *vxa_cdesc (int i), *vxa_cinfo (int i);

/* actions */
void vxa_do (NSString *what);          /* reset, eject, pause, overlay */
void vxa_load (NSString *path);        /* a game, its full path */
NSString *vxa_docs (void);
NSString *vxa_game (void);             /* the game in the slot now, its full path */
int vxa_state (int save, int slot);    /* 1: done; 0: this game has no save states */
int vxa_state_exists (int slot);
int vxa_state_supported (void);     /* 0: UVMC2 / PiTrex - no save states */
void vxa_hold (int on);                /* the game stopped while a screen covers it */
void ulog (NSString *s);               /* into the app's live log */

/* online play (the core's netvx.c: the desktop's way - phones and PCs together) */
int vx_net_host (int mode, const char *gamer, const char *key, const char *rom, int skip_boot, const char *cart_hw, double dacofs);
int vx_net_join (const char *where, const char *gamer, const char *key);
void vx_net_accept (int ok), vx_net_prepare (void), vx_net_go (void), vx_net_leave (void), vx_net_chat (const char *text);
void vx_net_pause (int on), vx_net_room (void), vx_net_lan (int on);
const char *vx_net_status (void);
int vx_net_regame (const char *rom, int skip_boot, const char *cart_hw, double dacofs); void vx_net_regame_answer (const char *path);
int vx_net_go_hot (void); void vx_net_prepare_hot (void), vx_net_take_port (int k);   /* (joining a running game; a port taken) */
int vx_app_port2 (void), vx_app_cart_out (void), vx_app_power_on (void), vx_app_paused (void);   /* (the deck's states) */
double vx_app_volume (void); void vx_app_turn (double d), vx_app_power (void);
int vxa_is_held (void); void vxa_toast_ext (NSString *s);
int vx_net_md5_file (const char *path, char *out33, long long *size);
int vx_net_claim (const char *name, const char *key, const char *old, char *out, int outn);   /* (1 reserved, 0 another's, -1 not allowed, -2 no answer) */
int vx_net_whoami (const char *key, char *out, int outn);                                  /* (1 found, 0 none, -2 no answer) */
void vxa_name_first (UIViewController *vc);  /* the first start: this device's name back, or asked for once */
NSString *vxa_net_ip (void);           /* this phone's address on its network */
NSString *vxa_net_gateway (void);      /* the nearby host: an ad-hoc network's host (.1), nil: not on one */
int vxa_hotspot_on (void);             /* this iPhone's Personal Hotspot is up */
/* iPhone / iPad nearby without a network (VXP2P.m: Apple's peer-to-peer Wi-Fi) */
void vxp_host_start (NSString *name), vxp_stop (void), vxp_browse (int on);
int vxp_hosting (void), vxp_join (NSString *name);
NSArray<NSString *> *vxp_games (void);
NSString *vxa_net_name (void), *vxa_net_key (void);
int vxa_net_playing (void);              /* (1 while a game for two runs: no save states) */

/* the theme: the PC app's colours */
/* (every colour of the interface through the colour scheme - blue, the default, or green: the core's vx_pal, Settings > Video > Colours) */
UIColor *vx_rgba (double r, double g, double b, double a);
#define VXC(rgb) vx_rgba (((rgb) >> 16 & 255) / 255.0, ((rgb) >> 8 & 255) / 255.0, ((rgb) & 255) / 255.0, 1)
#define VX_BG VXC (0x05080a)
#define VX_BAR VXC (0x0a1210)
#define VX_PANEL VXC (0x0b1511)
#define VX_BODY VXC (0x0f1c17)
#define VX_EDGE VXC (0x1d3329)
#define VX_EDGE2 VXC (0x2f5544)
#define VX_SEL VXC (0x24443a)
#define VX_G VXC (0x66aa88)
#define VX_HI VXC (0x88ccbb)
#define VX_HI2 VXC (0xbbffee)
#define VX_FG VXC (0xc8d6cf)
#define VX_FG2 VXC (0xa9bdb3)
#define VX_DIM VXC (0x7f978b)
#define VX_CHG VXC (0xd9a35e)

/* the screens (VXUI.m) */
@interface VXUI : NSObject
+ (void) showLibraryFrom:(UIViewController *)vc;
+ (void) showGameMenuFrom:(UIViewController *)vc;
+ (void) showSettingsFrom:(UIViewController *)vc;
+ (void) adjustOption:(int)i over:(UIViewController *)vc;   /* the one-slider panel over the running game */
+ (void) quickState:(BOOL)save from:(UIViewController *)vc;      /* (slot 1 saved or loaded, said in a line) */
+ (UIView *) quickBarFor:(UIViewController *)vc;              /* the row above the picture */
+ (void) styleNav:(UINavigationController *)n;
+ (void) showSettingsFrom:(UIViewController *)vc at:(int)focus;   /* (scrolled to that setting) */
+ (void) adjustOption:(int)i over:(UIViewController *)vc fromSettings:(BOOL)fs;
+ (void) showSizeOver:(UIViewController *)vc;                  /* (Screen size: the slider over the running game) */
+ (void) adjustStep:(int)d over:(UIViewController *)vc; + (void) adjustDone:(UIViewController *)vc;   /* (a controller's left / right and its button 1, while it is open) */
@end
@interface VXUI (Welcome)
+ (UIView *) welcomeView;                                      /* (tag 11: the line of text, 12: the progress bar) */
+ (void) showReadyFrom:(UIViewController *)vc;                 /* (once, after the first games arrived) */
@end
@interface VXUI (Parts)
+ (void) choosePartsIn:(UIViewController *)vc parts:(NSArray *)parts installed:(NSDictionary *)inst first:(BOOL)first go:(void (^) (NSArray<NSString *> *, BOOL))go later:(void (^) (void))later;
@end
@interface VXUI (Deck)
+ (UIView *) deckFor:(UIViewController *)vc;                  /* (the native control deck, below the picture) */
+ (void) showChoice:(int)i from:(UIViewController *)vc;
@end
@interface VXUI (Controls)
+ (void) showControlsFrom:(UIViewController *)vc;
@end
@interface VXUI (Online)
+ (void) showOnlineFrom:(UIViewController *)vc;
@end
@interface VXUI (Getter)                                        /* (VXGetter.m: Get games & extras, as the Android app's) */
+ (void) showGetterFrom:(UIViewController *)vc then:(void (^) (void))then;   /* (then: once it is closed) */
+ (int) getterGames;                                            /* (the original games here) */
@end
extern NSString *vxg_lastadded;                                /* (the game added last by Add files, its path: the library opens at it) */
NSArray<NSString *> *vxg_ident (NSString *path);              /* (a game file: its proper name when its contents are known, the game for its artwork; @"": none) */
void vxg_names (NSString *one), vxg_unimport (void);
int vxg_any_busy (void);                                        /* (a download of it still running) */
/* the app's own prompt (VXUI.m, as the Android app's panels - no iOS alerts): a title, a header, the text, a field to type
 * in (its placeholder; nil: none), the choices - each @[ title, note, VXGO (^(NSString *typed) { ... }) ] (NSNull: a line
 * shown only) -, a foot; closed: the close button (nil: nothing). A choice with a 4th element @YES leaves the prompt open
 * (its line said with vxa_prompt_say, closed with vxa_prompt_close: errors inline, as the Android app's) */
UIViewController *vxa_prompt (UIViewController *vc, NSString *title, NSString *head, NSString *body, NSString *field, NSString *fieldText, BOOL caps, NSArray<NSArray *> *choices, NSString *foot, void (^closed) (void));
void vxa_prompt_say (UIViewController *p, NSString *s), vxa_prompt_close (UIViewController *p);
#define VXGO(...) ((id) [(__VA_ARGS__) copy])   /* (variadic: a block's commas are no macro arguments) */
/* a controller's buttons (VXApp.m; Settings > Controls): the functions, each one's button and default, a button given, its
 * name for the player, the one pressed now, the controllers in the players' order; vxa_capture: 1 a button awaited */
#define VXA_FN 12
extern NSString *const vxa_fn_name[VXA_FN]; extern int vxa_capture;
NSString *vxa_bind_def (int f), *vxa_bound (int f), *vxa_assign (int f, NSString *b), *vxa_key_name (NSString *b), *vxa_pressed_now (void);
NSArray<NSString *> *vxa_ctrl_names (void);
/* Screen size (Settings > App; VXApp.m): the picture's share of the largest that fits, upright, kept for each controller */
NSString *vxa_size_pad (void);           /* (the controller it is kept for; @"": none) */
int vxa_size_pct (void), vxa_size_now (void), vxa_size_flip (void);   /* (the one set, -1: auto; the one in effect; a FlipPad attached) */
void vxa_size_set (int pct), vxa_size_begin (void), vxa_size_end (void);
BOOL vxa_even (void);                                           /* (Even sound: off by default) */
void vxa_audio_session (void);                                  /* (Even sound on / off, at once) */
/* the right side as a stick (VXUI.m): this game's key (its file's stem), its map (up, right, down, left: 4 digits, "2431"
 * the first suggestion), the panel choosing it */
NSString *vxa_rkey (void), *vxa_rmap (void);
void vxa_rmap_panel (UIViewController *vc, void (^closed) (void));
@interface VXDeck : UIView
@property (nonatomic, weak) UIViewController *game;
@property (nonatomic) int mode;                  /* (1 full, 2 slim) */
- (void) tick;
@end
