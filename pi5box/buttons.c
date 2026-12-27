/* buttons.c - vxbox's controllers: which of a controller's buttons does what. Each button has one function - a Vectrex button, a direction, or
 * something of the box's (the games list, pause, save, fast forward ...); the setup menu's tab BUTTONS changes it by pressing the button. Kept in
 * <saves>/buttons.txt, a line for each model of controller. Included by vxbox.c.
 * Copyright (c) 2026 Hugo Bokhorst. Part of Vectrex_EMU; see LICENSE.md. */
extern uint16_t SDL_JoystickGetVendor (SDL_Joystick *), SDL_JoystickGetProduct (SDL_Joystick *); extern int SDL_GameControllerHasButton (SDL_GameController *, int), SDL_GameControllerHasAxis (SDL_GameController *, int);
enum { F_NONE, F_B1, F_B2, F_B3, F_B4, F_UP, F_DOWN, F_LEFT, F_RIGHT, F_GAMES, F_MENU, F_RESET, F_PAUSE, F_OVL, F_EJECT, F_SAVE, F_LOAD, F_FAST, F_FASTT, F_SLOW, F_VUP, F_VDN, F_MUTE, F_SPEED, F_N };
static const char FC[F_N + 1] = "-1234udlrgmRpoesLfFw+_xv";   /* (in the file: a letter a function; never another meaning for one) */
static const char *const FN[F_N] = { "NOTHING", "BUTTON 1", "BUTTON 2", "BUTTON 3", "BUTTON 4", "STICK UP", "STICK DOWN", "STICK LEFT", "STICK RIGHT", "GAMES LIST", "SETUP MENU", "RESET BUTTON", "PAUSE", "OVERLAY ON/OFF",
	"EJECT / INSERT", "SAVE STATE", "LOAD STATE", "FAST, HELD", "FAST ON/OFF", "SLOW ON/OFF", "LOUDER", "QUIETER", "SOUND ON/OFF", "SPEED ON/OFF" };
/* a controller's buttons: SDL's game controllers: 0 - 15 as the RetroPad's (B Y SELECT START UP DOWN LEFT RIGHT A X L R L2 R2 L3 R3; B the lower button,
 * A the right one), then home, an extra one, four paddles, the touch pad. Anything else (arcade encoders, home-made boards) as a plain joystick: 0 - 31 its
 * buttons in order, 32 - 35 its hat */
enum { NS = 36 };
static struct { SDL_GameController *c; SDL_Joystick *j; int32_t id; unsigned char map[NS]; char name[60], key[72]; } pad[8]; static unsigned char keys[512];
static kv bt[40]; static int nbt;
static const signed char SG[23] = { 0, 2, 4, 6, 11, 12, 13, 14, 1, 3, 9, 10, -4, -5, 7, 8, 5, 15, 16, 17, 18, 19, 20 }, SJ[16] = { 2, 0, 8, 9, 32, 33, 34, 35, 3, 1, 4, 5, 6, 7, 10, 11 };
static int pad_src (int k, int s)
{
	if (pad[k].c) return s > 22 ? 0 : SG[s] >= 0 ? SDL_GameControllerGetButton (pad[k].c, SG[s]) != 0 : SDL_GameControllerGetAxis (pad[k].c, -SG[s]) > 12000;
	SDL_Joystick *j = pad[k].j; if (s < 32) return s < SDL_JoystickNumButtons (j) && SDL_JoystickGetButton (j, s);
	static const unsigned char H[4] = { 1, 4, 8, 2 }; return SDL_JoystickNumHats (j) > 0 && SDL_JoystickGetHat (j, 0) & H[s - 32];
}
static int src_has (int k, int s) { if (pad[k].c) return s < 23 && (SG[s] >= 0 ? SDL_GameControllerHasButton (pad[k].c, SG[s]) : SDL_GameControllerHasAxis (pad[k].c, -SG[s])); return s < 32 ? s < SDL_JoystickNumButtons (pad[k].j) : SDL_JoystickNumHats (pad[k].j) > 0; }
/* (by its place: what is printed on it differs - the lower one is B on a Nintendo's or an 8BitDo, A on an Xbox's) */
static const char *src_name (int k, int s)
{
	static const char *const N[23] = { "LOWER BUTTON", "LEFT BUTTON", "SELECT", "START", "D-PAD UP", "D-PAD DOWN", "D-PAD LEFT", "D-PAD RIGHT", "RIGHT BUTTON", "UPPER BUTTON", "L", "R", "L2", "R2", "LEFT STICK IN", "RIGHT STICK IN", "HOME", "EXTRA BUTTON", "PADDLE 1", "PADDLE 2", "PADDLE 3", "PADDLE 4", "TOUCH PAD" };
	static const char *const V[10] = { "ITS 3", "ITS 1", 0, 0, 0, 0, 0, 0, "ITS 4", "ITS 2" }; static char t[20];
	if (pad[k].c) return s < 10 && V[s] && strstr (pad[k].name, "Vectrex") ? V[s] : N[s]; if (s > 31) return N[s - 28]; snprintf (t, sizeof t, "NO. %d", s + 1); return t;
}
/* (as it comes: the four buttons, the directions, and what settings.txt says: controllers_swap, btn_browser, btn_reset ... - before core_buttons () below) */
static char b_set[4][12] = { "L3", "L", "L2", "off" };
static int retro_id (const char *n) { static const char *const N[16] = { "B", "Y", "SELECT", "START", "UP", "DOWN", "LEFT", "RIGHT", "A", "X", "L", "R", "L2", "R2", "L3", "R3" }; for (int i = 0; i < 16; i++) if (!strcasecmp (n, N[i])) return i; return -1; }
static int def_src (int k, int f)                 /* (a Vectrex button's or a direction's place before any change) */
{
	static const signed char R[9] = { -1, 1, 9, 0, 8, 4, 5, 6, 7 }; if (f <= F_B4 && !strcasecmp (mine ("controllers_swap", "off"), "on")) f = f == F_B1 ? F_B2 : f == F_B2 ? F_B1 : f == F_B3 ? F_B4 : F_B3;
	return pad[k].c ? R[f] : SJ[R[f]];
}
static void map_def (int k)
{
	unsigned char *m = pad[k].map; memset (m, 0, NS); static const unsigned char W[4] = { F_GAMES, F_RESET, F_PAUSE, F_EJECT };
	if (pad[k].c) m[16] = F_MENU; m[pad[k].c ? 3 : SJ[3]] = F_OVL; for (int i = 0; i < 4; i++) { const int r = retro_id (b_set[i]); if (r >= 0) m[pad[k].c ? r : SJ[r]] = W[i]; }
	for (int f = F_B1; f <= F_RIGHT; f++) m[def_src (k, f)] = (unsigned char) f;
}
static void map_get (int k) { map_def (k); const kv *o = kfind (bt, nbt, pad[k].key); if (o) for (int s = 0; s < NS && o->val[s]; s++) { const char *q = strchr (FC, o->val[s]); pad[k].map[s] = q ? (unsigned char) (q - FC) : F_NONE; } }
static void bt_file (char *o, size_t n) { snprintf (o, n, "%s/buttons.txt", save_dir); }
static void bt_load (void) { char f[1200]; bt_file (f, sizeof f); kread (f, bt, &nbt, 40); }
static void bt_save (void)
{
	char f[1200], t[1210]; bt_file (f, sizeof f); snprintf (t, sizeof t, "%s.new", f); FILE *o = fopen (t, "wb"); if (!o) return; for (int i = 0; i < nbt; i++) fprintf (o, "%s = %s\n", bt[i].key, bt[i].val);
	fflush (o); fsync (fileno (o)); fclose (o); if (rename (t, f)) { }
}
static void map_put (int k)                       /* (changed: kept, and for the others of its model too) */
{
	kv *o = kfind (bt, nbt, pad[k].key); if (!o) { if (nbt == 40) { memmove (bt, bt + 1, 39 * sizeof *bt); nbt--; } o = &bt[nbt++]; snprintf (o->key, sizeof o->key, "%s", pad[k].key); }
	for (int s = 0; s < NS; s++) o->val[s] = FC[pad[k].map[s]]; o->val[NS] = 0; bt_save (); for (int i = 0; i < 8; i++) if ((pad[i].c || pad[i].j) && !strcmp (pad[i].key, pad[k].key)) map_get (i);
}
static void map_reset (int k) { for (int i = 0; i < nbt; i++) if (!strcmp (bt[i].key, pad[k].key)) { memmove (bt + i, bt + i + 1, (size_t) (nbt - i - 1) * sizeof *bt); nbt--; bt_save (); break; } for (int i = 0; i < 8; i++) if (pad[i].c || pad[i].j) map_get (i); }

static void pad_new (int k, int32_t id, const char *name)
{
	SDL_Joystick *j = pad[k].c ? SDL_GameControllerGetJoystick (pad[k].c) : pad[k].j; pad[k].id = id; snprintf (pad[k].name, sizeof pad[k].name, "%s", name ? name : "controller");
	for (char *q = pad[k].name; *q; q++) if (*q < 32 || *q > 126 || *q == '=') *q = '-'; for (size_t n = strlen (pad[k].name); n && pad[k].name[n - 1] == ' '; ) pad[k].name[--n] = 0;
	snprintf (pad[k].key, sizeof pad[k].key, "%c %04x:%04x %.50s", pad[k].c ? 'c' : 'j', SDL_JoystickGetVendor (j), SDL_JoystickGetProduct (j), pad[k].name); map_get (k);
	say ("%s %d: %s%s", pad[k].c ? "controller" : "joystick", k + 1, pad[k].name, kfind (bt, nbt, pad[k].key) ? " (buttons of one's own)" : "");
}
static void pad_add (int ix)
{
	int k = 0; while (k < 8 && (pad[k].c || pad[k].j)) k++; if (k == 8) return;
	if (SDL_IsGameController (ix)) { SDL_GameController *c = SDL_GameControllerOpen (ix); if (!c) return; const int32_t id = SDL_JoystickInstanceID (SDL_GameControllerGetJoystick (c));
		for (int i = 0; i < 8; i++) if ((pad[i].c || pad[i].j) && pad[i].id == id) { SDL_GameControllerClose (c); return; }
		pad[k].c = c; pad_new (k, id, SDL_GameControllerName (c)); return; }
	SDL_Joystick *j = SDL_JoystickOpen (ix); if (!j) return; const int32_t id = SDL_JoystickInstanceID (j);
	for (int i = 0; i < 8; i++) if ((pad[i].c || pad[i].j) && pad[i].id == id) { SDL_JoystickClose (j); return; }
	if (SDL_JoystickNumButtons (j) < 2) { SDL_JoystickClose (j); return; }   /* (not a controller: a keyboard's or a mouse's extra keys) */
	pad[k].j = j; pad_new (k, id, SDL_JoystickName (j));
}
static void pad_gone (int32_t id) { for (int i = 0; i < 8; i++) if ((pad[i].c || pad[i].j) && pad[i].id == id) { say ("controller %d gone", i + 1); if (pad[i].c) SDL_GameControllerClose (pad[i].c); else SDL_JoystickClose (pad[i].j); pad[i].c = NULL; pad[i].j = NULL; } }
/* (player n's: the n-th one connected) */
static int pad_of (unsigned port) { for (int i = 0; i < 8; i++) if ((pad[i].c || pad[i].j) && !port--) return i; return -1; }
static int pad_fn (int k, int f) { for (int s = 0; s < NS; s++) if (pad[k].map[s] == f && pad_src (k, s)) return 1; return 0; }
static int fn_src (int k, int f) { for (int s = 0; s < NS; s++) if (pad[k].map[s] == f && src_has (k, s)) return s; return -1; }
/* (the four Vectrex buttons as bits, 1 the lowest: for the menu and the shortcuts - one that has no button: where it was at first) */
static int pad_four (int k) { int m = 0; for (int f = F_B1; f <= F_B4; f++) if (pad_fn (k, f) || (fn_src (k, f) < 0 && pad_src (k, def_src (k, f)))) m |= 1 << (f - F_B1); return m; }
/* what the core sees: a RetroPad whose buttons are fixed (core_buttons), L and R the controller's own - the games list's tabs */
static int16_t pad_btn (int k, unsigned id)
{
	static const unsigned char F[16] = { F_B3, F_B1, F_GAMES, F_OVL, F_UP, F_DOWN, F_LEFT, F_RIGHT, F_B4, F_B2, 0, 0, F_PAUSE, 0, F_RESET, F_EJECT };
	return id > 15 ? 0 : id == 10 || id == 11 ? pad_src (k, pad[k].c ? (int) id : SJ[id]) : F[id] ? pad_fn (k, F[id]) : 0;
}
static void pad_stick (int k, int *x, int *y) { *x = *y = 0; if (pad[k].c) { *x = SDL_GameControllerGetAxis (pad[k].c, 0); *y = SDL_GameControllerGetAxis (pad[k].c, 1); } else if (SDL_JoystickNumAxes (pad[k].j) > 1) { *x = SDL_JoystickGetAxis (pad[k].j, 0); *y = SDL_JoystickGetAxis (pad[k].j, 1); } }
static void pad_dir (int k, int *x, int *y) { pad_stick (k, x, y); if (pad_fn (k, F_UP)) *y = -32767; if (pad_fn (k, F_DOWN)) *y = 32767; if (pad_fn (k, F_LEFT)) *x = -32767; if (pad_fn (k, F_RIGHT)) *x = 32767; }
/* (settings.txt's buttons become the controllers' first ones; the core always gets the same) */
static void core_buttons (void)
{
	static const char *const K[4] = { "btn_browser", "btn_reset", "btn_pause", "btn_eject" }, *const V[4] = { "SELECT", "L3", "L2", "R3" };
	for (int i = 0; i < 4; i++) { snprintf (b_set[i], sizeof b_set[i], "%s", mine (K[i], b_set[i])); kv *o = kfind (set, nset, K[i]); if (!o) { preset (K[i], V[i]); continue; } snprintf (o->val, sizeof o->val, "%s", V[i]); }
}
/* ---- a new button for a function: pressed. The button's function before goes to the one that is free now; the Vectrex's four are never without */
static struct { int on, k, fn, armed; double t; } cap; static int cap_let; static void toast (const char *f, ...);
static int src_down (int k) { for (int s = 0; s < NS; s++) if (pad_src (k, s)) return s; return -1; }
static void cap_start (int k, int fn) { cap.on = 1; cap.k = k; cap.fn = fn; cap.armed = 0; cap.t = now (); }
static void map_give (int k, int fn, int s)       /* (s: -1 none) */
{
	unsigned char *m = pad[k].map; const int g = s < 0 ? 0 : m[s], o = fn_src (k, fn); if (g == fn) return; if (s < 0 && fn <= F_B4) { toast ("%s NEEDS A BUTTON", FN[fn]); return; }
	if (g >= F_B1 && g <= F_B4 && o < 0) { toast ("THAT IS %s: MOVE THAT ONE FIRST", FN[g]); return; }
	for (int i = 0; i < NS; i++) if (m[i] == fn) m[i] = F_NONE; if (s >= 0) { m[s] = (unsigned char) fn; if (o >= 0) m[o] = (unsigned char) g; if (g && fn_src (k, g) < 0) toast ("%s HAS NO BUTTON NOW", FN[g]); else if (g && o >= 0) toast ("%s IS NOW %s", src_name (k, o), FN[g]); }
	map_put (k); say ("buttons: %s = %s", FN[fn], s < 0 ? "none" : src_name (k, s));
}
/* (once a refresh; 1: the menu waits - also until the button is let go again) */
static int cap_tick (void)
{
	if (cap_let) { int d = 0; for (int i = 0; i < 8; i++) if ((pad[i].c || pad[i].j) && src_down (i) >= 0) d = 1; if (d && now () - cap.t < 15) return 1; cap_let = 0; return 1; }
	if (!cap.on) return 0; const int k = cap.k; if (!pad[k].c && !pad[k].j) { cap.on = 0; return 1; } const int s = src_down (k); int x, y; pad_stick (k, &x, &y);
	if (!cap.armed) { if (s < 0) cap.armed = 1; else if (now () - cap.t > 8) cap.on = 0; return 1; }
	if (s >= 0) map_give (k, cap.fn, s); else if (x < -20000 || keys[RETROK_LEFT]) map_give (k, cap.fn, -1); else if (now () - cap.t <= 8 && !keys[RETROK_ESCAPE]) return 1;
	cap.on = 0; cap_let = 1; cap.t = now (); return 1;
}
