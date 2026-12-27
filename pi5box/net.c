/* net.c - vxbox on a network: the setup menu's tabs NETWORK (the cable, Wi-Fi, games added by SFTP) and ONLINE (a game for two: the core's own online
 * play, as in the phone apps), and the letters picked with the stick or typed. The system's side - Wi-Fi, SFTP - is another program with the
 * rights for it (image/vxnet): asked through <dir>/cmd, its answer in <dir>/state. Included by vxbox.c after menu.c.
 * Copyright (c) 2026 Hugo Bokhorst. Part of Vectrex_EMU; see LICENSE.md. */
#include <fcntl.h>
#include <ifaddrs.h>
#include <net/if.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <sys/stat.h>
#include <dirent.h>
#include <strings.h>

/* ---- short lines over the game */
static char tst[3][160]; static double tst_t[3];
static void toast (const char *f, ...) { memmove (tst[0], tst[1], sizeof tst - sizeof tst[0]); memmove (tst_t, tst_t + 1, 2 * sizeof *tst_t); va_list a; va_start (a, f); vsnprintf (tst[2], sizeof tst[2], f, a); va_end (a); tst_t[2] = now () + 6; say ("%s", tst[2]); }
static void toast_back (void) { memmove (tst[1], tst[0], 2 * sizeof tst[0]); memmove (tst_t + 1, tst_t, 2 * sizeof *tst_t); tst_t[0] = 0; }   /* (the newest one away: another in its place) */

/* ---- the system's side */
static struct { char hex[68], name[36], kind[6]; int sig, known; } nw[40]; static int nnw;
static struct { int there, wifi, sftp, games; char ssid[68], join[16], pass[24], country[8], user[24], port[8]; } ns = { .games = -1 };
static const char *nd (void) { const char *e = getenv ("VXNET_DIR"); return e ? e : "/run/vxnet"; }
static void net_cmd (const char *f, ...)
{
	char p[300], l[400]; va_list a; va_start (a, f); vsnprintf (l, sizeof l - 1, f, a); va_end (a); strcat (l, "\n"); snprintf (p, sizeof p, "%s/cmd", nd ());
	const int d = open (p, O_WRONLY | O_NONBLOCK | O_CLOEXEC); if (d < 0) return; if (write (d, l, strlen (l)) < 0) { } close (d);
}
static void hex_of (const char *s, char *o, size_t n) { o[0] = 0; for (size_t i = 0; s[i] && i * 2 + 3 <= n; i++) snprintf (o + i * 2, 3, "%02x", (unsigned char) s[i]); }
static void hex_name (const char *h, char *o, size_t n)   /* (what the letters here can show: another alphabet's are ?) */
{
	size_t k = 0; for (; h[0] && h[1] && k + 1 < n; h += 2) { unsigned v; if (sscanf (h, "%2x", &v) != 1) break; if ((v & 0xC0) == 0x80) continue; o[k++] = v >= 32 && v < 127 ? (char) v : '?'; } o[k] = 0;
}
static void net_read (void)
{
	static struct timespec was; char p[300], l[300]; struct stat st; snprintf (p, sizeof p, "%s/state", nd ()); if (stat (p, &st)) { ns.there = 0; return; }
	if (ns.there && st.st_mtim.tv_sec == was.tv_sec && st.st_mtim.tv_nsec == was.tv_nsec) return;
	FILE *f = fopen (p, "r"); if (!f) return; was = st.st_mtim; ns.there = 1; nnw = 0; ns.ssid[0] = ns.join[0] = ns.pass[0] = 0; int g = ns.games;
	while (fgets (l, sizeof l, f)) { char k[12] = "", v[80] = ""; int n = 0; if (sscanf (l, "%11s %79s%n", k, v, &n) < 2) continue;
		if (!strcmp (k, "wifi")) ns.wifi = !strcmp (v, "on") ? 1 : !strcmp (v, "off") ? 0 : -1; else if (!strcmp (k, "ssid")) snprintf (ns.ssid, sizeof ns.ssid, "%s", v); else if (!strcmp (k, "join")) snprintf (ns.join, sizeof ns.join, "%s", v);
		else if (!strcmp (k, "sftp")) ns.sftp = !strcmp (v, "always") ? 2 : !strcmp (v, "now") ? 1 : !strcmp (v, "failed") ? -1 : 0; else if (!strcmp (k, "pass")) snprintf (ns.pass, sizeof ns.pass, "%s", v); else if (!strcmp (k, "user")) snprintf (ns.user, sizeof ns.user, "%s", v);
		else if (!strcmp (k, "port")) snprintf (ns.port, sizeof ns.port, "%s", v); else if (!strcmp (k, "country")) snprintf (ns.country, sizeof ns.country, "%s", v); else if (!strcmp (k, "games")) g = atoi (v);
		else if (!strcmp (k, "net") && nnw < 40) { snprintf (nw[nnw].hex, sizeof nw[nnw].hex, "%s", v); nw[nnw].kind[0] = 0; if (sscanf (l + n, "%d %5s %d", &nw[nnw].sig, nw[nnw].kind, &nw[nnw].known) == 3) { hex_name (v, nw[nnw].name, sizeof nw[nnw].name); nnw++; } } }
	fclose (f);
	if (ns.games >= 0 && g > ns.games) { pthread_t t; toast ("THE GAMES FOLDER HAS CHANGED"); if (!pthread_create (&t, NULL, cards_run, NULL)) pthread_detach (t); }   /* (the UVMC2's and PiTrex's files too; the games list is read each time it opens) */
	ns.games = g;
}
/* (this box's address: first letter e the cable, w Wi-Fi, 0 any) */
static int net_ip (char c, char *o, size_t n)
{
	struct ifaddrs *ia = NULL; o[0] = 0; if (getifaddrs (&ia)) return 0;
	for (struct ifaddrs *i = ia; i && !o[0]; i = i->ifa_next) if (i->ifa_addr && i->ifa_addr->sa_family == AF_INET && !(i->ifa_flags & IFF_LOOPBACK) && (i->ifa_flags & IFF_UP) && (c ? i->ifa_name[0] == c : i->ifa_name[0] == 'e' || i->ifa_name[0] == 'w'))
		snprintf (o, n, "%s", inet_ntoa (((struct sockaddr_in *) i->ifa_addr)->sin_addr));
	freeifaddrs (ia); return o[0] != 0;
}

/* ---- what the core says as JSON: a key's value in the object at o, the next element of a list, a text, a number */
static const char *j_ws (const char *p) { while (*p == ' ' || *p == '\n' || *p == '\t') p++; return p; }
static const char *j_skip (const char *p)
{
	p = j_ws (p); int d = 0; do { if (*p == '"') { for (p++; *p && *p != '"'; p++) if (*p == '\\' && p[1]) p++; if (*p) p++; } else if (*p == '{' || *p == '[') { d++; p++; } else if (*p == '}' || *p == ']') { d--; p++; }
		else if (!d) { while (*p && !strchr (",}] ", *p)) p++; } else p++; } while (d > 0 && *p); return p;
}
static const char *j_get (const char *o, const char *key)
{
	if (!o) return NULL; o = j_ws (o); if (*o != '{') return NULL; const size_t n = strlen (key);
	for (const char *p = j_ws (o + 1); *p == '"'; ) { const char *e = j_skip (p); const int hit = (size_t) (e - p) == n + 2 && !memcmp (p + 1, key, n); p = j_ws (e); if (*p != ':') return NULL; p = j_ws (p + 1); if (hit) return p; p = j_ws (j_skip (p)); if (*p != ',') return NULL; p = j_ws (p + 1); }
	return NULL;
}
static const char *j_first (const char *a) { if (!a) return NULL; a = j_ws (a); if (*a != '[') return NULL; a = j_ws (a + 1); return *a && *a != ']' ? a : NULL; }
static const char *j_next (const char *e) { if (!e) return NULL; e = j_ws (j_skip (e)); return *e == ',' ? j_ws (e + 1) : NULL; }
static const char *j_at (const char *a, int k) { const char *e = j_first (a); while (e && k--) e = j_next (e); return e; }
static int j_num (const char *v, int d) { if (!v) return d; if (!strncmp (v, "true", 4)) return 1; return *v == '-' || (*v >= '0' && *v <= '9') ? atoi (v) : d; }
static char *j_text (const char *v, char *o, size_t n)
{
	size_t k = 0; if (v && *v == '"') for (v++; *v && *v != '"' && k + 1 < n; v++) { unsigned c = (unsigned char) *v; if (c == '\\' && v[1]) { v++; c = (unsigned char) *v; if (c == 'u') { unsigned x = '?'; if (sscanf (v + 1, "%4x", &x) == 1) v += 4; c = x > 31 && x < 127 ? x : '?'; } else if (c == 'n' || c == 't' || c == 'r') c = ' '; } o[k++] = (char) c; }
	o[k] = 0; return o;
}
static char *no_ext (char *s) { char *e = strrchr (s, '.'); if (e && e != s && strlen (e) <= 5) *e = 0; return s; }

/* ---- the core's online play */
static struct { int (*host) (int, const char *, const char *, const char *, int, const char *, double), (*join) (const char *, const char *, const char *), (*go_hot) (void), (*claim) (const char *, const char *, const char *, char *, int), (*md5) (const char *, char *, long long *), (*playing) (void);
	void (*accept) (int), (*prepare) (void), (*prepare_hot) (void), (*go) (void), (*leave) (void), (*chat) (const char *), (*pause) (int), (*room) (void), (*lan) (int), (*answer) (const char *), (*port) (int), (*load) (const char *); const char *(*status) (void), *(*game) (void); } N;
static int net_core, net_used, on_play, host_mode = -1; static char nst[16384] = "{}", host_rom[1300], join_rom[1300], me_name[16], me_key[40]; static int me_ok; static volatile int claim_on;
static void net_init (void *so)
{
	void *(*fn) (const char *) = (void *(*) (const char *)) dlsym (so, "vxbox_core_fn"); if (!fn) { say ("this core: no online play"); return; } int bad = 0;
	#define G(m, n) if (!(N.m = (__typeof__ (N.m)) fn (#n))) bad = 1;
	G (host, vx_net_host) G (join, vx_net_join) G (go_hot, vx_net_go_hot) G (claim, vx_net_claim) G (md5, vx_net_md5_file) G (playing, vx_net_playing_now) G (accept, vx_net_accept) G (prepare, vx_net_prepare) G (prepare_hot, vx_net_prepare_hot) G (go, vx_net_go) G (leave, vx_net_leave) G (chat, vx_net_chat)
	G (pause, vx_net_pause) G (room, vx_net_room) G (lan, vx_net_lan) G (answer, vx_net_regame_answer) G (port, vx_net_take_port) G (load, vx_app_load) G (status, vx_net_status) G (game, vx_app_game)
	#undef G
	net_core = !bad; kv t[8]; int n = 0; memset (t, 0, sizeof t); char f[1200]; menu_files (f, sizeof f, "online.txt"); kread (f, t, &n, 8); kv *a = kfind (t, n, "name"), *b = kfind (t, n, "key"), *c = kfind (t, n, "kept"); if (a) snprintf (me_name, sizeof me_name, "%.10s", a->val); if (b) snprintf (me_key, sizeof me_key, "%.32s", b->val); me_ok = c && !strcmp (c->val, "yes");
}
static void me_save (void)
{
	char f[1200], t[1210]; if (strlen (me_key) != 32) { unsigned char r[16]; FILE *u = fopen ("/dev/urandom", "rb"); if (!u || fread (r, 1, 16, u) != 16) { if (u) fclose (u); return; } fclose (u); for (int i = 0; i < 16; i++) snprintf (me_key + i * 2, 3, "%02x", r[i]); }
	menu_files (f, sizeof f, "online.txt"); snprintf (t, sizeof t, "%s.new", f); FILE *o = fopen (t, "wb"); if (!o) return; fprintf (o, "name = %s\nkey = %s\nkept = %s\n", me_name, me_key, me_ok ? "yes" : "no"); fflush (o); fsync (fileno (o)); fclose (o); if (rename (t, f)) { }
}
/* (the name reserved at the meeting point: beside the game, up to 3 s) */
static char claim_name[16]; static volatile int claim_r = 9;
static void *claim_run (void *u) { (void) u; char g[64] = ""; claim_r = N.claim (claim_name, me_key, me_ok && strcmp (me_name, claim_name) ? me_name : NULL, g, sizeof g); claim_on = 0; return NULL; }
static void name_set (const char *s) { if (!*s || claim_on) return; snprintf (claim_name, sizeof claim_name, "%.10s", s); if (strlen (me_key) != 32) me_save (); if (strlen (me_key) != 32) return; claim_on = 1; claim_r = 9; pthread_t t; if (pthread_create (&t, NULL, claim_run, NULL)) claim_on = 0; else pthread_detach (t); }
static void name_tick (void)
{
	if (claim_on || claim_r == 9) return; const int r = claim_r; claim_r = 9;
	if (r == 1 || r == -2) { snprintf (me_name, sizeof me_name, "%s", claim_name); me_ok = r == 1; me_save (); toast (r == 1 ? "YOUR PLAYER NAME: %s" : "NO ANSWER FROM THE INTERNET: %s IS KEPT HERE", me_name); } else toast (r == 0 ? "%s BELONGS TO ANOTHER PLAYER: PICK ANOTHER" : "%s: THAT NAME IS NOT ALLOWED", claim_name);
}
/* (the host's game on this card: by its size first, then its MD5) */
static int find_in (const char *dir, const char *md5, long long size, char *o, size_t n, int depth)
{
	DIR *h = depth > 8 ? NULL : opendir (dir); if (!h) return 0; int hit = 0; char p[2300];
	for (struct dirent *e; !hit && (e = readdir (h)); ) { if (e->d_name[0] == '.') continue; snprintf (p, sizeof p, "%s/%s", dir, e->d_name); struct stat st; if (stat (p, &st)) continue;
		if (S_ISDIR (st.st_mode)) { hit = find_in (p, md5, size, o, n, depth + 1); continue; } const char *x = strrchr (e->d_name, '.'); static const char *const X[] = { ".bin", ".vec", ".gam", ".rom", ".um2", ".img", ".pit" }; int ok = 0; for (int i = 0; x && i < 7; i++) ok |= !strcasecmp (x, X[i]);
		if (!ok || (size >= 0 && size != (long long) st.st_size)) continue; char g[33]; long long z; if (N.md5 (p, g, &z) && !strcasecmp (g, md5)) { snprintf (o, n, "%s", p); hit = 1; } }
	closedir (h); return hit;
}
static int find_game (const char *game, char *o, size_t n)   /* (game: the JSON of it) */
{
	char m[40]; o[0] = 0; j_text (j_get (game, "md5"), m, sizeof m); if (!m[0]) return 0; const char *z = j_get (game, "size"); const long long size = z ? atoll (z) : -1; char d[1300]; snprintf (d, sizeof d, "%s/roms", games_dir); if (find_in (d, m, size, o, n, 0)) return 1;
	snprintf (d, sizeof d, "%s/pitrex", games_dir); return find_in (d, m, size, o, n, 8);
}
static int skip_intro (void) { kv *o = kfind (opt, nopt, "vectrex_emu_skip_intro"); return o && !strcmp (o->val, "on"); }
static const char *base_of (const char *p) { const char *b = strrchr (p, '/'); return b ? b + 1 : p; }
static void net_host (int mode)
{
	const char *g = N.game (); if (!g || !*g || access (g, R_OK)) { toast ("START A GAME FIRST: THE ONE YOU HOST"); return; }
	if (N.host (mode, me_name, me_key, g, skip_intro (), "auto", 0.0)) { snprintf (host_rom, sizeof host_rom, "%s", g); host_mode = mode; net_used = 1; say ("online: hosting %s (%d)", base_of (g), mode); }
}
static void net_join (const char *where) { net_used = 1; host_mode = -1; say ("online: joining %s", where); N.join (where, me_name, me_key); }
static void net_leave (void) { if (on_play) say ("online: leaving after game frame %d, %d compared, out of step: %d", j_num (j_get (nst, "frame"), 0), j_num (j_get (nst, "checked"), 0), j_num (j_get (nst, "desync"), -1)); N.leave (); on_play = 0; host_mode = -1; }
/* (each moment: what the online game asks of this program - as the phone apps' vxa_net_tick) */
static void net_tick (void)
{
	static double last, state_t, watch_t; const double t = now (); name_tick ();
	if (t - state_t > (menu_on ? 0.4 : 3)) { state_t = t; net_read (); if (menu_on && menu_tab == T_NET && t - watch_t > 2) { watch_t = t; net_cmd ("watch"); } }
	if (!net_core || !net_used || t - last < 0.15) return; last = t; snprintf (nst, sizeof nst, "%s", N.status ());
	static int asked, hot_started, said_lost, said_desync, said_pause, gap, seen_rg, seen_reset; static double hot_said; int just = 0;
	#define V(k) j_num (j_get (nst, k), 0)
	const int ph = V ("phase"), role = V ("role"), acc = V ("accepted"), ready = V ("ready"), hot = V ("hot"); char peer[40], g[200]; j_text (j_get (nst, "peer"), peer, sizeof peer); if (!peer[0]) strcpy (peer, role == 1 ? "PLAYER 2" : "THE HOST");
	const char *rel = V ("relay") ? " (RELAYED)" : "";
	#define STARTED() (on_play = just = 1, said_lost = said_desync = said_pause = gap = 0, seen_rg = V ("regame_n"), seen_reset = V ("reset_n"), menu_on ? menu_close () : (void) 0)
	if (ph < 3) { asked = hot_started = 0; join_rom[0] = 0; }
	if (role == 2 && hot_started && !on_play) { if (ph == 4) { STARTED (); toast ("IN %s'S GAME: YOU ARE PLAYER 2%s", peer, rel); } else if (t - hot_said > 2 && V ("hot_total") > 0) { hot_said = t; toast ("JOINING %s'S GAME: %d %%", peer, (int) (100.0 * V ("hot_got") / V ("hot_total"))); } }
	if (ph == 3 && !on_play) {
		if (role == 1 && acc == 1 && ready && host_rom[0]) {
			if (hot && N.go_hot ()) { STARTED (); toast ("%s JOINED AS PLAYER 2%s: YOUR GAME GOES ON", peer, rel); }
			else { N.prepare (); N.load (host_rom); N.go (); STARTED (); toast ("%s JOINED%s: BOTH START ANEW, YOU ARE PLAYER 1", peer, rel); } }
		else if (role == 2 && !asked) { asked = 1; const char *gm = j_get (nst, "game"); if (find_game (gm, join_rom, sizeof join_rom)) { N.accept (1); say ("online: the host's game here: %s", join_rom); }
			else { N.accept (0); toast ("YOU DO NOT HAVE %s", no_ext (j_text (j_get (gm, "name"), g, sizeof g))); } }
		else if (role == 2 && acc == 1 && ready && join_rom[0] && hot) { if (!hot_started) { hot_started = 1; hot_said = t; N.prepare_hot (); N.load (join_rom); if (menu_on) menu_close (); toast ("JOINING %s'S GAME", peer); } }
		else if (role == 2 && acc == 1 && ready && join_rom[0]) { N.prepare (); N.load (join_rom); N.go (); STARTED (); toast ("CONNECTED%s: YOU ARE PLAYER 2%s", rel, V ("stream") ? ", STREAMED BY THE HOST" : ""); } }
	{ static int told; char c[12]; j_text (j_get (nst, "code"), c, sizeof c); if (!c[0]) told = 0; else if (!told) { told = 1; say ("online: the code is %s", c); } }
	for (const char *c = j_first (j_get (nst, "chat")); c; c = j_next (c)) toast ("%s", j_text (c, g, sizeof g));
	if (on_play) {
		j_text (j_get (nst, "regame_msg"), g, sizeof g); if (g[0]) toast ("%s", g);
		{ const char *o = j_get (nst, "regame_offer"); if (o && *o == '{') { char p[1300]; const int ok = find_game (o, p, sizeof p); N.answer (ok ? p : NULL); if (!ok) toast ("YOU DO NOT HAVE %s", no_ext (j_text (j_get (o, "name"), g, sizeof g))); } }
		if (V ("regame_n") != seen_rg) { seen_rg = V ("regame_n"); toast ("NOW PLAYING %s", no_ext (j_text (j_get (j_get (nst, "game"), "name"), g, sizeof g))); { const char *q = N.game (); if (role == 1 && q && *q) snprintf (host_rom, sizeof host_rom, "%s", q); } }
		if (V ("reset_n") != seen_reset) { seen_reset = V ("reset_n"); toast ("RESET BY %s", V ("reset_by") == role ? "YOU" : peer); }
		{ const int w = V ("peer_why"); if (w && !said_pause) toast ("PAUSED BY %s", peer); else if (!w && said_pause) toast ("%s IS BACK", peer); said_pause = w; }
		if (j_num (j_get (nst, "desync"), -1) >= 0 && !said_desync) { said_desync = 1; toast ("OUT OF STEP: THE TWO GAMES DIFFER"); }
		if (V ("left") && !said_lost) { said_lost = 1; const int hm = host_mode; net_leave ();
			if (role == 1 && hm >= 0) { net_host (hm); toast ("%s LEFT: YOUR GAME GOES ON, OPEN FOR THE NEXT PLAYER", peer); } else toast ("%s LEFT: YOUR GAME GOES ON", peer); return; }
		const int l = V ("lost"); if (l && !gap) { gap = 1; toast ("NO CONNECTION: WAITING FOR %s", peer); } else if (!l && gap) { gap = 0; toast ("CONNECTED AGAIN"); }
		if (ph != 4 && !just) on_play = 0; }
	#undef STARTED
}
/* (tests: VXBOX_NET=host:MODE or join:WHERE, two seconds after the start) */
static void net_test (double since) { static int done; const char *e = getenv ("VXBOX_NET"); if (done || !e || !net_core || since < 2) return; done = 1; if (!me_name[0]) strcpy (me_name, "TEST"); if (strlen (me_key) != 32) me_save (); if (!strncmp (e, "host:", 5)) net_host (atoi (e + 5)); else if (!strncmp (e, "join:", 5)) net_join (e + 5); }

/* ---- letters: a USB keyboard's, or picked with the stick. Button 4 the letter, 1 deletes (nothing there: back), 2 the other letters, 3 done */
static struct { int on, max, kind, page, x, y; char title[40], b[72]; void (*done) (const char *); } ty;   /* (kind: 0 anything, 1 capitals and digits, 2 an address) */
static const char *const KP[3][4] = { { "1234567890", "qwertyuiop", "asdfghjkl-", "zxcvbnm._@" }, { "1234567890", "QWERTYUIOP", "ASDFGHJKL-", "ZXCVBNM._@" }, { "!\"#$%&'()*", "+,-./:;<=>", "?@[\\]^_`{|", "}~        " } };
static void type_ask (const char *title, int kind, int max, const char *was, void (*done) (const char *)) { memset (&ty, 0, sizeof ty); ty.on = 1; ty.kind = kind; ty.max = max; ty.page = kind == 1; ty.y = 1; ty.done = done; snprintf (ty.title, sizeof ty.title, "%s", title); snprintf (ty.b, sizeof ty.b, "%s", was); tv_held = 1; }
static void type_put (char c)
{
	if (c < 32 || c > 126) return; if (ty.kind == 1) { if (c >= 'a' && c <= 'z') c -= 32; if (!((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9'))) return; } if (ty.kind == 2 && !strchr ("0123456789.:", c)) return;
	const size_t n = strlen (ty.b); if ((int) n < ty.max) { ty.b[n] = c; ty.b[n + 1] = 0; }
}
static void type_del (void) { const size_t n = strlen (ty.b); if (n) ty.b[n - 1] = 0; else { ty.on = 0; tv_held = 1; } }
static void type_done (void) { ty.on = 0; tv_held = 1; if (ty.b[0]) ty.done (ty.b); }
static char type_pend;                            /* (a key without a letter from the system: as an American keyboard has it) */
static void type_key (int sym, int mod)
{
	type_pend = 0; if (sym == 13 || sym == 0x40000058) type_done (); else if (sym == 8) type_del (); else if (sym == 27) { ty.on = 0; tv_held = 1; }
	else if (sym >= 32 && sym < 127) { static const char A[] = "`1234567890-=[]\\;',./", B[] = "~!@#$%^&*()_+{}|:\"<>?"; const char *q = strchr (A, sym); type_pend = mod & 3 ? (sym >= 'a' && sym <= 'z' ? (char) (sym - 32) : q ? B[q - A] : (char) sym) : (char) sym; }
}
static void type_text (const char *s) { type_pend = 0; for (; *s; s++) type_put (*s); }
static void type_end (void) { if (type_pend) type_put (type_pend); type_pend = 0; }
static void type_tick (int p, int go)             /* (p: the buttons pressed now, go: 1 up 2 down 3 left 4 right) */
{
	const int w = ty.y == 4 ? 4 : 10;
	if (go == 1) { if (ty.y == 4) ty.x = ty.x * 10 / 4 + 1; ty.y = (ty.y + 4) % 5; if (ty.y == 4) ty.x = ty.x * 4 / 10; } else if (go == 2) { if (ty.y == 4) ty.x = ty.x * 10 / 4 + 1; ty.y = (ty.y + 1) % 5; if (ty.y == 4) ty.x = ty.x * 4 / 10; }
	else if (go == 3) ty.x = (ty.x + w - 1) % w; else if (go == 4) ty.x = (ty.x + 1) % w;
	if (p & 1) type_del (); else if (p & 2) ty.page = ty.kind ? ty.page : (ty.page + 1) % 3; else if (p & 4) type_done ();
	else if (p & 8) { if (ty.y < 4) { const char c = KP[ty.page][ty.y][ty.x]; if (c != ' ') type_put (c); } else if (ty.x == 0) ty.page = ty.kind ? ty.page : (ty.page + 1) % 3; else if (ty.x == 1) type_put (' '); else if (ty.x == 2) { if (ty.b[0]) type_del (); } else type_done (); }
}

/* ---- the three tabs' lines: buttons, network, online */
enum { A_NONE, A_WIFI, A_SCAN, A_NET, A_FORGET, A_COUNTRY, A_SFTP, A_NAME, A_HOST, A_CODE, A_ADDR, A_ROOM, A_LAN, A_LOOK, A_LEAVE, A_CHAT, A_PORT, A_FN, A_PAD, A_SWAP, A_FIRST, A_DONE };
typedef struct { char l[40], v[28], to[40]; int act, arg, cs; } mrow; static mrow R[90]; static int nR, r_sel[T_N], r_top;
static mrow *row (int act, int arg, const char *l, const char *f, ...) { static mrow none; if (nR >= 90) return &none; mrow *r = &R[nR++]; memset (r, 0, sizeof *r); r->act = act; r->arg = arg; snprintf (r->l, sizeof r->l, "%s", l); va_list a; va_start (a, f); vsnprintf (r->v, sizeof r->v, f, a); va_end (a); return r; }
static int b_pl; static int b_pad (void) { int k = pad_of ((unsigned) b_pl); if (k < 0) k = pad_of (b_pl = 0); return k; }   /* (which player's controller) */
static void rows_buttons (void)
{
	const int k = b_pad (); char l[20]; if (k < 0) { row (0, 0, "NO CONTROLLER CONNECTED", ""); return; } snprintf (l, sizeof l, "PLAYER %d", b_pl + 1); row (pad_of (1) >= 0 ? A_PAD : 0, 0, l, "%.*s", pad_of (1) >= 0 ? 15 : 18, pad[k].name);
	static const unsigned char O[] = { F_B1, F_B2, F_B3, F_B4, F_GAMES, F_MENU, F_RESET, F_PAUSE, F_OVL, F_EJECT, F_SAVE, F_LOAD, F_FAST, F_FASTT, F_SLOW, F_VUP, F_VDN, F_MUTE, F_SPEED, F_UP, F_DOWN, F_LEFT, F_RIGHT };
	int have_n = 0; for (int s = 0; s < NS; s++) have_n += src_has (k, s);   /* (four buttons, a Vectrex's own: no others to give away) */
	for (size_t i = 0; i < (have_n > 4 ? sizeof O : 4); i++) { const int f = O[i]; if (b_pl && f >= F_GAMES) continue; char v[60] = ""; for (int s = 0; s < NS; s++) if (pad[k].map[s] == f && src_has (k, s) && strlen (v) < 30) { if (v[0]) strcat (v, ", "); strcat (v, src_name (k, s)); }
		row (A_FN, f, FN[f], "%.15s", cap.on && cap.fn == f ? "PRESS IT NOW" : v[0] ? v : "-"); }
	row (A_SWAP, 0, "SWAP 1 / 2 AND 3 / 4", ""); row (A_FIRST, 0, "THIS PAGE AS AT FIRST", ""); row (A_DONE, 0, "DONE", "");
}
static void rows_network (void)
{
	char ip[40]; row (0, 0, "CABLE", "%s", net_ip ('e', ip, sizeof ip) ? ip : "not connected");
	if (!ns.there) { row (0, 0, "WI-FI", "not on this system"); return; }
	if (ns.wifi < 0) row (0, 0, "WI-FI", "none in this box"); else row (A_WIFI, 0, "WI-FI", "%s", ns.wifi ? "on" : "off");
	if (ns.wifi == 1) {
		if (ns.ssid[0]) { char s[36]; hex_name (ns.ssid, s, sizeof s); row (0, 0, " CONNECTED TO", "%.17s", s)->cs = 1; row (0, 0, " ADDRESS", "%s", net_ip ('w', ip, sizeof ip) ? ip : "waiting"); }
		else if (ns.join[0] && strcmp (ns.join, "ok")) row (0, 0, " CONNECTING", "%s", !strcmp (ns.join, "wrong") ? "wrong password" : !strcmp (ns.join, "failed") ? "did not work" : "...");
		for (int i = 0; i < nnw; i++) { const int here = !strcmp (nw[i].hex, ns.ssid); const int usable = strcmp (nw[i].kind, "eap") && strcmp (nw[i].kind, "wep"); mrow *r = row (usable ? A_NET : 0, i, "", "%s%d%%", here ? "here " : !usable ? "no " : nw[i].known ? "known " : !strcmp (nw[i].kind, "open") ? "open " : "", nw[i].sig); snprintf (r->l, sizeof r->l, " %.20s", nw[i].name); r->cs = 1; }
		row (A_SCAN, 0, nnw ? "SEARCH AGAIN" : "SEARCHING...", ""); if (ns.ssid[0]) row (A_FORGET, 0, "FORGET THIS NETWORK", ""); row (A_COUNTRY, 0, "WI-FI COUNTRY", "%s", ns.country[0] ? ns.country : "auto"); }
	row (A_SFTP, 0, "ADD GAMES (SFTP)", "%s", ns.sftp == 2 ? "always" : ns.sftp == 1 ? "on" : ns.sftp < 0 ? "failed" : "off");
	if (ns.sftp > 0) { row (0, 0, " SERVER", "%s", net_ip (0, ip, sizeof ip) ? ip : "no network"); if (ns.port[0] && strcmp (ns.port, "22")) row (0, 0, " PORT", "%s", ns.port); row (0, 0, " USER", "%s", ns.user)->cs = 1; row (0, 0, " PASSWORD", "%s", ns.pass)->cs = 1; }
}
static void rows_online (void)
{
	char ip[40], g[200], h[40]; if (!net_core) { row (0, 0, "NOT IN THIS VERSION", ""); return; } const int ph = V ("phase"), role = V ("role"); j_text (j_get (nst, "peer"), h, sizeof h);
	if (ph == 4) { const char *pt = j_get (nst, "ports"); const int mine = j_num (j_at (pt, role == 1 ? 0 : 1), role); row (0, 0, "PLAYING WITH", "%s", h[0] ? h : "another player"); row (0, 0, "YOU ARE PLAYER", "%d", role == 1 ? 1 : 2); row (0, 0, "CONNECTION", "%s, %d ms", V ("relay") ? "relayed" : "direct", V ("rtt")); row (A_CHAT, 0, "CHAT", ""); row (A_PORT, 1, "TAKE PORT 1", "%s", mine == 1 ? "yours" : ""); row (A_PORT, 2, "TAKE PORT 2", "%s", mine == 2 ? "yours" : ""); row (A_LEAVE, 0, "LEAVE THE ONLINE GAME", ""); return; }
	if (ph >= 1 && ph <= 3) { const int mode = V ("mode");
		if (role == 1) { const char *q = base_of (host_rom); snprintf (g, sizeof g, "%s", q); row (0, 0, "YOUR GAME", "%.18s", no_ext (g)); j_text (j_get (nst, "code"), g, sizeof g); if (mode == 2) row (0, 0, "WAITING HERE", "%s", net_ip (0, ip, sizeof ip) ? ip : "no network"); else row (0, 0, "YOUR CODE", "%s", g[0] ? g : "..."); row (0, 0, mode == 0 ? "ANYONE CAN JOIN IN THE ROOM" : mode == 1 ? "TELL PLAYER 2 THE CODE" : "PLAYER 2: ON THIS NETWORK", ""); if (h[0]) row (0, 0, "CONNECTING", "%s", h); else row (0, 0, "PLAY ON: IT STARTS BY ITSELF", ""); }
		else { row (0, 0, "CONNECTING...", ""); if (h[0]) row (0, 0, "HOST", "%s", h); }
		row (A_LEAVE, 0, "CANCEL", ""); return; }
	if (!net_ip (0, ip, sizeof ip)) row (0, 0, "NO NETWORK YET: BUTTON 2", ""); j_text (j_get (nst, "error"), g, sizeof g); if (ph == 5 && g[0]) row (0, 0, "NOT CONNECTED:", ""), row (0, 0, "", "")->cs = 0, snprintf (R[nR - 1].l, sizeof R[nR - 1].l, " %.27s", g);
	row (A_NAME, 0, "YOUR NAME", "%s", claim_on ? "asking..." : me_name[0] ? me_name : "none yet"); { const char *q = N.game (); snprintf (g, sizeof g, "%s", q && *q ? base_of (q) : "?"); } row (0, 0, "HOST THIS GAME", "%.14s", no_ext (g)); row (A_HOST, 2, " ON THIS NETWORK", ""); row (A_HOST, 1, " INTERNET, WITH A CODE", ""); row (A_HOST, 0, " INTERNET, GAME ROOM", "");
	row (0, 0, "JOIN A GAME", ""); int k = 0; char w[60];
	for (const char *e = j_first (j_get (nst, "lan")); e && k < 12; e = j_next (e), k++) { j_text (j_get (e, "name"), g, sizeof g); j_text (j_get (e, "gamer"), h, sizeof h); j_text (j_get (e, "ip"), w, 40); mrow *r = row (A_LAN, k, "", "%.10s", h); snprintf (r->l, sizeof r->l, " %.17s", no_ext (g)); snprintf (r->to, sizeof r->to, "%.24s:%d", w, j_num (j_get (e, "port"), 7744)); }
	if (!k) row (0, 0, " ON THIS NETWORK", "none");
	k = 0; for (const char *e = j_first (j_get (j_get (nst, "room"), "g")); e && k < 30; e = j_next (e), k++) { j_text (j_at (e, 2), g, sizeof g); j_text (j_at (e, 1), h, sizeof h); mrow *r = row (A_ROOM, k, "", "%.10s", h); snprintf (r->l, sizeof r->l, " %.17s", no_ext (g)); j_text (j_at (e, 0), r->to, sizeof r->to); }
	if (!k) { const int rs = V ("room_state"); row (0, 0, " GAME ROOM", "%s", rs == 1 ? "asking..." : rs == 3 ? "no answer" : "empty"); }
	row (A_LOOK, 0, " LOOK AGAIN", ""); row (A_CODE, 0, " ENTER A CODE", ""); row (A_ADDR, 0, " ENTER AN ADDRESS", "");
}
#undef V
static int r_step (int s, int d) { for (int i = 0; i < nR; i++) { s = (s + d + nR) % nR; if (R[s].act) return s; } return s; }
static void rows_make (void)                      /* (the line chosen stays the one chosen, also when others come and go) */
{
	int *s = &r_sel[menu_tab]; static int tab = -1; mrow was = { 0 }; if (tab == menu_tab && *s < nR) was = R[*s]; tab = menu_tab; nR = 0; if (menu_tab == T_BUTTONS) rows_buttons (); else if (menu_tab == T_NET) rows_network (); else rows_online ();
	if (was.act) for (int i = 0; i < nR; i++) if (R[i].act == was.act && (was.act == A_NET || was.act == A_LAN || was.act == A_ROOM ? !strcmp (R[i].l, was.l) && !strcmp (R[i].to, was.to) : R[i].arg == was.arg)) { *s = i; break; }
	if (*s >= nR) *s = nR ? nR - 1 : 0; if (nR && !R[*s].act) *s = r_step (*s, 1);
}
static void tab_enter (void) { if (menu_tab == T_NET) { net_read (); net_cmd ("watch"); if (ns.wifi == 1) net_cmd ("scan"); } if (menu_tab == T_ONLINE && net_core) { net_used = 1; N.lan (1); if (!N.playing () && !on_play && host_mode < 0) N.room (); } }
static int can_off (void) { return ns.there; }   /* (the system's side does it) */
static void switch_off (void) { if (net_core && net_used) net_leave (); net_cmd ("poweroff"); }
static void tabs_left (void) { ty.on = 0; if (net_core && net_used) N.lan (0); }
static char t_net[68], t_kind[8]; static int t_act, t_arg; static char t_to[40]; static void row_do (int act, int arg, const char *to);
static void d_pass (const char *s) { char h[140]; const size_t n = strlen (s); if (n < 8 || n > 63) { toast ("A WI-FI PASSWORD HAS 8 TO 63 LETTERS"); return; } hex_of (s, h, sizeof h); net_cmd ("join %s %s %s", t_net, t_kind, h); snprintf (ns.join, sizeof ns.join, "connecting"); }
static void d_name (const char *s) { name_set (s); }
static void d_name_go (const char *s) { snprintf (me_name, sizeof me_name, "%.10s", s); me_ok = 0; me_save (); name_set (s); row_do (t_act, t_arg, t_to); }
static void d_code (const char *s) { if (strlen (s) == 5) net_join (s); else toast ("A CODE HAS FIVE LETTERS"); }
static void d_addr (const char *s) { net_join (s); }
static void d_chat (const char *s) { N.chat (s); toast ("%s: %s", me_name[0] ? me_name : "YOU", s); }
static void row_do (int act, int arg, const char *to)
{
	if ((act == A_HOST || act == A_LAN || act == A_ROOM || act == A_CODE || act == A_ADDR) && !me_name[0]) { t_act = act; t_arg = arg; snprintf (t_to, sizeof t_to, "%s", to); type_ask ("YOUR NAME FIRST (A-Z, 0-9)", 1, 10, "", d_name_go); return; }
	switch (act) {
	case A_WIFI: net_cmd ("wifi %s", ns.wifi ? "off" : "on"); ns.wifi = !ns.wifi; nnw = 0; break; case A_SCAN: net_cmd ("scan"); toast ("SEARCHING"); break;
	case A_NET: if (arg < nnw) { snprintf (t_net, sizeof t_net, "%s", nw[arg].hex); snprintf (t_kind, sizeof t_kind, "%s", nw[arg].kind); const int wrong = !strcmp (ns.join, "wrong") || !strcmp (ns.join, "failed"); if (!strcmp (t_net, ns.ssid)) break;
		if (!strcmp (t_kind, "open")) net_cmd ("join %s open -", t_net); else if (nw[arg].known && !wrong) net_cmd ("join %s known -", t_net); else { char q[40]; snprintf (q, sizeof q, "PASSWORD: %.18s", nw[arg].name); type_ask (q, 0, 63, "", d_pass); } } break;
	case A_FORGET: net_cmd ("forget %s", ns.ssid); break; case A_NAME: type_ask ("YOUR NAME (A-Z, 0-9)", 1, 10, me_name, d_name); break;
	case A_HOST: net_host (arg); break; case A_LAN: case A_ROOM: net_join (to); break; case A_CODE: type_ask ("THE HOST'S CODE", 1, 5, "", d_code); break; case A_ADDR: type_ask ("THE HOST'S ADDRESS", 2, 21, "", d_addr); break;
	case A_LOOK: N.room (); break; case A_LEAVE: net_leave (); break; case A_CHAT: type_ask ("CHAT", 0, 60, "", d_chat); break; case A_PORT: N.port (arg); toast ("YOU TAKE PORT %d", arg); menu_close (); break;
	case A_FN: if (b_pad () >= 0) cap_start (b_pad (), arg); break; case A_DONE: menu_close (); break;
	case A_SWAP: { const int k = b_pad (); if (k < 0) break; static const unsigned char W[5] = { 0, F_B2, F_B1, F_B4, F_B3 }; for (int s = 0; s < NS; s++) if (pad[k].map[s] >= F_B1 && pad[k].map[s] <= F_B4) pad[k].map[s] = W[pad[k].map[s]]; map_put (k); tv_held = 1; } break;
	case A_FIRST: { const int k = b_pad (); if (k < 0) break; for (int i = 0; i < nmset; i++) if (!strcmp (mset[i].key, "controllers_swap")) { memmove (mset + i, mset + i + 1, (size_t) (--nmset - i) * sizeof *mset); set_to ("controllers_swap", strcmp (fraw ("controllers_swap"), "-") ? fraw ("controllers_swap") : "off"); menu_dirty = 1; break; }   /* (the first card image's swap) */
		map_reset (k); tv_held = 1; toast ("THE BUTTONS AS AT FIRST"); } break;
	default: break; }
}
static void row_turn (int act, int d)
{
	if (act == A_PAD) { int n = 0; while (pad_of ((unsigned) n) >= 0) n++; if (n) b_pl = (b_pl + d + n) % n; }
	else if (act == A_WIFI) row_do (act, 0, "");
	else if (act == A_SFTP) { static const char *const S[3] = { "off", "now", "always" }; const int k = ns.sftp < 0 ? 1 : (ns.sftp + d + 3) % 3; net_cmd ("sftp %s", S[k]); ns.sftp = k; }
	else if (act == A_COUNTRY) { static const char *const C[] = { "auto", "AT", "AU", "BE", "BR", "CA", "CH", "CZ", "DE", "DK", "ES", "FI", "FR", "GB", "GR", "HU", "IE", "IT", "JP", "NL", "NO", "NZ", "PL", "PT", "SE", "US", "ZA" }; const int n = sizeof C / sizeof *C; int k = 0; for (int i = 0; i < n; i++) if (!strcmp (C[i], ns.country)) k = i; k = (k + d + n) % n; snprintf (ns.country, sizeof ns.country, "%s", C[k]); net_cmd ("country %s", C[k]); }
}
static void tab_tick (int p, int go)
{
	rows_make (); int *s = &r_sel[menu_tab]; if (!nR) return; if (go == 1) *s = r_step (*s, -1); else if (go == 2) *s = r_step (*s, 1); const int a = R[*s].act; if (go > 2) row_turn (a, go == 3 ? -1 : 1);
	if (p & 8) { if (a == A_SFTP || a == A_COUNTRY || a == A_PAD) row_turn (a, 1); else row_do (a, R[*s].arg, R[*s].to); }
}
/* (drawn inside the menu's panel: u a dot, w its width) */
static void tab_draw (double x, double y, double w, double u, const float *lit, const float *dim, const float *bar)
{
	rows_make (); const int s = r_sel[menu_tab], N_ = 12; if (s < r_top) r_top = s; if (s >= r_top + N_) r_top = s - N_ + 1; if (r_top > nR - N_) r_top = nR - N_; if (r_top < 0) r_top = 0; if (s > 0 && s == r_top && !R[s - 1].act) r_top--;
	{ int e = s; while (e + 1 < nR && !R[e + 1].act) e++; if (e >= r_top + N_) r_top = e - N_ + 1 < s ? e - N_ + 1 : s; }   /* (what belongs to the line chosen, below it, shown with it) */
	for (int i = r_top; i < nR && i < r_top + N_; i++) { const double ly = y + (24 + 11 * (i - r_top)) * u; const int kb = R[i].act == A_FN ? b_pad () : -1; const float *c = (i == s && R[i].act) || (kb >= 0 && pad_fn (kb, R[i].arg)) ? lit : dim; if (i == s && R[i].act) m_rect (x + 4 * u, ly - 2 * u, w - 8 * u, 11 * u, bar);
		m_case = R[i].cs; const int turn = i == s && (R[i].act == A_WIFI || R[i].act == A_SFTP || R[i].act == A_COUNTRY || R[i].act == A_PAD); m_text (x + 8 * u, ly, u, c, R[i].l); char t[40]; snprintf (t, sizeof t, turn ? "< %s >" : "%s", R[i].v); m_text (x + w - (8 + 6 * (double) strlen (t)) * u, ly, u, c, t); m_case = 0; }
	if (r_top > 0) m_text (x + w - 14 * u, y + 15 * u, u, lit, "^"); if (r_top + N_ < nR) m_text (x + w - 14 * u, y + 156 * u, u, lit, "V");
}
static void type_draw (double x, double y, double w, double u, const float *lit, const float *dim, const float *bar)
{
	m_case = 1; m_text (x + 8 * u, y + 24 * u, u, dim, ty.title); char t[40]; const size_t n = strlen (ty.b); snprintf (t, sizeof t, "%s_", n > 26 ? ty.b + n - 26 : ty.b); m_rect (x + 6 * u, y + 35 * u, w - 12 * u, 13 * u, bar); m_text (x + 9 * u, y + 38 * u, u, lit, t);
	for (int j = 0; j < 4; j++) for (int i = 0; i < 10; i++) { const double kx = x + (8 + 17.6 * i) * u, ky = y + (56 + 19 * j) * u; const int on = ty.y == j && ty.x == i; m_rect (kx, ky, 15.6 * u, 16 * u, bar); if (on) { m_rect (kx, ky, 15.6 * u, u, lit); m_rect (kx, ky + 15 * u, 15.6 * u, u, lit); m_rect (kx, ky, u, 16 * u, lit); m_rect (kx + 14.6 * u, ky, u, 16 * u, lit); } const char s[2] = { KP[ty.page][j][i], 0 }; m_text (kx + 5.3 * u, ky + 4.5 * u, u, on ? lit : dim, s); }
	m_case = 0; const char *A[4] = { ty.kind ? "-" : ty.page == 0 ? "ABC" : ty.page == 1 ? "#+=" : "abc", "SPACE", "DELETE", "DONE" };
	for (int i = 0; i < 4; i++) { const double kx = x + (8 + 44 * i) * u, ky = y + 133 * u; const int on = ty.y == 4 && ty.x == i; m_rect (kx, ky, 42 * u, 14 * u, bar); if (on) { m_rect (kx, ky, 42 * u, u, lit); m_rect (kx, ky + 13 * u, 42 * u, u, lit); m_rect (kx, ky, u, 14 * u, lit); m_rect (kx + 41 * u, ky, u, 14 * u, lit); } m_case = i == 0; m_text (kx + (21 - 3 * (double) strlen (A[i])) * u, ky + 3.5 * u, u, on ? lit : dim, A[i]); m_case = 0; }
	m_text (x + 8 * u, y + 161 * u, u, dim, "4: LETTER   1: DELETE / BACK"); m_text (x + 8 * u, y + 172 * u, u, dim, "2: ABC #+=  3: DONE");
}
static void toast_draw (double W, double H, const float *panel, const float *lit)
{
	double u = floor (fmin (W, H) / 260); if (u < 1) u = 1; const int m = (int) (fmin (W, H) * 0.92 / (6 * u)) - 2; const double t = now (); double y = H - 8 * u;
	for (int i = 2; i >= 0; i--) { if (tst_t[i] < t || !tst[i][0]) continue; const char *s = tst[i]; char ln[4][120]; int n = 0; while (*s && n < 4) { int k = (int) strlen (s); if (k > m) { k = m; while (k > m / 2 && s[k] != ' ') k--; } if (k > 118) k = 118; snprintf (ln[n++], 120, "%.*s", k, s); s += k; while (*s == ' ') s++; }
		size_t w = 0; for (int j = 0; j < n; j++) if (strlen (ln[j]) > w) w = strlen (ln[j]); y -= (n * 10 + 6) * u; const double x = (W - (double) w * 6 * u) / 2; m_rect (x - 5 * u, y, (double) w * 6 * u + 9 * u, (n * 10 + 4) * u, panel); for (int j = 0; j < n; j++) m_text (x, y + (3 + 10 * j) * u, u, lit, ln[j]); }
}
