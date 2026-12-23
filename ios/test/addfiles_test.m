/* addfiles_test.m - Add files (ios/App/VXGetter.m) tested without a phone: the build machine's Mac runs this before the app is
 * built (ios.yml: a test that fails stops the build, nothing is uploaded). VXGetter.m itself, in it whole, the rest of the app
 * as stand-ins. The Android app's Getter.java does the same things.
 * Copyright (c) 2026 Hugo Bokhorst. Part of Vectrex_EMU; see LICENSE.md. */
#include "../App/VXGetter.m"

static NSString *docs; static NSString *table = @""; static int bad;
NSString *vxa_docs (void) { return docs; }
void ulog (NSString *s) { (void) s; }
void vxa_toast_ext (NSString *s) { (void) s; }
void vx_app_names (const char *t) { table = @(t); }
UIColor *vx_rgba (double r, double g, double b, double a) { return [UIColor colorWithRed:r green:g blue:b alpha:a]; }
UIViewController *vxa_addhelp_vc (void) { return nil; }
UIViewController *vxa_prompt (UIViewController *vc, NSString *t, NSString *h, NSString *b, NSString *f, NSString *ft, BOOL c, NSArray<NSArray *> *ch, NSString *fo, void (^cl) (void))
{ (void) vc; (void) t; (void) h; (void) b; (void) f; (void) ft; (void) c; (void) ch; (void) fo; (void) cl; return nil; }
@implementation VXUI
+ (void) styleNav:(UINavigationController *)n { (void) n; }
@end

static NSData *rom (int seed, int n) { NSMutableData *d = [NSMutableData dataWithLength:(NSUInteger) n]; unsigned char *p = d.mutableBytes; srandom ((unsigned) seed);
	for (int i = 0; i < n; i++) p[i] = (unsigned char) random (); memcpy (p, "g GCE 2026\x80", 11); return d; }
static NSString *roms (NSString *n) { return [[docs stringByAppendingPathComponent:@"roms"] stringByAppendingPathComponent:n]; }
static NSData *in (NSString *n) { return [NSData dataWithContentsOfFile:roms (n)]; }
static void put (NSString *n, NSData *d) { vxg_write (roms (n), d); }
static void is (NSString *what, id got, id want) { const BOOL ok = got == want || [got isEqual:want]; if (!ok) bad++; printf ("%s  %s%s\n", ok ? "ok  " : "FAIL", what.UTF8String, ok ? "" : [NSString stringWithFormat:@"\n      got:  %@\n      want: %@", got, want].UTF8String); }
static void yes (NSString *what, BOOL ok) { is (what, @(ok), @YES); }
/* a pick: @[ name, bytes, name, bytes... ]; how: the answer when names are taken (-1: none given) */
static NSString *pick (NSArray *f, int how)
{
	vxg_owned (); vxg_res_start (); for (NSUInteger i = 0; i + 1 < f.count; i += 2) vxg_importgames (f[i], f[i + 1], 0, @"");
	NSString *r = vxg_res_text (0); NSArray *q = [vxg_ask copy]; if (!q.count) return r; if (how < 0) return [NSString stringWithFormat:@"%@?%lu", r, (unsigned long) q.count];
	vxg_owned (); vxg_res_start (); for (NSArray *a in q) vxg_put (a[0], a[1], how, @""); return vxg_res_text (0);
}
/* a zip, its files stored as they are: @[ name, bytes... ] */
static void le (NSMutableData *o, unsigned long v, int n) { for (int i = 0; i < n; i++) { unsigned char c = (unsigned char) (v >> (8 * i)); [o appendBytes:&c length:1]; } }
static NSData *zip (NSArray *f)
{
	NSMutableData *o = [NSMutableData data], *cd = [NSMutableData data]; int n = 0;
	for (NSUInteger i = 0; i + 1 < f.count; i += 2, n++) { NSData *nm = [f[i] dataUsingEncoding:NSUTF8StringEncoding], *d = f[i + 1]; const unsigned long at = o.length, crc = crc32 (0, d.bytes, (uInt) d.length);
		le (o, 0x04034b50, 4); le (o, 20, 2); le (o, 0, 2); le (o, 0, 2); le (o, 0, 4); le (o, crc, 4); le (o, d.length, 4); le (o, d.length, 4); le (o, nm.length, 2); le (o, 0, 2); [o appendData:nm]; [o appendData:d];
		le (cd, 0x02014b50, 4); le (cd, 20, 2); le (cd, 20, 2); le (cd, 0, 2); le (cd, 0, 2); le (cd, 0, 4); le (cd, crc, 4); le (cd, d.length, 4); le (cd, d.length, 4); le (cd, nm.length, 2); le (cd, 0, 2); le (cd, 0, 2); le (cd, 0, 2); le (cd, 0, 2); le (cd, 0, 4); le (cd, at, 4); [cd appendData:nm]; }
	const unsigned long at = o.length; [o appendData:cd]; le (o, 0x06054b50, 4); le (o, 0, 4); le (o, (unsigned long) n, 2); le (o, (unsigned long) n, 2); le (o, cd.length, 4); le (o, at, 4); le (o, 0, 2); return o;
}
int main (void)
{
	@autoreleasepool {
		NSFileManager *fm = NSFileManager.defaultManager; docs = [NSTemporaryDirectory () stringByAppendingPathComponent:NSUUID.UUID.UUIDString];
		NSUserDefaults *u = NSUserDefaults.standardUserDefaults; vxg_init ();
		NSString *base = [NSBundle.mainBundle.resourcePath stringByAppendingPathComponent:@"Base/roms/Last Human.bin"]; vxg_write (base, rom (90, 4096));
		/* out of roms/Imported: the same file in both, another one of the same name, one alone */
		put (@"DWS66.bin", rom (1, 65536)); put (@"Imported/DWS66.bin", rom (1, 65536)); put (@"TWIN.bin", rom (2, 4096)); put (@"Imported/TWIN.bin", rom (3, 4096)); put (@"Imported/ALONE.bin", rom (4, 4096));
		[u setObject:@"roms/Imported/TWIN.bin" forKey:@"lastGame"]; [u setObject:@[ roms (@"Imported/ALONE.bin"), roms (@"TWIN.bin") ] forKey:@"recent"];
		vxg_unimport ();
		yes (@"Imported: gone", ![fm fileExistsAtPath:roms (@"Imported")]); is (@"Imported: the same one kept once", in (@"DWS66.bin"), rom (1, 65536)); yes (@"Imported: no second DWS66", !in (@"DWS66 (2).bin"));
		is (@"Imported: the other TWIN numbered", in (@"TWIN (2).bin"), rom (3, 4096)); is (@"Imported: TWIN as it was", in (@"TWIN.bin"), rom (2, 4096)); is (@"Imported: moved", in (@"ALONE.bin"), rom (4, 4096));
		is (@"the last game follows", [u stringForKey:@"lastGame"], @"roms/TWIN (2).bin"); is (@"the recent ones follow", [u arrayForKey:@"recent"], (@[ roms (@"ALONE.bin"), roms (@"TWIN.bin") ]));
		vxg_unimport (); yes (@"a second time: nothing", in (@"ALONE.bin") != nil);
		/* one file */
		is (@"new", pick (@[ @"NEW.bin", rom (10, 32768) ], -1), @"Added: NEW"); is (@"new: last added", vxg_lastadded, roms (@"NEW.bin"));
		is (@"again", pick (@[ @"NEW.bin", rom (10, 32768) ], -1), @"Already in the app: NEW"); is (@"again, renamed", pick (@[ @"NEW_old.bin", rom (10, 32768) ], -1), @"Already in the app: NEW");
		is (@"another version", pick (@[ @"NEW 1.1.bin", rom (11, 32768) ], -1), @"Added: NEW 1.1");
		is (@"a taken name: asked", pick (@[ @"NEW.bin", rom (12, 32768) ], -1), @"?1"); is (@"asked: untouched", in (@"NEW.bin"), rom (10, 32768));
		NSString *sv = [docs stringByAppendingPathComponent:@"saves/NEW.bin.sav"]; vxg_write (sv, rom (10, 32768));
		is (@"replace", pick (@[ @"NEW.bin", rom (12, 32768) ], VXG_REPLACE), @"Replaced: NEW"); is (@"replaced", in (@"NEW.bin"), rom (12, 32768));
		{ NSData *o = rom (10, 32768); is (@"replaced: the save is the old build's", [NSString stringWithContentsOfFile:[sv stringByAppendingString:@".id"] encoding:NSASCIIStringEncoding error:nil], ([NSString stringWithFormat:@"%08lx\n", (unsigned long) crc32 (0, o.bytes, (uInt) o.length)])); }
		is (@"the old one again: asked", pick (@[ @"NEW.bin", rom (10, 32768) ], -1), @"?1");
		is (@"keep both", pick (@[ @"NEW.bin", rom (13, 32768) ], VXG_KEEP), @"Added: NEW (2)"); is (@"keep both: a third", pick (@[ @"NEW.bin", rom (14, 32768) ], VXG_KEEP), @"Added: NEW (3)"); is (@"kept", in (@"NEW.bin"), rom (12, 32768));
		is (@"big and small letters", pick (@[ @"new.BIN", rom (15, 32768) ], -1), @"?1");
		is (@"a game of the app: beside it", pick (@[ @"Last Human.bin", rom (90, 4096), @"Last Human.bin", rom (16, 4096) ], -1), @"2 games added"); is (@"a game of the app: untouched", in (@"Last Human.bin"), rom (90, 4096));
		/* other endings, other files */
		is (@"sent as .txt", pick (@[ @"CHAT.txt", rom (20, 8192) ], -1), @"Added: CHAT"); yes (@"sent as .txt: a .bin", in (@"CHAT.bin") != nil);
		is (@"sent as .bin.txt", pick (@[ @"CHAT2.bin.txt", rom (21, 8192) ], -1), @"Added: CHAT2"); is (@"no ending", pick (@[ @"CHAT3", rom (22, 8192) ], -1), @"Added: CHAT3"); is (@"a .um2.txt", pick (@[ @"U.um2.txt", rom (23, 100) ], -1), @"Added: U"); yes (@"a .um2", in (@"U.um2") != nil);
		NSMutableData *bios = [NSMutableData dataWithLength:8192]; ((unsigned char *) bios.mutableBytes)[8190] = 0xf0; is (@"the BIOS", pick (@[ @"bios.bin", bios ], -1), @"Already in the app: the BIOS");
		is (@"text", pick (@[ @"readme.txt", [@"hello" dataUsingEncoding:NSUTF8StringEncoding] ], -1), @"Not a Vectrex game: readme.txt"); is (@"empty", pick (@[ @"e.bin", [NSData data] ], -1), @"Could not be read: e.bin");
		is (@"7z", pick (@[ @"x.7z", [NSMutableData dataWithLength:60] ], -1), @"Not a Vectrex game: x.7z (unpack it first)"); is (@"another .bin", pick (@[ @"o.bin", [NSMutableData dataWithLength:20000] ], -1), @"Not a Vectrex game: o.bin");
		is (@"a header in a bank", pick (@[ @"BANK.bin", ({ NSMutableData *d = [NSMutableData dataWithLength:65536]; memcpy ((char *) d.mutableBytes + 32768, "g GCE", 5); d; }) ], -1), @"Added: BANK");
		/* zips */
		NSData *z = zip (@[ @"v1/DWZ.bin", rom (30, 4096), @"v2/DWZ.bin", rom (31, 4096), @"v3/DWZ.bin", rom (32, 4096), @"v3/readme.txt", rom (33, 50), @"__MACOSX/v1/._DWZ.bin", rom (34, 200), @"._x.bin", rom (35, 200) ]);
		is (@"a zip of versions", pick (@[ @"vers.zip", z ], -1), @"3 games added"); is (@"v1", in (@"DWZ.bin"), rom (30, 4096)); is (@"v2", in (@"DWZ (v2).bin"), rom (31, 4096)); is (@"v3", in (@"DWZ (v3).bin"), rom (32, 4096));
		is (@"the zip again", pick (@[ @"vers.zip", z ], -1), @"Already in the app: DWZ, DWZ (v2), DWZ (v3)");
		is (@"zips in a zip", pick (@[ @"all.zip", zip (@[ @"one.zip", zip (@[ @"IN.bin", rom (40, 4096) ]), @"two.zip", zip (@[ @"IN.bin", rom (41, 4096) ]) ]) ], -1), @"2 games added"); is (@"named by its zip", in (@"IN (two).bin"), rom (41, 4096));
		is (@"a damaged zip", pick (@[ @"bad.zip", [z subdataWithRange:NSMakeRange (0, 3000)] ], -1), @"Could not be read: bad.zip"); is (@"a zip without games", pick (@[ @"no.zip", zip (@[ @"a.txt", rom (42, 50) ]) ], -1), @"Not a Vectrex game: no.zip");
		is (@"two of one name in a pick", pick (@[ @"P.bin", rom (50, 4096), @"P.bin", rom (51, 4096) ], -1), @"2 games added"); is (@"the second numbered", in (@"P (2).bin"), rom (51, 4096));
		is (@"many bad ones: counted", pick (@[ @"1.doc", [NSData data], @"2.doc", [NSMutableData dataWithLength:9], @"3.doc", [NSMutableData dataWithLength:9], @"4.doc", [NSMutableData dataWithLength:9], @"5.doc", [NSMutableData dataWithLength:9] ], -1), @"4 not Vectrex games\nCould not be read: 1.doc");
		/* what game it is */
		put (@"Armor Attack v2 (test).bin", rom (60, 4096)); put (@"Armor_Attack.bin", rom (61, 4096)); is (@"known by its title", vxg_ident (roms (@"Armor_Attack.bin")), (@[ @"", @"Armor Attack" ])); is (@"a version of it", vxg_ident (roms (@"Armor Attack v2 (test).bin")), (@[ @"", @"Armor Attack" ])); is (@"a version of one not known", vxg_ident (roms (@"NEW 1.1.bin")), (@[ @"", @"NEW" ])); is (@"DWS66 stays DWS66", vxg_title (@"DWS66"), @"DWS66"); is (@"not known", vxg_ident (roms (@"NEW.bin")), (@[ @"", @"" ]));
		vxg_names (nil); yes (@"told to the core", [table containsString:@"Armor_Attack\tArmor Attack\n"]); yes (@"only what it does not know", ![table containsString:@"NEW\t"]);
		[fm removeItemAtPath:docs error:nil]; [fm removeItemAtPath:[NSBundle.mainBundle.resourcePath stringByAppendingPathComponent:@"Base"] error:nil]; [u removeObjectForKey:@"lastGame"]; [u removeObjectForKey:@"recent"];
	}
	printf ("%s\n", bad ? "FAILED" : "all passed"); return bad != 0;
}
