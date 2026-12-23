/* VXGetter.m - Get games & extras, as the Android app's (Getter.java) and the PC's (src/frontend/getter.py): the same
 * items, sources and checks - the original GCE games, the free homebrew games that have an overlay, the PiTrex's SD
 * card files, the speech ROM, the full box art set. Each item has a chain of public sources tried in turn - the
 * project's own copies (Google Drive, archive.org), the other archive.org sets, GitHub, the authors' pages, the Wayback
 * Machine -; a download is checked before anything of it is unpacked (the project's copies by their exact bytes, a set
 * of games by the games' fingerprints, the PiTrex an SD card) and named as the emulator lists it. Files already there
 * are kept. The user downloads them and takes the responsibility (the notice, agreed to once). Add files...: the
 * user's own (a game, a zip of games, a UVMC2 game, the speech ROM, a PiTrex SD card zip), from Files.
 * The owner, 2026-11-25: the phone apps identical - the download page and its order (downloads first, the device test
 * after them) the same on Android and iOS.
 * Copyright (c) 2026 Hugo Bokhorst. Part of Vectrex_EMU; see LICENSE.md. */
#import <UIKit/UIKit.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>
#import <CommonCrypto/CommonDigest.h>
#include <zlib.h>
#import "VXApp.h"
#include "vx_token.h"

#ifdef VX_APPSTORE
static NSString *const VXG_DISCLAIMER = @"These files are not part of " VX_APP_NAME @" and do not come with it. You, the user, download them "
	"yourself from the sites named, and you take the responsibility for doing so. The original Vectrex games are free for "
	"non-commercial use by Smith Engineering's permission; the homebrew games and extras are offered with their makers' "
	"permission. This app is free and sells nothing.";
#else
static NSString *const VXG_DISCLAIMER = @"These files are not part of Vectrex_EMU and do not come with it. The maintainer of Vectrex_EMU on GitHub "
	"does not take responsibility for the sharing of these files. You, the user, download them yourself from "
	"the sites named, and you take the responsibility for doing so and for respecting their copyrights, which "
	"belong to their owners. (The original Vectrex games are free for non-commercial use by Smith Engineering's "
	"permission; the homebrew games, the overlays, the PiTrex files and the speech ROM belong to their authors.)";
#endif
static NSString *const VXG_WHAT[][2] = {
	{ @"GCE Vectrex games", @"the project's copy (Google Drive, archive.org), archive.org" },
	{ @"Free homebrew games", @"the project's copy (Google Drive, archive.org), archive.org, GitHub (Malban, MiSTer)" },
	{ @"PiTrex SD card files", @"Malban's site, the project's copy (archive.org, Google Drive), the Wayback Machine" },
	{ @"Speech ROM (al2.bin)", @"the project's copy (Google Drive, archive.org), Joe Zbiciak's site, the Wayback Machine" },
	{ @"Box art and labels (full set)", @"this project's GitHub release (its own remade artwork)" } };

/* ------------------------------------------------------------ the games' names (getter.py) */
static NSString *const VXG_GCE[] = { @"3D Crazy Coaster", @"3D Mine Storm", @"3D Narrow Escape", @"Armor Attack", @"Bedlam", @"Berzerk",
	@"Blitz! Action Football", @"Clean Sweep", @"Cosmic Chasm", @"Dark Tower (Proto)", @"Fortress of Narzod",
	@"Heads-Up Action Soccer", @"HyperChase Auto Race", @"Lunar Lander (Proto)", @"Mail Plane (Proto)", @"Mine Storm",
	@"Mine Storm II", @"Mine Storm III (Proto)", @"Mr. Boston Clean Sweep", @"Pitcher's Duel (Proto)", @"Polar Rescue",
	@"Pole Position", @"Rip Off", @"Rocket Sledge (Proto)", @"Scramble", @"Solar Quest", @"Space Wars", @"Spike",
	@"Spinball", @"Star Castle", @"Star Trek - The Motion Picture", @"StarHawk", @"Tour De France (Proto)",
	@"Web Wars", @"ZZAP (Proto)" };
#ifdef VX_APPSTORE   /* (the App Store build: every homebrew game it knows; it offers only those whose makers said yes -
                        the catalog (VXG_CATALOG), or before it is read the three of v2.0.3: ios/PERMISSIONS.md) */
static NSString *const VXG_HB[] = { @"Moon Lander", @"Nebula Commander", @"Thrust", @"Vectrexians", @"Telengard", @"Vectorblade", @"Neon Hawk (Demo)" };
static NSString *const VXG_HB_START[] = { @"Moon Lander", @"Telengard", @"Vectorblade" };
#define VXG_HB_MIN 1
/* (the catalog: what the App Store build offers beyond the original games, changed without an update - this project's
 *  own branch "catalog" on GitHub, never the project's server. {"homebrew": [names of VXG_HB], "files": [{"title",
 *  "url" (https), "sha256", "path" (where it goes: roms/..., system/vectrex_emu/overlays/..., system/vectrex_emu/uvmc2/...)}]}
 *  - each file checked by its sha256 before it is kept; the last one read kept for the next start) */
#define VXG_CATALOG @"https://raw.githubusercontent.com/hugonl31/Vectrex_EMU/catalog/catalog.json"
#else
static NSString *const VXG_HB[] = { @"Moon Lander", @"Nebula Commander", @"Thrust", @"Vectrexians",   /* (v2.0.1: Omega Chase, Patriots, Spike Hoppin' out - getter.py) */
	@"Telengard", @"Vectorblade", @"Neon Hawk (Demo)" };   /* (v2.0.3: Web Warp and Star Ship out - Europe's names for Web Wars, Star Trek) */
#define VXG_HB_MIN 3
#endif
#define VXG_NGCE ((int) (sizeof VXG_GCE / sizeof VXG_GCE[0]))
#define VXG_NHB ((int) (sizeof VXG_HB / sizeof VXG_HB[0]))
static NSString *const VXG_SUMLIST[] = { @"a81c9e4ca6c68e42", @"3D Crazy Coaster", @"e3b8594d71d33cc9", @"3D Mine Storm", @"8988075388910d62", @"3D Narrow Escape",
	@"eb76f860130f8cc8", @"Armor Attack", @"6efd76b38d603797", @"Bedlam", @"e4badd494ed54872", @"Berzerk", @"07952df0120da8f4", @"Blitz! Action Football", @"dbb0b378aacc2a18", @"Dark Tower (Proto)", @"d941cd07272ea246", @"Pole Position", @"21707811e544edae", @"Star Trek - The Motion Picture", @"6e27b509020260e3", @"Berzerk", @"d4fd15ceed0d4eff", @"Blitz! Action Football",
	@"67f8513958c04e93", @"Clean Sweep", @"56a7f277bf09f944", @"Cosmic Chasm", @"fbfd58464d42986d", @"Dark Tower (Proto)", @"bc27411caba93e4d", @"Fortress of Narzod",
	@"0406c13952fb0bd6", @"Heads-Up Action Soccer", @"a246f1d94a5b062b", @"HyperChase Auto Race", @"4318d453257b3599", @"Lunar Lander (Proto)",
	@"05f56e708f752ca8", @"Mail Plane (Proto)", @"5f756a350f7c163f", @"Mine Storm", @"39dbec9632885095", @"Mine Storm II", @"b456780dfbb2a5ec", @"Mine Storm III (Proto)",
	@"bc244985be4108c1", @"Moon Lander", @"765af69f6a231590", @"Mr. Boston Clean Sweep", @"d30fade000f73db3", @"Nebula Commander", @"42427dc02a6a25c0", @"Neon Hawk (Demo)",
	@"c390f580f841b270", @"Omega Chase", @"228dc86174f12aca", @"Patriots", @"4de711490c7edfe1", @"Pitcher's Duel (Proto)", @"a501ef26d670d50b", @"Polar Rescue",
	@"b0c0b12cbea918d8", @"Pole Position", @"22f7a490f6f7aaa3", @"Rip Off", @"526b347bc02a47c8", @"Rocket Sledge (Proto)", @"38e38b5c60466146", @"Scramble",
	@"b76f14c824344c02", @"Solar Quest", @"70c26d3974219ef4", @"Space Wars", @"9a2f8d06286c4315", @"Spike", @"775d6e5fd438246a", @"Spike Hoppin'",
	@"2e8285061530ccad", @"Spinball", @"5444ef96ef9fd758", @"Star Castle", @"d182eac5a54ffc64", @"Star Ship", @"3a2ee61316fb316d", @"Star Trek - The Motion Picture",
	@"86c6e6039ecdf971", @"StarHawk", @"ffc1e68c7b7fc721", @"Telengard", @"a29a9974706b5cff", @"Telengard", @"451ba51be3f94b3a", @"Thrust",
	@"4f461b0b51c82433", @"Tour De France (Proto)", @"95d4704dd59fe584", @"Vectorblade", @"9b40748fb9e395f7", @"Vectrexians", @"8e984cbb6c85d9bc", @"Web Warp",
	@"922621cf8e0fa4d8", @"Web Wars", @"1db76a96327738be", @"ZZAP (Proto)" };
static NSDictionary<NSString *, NSString *> *vxg_known, *vxg_hbknown, *vxg_sums;
static NSArray<NSString *> *vxg_gce, *vxg_hb;
static NSObject *vxg_lock;
static NSString *vxg_rep (NSString *s, NSString *pat, NSString *with, BOOL ci)
{
	NSRegularExpression *r = [NSRegularExpression regularExpressionWithPattern:pat options:ci ? NSRegularExpressionCaseInsensitive : 0 error:nil];
	return r ? [r stringByReplacingMatchesInString:s options:0 range:NSMakeRange (0, s.length) withTemplate:with] : s;
}
static BOOL vxg_has (NSString *s, NSString *pat, BOOL ci)
{
	NSRegularExpression *r = [NSRegularExpression regularExpressionWithPattern:pat options:ci ? NSRegularExpressionCaseInsensitive : 0 error:nil];
	return r && [r firstMatchInString:s options:0 range:NSMakeRange (0, s.length)] != nil;
}
static NSString *vxg_key (NSString *s)
{
	NSString *l = s.lowercaseString; NSMutableString *o = [NSMutableString string];
	for (NSUInteger i = 0; i < l.length; i++) { unichar c = [l characterAtIndex:i]; if ((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9')) [o appendFormat:@"%C", c]; }
	return o;
}
static NSArray<NSDictionary *> *vxg_extra;   /* (the catalog's files - none in a build without one) */
static void vxg_sethb (NSArray *allow)   /* (the homebrew games this build offers - allow nil: all it knows - and the names they go by) */
{
	NSMutableArray *a = [NSMutableArray array];
	for (int i = 0; i < VXG_NHB; i++) if (!allow || [allow containsObject:VXG_HB[i]]) [a addObject:VXG_HB[i]];
	NSMutableDictionary *h = [NSMutableDictionary dictionary];
	for (NSString *n in a) h[vxg_key (vxg_rep (n, @"\\s*\\(Demo\\)", @"", NO))] = n;
	h[@"neonhawkdemo"] = @"Neon Hawk (Demo)"; h[@"telengard256kflash"] = @"Telengard"; h[@"vectrexthrust"] = @"Thrust";
	for (NSString *key in h.allKeys) if (![a containsObject:h[key]]) [h removeObjectForKey:key];   /* (only the games offered) */
	vxg_hb = a; vxg_hbknown = h;
}
#ifdef VX_APPSTORE
static NSDictionary *vxg_catalog_parse (NSData *d)   /* (the catalog, checked: its homebrew names and its files; nil - not one) */
{
	NSDictionary *j = d ? [NSJSONSerialization JSONObjectWithData:d options:0 error:nil] : nil; if (![j isKindOfClass:NSDictionary.class]) return nil;
	NSMutableArray *hb = [NSMutableArray array], *files = [NSMutableArray array];
	if ([j[@"homebrew"] isKindOfClass:NSArray.class]) for (id n in j[@"homebrew"]) if ([n isKindOfClass:NSString.class]) [hb addObject:n];
	if ([j[@"files"] isKindOfClass:NSArray.class]) for (NSDictionary *f in j[@"files"]) {
		if (![f isKindOfClass:NSDictionary.class]) continue;
		NSString *u = f[@"url"], *h = f[@"sha256"], *p = f[@"path"];
		if (![u isKindOfClass:NSString.class] || ![h isKindOfClass:NSString.class] || ![p isKindOfClass:NSString.class]) continue;
		if (![u hasPrefix:@"https://"] || h.length != 64 || [p hasPrefix:@"/"] || [p containsString:@"\\"] || [p.pathComponents containsObject:@".."]) continue;
		if (![p hasPrefix:@"roms/"] && ![p hasPrefix:@"system/vectrex_emu/overlays/"] && ![p hasPrefix:@"system/vectrex_emu/uvmc2/"]) continue;   /* (only where games and overlays go) */
		[files addObject:@{ @"url": u, @"sha256": h.lowercaseString, @"path": p, @"title": [f[@"title"] isKindOfClass:NSString.class] ? f[@"title"] : p.lastPathComponent }]; }
	return @{ @"homebrew": hb, @"files": files };
}
static void vxg_catalog_apply (NSDictionary *c) { vxg_sethb (c[@"homebrew"]); vxg_extra = c[@"files"]; }
#endif
static void vxg_init (void)
{
	static dispatch_once_t once; dispatch_once (&once, ^{
		vxg_lock = [NSObject new];
		vxg_gce = [NSArray arrayWithObjects:VXG_GCE count:VXG_NGCE];
		NSMutableDictionary *k = [NSMutableDictionary dictionary], *h = [NSMutableDictionary dictionary], *s = [NSMutableDictionary dictionary];
		for (NSString *n in vxg_gce) k[vxg_key (vxg_rep (n, @"\\s*\\(Proto\\)", @"", NO))] = n;
		k[@"zzapscrollingspacegame"] = @"ZZAP (Proto)"; k[@"minestorm3"] = @"Mine Storm III (Proto)"; k[@"hyperchase"] = @"HyperChase Auto Race";
		k[@"blitz"] = @"Blitz! Action Football"; k[@"blitzfootball"] = @"Blitz! Action Football"; k[@"headsup"] = @"Heads-Up Action Soccer";
		k[@"headsupsoccer"] = @"Heads-Up Action Soccer"; k[@"startrek"] = @"Star Trek - The Motion Picture";
		const int n = (int) (sizeof VXG_SUMLIST / sizeof VXG_SUMLIST[0]); for (int i = 0; i + 1 < n; i += 2) s[VXG_SUMLIST[i]] = VXG_SUMLIST[i + 1];
		vxg_known = k; vxg_sums = s; (void) h;
#ifdef VX_APPSTORE
		vxg_sethb ([NSArray arrayWithObjects:VXG_HB_START count:(sizeof VXG_HB_START / sizeof VXG_HB_START[0])]);
		NSDictionary *c = vxg_catalog_parse ([NSUserDefaults.standardUserDefaults dataForKey:@"vxg.catalog"]); if (c) vxg_catalog_apply (c);   /* (the last one read) */
#else
		vxg_sethb (nil);
#endif
		});
}
static BOOL vxg_bad (NSString *low) { return vxg_has (low, @"\\[(b|h|a|f|o|t|p)\\d*\\]", NO); }
static NSString *vxg_hbname (NSString *stem)
{
	if (vxg_bad (stem.lowercaseString)) return nil;
	NSString *t = vxg_rep (stem, @"^zzz-unk-", @"", YES); t = vxg_rep (t, @"\\s*[\\(\\[][^\\)\\]]*[\\)\\]]", @"", NO); t = vxg_rep (t, @"\\s+by\\s+.*$", @"", YES);
	t = [t stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceCharacterSet]; t = vxg_rep (t, @"\\s+v?\\d+(\\.\\d+)+$", @"", NO);
	return vxg_hbknown[vxg_key (t)];
}
static NSString *vxg_gamename (NSString *stem)
{
	NSString *low = stem.lowercaseString;
	if (vxg_bad (low) || [low containsString:@"(pd)"]) return nil;
	if ([low containsString:@"boston"]) return @"Mr. Boston Clean Sweep";
	NSString *title = [vxg_rep (stem, @"\\s*[\\(\\[][^\\)\\]]*[\\)\\]]", @"", NO) stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceCharacterSet];
	NSString *k = vxg_known[vxg_key (title)]; if (k) return k;
	return title.length ? ([low containsString:@"proto"] ? [title stringByAppendingString:@" (Proto)"] : title) : nil;
}
static NSString *vxg_hex (const unsigned char *d, int n) { NSMutableString *s = [NSMutableString stringWithCapacity:(NSUInteger) n * 2]; for (int i = 0; i < n; i++) [s appendFormat:@"%02x", d[i]]; return s; }
static NSString *vxg_sha1 (const void *b, size_t n) { unsigned char h[CC_SHA1_DIGEST_LENGTH]; static const char z = 0; CC_SHA1 (b ? b : &z, (CC_LONG) n, h); return vxg_hex (h, CC_SHA1_DIGEST_LENGTH); }
static size_t vxg_trimmed (NSData *d) { const unsigned char *p = d.bytes; size_t n = d.length; while (n > 0 && p[n - 1] == 0xff) n--; while (n > 0 && p[n - 1] == 0) n--; return n; }
static NSString *vxg_fp (NSData *d) { return [vxg_sha1 (d.bytes, vxg_trimmed (d)) substringToIndex:16]; }   /* (a game's bytes without the padding at the end) */
static BOOL vxg_romext (NSString *n) { NSString *e = n.pathExtension.lowercaseString; return [@[ @"bin", @"vec", @"gam", @"rom" ] containsObject:e]; }
static NSString *vxg_stem (NSString *n) { return n.lastPathComponent.stringByDeletingPathExtension; }
static NSString *vxg_file_sha256 (NSString *path)
{
	FILE *f = fopen (path.fileSystemRepresentation, "rb"); if (!f) return @"";
	CC_SHA256_CTX c; CC_SHA256_Init (&c); unsigned char b[1 << 16]; size_t n; while ((n = fread (b, 1, sizeof b, f)) > 0) CC_SHA256_Update (&c, b, (CC_LONG) n); fclose (f);
	unsigned char h[CC_SHA256_DIGEST_LENGTH]; CC_SHA256_Final (h, &c); return vxg_hex (h, CC_SHA256_DIGEST_LENGTH);
}
static long long vxg_size (NSString *p) { return [[NSFileManager.defaultManager attributesOfItemAtPath:p error:nil][NSFileSize] longLongValue]; }
static BOOL vxg_iszip (NSData *d) { const unsigned char *p = d.bytes; return d.length > 4 && p[0] == 'P' && p[1] == 'K'; }

/* ------------------------------------------------------------ a zip read (its directory; stored or deflated entries) */
static unsigned vxz16 (const unsigned char *p) { return p[0] | (p[1] << 8); }
static size_t vxz32 (const unsigned char *p) { return (size_t) p[0] | ((size_t) p[1] << 8) | ((size_t) p[2] << 16) | ((size_t) p[3] << 24); }
typedef void (^vxz_cb) (NSString *name, NSData *(^read) (void), BOOL *stop);
static BOOL vxz_each (NSData *z, vxz_cb cb)
{
	const unsigned char *p = z.bytes; const size_t n = z.length; if (n < 22 || p[0] != 'P' || p[1] != 'K') return NO;
	long e = -1; for (long i = (long) n - 22; i >= 0 && i >= (long) n - 65557; i--) if (p[i] == 'P' && p[i + 1] == 'K' && p[i + 2] == 5 && p[i + 3] == 6) { e = i; break; }
	if (e < 0) return NO;
	const unsigned cnt = vxz16 (p + e + 10); size_t cd = vxz32 (p + e + 16); BOOL stop = NO;
	for (unsigned k = 0; k < cnt && !stop; k++) {
		if (cd + 46 > n || vxz32 (p + cd) != 0x02014b50) return NO;
		const unsigned meth = vxz16 (p + cd + 10), nl = vxz16 (p + cd + 28), xl = vxz16 (p + cd + 30), cl = vxz16 (p + cd + 32);
		const size_t csz = vxz32 (p + cd + 20), usz = vxz32 (p + cd + 24), lo = vxz32 (p + cd + 42);
		if (cd + 46 + nl > n) return NO;
		NSString *name = [[NSString alloc] initWithBytes:p + cd + 46 length:nl encoding:NSUTF8StringEncoding] ?: [[NSString alloc] initWithBytes:p + cd + 46 length:nl encoding:NSISOLatin1StringEncoding];
		cd += 46 + nl + xl + cl;
		name = [name stringByReplacingOccurrencesOfString:@"\\" withString:@"/"];
		if (!name.length || [name hasSuffix:@"/"]) continue;
		NSData *(^read) (void) = ^NSData * {
			if (lo + 30 > n || vxz32 (p + lo) != 0x04034b50) return nil;
			const size_t ds = lo + 30 + vxz16 (p + lo + 26) + vxz16 (p + lo + 28); if (ds + csz > n) return nil;
			if (meth == 0) return [NSData dataWithBytes:p + ds length:csz];
			if (meth != 8 || usz > (256u << 20)) return nil;
			NSMutableData *o = [NSMutableData dataWithLength:usz ? usz : 1]; z_stream s; memset (&s, 0, sizeof s);
			if (inflateInit2 (&s, -MAX_WBITS) != Z_OK) return nil;
			s.next_in = (Bytef *) (p + ds); s.avail_in = (uInt) csz; s.next_out = o.mutableBytes; s.avail_out = (uInt) (usz ? usz : 1);
			const int r = inflate (&s, Z_FINISH); inflateEnd (&s); o.length = usz; return r == Z_STREAM_END ? o : nil; };
		cb (name, read, &stop); }
	return YES;
}
static NSData *vxg_map (NSString *path) { return [NSData dataWithContentsOfFile:path options:NSDataReadingMappedIfSafe error:nil]; }

/* ------------------------------------------------------------ what is there */
static NSString *vxg_roms (void) { return [vxa_docs () stringByAppendingPathComponent:@"roms"]; }
static NSString *vxg_sys (void) { return [vxa_docs () stringByAppendingPathComponent:@"system"]; }
static NSString *vxg_px (void) { return [vxg_sys () stringByAppendingPathComponent:@"vectrex_emu/pitrex"]; }
static NSString *vxg_speech (void) { return [vxg_sys () stringByAppendingPathComponent:@"vectrex_emu/al2.bin"]; }
static NSArray<NSString *> *vxg_romfiles (void)
{
	NSMutableArray *o = [NSMutableArray array]; NSString *r = vxg_roms ();
	NSDirectoryEnumerator *en = [NSFileManager.defaultManager enumeratorAtPath:r];
	for (NSString *rel in en) { if (en.level > 5) { [en skipDescendants]; continue; }
		if (!vxg_romext (rel)) continue; NSString *p = [r stringByAppendingPathComponent:rel];
		long long sz = vxg_size (p); if (sz > 0 && sz <= (1 << 20)) [o addObject:p]; }
	return o;
}
static NSSet<NSString *> *vxg_present (void)
{
	vxg_init (); NSMutableSet *have = [NSMutableSet set];
	for (NSString *f in vxg_romfiles ()) { NSString *s = vxg_stem (f);
		for (NSString *n in @[ s, vxg_gamename (s) ?: @"", vxg_hbname (s) ?: @"" ]) if (n.length && ([vxg_gce containsObject:n] || [vxg_hb containsObject:n])) [have addObject:n];
		NSData *d = [NSData dataWithContentsOfFile:f]; NSString *g = d ? vxg_sums[vxg_fp (d)] : nil; if (g) [have addObject:g]; }
	return have;
}
static int vxg_count (NSSet *have, NSArray *of) { int n = 0; for (NSString *s in of) if ([have containsObject:s]) n++; return n; }
static NSString *vxg_state (int k, NSSet *have)
{
	NSFileManager *fm = NSFileManager.defaultManager;
	switch (k) {
	case 0: return [NSString stringWithFormat:@"%d of the %d original games", vxg_count (have, vxg_gce), VXG_NGCE];
	case 1: { NSString *x = @""; int xn = 0; for (NSDictionary *f in vxg_extra) if ([fm fileExistsAtPath:[vxa_docs () stringByAppendingPathComponent:f[@"path"]]]) xn++;
		if (vxg_extra.count) x = [NSString stringWithFormat:@", %d of %d extras", xn, (int) vxg_extra.count];
		return [NSString stringWithFormat:@"%d of %d free homebrew games%@", vxg_count (have, vxg_hb), (int) vxg_hb.count, x]; }
	case 2: return [fm fileExistsAtPath:[vxg_px () stringByAppendingPathComponent:@"pitrex.img"]] ? @"found" : @"not there";
	case 5: return [fm fileExistsAtPath:[vxg_roms () stringByAppendingPathComponent:@"VecDoom.um2"]] && [fm fileExistsAtPath:[vxg_roms () stringByAppendingPathComponent:@"Tests/Photo Test.bin"]]
	               && [fm fileExistsAtPath:[vxg_roms () stringByAppendingPathComponent:@"Vector Tank (UVMC2).um2"]] && [fm fileExistsAtPath:[vxg_roms () stringByAppendingPathComponent:@"Tests/3D Imager Test.bin"]] ? @"found" : @"not there";   /* (the test carts too; Nigel Harrison's UVMC2 ports: 2026-11-27) */
	case 4: { NSUInteger n = [fm contentsOfDirectoryAtPath:[vxg_sys () stringByAppendingPathComponent:@"vectrex_emu/thumbs/labels"] error:nil].count;
		return n >= 250 ? [NSString stringWithFormat:@"found (%lu labels)", (unsigned long) n] : n > 0 ? [NSString stringWithFormat:@"%lu labels", (unsigned long) n] : @"the 112 that come with the app"; }
	default: return [fm fileExistsAtPath:vxg_speech ()] || [fm fileExistsAtPath:[vxg_sys () stringByAppendingPathComponent:@"vectrex_emu/sp0256-al2.bin"]] ? @"found" : @"not there"; }
}
static BOOL vxg_complete (int k, NSSet *have)
{
	if (k == 1) { for (NSDictionary *f in vxg_extra) if (![NSFileManager.defaultManager fileExistsAtPath:[vxa_docs () stringByAppendingPathComponent:f[@"path"]]]) return NO;
		return vxg_count (have, vxg_hb) >= (int) vxg_hb.count; }
	return k == 0 ? vxg_count (have, vxg_gce) >= VXG_NGCE : [vxg_state (k, have) hasPrefix:@"found"];
}

/* ------------------------------------------------------------ the sources: each a chain of addresses */
#define VXG_DRIVE @"https://drive.usercontent.google.com/download?export=download&confirm=t&id="
static NSString *const VXG_DRIVE_GAMES = VXG_DRIVE @"1dcRdUxgMg2yX0ux-izPzcttY0SislQgF", *const VXG_DRIVE_SPEECH = VXG_DRIVE @"1L_fWaxPa4KLWnE7-RNCDqmI1clzSXxPP",
	*const VXG_DRIVE_PITREX = VXG_DRIVE @"17XNGNgabHEQ0eNc7zzuPhTPxmZ7G4Rri", *const VXG_DRIVE_HOMEBREW = VXG_DRIVE @"1N2lCNS8VSlBQeCqKp40nYoQVegHyhub7";
static NSString *const VXG_DRIVE_PITREX_NAME = @"PiTrex_sd_Jul29_25";   /* (the version the project's copy of the PiTrex's SD card is) */
#define VXG_MIRROR @"https://archive.org/download/vectrex-emu-extras/"
static NSString *const VXG_MIRROR_GAMES = VXG_MIRROR @"GCE_Vectrex_games.zip", *const VXG_MIRROR_HOMEBREW = VXG_MIRROR @"Vectrex_homebrew_free.zip",
	*const VXG_MIRROR_PITREX = VXG_MIRROR @"PiTrex_sd_Jul29_25.zip", *const VXG_MIRROR_SPEECH = VXG_MIRROR @"al2.bin";
/* (the full artwork set - the project's own remade box art and labels, 280 games, Simon Quincey's title artwork and
 *  pictures with his permission: from the project's GitHub release, the fastest source for a big file) */
static NSString *const VXG_ART = @"https://github.com/hugonl31/Vectrex_EMU/releases/download/artwork-1/Vectrex_EMU-artwork-full.zip";
static NSString *const VXG_SPEECH_SHA = @"6a4c0cd4aa9ae472ce28109b650680c76f76a53e6d6fd63af6b9bfde801a9e48";
static NSArray *vxg_pinned (NSString *u)
{
	static NSDictionary *pin; static dispatch_once_t once; dispatch_once (&once, ^{
		NSArray *g = @[ @169168LL, @"deaa7cf0ca07c5a57b9dd65f57089dc87a17de946f8d1c5246e992db8fa9d92d" ], *h = @[ @148368LL, @"c2b7987d991b8599f1563606897ccd6ba2124b0cab64372ace026546aa37aed8" ],
			*s = @[ @2048LL, VXG_SPEECH_SHA ], *p = @[ @188168647LL, @"237b4f61b267c15a1d1d3c16e761f4e63d31da11b24a1d25bec1e35b4a8d81ab" ];
		pin = @{ VXG_DRIVE_GAMES: g, VXG_MIRROR_GAMES: g, VXG_DRIVE_HOMEBREW: h, VXG_MIRROR_HOMEBREW: h, VXG_DRIVE_SPEECH: s, VXG_MIRROR_SPEECH: s,
			VXG_DRIVE_PITREX: p, VXG_MIRROR_PITREX: p, VXG_ART: @[ @96438203LL, @"375fb111813e7a11e69a96a5b9baa11d9f42baf521b2dc5067d833fc2448defe" ] }; });
	return pin[u];
}
static NSString *vxg_enc (NSString *s)   /* (as Java's URLEncoder with "%20": only letters, digits and -._~ left as they are) */
{
	static NSCharacterSet *ok; static dispatch_once_t once;
	dispatch_once (&once, ^{ NSMutableCharacterSet *c = [NSMutableCharacterSet characterSetWithCharactersInString:@"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._~"]; ok = c; });
	return [s stringByAddingPercentEncodingWithAllowedCharacters:ok] ?: s;
}
static NSString *vxg_dec (NSString *s) { return [s stringByRemovingPercentEncoding] ?: s; }   /* (a file's name in its address: as the file is called) */
/* a page's text (on the getter's own thread: waits) */
static NSString *vxg_text (NSString *url, double timeout)
{
	NSURL *u = [NSURL URLWithString:url]; if (!u) return nil;
	NSMutableURLRequest *rq = [NSMutableURLRequest requestWithURL:u]; [rq setValue:@"Vectrex_EMU" forHTTPHeaderField:@"User-Agent"]; rq.timeoutInterval = timeout;
	__block NSData *got = nil; dispatch_semaphore_t sem = dispatch_semaphore_create (0);
	[[NSURLSession.sharedSession dataTaskWithRequest:rq completionHandler:^(NSData *d, NSURLResponse *r, NSError *e) {
		if (!e && [r isKindOfClass:NSHTTPURLResponse.class] && ((NSHTTPURLResponse *) r).statusCode == 200) got = d; dispatch_semaphore_signal (sem); }] resume];
	dispatch_semaphore_wait (sem, DISPATCH_TIME_FOREVER);
	return got ? ([[NSString alloc] initWithData:got encoding:NSUTF8StringEncoding] ?: [[NSString alloc] initWithData:got encoding:NSISOLatin1StringEncoding]) : nil;
}
/* a file fetched to a path, its progress told every quarter second */
static BOOL vxg_fetch (NSString *url, NSString *to, void (^prog) (long long done, long long total), NSString **err)
{
	NSURL *u = [NSURL URLWithString:url]; if (!u) { if (err) *err = @"bad address"; return NO; }
	NSMutableURLRequest *rq = [NSMutableURLRequest requestWithURL:u]; [rq setValue:@"Vectrex_EMU" forHTTPHeaderField:@"User-Agent"]; rq.timeoutInterval = 90;
	__block NSString *bad = nil; dispatch_semaphore_t sem = dispatch_semaphore_create (0);
	NSURLSessionDownloadTask *t = [NSURLSession.sharedSession downloadTaskWithRequest:rq completionHandler:^(NSURL *loc, NSURLResponse *r, NSError *e) {
		const NSInteger code = [r isKindOfClass:NSHTTPURLResponse.class] ? ((NSHTTPURLResponse *) r).statusCode : 0;
		if (e) bad = e.localizedDescription; else if (code != 200) bad = [NSString stringWithFormat:@"HTTP %ld", (long) code];
		else { NSError *me = nil; [NSFileManager.defaultManager removeItemAtPath:to error:nil];
			if (![NSFileManager.defaultManager moveItemAtURL:loc toURL:[NSURL fileURLWithPath:to] error:&me]) bad = me.localizedDescription ?: @"not saved"; }
		dispatch_semaphore_signal (sem); }];
	[t resume];
	while (dispatch_semaphore_wait (sem, dispatch_time (DISPATCH_TIME_NOW, (int64_t) (250 * NSEC_PER_MSEC)))) if (prog) prog (t.countOfBytesReceived, t.countOfBytesExpectedToReceive);
	if (prog) prog (t.countOfBytesReceived, t.countOfBytesExpectedToReceive);
	if (bad && err) *err = bad;
	return bad == nil;
}
static NSArray<NSString *> *vxg_iasearch (NSString *q)
{
	NSMutableArray *o = [NSMutableArray array];
	NSString *t = vxg_text ([NSString stringWithFormat:@"https://archive.org/advancedsearch.php?q=%@&fl%%5B%%5D=identifier&sort%%5B%%5D=addeddate%%20desc&rows=5&output=json", vxg_enc (q)], 30);
	NSDictionary *j = t ? [NSJSONSerialization JSONObjectWithData:[t dataUsingEncoding:NSUTF8StringEncoding] options:0 error:nil] : nil;
	if ([j isKindOfClass:NSDictionary.class]) for (NSDictionary *d in j[@"response"][@"docs"]) if ([d isKindOfClass:NSDictionary.class] && d[@"identifier"]) [o addObject:d[@"identifier"]];
	return o;
}
static NSString *vxg_iazip (NSString *ident, NSString *pick)
{
	NSString *t = vxg_text ([@"https://archive.org/metadata/" stringByAppendingString:ident], 30);
	NSDictionary *j = t ? [NSJSONSerialization JSONObjectWithData:[t dataUsingEncoding:NSUTF8StringEncoding] options:0 error:nil] : nil;
	if (![j isKindOfClass:NSDictionary.class]) return nil;
	NSString *best = nil; long long bs = -1;
	for (NSDictionary *x in j[@"files"]) { if (![x isKindOfClass:NSDictionary.class]) continue; NSString *n = x[@"name"], *l = n.lowercaseString;
		if (![l hasSuffix:@".zip"] || ![x[@"source"] isEqual:@"original"] || vxg_has (l, @"(extra|patch)", NO)) continue;
		if (pick && ![l containsString:pick]) continue;
		long long sz = [x[@"size"] longLongValue]; if (sz > bs) { bs = sz; best = n; } }
	return best ? [NSString stringWithFormat:@"https://archive.org/download/%@/%@", ident, vxg_enc (best)] : nil;
}
static NSArray<NSString *> *vxg_wayback (NSString *prefix, NSString *pattern)
{
	NSMutableArray *hits = [NSMutableArray array];
	NSString *t = vxg_text ([NSString stringWithFormat:@"https://web.archive.org/cdx/search/cdx?url=%@&matchType=prefix&fl=original,timestamp,length&filter=statuscode:200", vxg_enc (prefix)], 60);
	for (NSString *ln in [t componentsSeparatedByString:@"\n"]) { NSArray *p = [[ln stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceCharacterSet] componentsSeparatedByString:@" "];
		if (p.count == 3 && vxg_has (p[0], pattern, YES) && [p[2] longLongValue] > 1000) [hits addObject:@[ p[1], p[0] ]]; }
	[hits sortUsingComparator:^NSComparisonResult (NSArray *a, NSArray *b) { return [(NSString *) b[0] compare:(NSString *) a[0]]; }];
	NSMutableArray *o = [NSMutableArray array]; for (NSArray *h in hits) [o addObject:[NSString stringWithFormat:@"https://web.archive.org/web/%@id_/%@", h[0], h[1]]];
	return o;
}
typedef NSArray<NSString *> *(^vxg_step) (void);
static vxg_step vxg_one (NSString *u) { return ^NSArray * { return @[ u ]; }; }
static NSArray *vxg_nn (NSArray *a) { NSMutableArray *o = [NSMutableArray array]; for (id x in a) if ([x isKindOfClass:NSString.class]) [o addObject:x]; return o; }
static NSArray<vxg_step> *vxg_chain (int k)
{
	NSString *mi = @"https://raw.githubusercontent.com/Videodr0me/Vectrex_MiSTer/master/games/";
	switch (k) {
	case 0: return @[ vxg_one (VXG_DRIVE_GAMES), vxg_one (VXG_MIRROR_GAMES), ^NSArray * { return vxg_nn (@[ ((id) vxg_iazip (@"vectrex-champion-collection", @"collection") ?: (id) NSNull.null) ]); },
		^NSArray * { NSMutableArray *o = [NSMutableArray array]; for (NSString *i in vxg_iasearch (@"title:(vectrex champion collection)")) { NSString *z = vxg_iazip (i, @"collection"); if (z) [o addObject:z]; } return o; },
		vxg_one (@"https://archive.org/download/vectrex-champion-collection/Vectrex%20Champion%20Collection.zip"),
		^NSArray * { return vxg_nn (@[ ((id) vxg_iazip (@"gce-vectrex-games-complete", nil) ?: (id) NSNull.null), ((id) vxg_iazip (@"GCE_Vectrex_TOSEC_2012_04_23", nil) ?: (id) NSNull.null), ((id) vxg_iazip (@"vectrex_202604", nil) ?: (id) NSNull.null) ]); } ];
	case 1: return @[ vxg_one (VXG_DRIVE_HOMEBREW), vxg_one ([mi stringByAppendingString:@"Vectorblade/Vectorblade%20(v1.13).bin"]), vxg_one ([mi stringByAppendingString:@"NeonHawk/Neon%20Hawk%20Demo%20(v1.0).bin"]),
		vxg_one (@"https://raw.githubusercontent.com/malbanGit/Telengard/master/Telengard_256kFlash.bin"), vxg_one (VXG_MIRROR_HOMEBREW),
		^NSArray * { return vxg_nn (@[ ((id) vxg_iazip (@"gce-vectrex-games-complete", nil) ?: (id) NSNull.null), ((id) vxg_iazip (@"GCE_Vectrex_TOSEC_2012_04_23", nil) ?: (id) NSNull.null) ]); },
		vxg_one ([mi stringByAppendingString:@"Telengard/Telengard%20(v1.03).bin"]) ];
	case 2: return @[ ^NSArray * { NSMutableArray *o = [NSMutableArray array]; NSString *page = vxg_text (@"http://vide.malban.de/pitrex/pitrex-baremetal-download", 30); if (!page) return o;
			/* (Malban's site is slow for 190 MB: when the newest file it offers is the version the project's own copy has,
			 *  that copy first - Google Drive, checked byte for byte; a newer version from his site) */
			NSRegularExpression *zn = [NSRegularExpression regularExpressionWithPattern:@"PiTrex_sd_\\w+\\.zip" options:NSRegularExpressionCaseInsensitive error:nil];
			NSMutableSet *names = [NSMutableSet set]; for (NSTextCheckingResult *m in [zn matchesInString:page options:0 range:NSMakeRange (0, page.length)]) [names addObject:[page substringWithRange:m.range].lowercaseString];
			if (names.count && [names isEqualToSet:[NSSet setWithObject:[VXG_DRIVE_PITREX_NAME.lowercaseString stringByAppendingString:@".zip"]]]) [o addObject:VXG_DRIVE_PITREX];
			NSRegularExpression *di = [NSRegularExpression regularExpressionWithPattern:@"download_id=(\\d+)" options:0 error:nil]; NSMutableSet *ids = [NSMutableSet set];
			for (NSTextCheckingResult *m in [di matchesInString:page options:0 range:NSMakeRange (0, page.length)]) {
				NSRange after = NSMakeRange (m.range.location, MIN (page.length - m.range.location, (NSUInteger) 1500));
				if ([zn firstMatchInString:page options:0 range:after]) [ids addObject:@([page substringWithRange:[m rangeAtIndex:1]].intValue)]; }
			for (NSNumber *i in [ids.allObjects sortedArrayUsingComparator:^NSComparisonResult (NSNumber *a, NSNumber *b) { return [b compare:a]; }])
				[o addObject:[NSString stringWithFormat:@"http://vide.malban.de/?sdm_process_download=1&download_id=%@", i]];
			return o; },
		vxg_one (@"http://vide.malban.de/?sdm_process_download=1&download_id=7074"), vxg_one (@"http://vectrex.malban.de/pitrex/PiTrex_sd_Jul29_25.zip"), vxg_one (VXG_MIRROR_PITREX),
		^NSArray * { return vxg_wayback (@"vectrex.malban.de/pitrex/", @"(pitrex_sd_|sd_drive_)[^/]*\\.zip$"); } ];
	case 4: return @[ vxg_one (VXG_ART) ];
	default: return @[ vxg_one (VXG_DRIVE_SPEECH), vxg_one (@"http://spatula-city.org/~im14u2c/sp0256-al2/al2.bin"), vxg_one (VXG_MIRROR_SPEECH),
		^NSArray * { return vxg_wayback (@"spatula-city.org/~im14u2c/sp0256-al2/al2.bin", @"al2\\.bin$"); } ]; }
}

/* ------------------------------------------------------------ checked */
/* the item's games (by their fingerprints) a zip has - zips in zips too */
static void vxg_found (NSData *zip, int k, NSMutableSet *out, int depth)
{
	NSArray *want = k == 0 ? vxg_gce : vxg_hb;
	vxz_each (zip, ^(NSString *n, NSData *(^read) (void), BOOL *stop) { (void) stop;
		if ([n.lowercaseString hasSuffix:@".zip"] && depth < 2) { NSData *d = read (); if (d) vxg_found (d, k, out, depth + 1); }
		else if (vxg_romext (n)) { NSData *d = read (); NSString *g = d ? vxg_sums[vxg_fp (d)] : nil; if (g && [want containsObject:g]) [out addObject:g]; } });
}
static BOOL vxg_is_pitrex (NSData *z)
{
	NSMutableSet *tops = [NSMutableSet set];
	if (!vxz_each (z, ^(NSString *n, NSData *(^read) (void), BOOL *stop) { (void) read; (void) stop;
			NSArray *parts = [n componentsSeparatedByString:@"/"]; if (parts.count <= 2) [tops addObject:[parts.lastObject lowercaseString]]; })) return NO;
	for (NSString *key in @[ @"pitrex.img", @"bootcode.bin", @"start.elf", @"config.txt" ]) if (![tops containsObject:key]) return NO;
	return YES;
}
/* a download is what it should be: the project's copy that very file, al2.bin its known bytes, a set enough of the
 * games, a homebrew file a known game, the PiTrex an SD card */
static BOOL vxg_check (int k, NSString *url, NSString *f)
{
	NSArray *pin = vxg_pinned (url); const long long sz = vxg_size (f);
	if (pin) return sz == [pin[0] longLongValue] && [vxg_file_sha256 (f) isEqualToString:pin[1]];
	if (k == 3) return sz == 2048 && [vxg_file_sha256 (f) isEqualToString:VXG_SPEECH_SHA];
	if (k == 2) { NSData *z = vxg_map (f); return z && vxg_iszip (z) && vxg_is_pitrex (z); }
	if (sz > (64LL << 20)) return NO;
	NSData *d = [NSData dataWithContentsOfFile:f]; if (!d) return NO;
	if (!vxg_iszip (d)) { if (k == 0) return NO; NSString *g = vxg_sums[vxg_fp (d)]; return g && [vxg_hb containsObject:g]; }
	NSMutableSet *got = [NSMutableSet set]; vxg_found (d, k, got, 0); return (int) got.count >= (k == 0 ? 20 : VXG_HB_MIN);
}

/* ------------------------------------------------------------ unpacked and named */
static NSMutableDictionary<NSString *, NSString *> *vxg_ownsums;   /* (what is there: its sums -> the name it is there under) */
static NSMutableSet *vxg_ownnames;
static void vxg_owned (void)
{
	vxg_ownsums = [NSMutableDictionary dictionary]; vxg_ownnames = [NSMutableSet set];
	for (NSString *f in vxg_romfiles ()) { NSString *s = vxg_stem (f); for (NSString *n in @[ s, vxg_gamename (s) ?: @"", vxg_hbname (s) ?: @"" ]) if (n.length) [vxg_ownnames addObject:n];
		NSData *d = [NSData dataWithContentsOfFile:f]; if (d) { vxg_ownsums[vxg_sha1 (d.bytes, d.length)] = s; vxg_ownsums[vxg_sha1 (d.bytes, vxg_trimmed (d))] = s; } }
}
static BOOL vxg_write (NSString *path, NSData *d)
{
	[NSFileManager.defaultManager createDirectoryAtPath:path.stringByDeletingLastPathComponent withIntermediateDirectories:YES attributes:nil error:nil];
	return [d writeToFile:path atomically:YES];
}
/* a game written only if the roms folder has it not yet (the same bytes under another name count): 1 if written */
static int vxg_writegame (NSString *name, NSData *d)
{
	NSString *out = [vxg_roms () stringByAppendingPathComponent:[name stringByAppendingString:@".bin"]]; if ([NSFileManager.defaultManager fileExistsAtPath:out]) return 0;
	NSString *a = vxg_sha1 (d.bytes, d.length), *b = vxg_sha1 (d.bytes, vxg_trimmed (d));
	if ([vxg_ownnames containsObject:name] || vxg_ownsums[a] || vxg_ownsums[b]) return 0;
	[vxg_ownnames addObject:name]; vxg_ownsums[a] = name; vxg_ownsums[b] = name;
	return vxg_write (out, d) ? 1 : 0;
}
/* one file of a download as ours: games and homebrew into roms (named), the speech ROM into the system folder */
static int vxg_place (int k, NSString *path, NSData *d)
{
	if (k == 3) { if (d.length != 2048 || [NSFileManager.defaultManager fileExistsAtPath:vxg_speech ()]) return 0; return vxg_write (vxg_speech (), d) ? 1 : 0; }
	if (!vxg_romext (path)) return 0; NSString *n = k == 0 ? vxg_gamename (vxg_stem (path)) : vxg_hbname (vxg_stem (path));
	return n ? vxg_writegame (n, d) : 0;
}
static int vxg_unpackbytes (int k, NSString *name, NSData *d, int depth)
{
	if (!vxg_iszip (d)) return vxg_place (k, name, d);
	__block int added = 0;
	vxz_each (d, ^(NSString *n, NSData *(^read) (void), BOOL *stop) { (void) stop; NSData *b = read (); if (!b) return;
		added += [n.lowercaseString hasSuffix:@".zip"] && depth < 2 ? vxg_unpackbytes (k, n, b, depth + 1) : vxg_place (k, n, b); });
	return added;
}
/* the PiTrex's SD card: every file into its folder (one folder round it all taken off), files there kept */
static int vxg_unpackpitrex (NSString *f)
{
	NSData *z = vxg_map (f); if (!z) return 0;
	NSMutableArray *names = [NSMutableArray array]; vxz_each (z, ^(NSString *n, NSData *(^read) (void), BOOL *stop) { (void) read; (void) stop; [names addObject:n]; });
	NSMutableSet *tops = [NSMutableSet set]; BOOL allIn = YES; for (NSString *n in names) { [tops addObject:[n componentsSeparatedByString:@"/"].firstObject]; if (![n containsString:@"/"]) allIn = NO; }
	NSString *strip = tops.count == 1 && allIn ? [tops.anyObject stringByAppendingString:@"/"] : @"";
	__block int added = 0; NSString *dir = vxg_px ();
	vxz_each (z, ^(NSString *n, NSData *(^read) (void), BOOL *stop) { (void) stop;
		if (strip.length && [n hasPrefix:strip]) n = [n substringFromIndex:strip.length];
		if (!n.length || [n containsString:@".."]) return; NSString *out = [dir stringByAppendingPathComponent:n];
		if ([NSFileManager.defaultManager fileExistsAtPath:out]) return;
		@autoreleasepool { NSData *b = read (); if (b && vxg_write (out, b)) added++; } });
	return added;
}
/* the artwork set: its system/vectrex_emu/thumbs/... into this app's system folder (where the library reads them); a
 * picture already there is kept - the player's own wins */
static int vxg_unpackart (NSString *f)
{
	NSData *z = vxg_map (f); if (!z) return 0; __block int added = 0;
	vxz_each (z, ^(NSString *n, NSData *(^read) (void), BOOL *stop) { (void) stop;
		if (![n hasPrefix:@"system/"] || [n containsString:@".."]) return;
		NSString *out = [vxg_sys () stringByAppendingPathComponent:[n substringFromIndex:7]]; if ([NSFileManager.defaultManager fileExistsAtPath:out]) return;
		@autoreleasepool { NSData *b = read (); if (b && vxg_write (out, b)) added++; } });
	return added;
}
/* an item through its chain: each address until one works (the games: until all of them are there); the files added */
static int vxg_getitem (int k, void (^prog) (long long, long long), void (^say) (NSString *), NSString **err)
{
	vxg_init ();
	if (k == 5) {   /* (the test extras: the project's server, the test token; a .tgz unpacked into the app's folder) */
#ifdef VX_LOG_TOKEN
		extern int vxa_untgz_ext (const char *tgz, const char *root, int *files);
		NSString *tmp = [NSTemporaryDirectory () stringByAppendingPathComponent:@"download5.tmp"]; __block NSString *bad = nil;
		NSMutableURLRequest *rq = [NSMutableURLRequest requestWithURL:[NSURL URLWithString:@"http://172.233.60.40:7746/iosextra/part/testx"]];
		[rq setValue:@VX_LOG_TOKEN forHTTPHeaderField:@"X-Vectrex-Token"]; rq.timeoutInterval = 60; dispatch_semaphore_t sem = dispatch_semaphore_create (0);
		NSURLSessionDownloadTask *t = [NSURLSession.sharedSession downloadTaskWithRequest:rq completionHandler:^(NSURL *loc, NSURLResponse *r, NSError *e) {
			const NSInteger code = [r isKindOfClass:NSHTTPURLResponse.class] ? ((NSHTTPURLResponse *) r).statusCode : 0;
			if (e) bad = e.localizedDescription; else if (code != 200) bad = [NSString stringWithFormat:@"HTTP %ld", (long) code];
			else { [NSFileManager.defaultManager removeItemAtPath:tmp error:nil]; if (![NSFileManager.defaultManager moveItemAtURL:loc toURL:[NSURL fileURLWithPath:tmp] error:nil]) bad = @"not saved"; }
			dispatch_semaphore_signal (sem); }];
		[t resume];
		while (dispatch_semaphore_wait (sem, dispatch_time (DISPATCH_TIME_NOW, (int64_t) (250 * NSEC_PER_MSEC)))) prog (t.countOfBytesReceived, t.countOfBytesExpectedToReceive);
		if (bad) { if (err) *err = bad; return -1; }
		int files = 0; const int r = vxa_untgz_ext (tmp.fileSystemRepresentation, vxa_docs ().fileSystemRepresentation, &files);
		[NSFileManager.defaultManager removeItemAtPath:tmp error:nil]; ulog ([NSString stringWithFormat:@"get: test extras - %d files (%d)", files, r]);
		if (r != 0) { if (err) *err = @"not unpacked"; return -1; }
		return files;
#else
		if (err) *err = @"not in this build"; return -1;
#endif
	}
	NSMutableSet *tried = [NSMutableSet set]; int added = 0; BOOL ok = NO;
	NSString *tmp = [NSTemporaryDirectory () stringByAppendingPathComponent:[NSString stringWithFormat:@"download%d.tmp", k]];   /* (each item its own: Download all runs them side by side) */
	@synchronized (vxg_lock) { vxg_owned (); }
	for (id sx in vxg_chain (k)) { vxg_step s = sx;
		NSArray *urls = s (); BOOL done = NO;
		for (NSString *u in urls) {
			if (![u isKindOfClass:NSString.class] || [tried containsObject:u]) continue; [tried addObject:u];
			say ([NSString stringWithFormat:@"trying %@...", [NSURL URLWithString:u].host ?: @"?"]);
			NSString *e = nil;
			if (!vxg_fetch (u, tmp, prog, &e)) { ulog ([NSString stringWithFormat:@"get: %@ - %@", u, e]); continue; }
			if (!vxg_check (k, u, tmp)) { ulog ([NSString stringWithFormat:@"get: %@ - not the file it should be", u]); [NSFileManager.defaultManager removeItemAtPath:tmp error:nil]; continue; }
			@synchronized (vxg_lock) {
				if (k == 4) added += vxg_unpackart (tmp); else if (k == 2) added += vxg_unpackpitrex (tmp);
				else { NSData *d = [NSData dataWithContentsOfFile:tmp]; if (d) added += vxg_unpackbytes (k, vxg_dec (u.lastPathComponent), d, 0); } }
			[NSFileManager.defaultManager removeItemAtPath:tmp error:nil];
			ok = YES; ulog ([NSString stringWithFormat:@"get: %@ - %d files", u, added]);
			if (k == 1 ? vxg_count (vxg_present (), vxg_hb) >= (int) vxg_hb.count : vxg_complete (k, vxg_present ())) { done = YES; break; } }
		if (done) break; }
#ifdef VX_APPSTORE
	if (k == 1) {   /* (the catalog's files not here yet: each fetched, kept only when its sha256 is the catalog's) */
		NSArray *xs = vxg_extra; int xok = 0, xbad = 0;
		for (NSDictionary *f in xs) { NSString *to = [vxa_docs () stringByAppendingPathComponent:f[@"path"]];
			if ([NSFileManager.defaultManager fileExistsAtPath:to]) continue;
			say ([NSString stringWithFormat:@"fetching %@...", f[@"title"]]); NSString *e = nil;
			NSString *xt = [NSTemporaryDirectory () stringByAppendingPathComponent:@"download1x.tmp"];
			if (!vxg_fetch (f[@"url"], xt, prog, &e) || ![vxg_file_sha256 (xt) isEqualToString:f[@"sha256"]]) {
				ulog ([NSString stringWithFormat:@"get: %@ - %@", f[@"url"], e ?: @"not the file it should be"]); [NSFileManager.defaultManager removeItemAtPath:xt error:nil]; xbad++; continue; }
			[NSFileManager.defaultManager createDirectoryAtPath:to.stringByDeletingLastPathComponent withIntermediateDirectories:YES attributes:nil error:nil];
			if ([NSFileManager.defaultManager moveItemAtPath:xt toPath:to error:nil]) { xok++; added++; } else xbad++; }
		if (xs.count && !xbad) ok = YES; }
#endif
	if (!ok && err) *err = @"none of its sources worked";
	return ok ? added : -1;
}

/* ------------------------------------------------------------ Add files...: the user's own, from Files */
/* (what became of the files picked, said when all are done: names - one is named in the message, more are counted) */
typedef enum { VXG_ADDED, VXG_REPLACED, VXG_SAME, VXG_NOTAGAME, VXG_UNREAD, VXG_UNSAVED, VXG_NRES } vxg_result;
static NSMutableArray<NSString *> *vxg_res[VXG_NRES]; static NSMutableSet<NSString *> *vxg_wrote;
static NSMutableArray<NSArray *> *vxg_ask;
static void vxg_res_start (void) { for (int i = 0; i < VXG_NRES; i++) vxg_res[i] = [NSMutableArray array]; vxg_wrote = [NSMutableSet set]; vxg_ask = [NSMutableArray array]; }
static NSString *vxg_res_text (int other)
{
	NSMutableArray *o = [NSMutableArray array]; const unsigned long n = vxg_res[VXG_ADDED].count;
	if (n) [o addObject:n == 1 ? [@"Added: " stringByAppendingString:vxg_res[VXG_ADDED][0]] : [NSString stringWithFormat:@"%lu games added", n]];
	if (other > 0) [o addObject:[NSString stringWithFormat:@"%d other %@ added", other, other == 1 ? @"file" : @"files"]];
	NSString *const few[] = { nil, @"Replaced", @"Already in the app", @"Not a Vectrex game", @"Could not be read", @"Could not be saved" };   /* (up to three by name) */
	NSString *const many[] = { nil, @"replaced", @"already in the app", @"not Vectrex games", @"could not be read", @"could not be saved" };
	for (int i = VXG_REPLACED; i < VXG_NRES; i++) { const unsigned long k = vxg_res[i].count;
		if (k) [o addObject:k <= 3 ? [NSString stringWithFormat:@"%@: %@", few[i], [vxg_res[i] componentsJoinedByString:@", "]] : [NSString stringWithFormat:@"%lu %@", k, many[i]]]; }
	return o.count ? [o componentsJoinedByString:@"\n"] : vxg_ask.count ? @"" : @"Nothing added";
}
NSString *vxg_lastadded;                             /* (the game added last, its path: the library opens at it) */
/* (vxg_ask, above: names taken by other contents, @[ file, bytes ] - the player asked: replace or keep both) */
enum { VXG_ASK, VXG_REPLACE, VXG_KEEP };
/* (a file's name in a folder as it is there, big or small letters alike - the phone tells them apart, people do not; else as given) */
static NSString *vxg_there (NSString *dir, NSString *file)
{
	NSString *p = [dir stringByAppendingPathComponent:file]; if ([NSFileManager.defaultManager fileExistsAtPath:p]) return p;
	for (NSString *n in [NSFileManager.defaultManager contentsOfDirectoryAtPath:dir error:nil]) if ([n caseInsensitiveCompare:file] == NSOrderedSame) return [dir stringByAppendingPathComponent:n];
	return p;
}
/* a file written into roms under its own name: the same bytes under that name - already there; other bytes - asked (how:
 * the answer), but a game that comes with the app always kept beside (an update of the app writes its own again). Two
 * files of one name in the same pick: both kept, the second with its folder's name (from) or a number */
static void vxg_put (NSString *file, NSData *d, int how, NSString *from)
{
	NSFileManager *fm = NSFileManager.defaultManager; NSString *dir = vxg_roms (), *out = vxg_there (dir, file), *stem = vxg_stem (file);
	BOOL was = [fm fileExistsAtPath:out]; NSData *old = was ? [NSData dataWithContentsOfFile:out] : nil;
	if (was && [old isEqualToData:d]) { [vxg_res[VXG_SAME] addObject:stem]; return; }
	const BOOL mine = [vxg_wrote containsObject:out.lowercaseString];
	if ([fm fileExistsAtPath:vxg_there ([NSBundle.mainBundle.resourcePath stringByAppendingPathComponent:@"Base/roms"], file)]) how = VXG_KEEP;
	if (was && !mine && how == VXG_ASK) { [vxg_ask addObject:@[ file, [NSData dataWithBytes:d.bytes length:d.length] ]]; return; }
	if (was && (mine || how == VXG_KEEP)) for (int k = from.length ? 1 : 2; was; k++) {
		stem = [NSString stringWithFormat:@"%@ (%@)", vxg_stem (file), k == 1 ? from : [@(k) stringValue]]; out = vxg_there (dir, [stem stringByAppendingPathExtension:file.pathExtension]); was = [fm fileExistsAtPath:out]; old = nil;
		if (was && [[NSData dataWithContentsOfFile:out] isEqualToData:d]) { [vxg_res[VXG_SAME] addObject:stem]; return; } }
	if (!vxg_write (out, d)) { ulog ([NSString stringWithFormat:@"add: %@ - not saved", file]); [vxg_res[VXG_UNSAVED] addObject:stem]; return; }
	if (old) {                                        /* (a flash save made before the core noted its build: the old one's - the core then sets it aside) */
		NSString *sv = [[[vxa_docs () stringByAppendingPathComponent:@"saves"] stringByAppendingPathComponent:out.lastPathComponent] stringByAppendingString:@".sav"], *sid = [sv stringByAppendingString:@".id"];
		if ([fm fileExistsAtPath:sv] && ![fm fileExistsAtPath:sid]) [[NSString stringWithFormat:@"%08lx\n", (unsigned long) crc32 (0, old.bytes, (uInt) old.length)] writeToFile:sid atomically:YES encoding:NSASCIIStringEncoding error:nil];
		[vxg_ownsums removeObjectForKey:vxg_sha1 (old.bytes, old.length)]; [vxg_ownsums removeObjectForKey:vxg_sha1 (old.bytes, vxg_trimmed (old))]; }   /* (gone: picked again it counts as new) */
	vxg_ownsums[vxg_sha1 (d.bytes, d.length)] = stem; vxg_lastadded = out;
	[vxg_wrote addObject:out.lowercaseString]; [vxg_res[was ? VXG_REPLACED : VXG_ADDED] addObject:stem];
}
/* (a Vectrex cartridge, by its contents: "g GCE" at its start - the BIOS runs nothing without it - or at the start of a bank) */
static BOOL vxg_isgame (NSData *d)
{
	const char *p = d.bytes; if (d.length > (1 << 20)) return NO;
	for (size_t o = 0; o + 5 <= d.length; o += 0x1000) if (!memcmp (p + o, "g GCE", 5)) return YES;
	return NO;
}
/* (the Vectrex's BIOS, 4 or 8 KB: its last two bytes, where the 6809 starts - $F000) */
static BOOL vxg_isbios (NSData *d) { const unsigned char *p = d.bytes; const size_t n = d.length; return (n == 4096 || n == 8192) && p[n - 2] == 0xf0 && p[n - 1] == 0; }
static BOOL vxg_special (NSString *n) { return [@[ @"um2", @"uvp", @"v4e" ] containsObject:n.pathExtension.lowercaseString]; }
/* a game file, or a zip of them, into roms - each with the name it came with (the owner, 2026-12-23: a developer's
 * versions of a game side by side; the library shows a known game's proper name). from: the folder or zip it was in */
static void vxg_importgames (NSString *name, NSData *d, int depth, NSString *from)
{
	NSString *l = name.lastPathComponent;
	if (!d.length) { [vxg_res[VXG_UNREAD] addObject:l]; return; }
	if ([l.pathExtension.lowercaseString isEqualToString:@"txt"]) { NSString *in = l.stringByDeletingPathExtension; if (vxg_special (in) || vxg_romext (in)) l = in; }   /* (game.bin.txt: sent through a chat) */
	NSString *e = l.pathExtension.lowercaseString;
	if (vxg_special (l)) { vxg_put (l, d, VXG_ASK, from); return; }   /* (as it is: a UVMC2 game, a UVMC2 game's package (a zip: not opened - the core installs it), a Vec4ever file) */
	if (vxg_iszip (d)) { __block int n = 0;
		const BOOL ok = vxz_each (d, ^(NSString *en, NSData *(^read) (void), BOOL *stop) { (void) stop;
			if ([en.lastPathComponent hasPrefix:@"."] || [en.lowercaseString hasPrefix:@"__macosx/"]) return;   /* (a Mac's zip: its hidden halves of the files) */
			if (!([en.pathExtension.lowercaseString isEqualToString:@"zip"] && depth < 2) && !vxg_romext (en) && !vxg_special (en)) return;
			n++; NSData *b = read (); NSString *dir = en.stringByDeletingLastPathComponent.lastPathComponent;
			if (b) vxg_importgames (en, b, depth + 1, dir.length ? dir : depth > 0 ? vxg_stem (l) : @""); else [vxg_res[VXG_UNREAD] addObject:en.lastPathComponent]; });
		if (!ok) [vxg_res[VXG_UNREAD] addObject:l]; else if (!n) [vxg_res[VXG_NOTAGAME] addObject:l];
		return; }
	if ([@[ @"7z", @"rar", @"gz", @"tar", @"xz", @"bz2" ] containsObject:e]) { [vxg_res[VXG_NOTAGAME] addObject:[l stringByAppendingString:@" (unpack it first)"]]; return; }
	if (vxg_isbios (d)) { [vxg_res[VXG_SAME] addObject:@"the BIOS"]; return; }
	if (!vxg_isgame (d)) { [vxg_res[VXG_NOTAGAME] addObject:l]; return; }
	NSString *there = vxg_ownsums[vxg_sha1 (d.bytes, d.length)]; if (there) { [vxg_res[VXG_SAME] addObject:vxg_sums[vxg_fp (d)] ?: there]; return; }
	NSString *f = vxg_rep (l, @"[\\\\:*?\"<>|]", @"_", NO); if (![@[ @"bin", @"vec", @"gam" ] containsObject:e]) f = [vxg_stem (f) stringByAppendingPathExtension:@"bin"];   /* (a game by its contents, whatever its ending: the library lists .bin) */
	vxg_put (f, d, VXG_ASK, from);
}
/* ------------------------------------------------------------ what game a file is */
/* (a title without what a developer puts after it: v1.2, _1.3b, beta 2, build 12, a date) */
static NSString *vxg_title (NSString *s)
{
	NSString *t = vxg_rep (s, @"\\s*[\\(\\[][^\\)\\]]*[\\)\\]]", @"", NO); for (int i = 0; i < 3; i++) t = vxg_rep (t, @"[\\s_\\-.]+(?:(?:v|ver|version|rev|build|beta|alpha|rc|r|b)[\\s_.\\-]*\\d+(?:[._]\\d+)*[a-z]?|\\d+(?:[._]\\d+)+[a-z]?|\\d{8}|\\d{6}|(?:beta|alpha|wip|old|final|fixed|fix)\\d*)$", @"", YES);
	return [[t stringByReplacingOccurrencesOfString:@"_" withString:@" "] stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceCharacterSet];
}
/* @[ its name when its contents are a known game's (else @""), the game for its artwork (known by its contents, else by its
 * title; else @"") ] - read once, again when it changes */
NSArray<NSString *> *vxg_ident (NSString *path)
{
	vxg_init (); static NSMutableDictionary<NSString *, NSArray *> *seen; static dispatch_once_t once; dispatch_once (&once, ^{ seen = [NSMutableDictionary dictionary]; });
	NSDictionary *at = [NSFileManager.defaultManager attributesOfItemAtPath:path error:nil]; const unsigned long long len = at.fileSize;
	NSString *key = [NSString stringWithFormat:@"%llu/%f", len, at.fileModificationDate.timeIntervalSince1970];
	@synchronized (seen) { NSArray *c = seen[path]; if (c && [c[0] isEqualToString:key]) return c[1]; }
	NSString *s = vxg_stem (path), *known = nil;
	if (vxg_romext (path) && len > 0 && len <= (1 << 20)) { NSData *d = [NSData dataWithContentsOfFile:path]; if (d) known = vxg_sums[vxg_fp (d)]; }
	NSString *g = vxg_gamename (s), *art = known ?: (g && [vxg_known.allValues containsObject:g] ? g : vxg_hbname (s));
	if (!art) { NSString *t = vxg_title (s); art = vxg_known[vxg_key (t)] ?: vxg_hbname (t); if (!art && t.length && ![t isEqualToString:s]) art = t; }   /* ("Thrust v1.3": Thrust's box and overlay) */
	NSArray *r = @[ known ?: @"", art ?: @"" ]; @synchronized (seen) { seen[path] = @[ key, r ]; } return r;
}
/* (what game each file is, for the core: the overlay of a file whose name does not say it - one: only that file, at the start) */
void vxg_names (NSString *one)
{
	extern void vx_app_names (const char *t); NSMutableString *o = [NSMutableString string];
	for (NSString *f in one ? @[ one ] : vxg_romfiles ()) { NSString *s = vxg_stem (f), *a = vxg_ident (f)[1]; if (a.length && ![a isEqualToString:s]) [o appendFormat:@"%@\t%@\n", s, a]; }
	vx_app_names (o.UTF8String);
}
/* (up to 2.0.5 the player's own games went into roms/Imported: out of it, once - the owner, 2026-12-23: nobody found them
 *  there. The same file in both: one kept; another one of that name: numbered. The last game and the recent ones follow) */
void vxg_unimport (void)
{
	NSFileManager *fm = NSFileManager.defaultManager; NSUserDefaults *u = NSUserDefaults.standardUserDefaults;
	NSString *roms = vxg_roms (), *dir = [roms stringByAppendingPathComponent:@"Imported"]; BOOL isdir = NO;
	if (![fm fileExistsAtPath:dir isDirectory:&isdir] || !isdir) return;
	NSString *last = [u stringForKey:@"lastGame"]; NSMutableArray *rec = [([u arrayForKey:@"recent"] ?: @[]) mutableCopy]; int n = 0;
	for (NSString *name in [fm contentsOfDirectoryAtPath:dir error:nil]) {
		NSString *from = [dir stringByAppendingPathComponent:name], *to = [roms stringByAppendingPathComponent:name]; BOOL sub = NO, same = NO;
		if ([name isEqualToString:@".DS_Store"]) { [fm removeItemAtPath:from error:nil]; continue; }
		if (![fm fileExistsAtPath:from isDirectory:&sub]) continue;
		if (sub) { if (![fm fileExistsAtPath:to]) [fm moveItemAtPath:from toPath:to error:nil]; continue; }
		for (int k = 2; [fm fileExistsAtPath:to] && !(same = [fm contentsEqualAtPath:from andPath:to]); k++) {
			NSString *s = [NSString stringWithFormat:@"%@ (%d)", vxg_stem (name), k]; to = [roms stringByAppendingPathComponent:name.pathExtension.length ? [s stringByAppendingPathExtension:name.pathExtension] : s]; }
		if (same ? ![fm removeItemAtPath:from error:nil] : ![fm moveItemAtPath:from toPath:to error:nil]) { ulog ([NSString stringWithFormat:@"imported: %@ not moved", name]); continue; }
		n++; NSString *tail = [@"roms/Imported/" stringByAppendingString:name];
		if ([last isEqualToString:tail]) last = [@"roms/" stringByAppendingString:to.lastPathComponent];
		for (NSUInteger i = 0; i < rec.count; i++) if ([rec[i] hasSuffix:[@"/" stringByAppendingString:tail]]) rec[i] = to; }
	if (n) { if (last) [u setObject:last forKey:@"lastGame"]; [u setObject:rec forKey:@"recent"]; }
	const BOOL empty = ![fm contentsOfDirectoryAtPath:dir error:nil].count; if (empty) [fm removeItemAtPath:dir error:nil];
	ulog ([NSString stringWithFormat:@"imported: %d games moved into roms%@", n, empty ? @"" : @" (the folder is not empty)"]);
}

/* ------------------------------------------------------------ the screen */
static NSString *const VXG_TITLE[] = { @"GCE Vectrex games", @"Homebrew games (free)", @"PiTrex SD card", @"Speech ROM (al2.bin)", @"Box art and labels (full set)", @"Test extras (test build only)" };
static NSString *const VXG_SIZE[] = { @"0.2 MB", @"1 MB", @"190 MB", @"2 KB", @"96 MB", @"25 MB" };
static NSString *const VXG_SITE[] = { @"archive.org", @"archive.org, GitHub", @"vide.malban.de", @"spatula-city.org", @"this project's GitHub", @"the test carts, VecDoom, Doom, Quake, Veccy Road, Nigel Harrison's UVMC2 ports - the project's server" };
#define VXG_N 6
/* (the private test build - the owner, 2026-11-25: the app private until he is happy: the public build's page and one item
 *  more, the test extras from the project's server behind the test token; a build without the token has not got it) */
#ifdef VX_LOG_TOKEN
#define VXG_ITEMS VXG_N
#else
#define VXG_ITEMS (VXG_N - 1)
#endif
/* (the rows: the items the page shows - the App Store build only the original GCE games (Smith Engineering's
 *  non-commercial permission) and this project's own box art; the rest by Add files) */
#ifdef VX_APPSTORE
static const int VXG_ROW[] = { 0, 1, 4 };
#define VXG_NROWS 3
#else
static const int VXG_ROW[] = { 0, 1, 2, 3, 4, 5 };
#define VXG_NROWS VXG_ITEMS
#endif
static int vxg_row_of (int k) { for (int i = 0; i < VXG_NROWS; i++) if (VXG_ROW[i] == k) return i; return -1; }
static BOOL vxg_busy[VXG_N];
static NSString *vxg_det[VXG_N];   /* (a row's line while it downloads, and its result) */
int vxg_any_busy (void) { for (int i = 0; i < VXG_N; i++) if (vxg_busy[i]) return 1; return 0; }

#ifdef VX_APPSTORE
/* (the catalog read anew when the page opens - a few hundred bytes from GitHub; kept for the next start) */
static void vxg_catalog_refresh (void (^done) (void))
{
	dispatch_async (dispatch_get_global_queue (QOS_CLASS_UTILITY, 0), ^{
		vxg_init (); NSString *t = vxg_text (VXG_CATALOG, 15); NSData *d = [t dataUsingEncoding:NSUTF8StringEncoding];
		NSDictionary *c = vxg_catalog_parse (d); if (!c) { ulog (@"catalog: not read - the last one stays"); return; }
		@synchronized (vxg_lock) { vxg_catalog_apply (c); }
		[NSUserDefaults.standardUserDefaults setObject:d forKey:@"vxg.catalog"];
		ulog ([NSString stringWithFormat:@"catalog: %lu homebrew games, %lu files", (unsigned long) [c[@"homebrew"] count], (unsigned long) [c[@"files"] count]]);
		dispatch_async (dispatch_get_main_queue (), done); });
}
#endif
@interface VXGetterVC : UITableViewController <UIDocumentPickerDelegate>
@property (nonatomic, copy) void (^onClose) (void);
@end
@interface VXGetterVC (Says)
- (void) toast:(NSString *)s;
- (void) again;
@end
static VXGetterVC *vxg_open (VXGetterVC *g) { return g.navigationController.presentingViewController ? g : nil; }   /* (the page, while it is on the screen) */
static void vxg_say (VXGetterVC *g, NSString *s) { if (g) [g toast:s]; else vxa_toast_ext ([s stringByReplacingOccurrencesOfString:@"\n" withString:@", "]); }
/* the names taken: replace the old ones, or keep both - closed: nothing done with them */
static void vxg_asksame (VXGetterVC *page, NSArray<NSArray *> *q, int tries)
{
	UIViewController *vc = page; if (!vc) for (UIScene *sc in UIApplication.sharedApplication.connectedScenes) if ([sc isKindOfClass:UIWindowScene.class]) for (UIWindow *w in ((UIWindowScene *) sc).windows) if (w.isKeyWindow) vc = w.rootViewController;
	if (!vc) return;
	/* (Files still closing: iOS drops a screen put up meanwhile - once it has gone) */
	UIViewController *top = vc; while (top.presentedViewController && !top.presentedViewController.isBeingDismissed) top = top.presentedViewController;
	if ((top.presentedViewController || top.navigationController.presentedViewController || [top isKindOfClass:UIDocumentPickerViewController.class]) && tries < 40) {
		__weak VXGetterVC *wp = page; dispatch_after (dispatch_time (DISPATCH_TIME_NOW, (int64_t) (0.15 * NSEC_PER_SEC)), dispatch_get_main_queue (), ^{ vxg_asksame (vxg_open (wp), q, tries + 1); }); return; }
	NSMutableArray *l = [NSMutableArray array]; for (NSArray *f in q) [l addObject:vxg_stem (f[0])];
	NSString *names = [l componentsJoinedByString:@", "]; const BOOL one = q.count == 1; __weak VXGetterVC *ws = page;
	void (^go) (int) = ^(int how) { dispatch_async (dispatch_get_global_queue (QOS_CLASS_USER_INITIATED, 0), ^{ NSString *r = nil;
		@synchronized (vxg_lock) { vxg_owned (); vxg_res_start (); for (NSArray *f in q) vxg_put (f[0], f[1], how, @""); r = vxg_res_text (0); }
		vxg_names (nil); ulog ([NSString stringWithFormat:@"add: %@", [r stringByReplacingOccurrencesOfString:@"\n" withString:@", "]]);
		dispatch_async (dispatch_get_main_queue (), ^{ VXGetterVC *g = vxg_open (ws); [g again]; vxg_say (g, r); if (!g) [NSNotificationCenter.defaultCenter postNotificationName:@"vxg.added" object:nil]; }); }); };
	vxa_prompt (vc, @"Same file name", nil, one ? [NSString stringWithFormat:@"%@ is already in the app, with different contents.", names]
			: [NSString stringWithFormat:@"%lu files have the name of a game already in the app, with different contents: %@.", (unsigned long) q.count, names], nil, nil, NO, @[
			@[ @"Replace", one ? @"The one in the app is overwritten" : @"The ones in the app are overwritten", VXGO (^(NSString *x) { (void) x; go (VXG_REPLACE); }) ],
			@[ @"Keep both", one ? @"The new one is added with a number after its name" : @"The new ones are added with a number after their names", VXGO (^(NSString *x) { (void) x; go (VXG_KEEP); }) ] ], nil, nil);
}
@implementation VXGetterVC { NSSet *_have; BOOL _closed; }
- (void) again { _have = vxg_present (); [self.tableView reloadData]; }
- (void) viewDidLoad
{
	[super viewDidLoad]; self.title = @"Get games & extras"; self.tableView.backgroundColor = VX_BG; self.tableView.separatorColor = VX_EDGE;
	_have = vxg_present (); for (int i = 0; i < VXG_N; i++) if (!vxg_busy[i]) vxg_det[i] = nil;
	__weak VXGetterVC *ws = self;
#ifdef VX_APPSTORE
	vxg_catalog_refresh (^{ VXGetterVC *g = ws; if (g) { g->_have = vxg_present (); if (g.tableView.window) [g.tableView reloadData]; } });
#endif
	self.navigationItem.rightBarButtonItem = [[UIBarButtonItem alloc] initWithPrimaryAction:[UIAction actionWithTitle:@"Close" image:nil identifier:nil handler:^(UIAction *a) { (void) a; [ws.navigationController dismissViewControllerAnimated:YES completion:nil]; }]];
	ulog (@"ui get games & extras");
}
- (void) viewDidDisappear:(BOOL)a
{
	[super viewDidDisappear:a];
	if (!_closed && (self.navigationController.isBeingDismissed || self.isBeingDismissed || !self.navigationController.presentingViewController)) { _closed = YES; if (self.onClose) self.onClose (); }
}
- (NSInteger) numberOfSectionsInTableView:(UITableView *)t { return 3; }
- (NSInteger) tableView:(UITableView *)t numberOfRowsInSection:(NSInteger)s { return s == 0 ? VXG_NROWS + 1 : s == 1 ? 2 : 0; }
- (NSString *) tableView:(UITableView *)t titleForHeaderInSection:(NSInteger)s { return s == 0 ? @"DOWNLOAD" : s == 1 ? @"YOUR OWN FILES" : @"NOTICE"; }
- (NSString *) tableView:(UITableView *)t titleForFooterInSection:(NSInteger)s
{
#ifdef VX_APPSTORE
	return s == 0 ? @"Files already there are kept. The box art for 112 games comes with the app; the full set has 280 (96 MB): best on Wi-Fi."
#else
	return s == 0 ? @"Files already there are kept. The box art for 112 games comes with the app; the full set has 280. The PiTrex's SD card (190 MB) and the full box art (96 MB) are large: best on Wi-Fi."
#endif
		: s == 1 ? @"Games (.bin, .vec, a zip of them), UVMC2 games (.um2, .uvp), the speech ROM, a PiTrex SD card zip." : VXG_DISCLAIMER;
}
- (void) tableView:(UITableView *)t willDisplayHeaderView:(UITableViewHeaderFooterView *)v forSection:(NSInteger)s { v.textLabel.textColor = VX_DIM; }
- (void) tableView:(UITableView *)t willDisplayFooterView:(UITableViewHeaderFooterView *)v forSection:(NSInteger)s { v.textLabel.textColor = VX_DIM; }
/* the green tick at a row's right: an item all here (not while it downloads), Download all when every item is (the owner, 2026-11-26) */
static UIView *vxg_tick (void)
{
	UIImageView *v = [[UIImageView alloc] initWithImage:[UIImage systemImageNamed:@"checkmark" withConfiguration:[UIImageSymbolConfiguration configurationWithPointSize:20 weight:UIImageSymbolWeightBold]]];
	v.tintColor = [UIColor colorWithRed:0x3c / 255.0 green:0xcf / 255.0 blue:0x5a / 255.0 alpha:1]; return v;
}
- (UITableViewCell *) tableView:(UITableView *)t cellForRowAtIndexPath:(NSIndexPath *)ip
{
	UITableViewCell *c = [[UITableViewCell alloc] initWithStyle:UITableViewCellStyleSubtitle reuseIdentifier:nil];
	c.backgroundColor = VX_PANEL; c.textLabel.textColor = VX_FG; c.detailTextLabel.textColor = VX_DIM; c.detailTextLabel.numberOfLines = 0;
	UIView *sb = [UIView new]; sb.backgroundColor = VX_SEL; c.selectedBackgroundView = sb;
	const NSInteger r = ip.row;
	if (ip.section == 1 && r == 1) { c.textLabel.text = @"What you can add"; c.detailTextLabel.text = @"Your games, UVMC2 games and their SD card, speech, the PiTrex - and where they go";
		c.accessoryType = UITableViewCellAccessoryDisclosureIndicator; return c; }
	if (ip.section == 1) { c.textLabel.text = @"Add files..."; c.detailTextLabel.text = @"from Files: iCloud, this device, a USB stick"; return c; }
	if (r == VXG_NROWS) { c.textLabel.text = @"Download all"; c.detailTextLabel.text = @"What is not here yet"; c.textLabel.textColor = VX_HI;
		BOOL all = YES; for (int i = 0; i < VXG_NROWS; i++) all &= vxg_complete (VXG_ROW[i], _have); if (all) c.accessoryView = vxg_tick (); return c; }
	const int k = VXG_ROW[r];
	c.textLabel.text = VXG_TITLE[k];
	c.detailTextLabel.text = vxg_det[k] ?: [NSString stringWithFormat:@"%@  -  %@, %@", vxg_state (k, _have), VXG_SIZE[k], VXG_SITE[k]];
	if (vxg_busy[k]) c.detailTextLabel.textColor = VX_CHG; else if (vxg_complete (k, _have)) c.accessoryView = vxg_tick ();
	return c;
}
- (void) tableView:(UITableView *)t didSelectRowAtIndexPath:(NSIndexPath *)ip
{
	[t deselectRowAtIndexPath:ip animated:YES];
	if (ip.section == 1 && ip.row == 1) { extern UIViewController *vxa_addhelp_vc (void); [self.navigationController pushViewController:vxa_addhelp_vc () animated:YES]; return; }
	if (ip.section == 1) { [self pick]; return; }
	if (ip.section) return;
	if (ip.row == VXG_NROWS) { NSSet *h = vxg_present (); NSMutableArray *ks = [NSMutableArray array]; for (int i = 0; i < VXG_NROWS; i++) if (!vxg_complete (VXG_ROW[i], h)) [ks addObject:@(VXG_ROW[i])];
		if (!ks.count) { [self toast:@"Everything is here"]; return; } [self start:ks]; return; }
	[self start:@[ @(VXG_ROW[ip.row]) ]];
}
- (void) toast:(NSString *)s
{
	UILabel *l = [UILabel new]; l.text = [NSString stringWithFormat:@"   %@   ", [s stringByReplacingOccurrencesOfString:@"\n" withString:@"   \n   "]]; l.font = [UIFont systemFontOfSize:14 weight:UIFontWeightMedium]; l.textColor = VX_HI; l.numberOfLines = 0;
	l.backgroundColor = [VX_PANEL colorWithAlphaComponent:0.95]; l.layer.cornerRadius = 10; l.layer.masksToBounds = YES; l.layer.borderWidth = 1; l.layer.borderColor = VX_EDGE2.CGColor;
	UIView *v = self.navigationController.view ?: self.view; CGSize sz = [l sizeThatFits:CGSizeMake (v.bounds.size.width - 40, 400)];
	l.frame = CGRectMake ((v.bounds.size.width - MIN (sz.width, v.bounds.size.width - 40)) / 2, v.safeAreaInsets.top + 60, MIN (sz.width, v.bounds.size.width - 40), MAX (34, sz.height + 12));
	[v addSubview:l]; [UIView animateWithDuration:0.4 delay:MAX (2.6, MIN (6.0, 0.07 * (double) s.length)) options:0 animations:^{ l.alpha = 0; } completion:^(BOOL d) { (void) d; [l removeFromSuperview]; }];
}
- (void) start:(NSArray<NSNumber *> *)ks
{
	if ([NSUserDefaults.standardUserDefaults boolForKey:@"dl.agreed"]) { [self run:ks]; return; }
	NSMutableString *s = [NSMutableString stringWithString:@"The files and where they come from:\n"];
	for (int i = 0; i < VXG_NROWS; i++) if (VXG_ROW[i] < 5) [s appendFormat:@"\n%@: %@", VXG_WHAT[VXG_ROW[i]][0], VXG_WHAT[VXG_ROW[i]][1]];
	__weak VXGetterVC *ws = self;   /* (the app's own prompt, as the Android app's) */
	vxa_prompt (self, @"Before you download", @"Notice", VXG_DISCLAIMER, nil, nil, NO, @[
			@[ @"I agree - download", @"", VXGO (^(NSString *x) { (void) x; [NSUserDefaults.standardUserDefaults setBool:YES forKey:@"dl.agreed"]; ulog (@"downloads: the notice agreed to"); [ws run:ks]; }) ],
			@[ @"Cancel", @"", VXGO (^(NSString *x) { (void) x; }) ] ], s, nil);
}
- (void) say:(int)k text:(NSString *)s
{
	dispatch_async (dispatch_get_main_queue (), ^{ vxg_det[k] = s; const int row = vxg_row_of (k);
		if (row >= 0 && self.tableView.window) [self.tableView reloadRowsAtIndexPaths:@[ [NSIndexPath indexPathForRow:row inSection:0] ] withRowAnimation:UITableViewRowAnimationNone]; });
}
- (void) run:(NSArray<NSNumber *> *)ks
{
	for (NSNumber *kn in ks) { const int k = kn.intValue; if (vxg_busy[k]) continue; vxg_busy[k] = YES; [self say:k text:@"starting..."];
		__weak VXGetterVC *ws = self;
		dispatch_async (dispatch_get_global_queue (QOS_CLASS_USER_INITIATED, 0), ^{
			__block double last = 0; NSString *e = nil;
			const int n = vxg_getitem (k, ^(long long done, long long total) { const double now = CACurrentMediaTime (); if (now - last < 0.25) return; last = now;
					[ws say:k text:total > 0 ? [NSString stringWithFormat:@"%.1f of %.1f MB  -  %.0f %%", done / 1e6, total / 1e6, 100.0 * done / total] : [NSString stringWithFormat:@"%.1f MB", done / 1e6]]; },
				^(NSString *s) { [ws say:k text:s]; }, &e);
			NSString *res = n >= 0 ? [NSString stringWithFormat:@"%@  -  %@", vxg_state (k, vxg_present ()), n > 0 ? [NSString stringWithFormat:@"%d files added", n] : @"nothing new"]
				: [NSString stringWithFormat:@"Could not be downloaded: %@. Try again later, or get it by hand and use Add files.", e ?: @"?"];
			if (n < 0) ulog ([NSString stringWithFormat:@"get %@: %@", VXG_TITLE[k], e]);
			vxg_busy[k] = NO; NSSet *h = vxg_present ();
			dispatch_async (dispatch_get_main_queue (), ^{ VXGetterVC *g = ws; if (g) { g->_have = h; vxg_det[k] = res; if (g.tableView.window) [g.tableView reloadData]; } });   /* (the ticks: Download all's row too) */
			dispatch_async (dispatch_get_main_queue (), ^{ VXGetterVC *g = ws; if (g) [g toast:[NSString stringWithFormat:@"%@: %@", VXG_TITLE[k], res]]; else vxa_toast_ext ([NSString stringWithFormat:@"%@: %@", VXG_TITLE[k], res]); }); }); }
}
- (void) pick
{
	UIDocumentPickerViewController *p = [[UIDocumentPickerViewController alloc] initForOpeningContentTypes:@[ UTTypeData ] asCopy:YES];
	p.allowsMultipleSelection = YES; p.delegate = self; [self presentViewController:p animated:YES completion:nil];
}
- (void) documentPicker:(UIDocumentPickerViewController *)c didPickDocumentsAtURLs:(NSArray<NSURL *> *)urls
{
	[self toast:[NSString stringWithFormat:@"Adding %lu %@", (unsigned long) urls.count, urls.count == 1 ? @"file..." : @"files..."]];
	__weak VXGetterVC *ws = self;
	dispatch_async (dispatch_get_global_queue (QOS_CLASS_USER_INITIATED, 0), ^{
		vxg_init (); int other = 0; NSString *r = nil; NSArray *q = nil;
		@synchronized (vxg_lock) { vxg_owned (); vxg_res_start ();
			for (NSURL *u in urls) { @autoreleasepool {
				NSString *name = u.lastPathComponent; NSData *d = vxg_map (u.path); if (!d) { ulog ([NSString stringWithFormat:@"add: %@ - not read", name]); [vxg_res[VXG_UNREAD] addObject:name]; continue; }
				if (vxg_iszip (d) && vxg_is_pitrex (d)) { const int k = vxg_unpackpitrex (u.path); if (k) other += k; else [vxg_res[VXG_SAME] addObject:@"the PiTrex SD card"]; continue; }   /* (a PiTrex SD card) */
				if (d.length == 2048 && [vxg_file_sha256 (u.path) isEqualToString:VXG_SPEECH_SHA]) { const int k = vxg_place (3, @"al2.bin", d); if (k) other += k; else [vxg_res[VXG_SAME] addObject:@"the speech ROM"]; continue; }
				if (d.length > (64u << 20)) { [vxg_res[VXG_NOTAGAME] addObject:name]; continue; }
				vxg_importgames (name, d, 0, @""); } }
			r = vxg_res_text (other); q = [vxg_ask copy]; }
		vxg_names (nil);
		ulog ([NSString stringWithFormat:@"add: %@", [r stringByReplacingOccurrencesOfString:@"\n" withString:@", "]]);
		dispatch_async (dispatch_get_main_queue (), ^{ VXGetterVC *g = vxg_open (ws); [g again];
			if (r.length) vxg_say (g, r); if (q.count) vxg_asksame (g, q, 0); if (!g) [NSNotificationCenter.defaultCenter postNotificationName:@"vxg.added" object:nil]; }); });
}
@end

@implementation VXUI (Getter)
+ (void) showGetterFrom:(UIViewController *)vc then:(void (^) (void))then
{
	UIViewController *top = vc; while (top.presentedViewController) top = top.presentedViewController;
	VXGetterVC *g = [[VXGetterVC alloc] initWithStyle:UITableViewStyleInsetGrouped]; g.onClose = then;
	UINavigationController *n = [[UINavigationController alloc] initWithRootViewController:g]; [self styleNav:n];
	n.modalPresentationStyle = UIModalPresentationFormSheet;
	[top presentViewController:n animated:YES completion:nil];
}
+ (int) getterGames { vxg_init (); return vxg_count (vxg_present (), vxg_gce); }
@end
