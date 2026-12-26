/* vxbox.c - Vectrex_EMU on a Raspberry Pi 5 as a machine of its own (2026-12-26): the libretro core (the phone apps' renderer) straight
 * on the screen through SDL2's KMSDRM driver - no X, no desktop, no Python. Sound, any number of controllers that come and go, a keyboard,
 * settings from one text file, a sign of life for systemd's watchdog.
 *
 *   vxbox CORE.so SYSTEM_DIR SAVE_DIR SETTINGS.txt GAME.bin
 *
 * SETTINGS.txt: "name = value" lines; a name is one of the core's options without its "vectrex_emu_" (README.md), or one of this
 * program's: volume (0 - 100), controllers_swap (on: A/B and X/Y changed over), start (a game's name, or last), sound (a card's name, or auto).
 * VXBOX_FRAMES=n (tests): ends after n refreshes and prints its figures. SDL2's few calls are declared here (its ABI is fixed): no
 * development package needed. cc -O2 -o vxbox vxbox.c -ldl -lm -l:libSDL2-2.0.so.0 -l:libGLESv2.so.2 */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdarg.h>
#include <stddef.h>
#include <math.h>
#include <time.h>
#include <signal.h>
#include <unistd.h>
#include <dlfcn.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/syscall.h>
#include "libretro.h"

/* ---- SDL2 */
typedef struct SDL_Window SDL_Window; typedef struct SDL_GameController SDL_GameController; typedef struct SDL_Joystick SDL_Joystick;
typedef struct { uint32_t format; int w, h, refresh_rate; void *driverdata; } SDL_DisplayMode;
typedef struct { int freq; uint16_t format; uint8_t channels, silence; uint16_t samples, padding; uint32_t size; void *callback, *userdata; } SDL_AudioSpec;
typedef union { uint32_t type; struct { uint32_t type, t; int32_t which; } dev; struct { uint32_t type, t, win; uint8_t state, repeat, p2, p3; int32_t scancode, sym; uint16_t mod; } key; uint8_t pad[128]; } SDL_Event;
extern int SDL_Init (uint32_t); extern void SDL_Quit (void); extern const char *SDL_GetError (void); extern int SDL_SetHint (const char *, const char *);
extern SDL_Window *SDL_CreateWindow (const char *, int, int, int, int, uint32_t); extern int SDL_GL_SetAttribute (int, int); extern void *SDL_GL_CreateContext (SDL_Window *);
extern int SDL_GL_SetSwapInterval (int); extern void SDL_GL_SwapWindow (SDL_Window *); extern void *SDL_GL_GetProcAddress (const char *); extern void SDL_GL_GetDrawableSize (SDL_Window *, int *, int *);
extern int SDL_GetCurrentDisplayMode (int, SDL_DisplayMode *); extern const char *SDL_GetCurrentVideoDriver (void); extern int SDL_ShowCursor (int); extern int SDL_PollEvent (SDL_Event *);
extern int SDL_NumJoysticks (void); extern int SDL_IsGameController (int); extern SDL_GameController *SDL_GameControllerOpen (int); extern void SDL_GameControllerClose (SDL_GameController *);
extern SDL_Joystick *SDL_GameControllerGetJoystick (SDL_GameController *); extern int32_t SDL_JoystickInstanceID (SDL_Joystick *); extern const char *SDL_GameControllerName (SDL_GameController *);
extern uint8_t SDL_GameControllerGetButton (SDL_GameController *, int); extern int16_t SDL_GameControllerGetAxis (SDL_GameController *, int); extern int SDL_GameControllerAddMappingsFromRW (void *, int); extern void *SDL_RWFromFile (const char *, const char *);
extern SDL_Joystick *SDL_JoystickOpen (int); extern void SDL_JoystickClose (SDL_Joystick *); extern int SDL_JoystickNumAxes (SDL_Joystick *), SDL_JoystickNumButtons (SDL_Joystick *), SDL_JoystickNumHats (SDL_Joystick *);
extern int16_t SDL_JoystickGetAxis (SDL_Joystick *, int); extern uint8_t SDL_JoystickGetButton (SDL_Joystick *, int), SDL_JoystickGetHat (SDL_Joystick *, int); extern const char *SDL_JoystickName (SDL_Joystick *);
extern uint32_t SDL_OpenAudioDevice (const char *, int, const SDL_AudioSpec *, SDL_AudioSpec *, int); extern void SDL_PauseAudioDevice (uint32_t, int); extern void SDL_CloseAudioDevice (uint32_t);
extern int SDL_QueueAudio (uint32_t, const void *, uint32_t); extern uint32_t SDL_GetQueuedAudioSize (uint32_t); extern int SDL_GetAudioDeviceStatus (uint32_t);
extern int SDL_GetNumDisplayModes (int), SDL_GetDisplayMode (int, int, SDL_DisplayMode *), SDL_GetDesktopDisplayMode (int, SDL_DisplayMode *), SDL_SetWindowDisplayMode (SDL_Window *, const SDL_DisplayMode *);
enum { K_VIDEO = 0x20, K_AUDIO = 0x10, K_PAD = 0x2000, K_JOY = 0x200, W_FULL = 0x1, W_GL = 2, E_QUIT = 0x100, E_KEYDOWN = 0x300, E_KEYUP = 0x301, E_JOYADD = 0x605, E_JOYGONE = 0x606, E_AUDIOADD = 0x1100, E_AUDIOGONE = 0x1101 };

/* ---- OpenGL ES 3, what is needed to put the core's picture on the screen */
typedef unsigned GLuint; typedef unsigned GLenum; typedef int GLint;
extern void glGenTextures (int, GLuint *), glBindTexture (GLenum, GLuint), glTexParameteri (GLenum, GLenum, GLint), glTexImage2D (GLenum, GLint, GLint, int, int, GLint, GLenum, GLenum, const void *);
extern void glGenFramebuffers (int, GLuint *), glBindFramebuffer (GLenum, GLuint), glFramebufferTexture2D (GLenum, GLenum, GLenum, GLuint, GLint), glBlitFramebuffer (GLint, GLint, GLint, GLint, GLint, GLint, GLint, GLint, unsigned, GLenum);
extern void glClearColor (float, float, float, float), glClear (unsigned), glDisable (GLenum), glDeleteTextures (int, const GLuint *), glInvalidateFramebuffer (GLenum, int, const GLenum *), glReadPixels (GLint, GLint, int, int, GLenum, GLenum, void *);
extern GLenum glCheckFramebufferStatus (GLenum), glGetError (void); extern const unsigned char *glGetString (GLenum);

static double now (void) { struct timespec t; clock_gettime (CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
static void say (const char *f, ...) { va_list a; va_start (a, f); vfprintf (stderr, f, a); va_end (a); fputc ('\n', stderr); fflush (stderr); }
static volatile sig_atomic_t quit; static void on_sig (int s) { (void) s; quit = 1; }

/* ---- systemd: ready, alive */
static void sd (const char *m)
{
	const char *p = getenv ("NOTIFY_SOCKET"); if (!p || !*p) return;
	struct sockaddr_un a = { .sun_family = AF_UNIX }; snprintf (a.sun_path, sizeof a.sun_path, "%s", p); const size_t n = strlen (a.sun_path); if (a.sun_path[0] == '@') a.sun_path[0] = 0;
	const int s = socket (AF_UNIX, SOCK_DGRAM | SOCK_CLOEXEC, 0); if (s < 0) return;
	if (sendto (s, m, strlen (m), MSG_NOSIGNAL, (struct sockaddr *) &a, (socklen_t) (offsetof (struct sockaddr_un, sun_path) + n)) < 0) { }
	close (s);
}

/* ---- the settings: the core's options, their defaults, the file's lines over them, what the core itself set last (kept with the saves) */
typedef struct { char key[72], val[160]; } kv; static kv opt[400]; static int nopt; static kv set[200]; static int nset; static char own_file[1200]; static kv own[100]; static int nown; static int opt_dirty;
static kv *kfind (kv *v, int n, const char *k) { for (int i = 0; i < n; i++) if (!strcmp (v[i].key, k)) return &v[i]; return NULL; }
static void kread (const char *fn, kv *v, int *n, int max)
{
	FILE *f = fopen (fn, "rb"); if (!f) return; char l[400];
	while (fgets (l, sizeof l, f) && *n < max) { char *p = l; if (!strncmp (p, "\xef\xbb\xbf", 3)) p += 3; while (*p == ' ' || *p == '\t') p++; if (*p == '#' || *p == ';') continue;
		char *e = strchr (p, '='); if (!e) continue; char *q = e; while (q > p && (q[-1] == ' ' || q[-1] == '\t')) q--; *q = 0; e++; while (*e == ' ' || *e == '\t') e++;
		{ char *c = strstr (e, " #"); if (c) *c = 0; } size_t m = strlen (e); while (m && strchr (" \t\r\n", e[m - 1])) e[--m] = 0; if (!*p || !*e) continue;
		kv *o = kfind (v, *n, p); if (!o) { o = &v[(*n)++]; snprintf (o->key, sizeof o->key, "%s", p); } snprintf (o->val, sizeof o->val, "%s", e); }
	fclose (f);
}
static const char *mine (const char *k, const char *d) { kv *o = kfind (set, nset, k); return o ? o->val : d; }
static void preset (const char *k, const char *v) { if (kfind (set, nset, k) || nset >= 200) return; kv *o = &set[nset++]; snprintf (o->key, sizeof o->key, "%s", k); snprintf (o->val, sizeof o->val, "%s", v); }   /* (where the file says nothing) */
/* (a value as the file has it - "off", "270", "75%" - against the core's own list: the same, else the one that starts with it) */
static int has_val (const char *list, const char *v, char *out, size_t n)
{
	for (int pass = 0; pass < 2; pass++) for (const char *p = list; p && *p; ) { const char *e = strchr (p, '|'); const size_t m = e ? (size_t) (e - p) : strlen (p), vm = strlen (v);
		if ((!pass && m == vm && !strncasecmp (p, v, m)) || (pass && m > vm && !strncasecmp (p, v, vm) && p[vm] == ' ')) { snprintf (out, n, "%.*s", (int) m, p); return 1; } p = e ? e + 1 : NULL; }
	return 0;
}
static void opts_set (const struct retro_variable *v)
{
	for (; v && v->key; v++) { const char *l = v->value ? strchr (v->value, ';') : NULL; if (!l) continue; l++; while (*l == ' ') l++;
		kv *o = kfind (opt, nopt, v->key); if (!o) { if (nopt >= 400) continue; o = &opt[nopt++]; snprintf (o->key, sizeof o->key, "%s", v->key); }
		const char *e = strchr (l, '|'); snprintf (o->val, sizeof o->val, "%.*s", (int) (e ? (size_t) (e - l) : strlen (l)), l);
		const char *sk = !strncmp (v->key, "vectrex_emu_", 12) ? v->key + 12 : v->key; kv *a = kfind (own, nown, v->key), *b = kfind (set, nset, sk); char t[160];
		if (a && has_val (l, a->val, t, sizeof t)) snprintf (o->val, sizeof o->val, "%s", t);
		if (b) { if (has_val (l, b->val, t, sizeof t)) snprintf (o->val, sizeof o->val, "%s", t); else say ("settings: %s = %s is not one of: %s", sk, b->val, l); } }
	opt_dirty = 1;
}
static void own_save (void)
{
	char t[1210]; snprintf (t, sizeof t, "%s.new", own_file); FILE *f = fopen (t, "wb"); if (!f) return;
	for (int i = 0; i < nown; i++) fprintf (f, "%s = %s\n", own[i].key, own[i].val);
	fflush (f); fsync (fileno (f)); fclose (f); if (rename (t, own_file)) { }   /* (whole or not at all: the power may go any time) */
}

/* ---- the core */
#define CORE(X) X(retro_set_environment) X(retro_set_video_refresh) X(retro_set_audio_sample) X(retro_set_audio_sample_batch) X(retro_set_input_poll) X(retro_set_input_state) \
	X(retro_init) X(retro_deinit) X(retro_load_game) X(retro_unload_game) X(retro_get_system_av_info) X(retro_run)
#define X(n) static __typeof__ (n) *p_##n;
CORE (X)
#undef X
static const char *sys_dir, *save_dir; static struct retro_hw_render_callback hw; static int hw_on; static struct retro_system_av_info av; static retro_keyboard_event_t kb_cb;
static GLuint cfbo, ctex; static int cw, ch, fw, fh, have, nodraw, nosound; static SDL_Window *win; static int sw, shh;
static uintptr_t get_fb (void) { return cfbo; }
static retro_proc_address_t get_proc (const char *s) { return (retro_proc_address_t) SDL_GL_GetProcAddress (s); }
static void core_fb (int w, int h)
{
	if (w <= cw && h <= ch) return;
	if (ctex) glDeleteTextures (1, &ctex);
	if (w < 64) w = 64; if (h < 64) h = 64; cw = w; ch = h; glGenTextures (1, &ctex); glBindTexture (0x0DE1, ctex); glTexParameteri (0x0DE1, 0x2801, 0x2601); glTexParameteri (0x0DE1, 0x2800, 0x2601);
	glTexImage2D (0x0DE1, 0, 0x8058, w, h, 0, 0x1908, 0x1401, NULL); if (!cfbo) glGenFramebuffers (1, &cfbo);
	glBindFramebuffer (0x8D40, cfbo); glFramebufferTexture2D (0x8D40, 0x8CE0, 0x0DE1, ctex, 0); if (glCheckFramebufferStatus (0x8D40) != 0x8CD5) say ("the core's framebuffer: incomplete");
	glClearColor (0, 0, 0, 1); glClear (0x4000); glBindFramebuffer (0x8D40, 0);
}
static void corelog (enum retro_log_level l, const char *f, ...) { va_list a; (void) l; va_start (a, f); vfprintf (stderr, f, a); va_end (a); }
static bool env (unsigned cmd, void *data)
{
	switch (cmd) {
	case RETRO_ENVIRONMENT_GET_CAN_DUPE: *(bool *) data = true; return true;
	case RETRO_ENVIRONMENT_SET_MESSAGE: say ("core: %s", ((const struct retro_message *) data)->msg); return true;
	case 60: say ("core: %s", *(const char **) data); return true;
	case RETRO_ENVIRONMENT_SHUTDOWN: quit = 1; return true;
	case RETRO_ENVIRONMENT_SET_PERFORMANCE_LEVEL: case RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS: case RETRO_ENVIRONMENT_SET_CONTROLLER_INFO: case RETRO_ENVIRONMENT_SET_SUPPORT_NO_GAME: return true;
	case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY: *(const char **) data = sys_dir; return true;
	case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY: *(const char **) data = save_dir; return true;
	case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT: return *(const int *) data == RETRO_PIXEL_FORMAT_XRGB8888;
	case RETRO_ENVIRONMENT_SET_KEYBOARD_CALLBACK: kb_cb = ((const struct retro_keyboard_callback *) data)->callback; return true;
	case RETRO_ENVIRONMENT_SET_HW_RENDER: { struct retro_hw_render_callback *c = data;
		if (c->context_type != RETRO_HW_CONTEXT_OPENGLES3 && !(c->context_type == RETRO_HW_CONTEXT_OPENGLES_VERSION && c->version_major == 3)) return false;
		c->get_current_framebuffer = get_fb; c->get_proc_address = get_proc; hw = *c; hw_on = 1; return true; }
	case 56: *(unsigned *) data = RETRO_HW_CONTEXT_OPENGLES3; return true;
	case RETRO_ENVIRONMENT_SET_VARIABLES: opts_set (data); return true;
	case RETRO_ENVIRONMENT_GET_VARIABLE: { struct retro_variable *v = data; kv *o = kfind (opt, nopt, v->key); v->value = o ? o->val : NULL; return o != NULL; }
	case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE: *(bool *) data = opt_dirty; opt_dirty = 0; return true;
	case 70: { const struct retro_variable *v = data; if (!v || !v->key) return true; kv *o = kfind (opt, nopt, v->key); if (!o || !v->value) return false;
		snprintf (o->val, sizeof o->val, "%s", v->value); kv *w = kfind (own, nown, v->key); if (!w && nown < 100) { w = &own[nown++]; snprintf (w->key, sizeof w->key, "%s", v->key); }
		if (w && strcmp (w->val, v->value)) { snprintf (w->val, sizeof w->val, "%s", v->value); own_save (); } return true; }
	case RETRO_ENVIRONMENT_GET_LOG_INTERFACE: ((struct retro_log_callback *) data)->log = corelog; return true;
	case RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO: av = *(const struct retro_system_av_info *) data; if (hw_on) core_fb ((int) av.geometry.max_width, (int) av.geometry.max_height); return true;
	case RETRO_ENVIRONMENT_SET_GEOMETRY: av.geometry = *(const struct retro_game_geometry *) data; return true;
	case RETRO_ENVIRONMENT_GET_LANGUAGE: *(unsigned *) data = RETRO_LANGUAGE_ENGLISH; return true;
	case RETRO_ENVIRONMENT_GET_AUDIO_VIDEO_ENABLE: *(int *) data = nodraw ? 2 : 3; return true;
	default: return false; }
}
static void video (const void *d, unsigned w, unsigned h, size_t p) { (void) p; if (d == RETRO_HW_FRAME_BUFFER_VALID) { fw = (int) w; fh = (int) h; have = 1; } }
/* (the game to start with: "start = NAME" - a file of the first game's folder, with or without its ending -, or "start = last") */
static const char *first_game (const char *def)
{
	static char g[1300]; const char *w = mine ("start", ""); if (!*w) return def;
	if (!strcasecmp (w, "last")) { char p[1300]; snprintf (p, sizeof p, "%s/vectrex_emu_recent.txt", save_dir); FILE *f = fopen (p, "rb"); if (!f) return def; g[0] = 0; if (!fgets (g, sizeof g, f)) g[0] = 0; fclose (f);
		g[strcspn (g, "\r\n")] = 0; return g[0] && !access (g, R_OK) ? g : def; }
	const char *e = strrchr (def, '/'); static const char *const X[] = { "", ".bin", ".vec", ".um2", ".gam", ".img" };
	for (size_t i = 0; i < sizeof X / sizeof *X; i++) { snprintf (g, sizeof g, "%.*s/%s%s", e ? (int) (e - def) : 1, e ? def : ".", w, X[i]); if (!access (g, R_OK)) return g; }
	say ("settings: start = %s: no such game", w); return def;
}
static void present (void)   /* (the picture in the middle, as large as fits; its own size where that is nearly the same - the lines sharp) */
{
	if (have) { double k = fmin ((double) sw / fw, (double) shh / fh); if (k > 0.97 && k < 1.04 && fw <= sw && fh <= shh) k = 1; const int w = (int) (fw * k + 0.5), h = (int) (fh * k + 0.5), x = (sw - w) / 2, y = (shh - h) / 2;
		glBindFramebuffer (0x8D40, 0); glDisable (0x0C11); if (w < sw || h < shh) { glClearColor (0, 0, 0, 1); glClear (0x4000); }
		glBindFramebuffer (0x8CA8, cfbo); glBindFramebuffer (0x8CA9, 0); if (hw.bottom_left_origin) glBlitFramebuffer (0, 0, fw, fh, x, y, x + w, y + h, 0x4000, k == 1 ? 0x2600 : 0x2601); else glBlitFramebuffer (0, 0, fw, fh, x, y + h, x + w, y, 0x4000, k == 1 ? 0x2600 : 0x2601);
		glBindFramebuffer (0x8D40, 0); }
}

/* ---- the sound: queued, the rate moved by up to 0.5 % to keep ~45 ms waiting - the screen's refresh sets the pace */
static uint32_t adev; static double arate = 44100, aratio = 1, avol = 1; static double apos; static int16_t alast[2]; static int16_t *abuf; static size_t abufn; static long adry; static double asec, atry;
/* (which sound card: "sound = NAME" in the settings, else the first that is not HDMI - a USB one, a sound board -, else the HDMI socket with a
 *  screen on it. SDL's ALSA driver opens what AUDIODEV names) */
static void audio_pick (void)
{
	const char *want = mine ("sound", "auto"); char id[4][40]; int n = 0, hd = -1, other = -1, asked = -1; FILE *f = fopen ("/proc/asound/cards", "r"); if (!f) return; char l[200];
	while (n < 4 && fgets (l, sizeof l, f)) { int c; char nm[40]; if (sscanf (l, " %d [%39[^] ]", &c, nm) != 2) continue; snprintf (id[n], sizeof id[n], "%s", nm);
		if (!strcasecmp (want, nm)) asked = n;
		if (!strncmp (nm, "vc4hdmi", 7)) { for (int k = 0; k < 3; k++) { char p[120], st[20] = ""; snprintf (p, sizeof p, "/sys/class/drm/card%d-HDMI-A-%d/status", k, atoi (nm + 7) + 1); FILE *g = fopen (p, "r"); if (!g) continue; if (!fgets (st, sizeof st, g)) st[0] = 0; fclose (g);
			if (!strncmp (st, "connected", 9) && hd < 0) hd = n; } }
		else if (other < 0) other = n;
		n++; }
	fclose (f); const int k = asked >= 0 ? asked : other >= 0 ? other : hd; if (k < 0) { unsetenv ("AUDIODEV"); return; }
	char d[80]; snprintf (d, sizeof d, "default:CARD=%s", id[k]); setenv ("AUDIODEV", d, 1); say ("sound card: %s", id[k]);
}
static void audio_open (void)
{
	audio_pick ();
	if (adev) { SDL_CloseAudioDevice (adev); adev = 0; } atry = now ();
	SDL_AudioSpec w = { .freq = (int) (av.timing.sample_rate + 0.5), .format = 0x8010, .channels = 2, .samples = 512 }, g; adev = SDL_OpenAudioDevice (NULL, 0, &w, &g, 0);
	if (!adev) { static int told; if (!told++) say ("no sound device yet: %s", SDL_GetError ()); return; }
	arate = w.freq; SDL_PauseAudioDevice (adev, 0); say ("sound: %d Hz", w.freq);
}
static size_t audio_batch (const int16_t *d, size_t n)
{
	if (!adev || nosound || !n) return n;
	const size_t mx = (size_t) (n * 1.02) + 8; if (mx > abufn) { free (abuf); abufn = mx; abuf = malloc (mx * 4); if (!abuf) { abufn = 0; return n; } }
	size_t m = 0; for (; apos < (double) n && m < mx; apos += aratio) { const long i = (long) apos; const double f = apos - i; const int16_t *b = d + i * 2, *a = i ? b - 2 : alast;
		for (int c = 0; c < 2; c++) abuf[m * 2 + c] = (int16_t) lrint ((a[c] + (b[c] - a[c]) * f) * avol); m++; }
	apos -= (double) n; if (apos < 0) apos = 0; alast[0] = d[n * 2 - 2]; alast[1] = d[n * 2 - 1];
	SDL_QueueAudio (adev, abuf, (uint32_t) (m * 4)); return n;
}
static void audio_one (int16_t l, int16_t r) { const int16_t d[2] = { l, r }; audio_batch (d, 1); }

/* ---- the mouse pointer's calls never reach the graphics driver: SDL shows and moves one by itself, and the Pi's driver (vc4, kernel 6.18.50)
 *  can crash on that while the screen is starting - the picture then stands until the power is off. libdrm calls this ioctl, not libc's */
__attribute__ ((visibility ("default"))) int ioctl (int fd, unsigned long rq, ...)
{
	va_list v; va_start (v, rq); void *a = va_arg (v, void *); va_end (v);
	if ((rq & 0xFFFF) == 0x64A3 || (rq & 0xFFFF) == 0x64BB) return 0;   /* (DRM_IOCTL_MODE_CURSOR, CURSOR2) */
	return (int) syscall (SYS_ioctl, fd, rq, a);
}

/* ---- controllers: SDL's game controllers; anything else (arcade encoders, home-made boards) as a plain joystick: axes 0 / 1 or the hat, buttons in order */
static struct { SDL_GameController *c; SDL_Joystick *j; int32_t id; } pad[8]; static int swap_ab; static unsigned char keys[512];
static void pad_add (int ix)
{
	int k = 0; while (k < 8 && (pad[k].c || pad[k].j)) k++; if (k == 8) return;
	if (SDL_IsGameController (ix)) { SDL_GameController *c = SDL_GameControllerOpen (ix); if (!c) return; const int32_t id = SDL_JoystickInstanceID (SDL_GameControllerGetJoystick (c));
		for (int i = 0; i < 8; i++) if ((pad[i].c || pad[i].j) && pad[i].id == id) { SDL_GameControllerClose (c); return; }
		pad[k].c = c; pad[k].id = id; say ("controller %d: %s", k + 1, SDL_GameControllerName (c)); return; }
	SDL_Joystick *j = SDL_JoystickOpen (ix); if (!j) return; const int32_t id = SDL_JoystickInstanceID (j);
	for (int i = 0; i < 8; i++) if ((pad[i].c || pad[i].j) && pad[i].id == id) { SDL_JoystickClose (j); return; }
	if (SDL_JoystickNumButtons (j) < 2) { SDL_JoystickClose (j); return; }   /* (not a controller: a keyboard's or a mouse's extra keys) */
	pad[k].j = j; pad[k].id = id; say ("joystick %d: %s", k + 1, SDL_JoystickName (j));
}
static void pad_gone (int32_t id) { for (int i = 0; i < 8; i++) if ((pad[i].c || pad[i].j) && pad[i].id == id) { say ("controller %d gone", i + 1); if (pad[i].c) SDL_GameControllerClose (pad[i].c); else SDL_JoystickClose (pad[i].j); pad[i].c = NULL; pad[i].j = NULL; } }
/* (player n's: the n-th one connected) */
static int pad_of (unsigned port) { for (int i = 0; i < 8; i++) if ((pad[i].c || pad[i].j) && !port--) return i; return -1; }
static int16_t pad_btn (int k, unsigned id)
{
	/* RetroPad: B Y SELECT START UP DOWN LEFT RIGHT A X L R L2 R2 L3 R3 (B the lower button, A the right one) */
	static const signed char G[16] = { 0, 2, 4, 6, 11, 12, 13, 14, 1, 3, 9, 10, -4, -5, 7, 8 }, J[16] = { 2, 0, 8, 9, -1, -1, -1, -1, 3, 1, 4, 5, 6, 7, 10, 11 };
	if (id > 15) return 0;
	if (swap_ab) id = id == 0 ? 8 : id == 8 ? 0 : id == 1 ? 9 : id == 9 ? 1 : id;
	if (pad[k].c) return G[id] >= 0 ? SDL_GameControllerGetButton (pad[k].c, G[id]) : SDL_GameControllerGetAxis (pad[k].c, -G[id]) > 12000;
	SDL_Joystick *j = pad[k].j; if (J[id] >= 0) return J[id] < SDL_JoystickNumButtons (j) && SDL_JoystickGetButton (j, J[id]);
	const int h = SDL_JoystickNumHats (j) > 0 ? SDL_JoystickGetHat (j, 0) : 0; return id == 4 ? (h & 1) != 0 : id == 5 ? (h & 4) != 0 : id == 6 ? (h & 8) != 0 : (h & 2) != 0;
}
static int16_t input_state (unsigned port, unsigned device, unsigned index, unsigned id)
{
	const int k = pad_of (port);
	if (device == RETRO_DEVICE_KEYBOARD) return port == 0 && id < 512 ? keys[id] : 0;
	if (k < 0) return 0;
	if (device == RETRO_DEVICE_JOYPAD) { if (id == 256 /* RETRO_DEVICE_ID_JOYPAD_MASK */) { int m = 0; for (unsigned i = 0; i < 16; i++) if (pad_btn (k, i)) m |= 1 << i; return (int16_t) m; } return pad_btn (k, id); }
	if (device == RETRO_DEVICE_ANALOG && index <= RETRO_DEVICE_INDEX_ANALOG_RIGHT) { const int a = (index == RETRO_DEVICE_INDEX_ANALOG_RIGHT ? 2 : 0) + (id == RETRO_DEVICE_ID_ANALOG_Y);
		return pad[k].c ? SDL_GameControllerGetAxis (pad[k].c, a) : a < 2 && a < SDL_JoystickNumAxes (pad[k].j) ? SDL_JoystickGetAxis (pad[k].j, a) : 0; }
	return 0;
}
/* (libretro's key numbers are SDL 1's: SDL2's for the letters and signs, the rest by scancode) */
static unsigned rkey (int sc, int sym)
{
	if (sym > 0 && sym < 128) return (unsigned) sym;
	if (sc >= 58 && sc <= 69) return RETROK_F1 + (unsigned) (sc - 58);
	switch (sc) { case 73: return RETROK_INSERT; case 74: return RETROK_HOME; case 75: return RETROK_PAGEUP; case 77: return RETROK_END; case 78: return RETROK_PAGEDOWN; case 79: return RETROK_RIGHT; case 80: return RETROK_LEFT;
	case 81: return RETROK_DOWN; case 82: return RETROK_UP; case 224: return RETROK_LCTRL; case 225: return RETROK_LSHIFT; case 226: return RETROK_LALT; case 228: return RETROK_RCTRL; case 229: return RETROK_RSHIFT; case 230: return RETROK_RALT; default: return 0; }
}
/* ---- the screen's mode. "screen = auto": the size the screen names as its own (one over 1920 x 1200: its largest of the same shape up to
 *  that - the screen enlarges it, the lines cost less), at the rate nearest the game's 60 a second. Or WIDTHxHEIGHT, WIDTHxHEIGHT@RATE */
static int mode_pick (SDL_DisplayMode *o)
{
	SDL_DisplayMode d, m; if (SDL_GetDesktopDisplayMode (0, &d)) return 0; const int n = SDL_GetNumDisplayModes (0); int ww = 0, wh = 0, wr = 0, have_m = 0; double best = 1e9;
	const char *want = mine ("screen", "auto"); if (sscanf (want, "%dx%d@%d", &ww, &wh, &wr) < 2) ww = wh = wr = 0;
	for (int pass = ww ? 0 : 1; pass < 2 && !have_m; pass++) {
		if (pass == 1) { if (ww) say ("settings: screen = %s: this screen has no such mode", want); ww = d.w; wh = d.h; wr = 0;
			const int big = d.w > d.h ? d.w : d.h, small = d.w > d.h ? d.h : d.w;
			if (big > 1920 || small > 1200) { long a = 0; for (int i = 0; i < n; i++) if (!SDL_GetDisplayMode (0, i, &m)) { const int b = m.w > m.h ? m.w : m.h, c = m.w > m.h ? m.h : m.w;
				if (b <= 1920 && c <= 1200 && fabs ((double) m.w / m.h / ((double) d.w / d.h) - 1) < 0.02 && (long) m.w * m.h > a) { a = (long) m.w * m.h; ww = m.w; wh = m.h; } } } }
		for (int i = 0; i < n; i++) if (!SDL_GetDisplayMode (0, i, &m) && m.w == ww && m.h == wh) { const double q = fabs (m.refresh_rate - (wr ? wr : 60)); if (q < best) { best = q; *o = m; have_m = 1; } } }
	say ("the screen's own: %d x %d, %d Hz; %d modes%s", d.w, d.h, d.refresh_rate, n, have_m ? "" : ", none chosen"); return have_m;
}
static void poll_nothing (void) { }
static void events (void)
{
	SDL_Event e; while (SDL_PollEvent (&e)) switch (e.type) {
	case E_QUIT: quit = 1; break; case E_JOYADD: pad_add (e.dev.which); break; case E_JOYGONE: pad_gone (e.dev.which); break;
	case E_AUDIOADD: case E_AUDIOGONE: if (now () - asec > 2) { asec = now (); audio_open (); } break;   /* (a headset, a USB sound card: in or out) */
	case E_KEYDOWN: case E_KEYUP: if (!e.key.repeat) { const unsigned k = rkey (e.key.scancode, e.key.sym); const int m = e.key.mod; if (k && k < 512) { keys[k] = e.type == E_KEYDOWN;
		if (kb_cb) kb_cb (e.type == E_KEYDOWN, k, k < 128 ? k : 0, (uint16_t) ((m & 3 ? RETROKMOD_SHIFT : 0) | (m & 0xC0 ? RETROKMOD_CTRL : 0) | (m & 0x300 ? RETROKMOD_ALT : 0))); } } break;
	default: break; }
}

int main (int argc, char **argv)
{
	if (argc < 6) { say ("vxbox CORE.so SYSTEM_DIR SAVE_DIR SETTINGS.txt GAME.bin"); return 2; }
	sys_dir = argv[2]; save_dir = argv[3]; const double t_start = now (); struct sigaction sa = { .sa_handler = on_sig }; sigaction (SIGTERM, &sa, NULL); sigaction (SIGINT, &sa, NULL);
	kread (argv[4], set, &nset, 200); snprintf (own_file, sizeof own_file, "%s/options.txt", save_dir); kread (own_file, own, &nown, 100);
	avol = fmin (fmax (atof (mine ("volume", "100")) / 100, 0), 1); swap_ab = !strcasecmp (mine ("controllers_swap", "off"), "on");
	void *so = dlopen (argv[1], RTLD_NOW | RTLD_LOCAL); if (!so) { say ("%s", dlerror ()); return 1; }
	#define X(n) p_##n = (__typeof__ (p_##n)) dlsym (so, #n); if (!p_##n) { say ("the core has no %s", #n); return 1; }
	CORE (X)
	#undef X
	SDL_SetHint ("SDL_VIDEO_EGL_ALLOW_TRANSPARENCY", "0"); SDL_SetHint ("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1");
	if (SDL_Init (K_VIDEO)) { say ("the screen: %s", SDL_GetError ()); return 1; }
	if (SDL_Init (K_AUDIO)) say ("the sound: %s", SDL_GetError ());
	if (SDL_Init (K_PAD | K_JOY)) say ("the controllers: %s", SDL_GetError ());
	{ char f[1200]; snprintf (f, sizeof f, "%s/gamecontrollerdb.txt", sys_dir); if (!access (f, R_OK)) say ("controller list: %d entries", SDL_GameControllerAddMappingsFromRW (SDL_RWFromFile (f, "rb"), 1)); }
	SDL_GL_SetAttribute (21, 4); SDL_GL_SetAttribute (17, 3); SDL_GL_SetAttribute (18, 0); SDL_GL_SetAttribute (5, 1); SDL_GL_SetAttribute (6, 0);   /* (OpenGL ES 3.0, two pictures, no depth) */
	SDL_DisplayMode pm = { 0 }; const int pmk = mode_pick (&pm);
	win = SDL_CreateWindow ("Vectrex_EMU", 0, 0, pmk ? pm.w : 640, pmk ? pm.h : 480, (pmk ? W_FULL : 0x1001) | W_GL); if (!win) { say ("the window: %s", SDL_GetError ()); return 1; }
	if (pmk) SDL_SetWindowDisplayMode (win, &pm);
	if (!SDL_GL_CreateContext (win)) { say ("OpenGL ES 3: %s", SDL_GetError ()); return 1; }
	SDL_ShowCursor (0); const int vs = !SDL_GL_SetSwapInterval (1); SDL_GL_GetDrawableSize (win, &sw, &shh); SDL_DisplayMode dm = { 0 }; SDL_GetCurrentDisplayMode (0, &dm); double hz = dm.refresh_rate > 0 ? dm.refresh_rate : 60;
	say ("screen: %d x %d, %.0f Hz (%s, %s)%s", sw, shh, hz, SDL_GetCurrentVideoDriver (), (const char *) glGetString (0x1F01), vs ? "" : ", no vertical sync");
	glClearColor (0, 0, 0, 1); glClear (0x4000); SDL_GL_SwapWindow (win);
	/* (what the file leaves out: the picture upright on the screen, no drawn case, the keyboard on; a picture the Pi 5 draws 60 times a second - larger
	 *  screens get it enlarged: at 1080 lines it made 45. Turned a quarter, the screen's height is the picture's short side) */
	preset ("rotate", "off"); preset ("case", "off"); preset ("keys", "on");
	{ const char *ro = mine ("rotate", "off"); const int odd = !strncmp (ro, "90", 2) || !strncmp (ro, "270", 3), cap = odd ? 600 : 800; if (!strcasecmp (mine ("size", "auto"), "auto") && shh > cap) { char z[20]; snprintf (z, sizeof z, "%d px", cap); kv *o = kfind (set, nset, "size"); if (o) snprintf (o->val, sizeof o->val, "%s", z); else preset ("size", z); say ("the picture: %d lines, enlarged", cap); } }
	p_retro_set_environment (env); p_retro_set_video_refresh (video); p_retro_set_audio_sample (audio_one); p_retro_set_audio_sample_batch (audio_batch); p_retro_set_input_poll (poll_nothing); p_retro_set_input_state (input_state); p_retro_init ();
	struct retro_game_info gi = { first_game (argv[5]), NULL, 0, NULL }; if (!p_retro_load_game (&gi)) { say ("%s: not loaded", gi.path); if (!strcmp (gi.path, argv[5])) return 1; gi.path = argv[5]; if (!p_retro_load_game (&gi)) return 1; }
	p_retro_get_system_av_info (&av); if (!hw_on) { say ("the core draws without the GPU: not here"); return 1; }
	core_fb ((int) av.geometry.max_width, (int) av.geometry.max_height); hw.context_reset (); audio_open (); sd ("READY=1");
	say ("ready after %.2f s: %u x %u, %.1f Hz", now () - t_start, av.geometry.base_width, av.geometry.base_height, av.timing.fps);
	const long nmax = getenv ("VXBOX_FRAMES") ? atol (getenv ("VXBOX_FRAMES")) : 0; const char *shot = getenv ("VXBOX_SHOT"); const int pads = getenv ("VXBOX_PADS") != NULL; long n = 0, runs = 0, late = 0, sn = 0; double acc = 0, last = 0, stat = now (), beat = 0, run_t = 0, run_max = 0; const double t_loop = now ();
	while (!quit) {
		events (); if (pads) for (unsigned u = 0; u < 2; u++) { static int was[2]; const int m = (uint16_t) input_state (u, RETRO_DEVICE_JOYPAD, 0, 256), x = input_state (u, RETRO_DEVICE_ANALOG, 0, 0), y = input_state (u, RETRO_DEVICE_ANALOG, 0, 1), k = m | (x > 9000) << 16 | (x < -9000) << 17 | (y < -9000) << 18 | (y > 9000) << 19;
			if (k != was[u]) { static const char *const N[20] = { "B", "Y", "SELECT", "START", "up", "down", "left", "right", "A", "X", "L", "R", "L2", "R2", "L3", "R3", "stick-right", "stick-left", "stick-up", "stick-down" }; char l[200] = ""; was[u] = k; for (int i = 0; i < 20; i++) if (k >> i & 1) { strcat (l, " "); strcat (l, N[i]); } say ("player %u:%s", u + 1, l[0] ? l : " -"); } }
		const double t = now (), fps = av.timing.fps > 0 ? av.timing.fps : 60; double dt = last ? t - last : 1 / fps; last = t; if (dt > 1.5 / hz && n > 60) late++; if (dt > 0.1) dt = 0.1;
		/* (the screen within 2 % of the emulator's rate: one run a refresh, the sound's rate follows - else by the clock) */
		int k = 1; if (fabs (hz / fps - 1) > 0.02 || !vs) { acc += dt * fps; k = (int) acc; acc -= k; } else { acc += dt * fps - 1; if (acc > 1.5) { k = 2; acc -= 1; } else if (acc < -1.5) acc = 0; }   /* (a refresh missed: the game catches up) */
		if (k > 4) k = 4;
		const double q = adev ? SDL_GetQueuedAudioSize (adev) / 4.0 / arate : 0; aratio = 1 + fmin (fmax ((q - 0.045) * 0.1, -0.005), 0.005);
		if (adev) { if (q < 0.002 && n > 120) adry++; nosound = q > 0.2; } else if (t - atry > 5) audio_open ();   /* (far behind: this refresh's sound left out) */
		for (int i = 0; i < k; i++) { nodraw = i < k - 1; p_retro_run (); runs++; } nodraw = 0;
		const double w = now () - t; run_t += w; if (w > run_max) run_max = w;
		present (); if (shot && n == nmax - 1) { FILE *f = fopen (shot, "wb"); unsigned char *b = malloc ((size_t) sw * shh * 4); if (f && b) { glReadPixels (0, 0, sw, shh, 0x1908, 0x1401, b); fprintf (f, "P6\n%d %d\n255\n", sw, shh); for (int y = shh - 1; y >= 0; y--) for (int x = 0; x < sw; x++) fwrite (b + ((size_t) y * sw + x) * 4, 1, 3, f); fclose (f); } free (b); }
		SDL_GL_SwapWindow (win); n++; sn++;
		if (now () - beat > 1) { beat = now (); sd ("WATCHDOG=1"); }
		if (now () - stat > (nmax ? 2 : 60)) { const double s = now () - stat; stat = now (); say ("%.1f pictures/s, %.1f runs/s, %.1f ms a run (most %.1f), %ld late, sound %.0f ms (%ld dry)", sn / s, runs / s, run_t / sn * 1e3, run_max * 1e3, late, q * 1e3, adry); sn = runs = late = 0; adry = 0; run_t = run_max = 0; }
		if (nmax && n >= nmax) break; }
	say ("ends after %ld refreshes, %.1f a second", n, n / (now () - t_loop)); sd ("STOPPING=1");
	p_retro_unload_game (); p_retro_deinit (); SDL_Quit (); return 0;
}
