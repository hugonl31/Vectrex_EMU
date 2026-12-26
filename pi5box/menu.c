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

/* ---- the settings it changes */
enum { M_ROT, M_SIZE, M_X, M_Y, M_OVL, M_LOOK, M_VOL, M_BUZZ, M_START, M_SPEED, M_DEF, M_DONE, M_N };
static const struct { const char *name, *key, *def, *vals; int lo, hi, step; } MI[M_N] = {
	{ "ROTATION", "rotate", "off", "off|90|180|270", 0, 0, 0 }, { "PICTURE SIZE", "picture_size", "100", NULL, 40, 130, 1 }, { "MOVE LEFT / RIGHT", "picture_x", "0", NULL, -50, 50, 1 }, { "MOVE UP / DOWN", "picture_y", "0", NULL, -50, 50, 1 },
	{ "OVERLAY", "overlay", "on", "on|off", 0, 0, 0 }, { "LINES", "tube_look", "Bright", "Bright|Medium|Vectrex", 0, 0, 0 }, { "VOLUME", "volume", "100", NULL, 0, 100, 5 }, { "VECTREX HUM", "buzz", "on", "on|off", 0, 0, 0 },
	{ "START WITH", "start", "Mine Storm", "Mine Storm|last", 0, 0, 0 }, { "SHOW SPEED", "show_speed", "off", "off|on", 0, 0, 0 }, { "ALL AS AT FIRST", NULL, NULL, NULL, 0, 0, 0 }, { "DONE", NULL, NULL, NULL, 0, 0, 0 } };
static kv mset[20], fset[200]; static int nmset, nfset; static int menu_on, menu_sel, menu_run, menu_dirty, menu_safe, menu_tab;   /* (menu_tab: 0 the settings here, 1 the network, 2 online: net.c) */ static double pic_k = 1, pic_x, pic_y; static int show_speed; static char speed_txt[64];
static const char *fval (const char *k) { kv *o = kfind (fset, nfset, k); return o ? o->val : "-"; }
static void menu_files (char *o, size_t n, const char *f) { snprintf (o, n, "%s/%s", save_dir, f); }
static void set_to (const char *k, const char *v) { kv *o = kfind (set, nset, k); if (!o) { if (nset >= 200) return; o = &set[nset++]; snprintf (o->key, sizeof o->key, "%s", k); } snprintf (o->val, sizeof o->val, "%s", v); }
/* (once, after settings.txt: the menu's values over it, except where the file's line has changed since) */
static void menu_load (void)
{
	char f[1200]; memcpy (fset, set, sizeof set); nfset = nset; menu_files (f, sizeof f, "safe_start"); menu_safe = !access (f, F_OK);
	if (menu_safe) { if (unlink (f)) { } say ("safe picture settings, the menu open"); set_to ("screen", "auto"); set_to ("size", "auto"); for (int i = M_ROT; i <= M_Y; i++) set_to (MI[i].key, MI[i].def); menu_on = 1; return; }
	menu_files (f, sizeof f, "menu.txt"); kv t[20]; int n = 0; memset (t, 0, sizeof t); kread (f, t, &n, 20);
	for (int i = 0; i < n; i++) { char *b = strstr (t[i].val, " | "); if (!b) continue; *b = 0; if (strcmp (b + 3, fval (t[i].key))) continue; int known = 0; for (int j = 0; j < M_DEF; j++) known |= !strcmp (MI[j].key, t[i].key);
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
	 avol = fmin (fmax (atof (mine ("volume", "100")) / 100, 0), 1); show_speed = !strcasecmp (mine ("show_speed", "off"), "on"); m_rot = rot_of (mine ("rotate", "off")); }
static void menu_put (int i, const char *v)
{
	const char *k = MI[i].key; if (!strcmp (mine (k, MI[i].def), v)) return; set_to (k, v); kv *o = kfind (mset, nmset, k); if (!o && nmset < 20) { o = &mset[nmset++]; snprintf (o->key, sizeof o->key, "%s", k); } if (o) snprintf (o->val, sizeof o->val, "%s", v);
	menu_dirty = 1; pic_height (); opts_again (); menu_values (); menu_run = 14;   /* (the game a moment on: the picture as it is now) */
}
static void menu_change (int i, int d)
{
	const char *c = mine (MI[i].key, MI[i].def); char v[40];
	if (!MI[i].vals) { int n = atoi (c) + d * MI[i].step; n = n < MI[i].lo ? MI[i].lo : n > MI[i].hi ? MI[i].hi : n; snprintf (v, sizeof v, "%d", n); menu_put (i, v); return; }
	char l[80], *a[6]; int n = 0, at = 0; snprintf (l, sizeof l, "%s", MI[i].vals); for (char *p = strtok (l, "|"); p && n < 6; p = strtok (NULL, "|")) { if (!strncasecmp (p, c, strlen (p))) at = n; a[n++] = p; }
	menu_put (i, a[(at + d + n) % n]);
}
static void tab_enter (void), tabs_left (void), tab_tick (int p, int go), type_tick (int p, int go), menu_paused (int on); static int typing (void);
static void menu_open (void) { menu_on = 1; menu_sel = menu_tab = 0; tv_held = 1; menu_paused (1); say ("the setup menu"); }
static void menu_close (void) { menu_on = 0; tv_held = 1; menu_save (); tabs_left (); menu_paused (0); say ("the setup menu closed"); }
/* (once a refresh while it is open: b the four buttons' bits, x y the stick) */
static void menu_tick (int b, int x, int y)
{
	static int was = 15, dir; static double next; const double t = now (); if (tv_held) { was = b; return; }
	const int d = abs (y) >= abs (x) ? (y < -16384 ? 1 : y > 16384 ? 2 : 0) : (x < -16384 ? 3 : x > 16384 ? 4 : 0); int go = 0;
	if (d != dir) { dir = d; next = t + 0.4; go = d; } else if (d && t >= next) { next = t + 0.09; go = d; }
	const int p = b & ~was; was = b;
	if (typing ()) { type_tick (p, go); return; }
	if (p & 1) { menu_close (); return; }
	if (p & 6) { menu_tab = (menu_tab + (p & 2 ? 2 : 1)) % 3; tab_enter (); return; }
	if (menu_tab) { tab_tick (p, go); return; }
	if (go == 1) menu_sel = (menu_sel + M_N - 1) % M_N; else if (go == 2) menu_sel = (menu_sel + 1) % M_N; else if (go && menu_sel < M_DEF) menu_change (menu_sel, go == 3 ? -1 : 1);
	if (p & 8) { if (menu_sel == M_DONE) menu_close (); else if (menu_sel == M_DEF) { for (int i = 0; i < M_DEF; i++) menu_put (i, MI[i].def); } else if (MI[menu_sel].vals) menu_change (menu_sel, 1); }
}
static void tab_draw (double x, double y, double w, double u, const float *lit, const float *dim, const float *bar), type_draw (double x, double y, double w, double u, const float *lit, const float *dim, const float *bar), toast_draw (double W, double H, const float *panel, const float *lit);
static void menu_draw (void)
{
	static const float PANEL[4] = { 0.01f, 0.02f, 0.05f, 0.9f }, EDGE[4] = { 0.35f, 0.65f, 1, 1 }, LIT[4] = { 0.85f, 0.95f, 1, 1 }, DIM[4] = { 0.4f, 0.62f, 0.9f, 1 }, BAR[4] = { 0.1f, 0.25f, 0.55f, 0.9f };
	const double W = m_rot & 1 ? shh : sw, H = m_rot & 1 ? sw : shh;
	if (show_speed && !menu_on) { double u = floor (fmin (W, H) / 260); if (u < 1) u = 1; const double w = strlen (speed_txt) * 6 * u; m_rect (0, 0, w + 6 * u, 13 * u, PANEL); m_text (3 * u, 3 * u, u, LIT, speed_txt); }
	/* (in the middle of the picture and no larger than it: a case may cover the screen's edge) */
	if (menu_on) { const double pk = fmin (pic_k, 1), hh = shh; double u = fmin (W / 200, H / 196) * pk; if (have) { const double q = fmin ((double) sw / fw, (double) shh / fh) * pk; u = fmin (u, fmin ((m_rot & 1 ? fh : fw) * q / 192, (m_rot & 1 ? fw : fh) * q / 188)); } if (u >= 2) u = floor (u); const double w = 190 * u, h = 186 * u, x = floor ((W - w) / 2 + pic_x * hh), y = floor ((H - h) / 2 - pic_y * hh);
		if (!menu_tab && menu_sel <= M_Y && have) { const double q = fmin ((double) sw / fw, (double) shh / fh) * pic_k, pw = (m_rot & 1 ? fh : fw) * q, ph = (m_rot & 1 ? fw : fh) * q, px = (W - pw) / 2 + pic_x * hh, py = (H - ph) / 2 - pic_y * hh, z = 3;   /* (the picture's edge while it is fitted) */
			m_rect (px, py, pw, z, EDGE); m_rect (px, py + ph - z, pw, z, EDGE); m_rect (px, py, z, ph, EDGE); m_rect (px + pw - z, py, z, ph, EDGE); }
		m_rect (x, y, w, h, PANEL); m_rect (x, y, w, u, EDGE); m_rect (x, y + h - u, w, u, EDGE); m_rect (x, y, u, h, EDGE); m_rect (x + w - u, y, u, h, EDGE);
		{ static const char *const T[3] = { "SETUP", "NETWORK", "ONLINE" }; double tx = x + 8 * u; for (int i = 0; i < 3; i++) { const double tw = 6 * (double) strlen (T[i]) * u; if (i == menu_tab) m_rect (tx - 3 * u, y + 5 * u, tw + 5 * u, 13 * u, BAR); m_text (tx, y + 8 * u, u, i == menu_tab ? LIT : DIM, T[i]); tx += tw + 14 * u; } }
		if (typing ()) type_draw (x, y, w, u, LIT, DIM, BAR); else { if (menu_tab) tab_draw (x, y, w, u, LIT, DIM, BAR); else for (int i = 0; i < M_N; i++) { const double ly = y + (24 + 11 * i) * u; const float *c = i == menu_sel ? LIT : DIM; if (i == menu_sel) m_rect (x + 4 * u, ly - 2 * u, w - 8 * u, 11 * u, BAR); m_text (x + 8 * u, ly, u, c, MI[i].name);
			if (i < M_DEF) { char t[60]; const char *v = mine (MI[i].key, MI[i].def); snprintf (t, sizeof t, i == menu_sel ? "< %.12s%s >" : "%.12s%s", i == M_ROT && !strcmp (v, "off") ? "0" : i == M_START && !strcasecmp (v, "last") ? "last played" : v, i == M_SIZE || i == M_VOL ? "%" : ""); m_text (x + w - (8 + 6 * (double) strlen (t) - (i == menu_sel ? 0 : -12)) * u, ly, u, c, t); } }
		m_text (x + 8 * u, y + 161 * u, u, DIM, "STICK: CHOOSE AND CHANGE"); m_text (x + 8 * u, y + 172 * u, u, DIM, "4: OK  1: BACK  2 / 3: TABS"); } }
	toast_draw (W, H, PANEL, LIT);
	m_flush ();
}
