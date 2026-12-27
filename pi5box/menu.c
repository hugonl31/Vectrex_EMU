/* menu.c - vxbox's setup menu: the screen's rotation, the picture's size and place, and the settings one wants without a PC. Drawn by vxbox itself,
 * upright as the picture is. Opened with the stick left and all four buttons for a second (F10 on a keyboard), or with the four buttons held while
 * the box starts: then with safe picture settings. The game waits meanwhile. Kept in <saves>/menu.txt, each with what settings.txt said at the time:
 * a line changed there later counts again. Included by vxbox.c.
 * Copyright (c) 2026 Hugo Bokhorst. Part of Vectrex_EMU; see LICENSE.md. */
extern GLuint glCreateShader (GLenum), glCreateProgram (void); extern void glShaderSource (GLuint, int, const char *const *, const GLint *), glCompileShader (GLuint), glAttachShader (GLuint, GLuint), glLinkProgram (GLuint), glUseProgram (GLuint);
extern void glGetProgramiv (GLuint, GLenum, GLint *), glGenBuffers (int, GLuint *), glBindBuffer (GLenum, GLuint), glBufferData (GLenum, long, const void *, GLenum), glGenVertexArrays (int, GLuint *), glBindVertexArray (GLuint);
extern void glEnableVertexAttribArray (GLuint), glVertexAttribPointer (GLuint, GLint, GLenum, unsigned char, int, const void *), glDrawArrays (GLenum, GLint, int), glEnable (GLenum), glBlendFunc (GLenum, GLenum), glViewport (GLint, GLint, int, int), glColorMask (unsigned char, unsigned char, unsigned char, unsigned char);

/* 5 x 7 letters, a column a byte, the top in bit 0; from the space to ~ */
static const unsigned char FONT[95][5] = {
	{0,0,0,0,0},{0,0,0x5F,0,0},{0,7,0,7,0},{0x14,0x7F,0x14,0x7F,0x14},{0x24,0x2A,0x7F,0x2A,0x12},{0x23,0x13,8,0x64,0x62},{0x36,0x49,0x55,0x22,0x50},{0,5,3,0,0},{0,0x1C,0x22,0x41,0},{0,0x41,0x22,0x1C,0},{0x14,8,0x3E,8,0x14},{8,8,0x3E,8,8},{0,0x50,0x30,0,0},{8,8,8,8,8},{0,0x60,0x60,0,0},{0x20,0x10,8,4,2},
	{0x3E,0x51,0x49,0x45,0x3E},{0,0x42,0x7F,0x40,0},{0x42,0x61,0x51,0x49,0x46},{0x21,0x41,0x45,0x4B,0x31},{0x18,0x14,0x12,0x7F,0x10},{0x27,0x45,0x45,0x45,0x39},{0x3C,0x4A,0x49,0x49,0x30},{1,0x71,9,5,3},{0x36,0x49,0x49,0x49,0x36},{6,0x49,0x49,0x29,0x1E},{0,0x36,0x36,0,0},{0,0x56,0x36,0,0},{8,0x14,0x22,0x41,0},{0x14,0x14,0x14,0x14,0x14},{0,0x41,0x22,0x14,8},{2,1,0x51,9,6},
	{0x32,0x49,0x79,0x41,0x3E},{0x7E,0x11,0x11,0x11,0x7E},{0x7F,0x49,0x49,0x49,0x36},{0x3E,0x41,0x41,0x41,0x22},{0x7F,0x41,0x41,0x22,0x1C},{0x7F,0x49,0x49,0x49,0x41},{0x7F,9,9,9,1},{0x3E,0x41,0x49,0x49,0x7A},{0x7F,8,8,8,0x7F},{0,0x41,0x7F,0x41,0},{0x20,0x40,0x41,0x3F,1},{0x7F,8,0x14,0x22,0x41},{0x7F,0x40,0x40,0x40,0x40},{0x7F,2,0xC,2,0x7F},{0x7F,4,8,0x10,0x7F},{0x3E,0x41,0x41,0x41,0x3E},
	{0x7F,9,9,9,6},{0x3E,0x41,0x51,0x21,0x5E},{0x7F,9,0x19,0x29,0x46},{0x46,0x49,0x49,0x49,0x31},{1,1,0x7F,1,1},{0x3F,0x40,0x40,0x40,0x3F},{0x1F,0x20,0x40,0x20,0x1F},{0x3F,0x40,0x38,0x40,0x3F},{0x63,0x14,8,0x14,0x63},{7,8,0x70,8,7},{0x61,0x51,0x49,0x45,0x43},{0,0x7F,0x41,0x41,0},{2,4,8,0x10,0x20},{0,0x41,0x41,0x7F,0},{4,2,1,2,4},{0x40,0x40,0x40,0x40,0x40},
	{0,1,2,4,0},{0x20,0x54,0x54,0x54,0x78},{0x7F,0x48,0x44,0x44,0x38},{0x38,0x44,0x44,0x44,0x20},{0x38,0x44,0x44,0x48,0x7F},{0x38,0x54,0x54,0x54,0x18},{8,0x7E,9,1,2},{0xC,0x52,0x52,0x52,0x3E},{0x7F,8,4,4,0x78},{0,0x44,0x7D,0x40,0},{0x20,0x40,0x44,0x3D,0},{0x7F,0x10,0x28,0x44,0},{0,0x41,0x7F,0x40,0},{0x7C,4,0x18,4,0x78},{0x7C,8,4,4,0x78},{0x38,0x44,0x44,0x44,0x38},
	{0x7C,0x14,0x14,0x14,8},{8,0x14,0x14,0x18,0x7C},{0x7C,8,4,4,8},{0x48,0x54,0x54,0x54,0x20},{4,0x3F,0x44,0x40,0x20},{0x3C,0x40,0x40,0x20,0x7C},{0x1C,0x20,0x40,0x20,0x1C},{0x3C,0x40,0x30,0x40,0x3C},{0x44,0x28,0x10,0x28,0x44},{0xC,0x50,0x50,0x50,0x3C},{0x44,0x64,0x54,0x4C,0x44},{0,8,0x36,0x41,0},{0,0,0x7F,0,0},{0,0x41,0x36,8,0},{8,4,8,0x10,8} };

static float *mv; static int mvn, mvc; static int m_rot, m_case;   /* (m_case: small letters as they are - a name, a password; else all capitals) */
static int rot_of (const char *s) { const int v = atoi (s); return v == 90 ? 1 : v == 180 ? 2 : v == 270 ? 3 : 0; }
/* a rectangle, in pixels of the screen as it is looked at (turned with the picture), y down */
static void m_rect (double x, double y, double w, double h, const float *c)
{
	const double W = m_rot & 1 ? shh : sw, H = m_rot & 1 ? sw : shh; const double X[6] = { x, x + w, x, x, x + w, x + w }, Y[6] = { y, y, y + h, y + h, y, y + h };
	if (mvn + 36 > mvc) { mvc = mvc ? mvc * 2 : 16384; float *n = realloc (mv, (size_t) mvc * sizeof *n); if (!n) { mvc /= 2; return; } mv = n; }
	for (int i = 0; i < 6; i++) { const float a = (float) (X[i] / W * 2 - 1), b = (float) (1 - Y[i] / H * 2); float *o = mv + mvn; mvn += 6;
		o[0] = m_rot == 1 ? -b : m_rot == 2 ? -a : m_rot == 3 ? b : a; o[1] = m_rot == 1 ? a : m_rot == 2 ? -b : m_rot == 3 ? -a : b; memcpy (o + 2, c, 16); }
}
static void m_text (double x, double y, double u, const float *c, const char *s)
{
	for (; *s; s++, x += 6 * u) { int k = !m_case && *s >= 'a' && *s <= 'z' ? *s - 32 : *s; if (k < 32 || k > 126) k = '?'; const unsigned char *g = FONT[k - 32];
		for (int i = 0; i < 5; i++) for (int j = 0; j < 7; ) { if (!(g[i] >> j & 1)) { j++; continue; } int e = j; while (e < 7 && g[i] >> e & 1) e++; m_rect (x + i * u, y + j * u, u, (e - j) * u, c); j = e; } }
}
static void m_flush (void)
{
	static GLuint pr, vb, va; static int bad; if (!mvn || bad) { mvn = 0; return; }
	if (!pr) { const char *v = "#version 300 es\nlayout(location=0) in vec2 p; layout(location=1) in vec4 c; out vec4 k; void main() { k = c; gl_Position = vec4(p, 0.0, 1.0); }", *f = "#version 300 es\nprecision mediump float; in vec4 k; out vec4 o; void main() { o = k; }";
		const GLuint a = glCreateShader (0x8B31), b = glCreateShader (0x8B30); glShaderSource (a, 1, &v, NULL); glCompileShader (a); glShaderSource (b, 1, &f, NULL); glCompileShader (b); pr = glCreateProgram (); glAttachShader (pr, a); glAttachShader (pr, b); glLinkProgram (pr);
		GLint ok = 0; glGetProgramiv (pr, 0x8B82, &ok); if (!ok) { say ("the menu's shader: not linked"); bad = 1; mvn = 0; return; } glGenBuffers (1, &vb); glGenVertexArrays (1, &va); }
	glBindFramebuffer (0x8D40, 0); glViewport (0, 0, sw, shh); glDisable (0x0C11); glDisable (0x0B71); glDisable (0x0B44); glColorMask (1, 1, 1, 1); glEnable (0x0BE2); glBlendFunc (0x0302, 0x0303);
	glUseProgram (pr); glBindVertexArray (va); glBindBuffer (0x8892, vb); glBufferData (0x8892, (long) mvn * 4, mv, 0x88E0); glEnableVertexAttribArray (0); glEnableVertexAttribArray (1);
	glVertexAttribPointer (0, 2, 0x1406, 0, 24, (void *) 0); glVertexAttribPointer (1, 4, 0x1406, 0, 24, (void *) 8); glDrawArrays (4, 0, mvn / 6);
	glDisable (0x0BE2); glBindVertexArray (0); glBindBuffer (0x8892, 0); glUseProgram (0); mvn = 0;
}

/* ---- the settings it changes: three tabs of them; the buttons', the network's and the online game's are net.c's */
enum { T_SCREEN, T_LOOK, T_VECTREX, T_BUTTONS, T_NET, T_ONLINE, T_N };
static const char *const TN[T_N] = { "SCREEN", "LOOK", "VECTREX", "BUTTONS", "NETWORK", "ONLINE" };
enum { M_ROT, M_SIZE, M_X, M_Y, M_SPEED, M_DEF1, M_DONE1, M_LINES, M_GLOW, M_GLOWL, M_OVL, M_TINT, M_PRINT, M_ROOM, M_DEF2, M_DONE2,
	M_VOL, M_BUZZ, M_SPK, M_START, M_INTRO, M_GAMES, M_SAVE, M_LOAD, M_RESET, M_OFF, M_DEF3, M_DONE3, M_N };
#define X2 "0x|0.25x|0.5x|0.75x|1x|1.25x|1.5x|1.75x|2x"
/* (vals: the values one after the other, says: what the menu calls them, where that is something else; without vals a number lo .. hi. No key: an action) */
static const struct { int tab; const char *name, *key, *def, *vals, *says; int lo, hi, step; } MI[M_N] = {
	{ T_SCREEN, "ROTATION", "rotate", "off", "off|90|180|270", "0|90|180|270", 0, 0, 0 }, { T_SCREEN, "PICTURE SIZE", "picture_size", "100", NULL, NULL, 40, 130, 1 }, { T_SCREEN, "MOVE LEFT / RIGHT", "picture_x", "0", NULL, NULL, -50, 50, 1 },
	{ T_SCREEN, "MOVE UP / DOWN", "picture_y", "0", NULL, NULL, -50, 50, 1 }, { T_SCREEN, "SHOW SPEED", "show_speed", "off", "off|on", NULL, 0, 0, 0 }, { T_SCREEN, "THIS PAGE AS AT FIRST", NULL, NULL, NULL, NULL, 0, 0, 0 }, { T_SCREEN, "DONE", NULL, NULL, NULL, NULL, 0, 0, 0 },
	{ T_LOOK, "LINES", "tube_look", "Bright", "Bright|Medium|Vectrex", "bright|medium|as real", 0, 0, 0 }, { T_LOOK, "AFTERGLOW", "afterglow", "1.1x", "off|0.1x|0.3x|0.6x|0.9x|1.1x|1.2x", "off|very short|short|medium|long|as real|longer", 0, 0, 0 },
	{ T_LOOK, "AFTERGLOW LIGHT", "trail_bright", "1x", "0.5x|0.75x|1x|1.25x|1.5x|2x|3x", NULL, 0, 0, 0 }, { T_LOOK, "OVERLAY", "overlay", "on", "off|on", NULL, 0, 0, 0 }, { T_LOOK, "OVERLAY COLOUR", "ov_tint", "1x", X2, NULL, 0, 0, 0 },
	{ T_LOOK, "OVERLAY ARTWORK", "ov_print", "1x", X2, NULL, 0, 0, 0 }, { T_LOOK, "ROOM LIGHT", "room", "1x", "off|0.5x|0.75x|1x|1.25x|1.5x|1.75x|2x", NULL, 0, 0, 0 }, { T_LOOK, "THIS PAGE AS AT FIRST", NULL, NULL, NULL, NULL, 0, 0, 0 }, { T_LOOK, "DONE", NULL, NULL, NULL, NULL, 0, 0, 0 },
	{ T_VECTREX, "VOLUME", "volume", "100", NULL, NULL, 0, 100, 5 }, { T_VECTREX, "BUZZ", "buzz_vol", "1x", X2, "off|25%|50%|75%|100%|125%|150%|175%|200%", 0, 0, 0 }, { T_VECTREX, "SMALL SPEAKER SOUND", "speaker", "on", "off|on", NULL, 0, 0, 0 },
	{ T_VECTREX, "START WITH", "start", "Mine Storm", "Mine Storm|last", "Mine Storm|last game", 0, 0, 0 }, { T_VECTREX, "SKIP THE INTRO", "skip_intro", "off", "off|on", NULL, 0, 0, 0 },
	{ T_VECTREX, "THE GAMES LIST", NULL, NULL, NULL, NULL, 0, 0, 0 }, { T_VECTREX, "SAVE STATE", NULL, NULL, NULL, NULL, 0, 0, 0 }, { T_VECTREX, "LOAD STATE", NULL, NULL, NULL, NULL, 0, 0, 0 }, { T_VECTREX, "RESET BUTTON", NULL, NULL, NULL, NULL, 0, 0, 0 }, { T_VECTREX, "SWITCH OFF", NULL, NULL, NULL, NULL, 0, 0, 0 }, { T_VECTREX, "THIS PAGE AS AT FIRST", NULL, NULL, NULL, NULL, 0, 0, 0 }, { T_VECTREX, "DONE", NULL, NULL, NULL, NULL, 0, 0, 0 } };
static kv mset[40], fset[200]; static int nmset, nfset; static int menu_on, menu_sel, menu_run, menu_dirty, menu_safe, menu_tab;   /* (menu_sel: -1 none yet) */ static double pic_k = 1, pic_x, pic_y; static int show_speed; static char speed_txt[64]; static int mute;
static int m_wait = 1; static double off_ask, gone_t, peek_t;   /* (m_wait: nothing counts until stick and buttons have been let go) */
static const char *fraw (const char *k) { kv *o = kfind (fset, nfset, k); return o ? o->val : "-"; }
/* (what settings.txt says; the buzz has two lines there: on / off, and how loud) */
static const char *fval (const char *k) { static char t[60]; if (strcmp (k, "buzz_vol")) return fraw (k); snprintf (t, sizeof t, "%.20s/%.20s", fraw ("buzz"), fraw (k)); return t; }
static void menu_files (char *o, size_t n, const char *f) { snprintf (o, n, "%s/%s", save_dir, f); }
static void set_to (const char *k, const char *v) { kv *o = kfind (set, nset, k); if (!o) { if (nset >= 200) return; o = &set[nset++]; snprintf (o->key, sizeof o->key, "%s", k); } snprintf (o->val, sizeof o->val, "%s", v); }
/* (once, after settings.txt: the menu's values over it, except where the file's line has changed since) */
static void menu_load (void)
{
	char f[1200]; memcpy (fset, set, sizeof set); nfset = nset; if (!strcasecmp (mine ("buzz", "on"), "off")) set_to ("buzz_vol", "0x"); set_to ("buzz", "on");   /* (off: the menu's volume 0) */
	menu_files (f, sizeof f, "safe_start"); menu_safe = !access (f, F_OK);
	if (menu_safe) { if (unlink (f)) { } say ("safe picture settings, the menu open"); set_to ("screen", "auto"); set_to ("size", "auto"); for (int i = M_ROT; i <= M_Y; i++) set_to (MI[i].key, MI[i].def); menu_on = 1; menu_sel = -1; return; }   /* (the controllers' buttons as at first too) */
	bt_load ();
	menu_files (f, sizeof f, "menu.txt"); kv t[40]; int n = 0; memset (t, 0, sizeof t); kread (f, t, &n, 40);
	for (int i = 0; i < n; i++) { char *b = strstr (t[i].val, " | "); if (!b) continue; *b = 0; if (strcmp (b + 3, fval (t[i].key))) continue;
		if (!strcmp (t[i].key, "buzz")) { strcpy (t[i].key, "buzz_vol"); strcpy (t[i].val, !strcasecmp (t[i].val, "off") ? "0x" : "1x"); }   /* (the first card image's: on / off) */
		int known = !strcmp (t[i].key, "controllers_swap"); for (int j = 0; j < M_N; j++) known |= MI[j].key && !strcmp (MI[j].key, t[i].key);
		if (known) { mset[nmset++] = t[i]; set_to (t[i].key, t[i].val); } }
}
static void menu_save (void)
{
	if (!menu_dirty) return; menu_dirty = 0; char f[1200], t[1210]; menu_files (f, sizeof f, "menu.txt"); snprintf (t, sizeof t, "%s.new", f); FILE *o = fopen (t, "wb"); if (!o) return;
	for (int i = 0; i < nmset; i++) fprintf (o, "%s = %s | %s\n", mset[i].key, mset[i].val, fval (mset[i].key));
	fflush (o); fsync (fileno (o)); fclose (o); if (rename (t, f)) { }
}
/* (the picture's height the core draws: what the Pi 5 does 60 times a second, larger screens get it enlarged) */
static void pic_height (void)
{
	const int cap = rot_of (mine ("rotate", "off")) & 1 ? 600 : 800; if (strcasecmp (fval ("size"), "auto") && strcmp (fval ("size"), "-") && !menu_safe) return;
	char z[20] = "auto"; if (shh > cap) snprintf (z, sizeof z, "%d px", cap); set_to ("size", z);
}
static void menu_values (void) { pic_k = fmin (fmax (atof (mine ("picture_size", "100")) / 100, 0.4), 1.3); pic_x = atof (mine ("picture_x", "0")) / 200; pic_y = atof (mine ("picture_y", "0")) / 200;   /* (half per cents of the screen's height) */
	 avol = mute ? 0 : fmin (fmax (atof (mine ("volume", "100")) / 100, 0), 1); show_speed = !strcasecmp (mine ("show_speed", "off"), "on"); m_rot = rot_of (mine ("rotate", "off")); }
static void menu_keep (const char *k, const char *v) { set_to (k, v); kv *o = kfind (mset, nmset, k); if (!o && nmset < 40) { o = &mset[nmset++]; snprintf (o->key, sizeof o->key, "%s", k); } if (o) snprintf (o->val, sizeof o->val, "%s", v); menu_dirty = 1; }
/* (the overlay switched with its shortcut: the menu's setting too - or the next change here would switch it back) */
static void menu_note (const char *k, const char *v) { if (strcmp (k, "vectrex_emu_overlay") || !strcasecmp (mine ("overlay", "on"), v)) return; menu_keep ("overlay", v); menu_save (); }
static void menu_put (int i, const char *v)
{
	const char *k = MI[i].key; if (!strcmp (mine (k, MI[i].def), v)) return; menu_keep (k, v);
	pic_height (); opts_again (); menu_values (); menu_run = 14; if (MI[i].tab == T_LOOK) peek_t = now () + 1.6;   /* (the game a moment on: the picture as it is now) */
}
/* (a value's place in a list, the text of a place) */
static int in_list (const char *l, const char *v) { int n = 0; for (const char *p = l; p; n++) { const char *e = strchr (p, '|'); const size_t m = e ? (size_t) (e - p) : strlen (p); if (!strncasecmp (p, v, m) && (!v[m] || v[m] == ' ')) return n; p = e ? e + 1 : NULL; } return -1; }
static void of_list (const char *l, int k, char *o, size_t n) { while (k-- > 0 && l) { l = strchr (l, '|'); if (l) l++; } snprintf (o, n, "%.*s", l ? (int) strcspn (l, "|") : 0, l ? l : ""); }
static void menu_change (int i, int d)
{
	const char *c = mine (MI[i].key, MI[i].def); char v[40];
	if (!MI[i].vals) { int n = atoi (c) + d * MI[i].step; n = n < MI[i].lo ? MI[i].lo : n > MI[i].hi ? MI[i].hi : n; snprintf (v, sizeof v, "%d", n); menu_put (i, v); return; }
	int n = 1, at = in_list (MI[i].vals, c); for (const char *p = MI[i].vals; *p; p++) n += *p == '|'; if (at < 0) at = in_list (MI[i].vals, MI[i].def);
	const int round = n < 5; at = round ? (at + d + n) % n : at + d < 0 ? 0 : at + d >= n ? n - 1 : at + d; of_list (MI[i].vals, at, v, sizeof v); menu_put (i, v);   /* (few: round and round; more, or less: to its end) */
}
static void menu_says (int i, char *o, size_t n)
{
	const char *v = mine (MI[i].key, MI[i].def); const int at = MI[i].vals ? in_list (MI[i].vals, v) : -1; const size_t m = strlen (v);
	if (at >= 0 && MI[i].says) of_list (MI[i].says, at, o, n); else if (m > 1 && v[m - 1] == 'x') snprintf (o, n, "%.0f%%", atof (v) * 100); else snprintf (o, n, "%.12s%s", v, i == M_SIZE || i == M_VOL ? "%" : "");
}
static void tab_enter (void), tabs_left (void), tab_tick (int p, int go), type_tick (int p, int go), menu_paused (int on), switch_off (void), tv_send (int id), state_save (void), state_load (void); static int typing (void), can_off (void);
static void menu_open (void) { menu_on = 1; menu_sel = -1; menu_tab = 0; tv_held = m_wait = 1; off_ask = peek_t = 0; menu_paused (1); say ("the setup menu"); }
static void menu_close (void) { menu_on = 0; tv_held = 1; menu_save (); tabs_left (); menu_paused (0); say ("the setup menu closed"); }
static int m_first (int tab) { int i = 0; while (i < M_N && MI[i].tab != tab) i++; return i; }
static int m_count (int tab) { int n = 0; for (int i = 0; i < M_N; i++) n += MI[i].tab == tab; return n; }
static void menu_go (int d) { menu_tab = (menu_tab + d + T_N) % T_N; menu_sel = menu_tab < T_BUTTONS ? m_first (menu_tab) : 0; off_ask = peek_t = 0; tab_enter (); }
/* (once a refresh while it is open: b the four buttons' bits, x y the stick) */
static void menu_tick (int b, int x, int y)
{
	static int was = 15, dir; static double next, rest, since; const double t = now ();
	const int d = abs (y) >= abs (x) ? (y < -16384 ? 1 : y > 16384 ? 2 : 0) : (x < -16384 ? 3 : x > 16384 ? 4 : 0); int go = 0;
	/* (just opened, with the stick held to the left: it counts once stick and buttons have been let go for a moment. A stick that never comes back to
	 *  its middle: after three seconds, from its next move on) */
	if (m_wait) { if (m_wait == 1) { m_wait = 2; rest = 0; since = t; } if (b) since = t; if (b || d) rest = 0; else if (!rest) rest = t; was = b; dir = d; next = 1e18; if ((rest && t - rest > 0.15) || t - since > 3) m_wait = 0; return; }
	if (gone_t) { if (b & 1 && t - gone_t > 20) { gone_t = off_ask = 0; tv_held = 1; } return; }
	if (tv_held) { was = b; dir = d; next = 1e18; return; }
	if (d != dir) { dir = d; next = t + 0.4; go = d; } else if (d && t >= next) { next = t + 0.09; go = d; }
	const int p = b & ~was; was = b;
	if (typing ()) { type_tick (p, go); return; }
	if (p & 1) { menu_close (); return; }
	if (p & 6) { menu_go (p & 2 ? -1 : 1); return; }
	if (menu_tab >= T_BUTTONS) { tab_tick (p, go); return; }
	const int f = m_first (menu_tab), n = m_count (menu_tab);
	if (menu_sel < 0) { if (go == 3 || go == 4) menu_go (go == 3 ? -1 : 1); else if (go || p & 8) menu_sel = go == 1 ? f + n - 1 : f; return; }   /* (nothing chosen yet: nothing to change) */
	if (go || (p && menu_sel != M_OFF)) off_ask = 0;
	if (go == 1) { menu_sel = f + (menu_sel - f + n - 1) % n; peek_t = 0; } else if (go == 2) { menu_sel = f + (menu_sel - f + 1) % n; peek_t = 0; } else if (go && MI[menu_sel].key) menu_change (menu_sel, go == 3 ? -1 : 1);
	if (p & 8) switch (menu_sel) {
	case M_DONE1: case M_DONE2: case M_DONE3: menu_close (); break;
	case M_DEF1: case M_DEF2: case M_DEF3: for (int i = f; i < f + n; i++) if (MI[i].key) menu_put (i, MI[i].def); peek_t = 0; break;
	case M_GAMES: menu_close (); tv_send (core_btn ("vectrex_emu_btn_browser", 2)); break; case M_RESET: menu_close (); tv_send (core_btn ("vectrex_emu_btn_reset", 14)); break;
		case M_SAVE: menu_close (); state_save (); break; case M_LOAD: menu_close (); state_load (); break;
	case M_OFF: if (!can_off ()) break; if (!off_ask || t - off_ask > 6) { off_ask = t; break; } menu_save (); gone_t = t; say ("switching off"); switch_off (); break;
	default: if (MI[menu_sel].vals) menu_change (menu_sel, 1); }
}
static void tab_draw (double x, double y, double w, double u, const float *lit, const float *dim, const float *bar), type_draw (double x, double y, double w, double u, const float *lit, const float *dim, const float *bar), toast_draw (double W, double H, const float *panel, const float *lit);
static void menu_draw (void)
{
	static const float PANEL[4] = { 0.01f, 0.02f, 0.05f, 0.9f }, EDGE[4] = { 0.35f, 0.65f, 1, 1 }, LIT[4] = { 0.85f, 0.95f, 1, 1 }, DIM[4] = { 0.4f, 0.62f, 0.9f, 1 }, BAR[4] = { 0.1f, 0.25f, 0.55f, 0.9f };
	const double W = m_rot & 1 ? shh : sw, H = m_rot & 1 ? sw : shh;
	if (show_speed && !menu_on) { double u = floor (fmin (W, H) / 260); if (u < 1) u = 1; const double w = strlen (speed_txt) * 6 * u; m_rect (0, 0, w + 6 * u, 13 * u, PANEL); m_text (3 * u, 3 * u, u, LIT, speed_txt); }
	/* (in the middle of the picture and no larger than it: a case may cover the screen's edge) */
	if (menu_on) { const double pk = fmin (pic_k, 1), hh = shh; double u = fmin (W / 200, H / 196) * pk; if (have) { const double q = fmin ((double) sw / fw, (double) shh / fh) * pk; u = fmin (u, fmin ((m_rot & 1 ? fh : fw) * q / 192, (m_rot & 1 ? fw : fh) * q / 188)); } if (u >= 2) u = floor (u);
		const int peek = menu_tab == T_LOOK && menu_sel >= 0 && MI[menu_sel].key && now () < peek_t; const double w = 190 * u, h = (peek ? 15 : 186) * u, x = floor ((W - w) / 2 + pic_x * hh), y = floor ((H - 186 * u) / 2 - pic_y * hh) + (peek ? 171 * u : 0);
		if (menu_tab == T_SCREEN && menu_sel <= M_Y && have) { const double q = fmin ((double) sw / fw, (double) shh / fh) * pic_k, pw = (m_rot & 1 ? fh : fw) * q, ph = (m_rot & 1 ? fw : fh) * q, px = (W - pw) / 2 + pic_x * hh, py = (H - ph) / 2 - pic_y * hh, z = 3;   /* (the picture's edge while it is fitted) */
			m_rect (px, py, pw, z, EDGE); m_rect (px, py + ph - z, pw, z, EDGE); m_rect (px, py, z, ph, EDGE); m_rect (px + pw - z, py, z, ph, EDGE); }
		m_rect (x, y, w, h, PANEL); m_rect (x, y, w, u, EDGE); m_rect (x, y + h - u, w, u, EDGE); m_rect (x, y, u, h, EDGE); m_rect (x + w - u, y, u, h, EDGE);
		if (gone_t) { m_text (x + 8 * u, y + 40 * u, u, LIT, "SWITCHING OFF ..."); m_text (x + 8 * u, y + 62 * u, u, DIM, "THE POWER CAN GO ONCE THE"); m_text (x + 8 * u, y + 73 * u, u, DIM, "GREEN LIGHT IS OUT."); if (now () - gone_t > 20) m_text (x + 8 * u, y + 95 * u, u, LIT, "IT DID NOT WORK: BUTTON 1"); m_flush (); return; }
		/* (the tab in the middle, the ones beside it at its sides with their buttons, a dot for each) */
		if (!peek) { const char *a = TN[(menu_tab + T_N - 1) % T_N], *b = TN[menu_tab], *c = TN[(menu_tab + 1) % T_N]; const double bw = 6 * (double) strlen (b) * u, bx = x + (w - bw) / 2; char t[20]; m_rect (bx - 5 * u, y + 4 * u, bw + 9 * u, 11 * u, BAR); m_text (bx, y + 6 * u, u, LIT, b);
			snprintf (t, sizeof t, "2 %s", a); m_text (x + 6 * u, y + 6 * u, u, DIM, t); snprintf (t, sizeof t, "%s 3", c); m_text (x + w - (5 + 6 * (double) strlen (t)) * u, y + 6 * u, u, DIM, t); for (int i = 0; i < T_N; i++) m_rect (x + w / 2 + (6 * (i - (T_N - 1) / 2.0) - 1.5) * u, y + 17 * u, 3 * u, 2 * u, i == menu_tab ? LIT : BAR); }
		if (typing ()) type_draw (x, y, w, u, LIT, DIM, BAR); else { if (menu_tab >= T_BUTTONS) tab_draw (x, y, w, u, LIT, DIM, BAR); else { const int f = m_first (menu_tab), n = m_count (menu_tab); for (int i = f; i < f + n; i++) { if (peek && i != menu_sel) continue; const int on = i == menu_sel, ask = i == M_OFF && off_ask && now () - off_ask < 6;
				const double ly = y + (peek ? 4 : 24 + 11 * (i - f)) * u; const float *c = on ? LIT : DIM; if (on) m_rect (x + 4 * u, ly - 2 * u, w - 8 * u, 11 * u, BAR); m_text (x + 8 * u, ly, u, c, i == M_OFF && !can_off () ? "SWITCH OFF: NOT HERE" : ask ? "REALLY? BUTTON 4 ONCE MORE" : MI[i].name);
				if (MI[i].key) { char v[40], t[60]; menu_says (i, v, sizeof v); snprintf (t, sizeof t, on ? "< %s >" : "%s", v); m_text (x + w - (8 + 6 * (double) strlen (t) - (on ? 0 : -12)) * u, ly, u, c, t); } } }
		if (cap.on) { m_text (x + 8 * u, y + 161 * u, u, LIT, "PRESS THE BUTTON FOR IT"); m_text (x + 8 * u, y + 172 * u, u, DIM, "STICK LEFT: NONE"); } else if (!peek) { m_text (x + 8 * u, y + 161 * u, u, DIM, menu_tab == T_BUTTONS ? "4, THEN PRESS A NEW BUTTON" : menu_sel < 0 && menu_tab < T_BUTTONS ? "STICK UP / DOWN: CHOOSE" : "STICK: CHOOSE AND CHANGE"); m_text (x + 8 * u, y + 172 * u, u, DIM, "4: OK  1: BACK  2 / 3: TABS"); } } }
	toast_draw (W, H, PANEL, LIT);
	m_flush ();
}
