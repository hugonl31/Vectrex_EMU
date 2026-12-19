/* gun.c - the lightgun (included by vecx.c): a pointer - the PC's mouse, later RetroArch's lightgun / pointer and the
 * phones' touch - aims a game's own reticle (Tony via the owner, 2026-11-29: "it would be great to be able to control
 * the reticle with a mouse ... star hawk comes to mind").
 *
 * A Vectrex game with a gun sight keeps where it is in its RAM and moves it as the stick says: Star Hawk at 7 units a
 * frame with the stick right over, half that at half (measured 2026-11-29: X at $C8B5 and $C8BA, Y at $C8B6 and $C8B9,
 * -120..120; drawn at 17500 + 130 X, 20500 - 130 Y in the lines' units, to the unit). Each game its own profile: where
 * its sight is, how far it goes, where it is drawn, and how to tell it is in play. The frontend sends where the pointer
 * is (the lines' units - as the light pen's, vt_set_analog 24 / 25) and the mode (vt_set_analog 31 32 33):
 *
 *   steer  the stick moves the sight to the pointer as fast as the game lets it - no change to the game: the stick
 *          the frame is recorded with is the one that steered (recordings replay)
 *   place  the sight is put where the pointer is (written into the game's RAM each frame, the stick held centred) - a
 *          lightgun's feel; a change to the game (not online - the frontends leave it out there)
 *
 * Outside play (the title, between rounds), or in a game with no profile, nothing is touched: the frontend's stick
 * goes through as it is. Copyright (c) 2026 Hugo Bokhorst. Part of Vectrex_EMU; see LICENSE.md. */

typedef struct {
	const char *title;                      /* (in the cartridge's first 64 bytes) */
	unsigned short ax[2], ay[2];            /* (its sight's X and Y: every copy the game keeps) */
	int lo, hi;                             /* (how far it goes, both ways) */
	double cx, cy, k;                       /* (drawn at cx + k X, cy - k Y in the lines' units) */
	unsigned short act; unsigned char actv; /* (in play while this byte is this) */
	int vmax;                               /* (units a frame with the stick right over) */
	int step, base;                         /* (the stick that moves it d units a frame: base + step d - steer) */
} gun_prof;
static const gun_prof gun_profs[] = {
	{ "STAR HAWK", { 0xC8B5, 0xC8BA }, { 0xC8B6, 0xC8B9 }, -120, 120, 17500.0, 20500.0, 130.0, 0xC880, 0xFF, 7, 16, 16 },   /* (its sight moves a frame
	                                           after the stick says: 24-39 one unit a frame, 40-55 two ... 127 seven) */
};
static double gun_x, gun_y; static int gun_mode;   /* (the pointer, in the lines' units; 0 off, 1 steer, 2 place) */
/* a "position" game - the stick is the sight (Star Wars, The Empire Strikes Back: the arcade's yoke): where the sight is with
 * the stick centred and how far it goes a stick unit each way - from the frontend, its calibration or its built-in list
 * (vt_set_analog 34 on / off, 35 36 the centre, 37 38 left / right, 39 40 up / down - the lines' units). It wins over the
 * table above: the pointer becomes the stick that puts the sight under it, in play or not (the stick only aims) */
static int gun_pos; static double gun_ox, gun_oy, gun_kl = 150, gun_kr = 150, gun_ku = 150, gun_kd = 150;
/* (Star Wars learns its stick: the furthest it has seen each way is the screen's edge - a stick of 64 puts the sight 11900
 * units out at first, 9080 once 127 has been seen; measured 2026-11-29. So the game is shown the whole range each time the
 * lightgun takes over - 3 frames right-up, 3 left-down (gun_teach) - and the profile is for that: 142 / 144 a step)
 * (41: the game's own dead zone, in stick steps - Star Wars: the sight stays centred up to 16, then jumps to 17 x 142 units.
 * A sight wanted inside it: the stick alternates between centred and just outside, in the share that averages to it - the
 * game smooths its sight over some 40 frames, so it settles in between; gun_ex / gun_ey: what is owed so far) */
static double gun_dz, gun_ex, gun_ey;
/* (42: speed-up - a game that glides its sight to the stick (Star Wars: 19 % of the way a frame, after 3 frames) is pushed
 * harder while it is on its way: the stick is where a model of that glide is plus G times what is left (G 1: off - the
 * stick is the target). The model is the game's glide without its delay; G at most ~2.5 keeps it from overshooting) */
static double gun_g = 1, gun_mx, gun_my;
static int gun_teach;                       /* (frames left of showing the game the stick's whole range) */
#define GUN_GLIDE 0.19
static int gun_seen = -2;                   /* (the profile found for the cartridge in: -1 none, -2 not looked yet) */
static int gun_px, gun_py;                  /* (steer: the move asked last frame - the game makes it this frame) */

static void gun_set (int what, double v)
{
	if (what == 0) gun_x = v;
	else if (what == 1) gun_y = v;
	else if (what == 2) { const int was = gun_mode; gun_mode = v < 0.5 ? 0 : v < 1.5 ? 1 : 2; gun_seen = -2; if (!was && gun_mode && gun_pos) gun_teach = 6; }
	else if (what == 3) { const int was = gun_pos; gun_pos = v > 0.5; if (!was && gun_pos && gun_mode) gun_teach = 6; }
	else if (what == 4) gun_ox = v;
	else if (what == 5) gun_oy = v;
	else if (what == 10) gun_dz = v < 0 ? 0 : v;
	else if (what == 11) gun_g = v < 1 ? 1 : v > 4 ? 4 : v;
	else { v = v < 1 ? 1 : v; if (what == 6) gun_kl = v; else if (what == 7) gun_kr = v; else if (what == 8) gun_ku = v; else if (what == 9) gun_kd = v; }
}
static int gun_find (void)                  /* (the cartridge's profile, by its title) */
{
	unsigned char h[64];
	for (int i = 0; i < 64; i++) h[i] = e6809_read8 ((unsigned) i);
	for (int p = 0; p < (int) (sizeof gun_profs / sizeof gun_profs[0]); p++) {
		const size_t L = strlen (gun_profs[p].title);
		for (size_t i = 0; i + L <= 64; i++) if (!memcmp (h + i, gun_profs[p].title, L)) return p;
	}
	return -1;
}
static double gun_dither (double s, double *e)  /* (a stick inside the game's dead zone: alternated, see gun_dz) */
{
	if (gun_dz < 0.5 || fabs (s) >= gun_dz) { *e = 0; return s; }
	const double L = floor (gun_dz) + 1;
	*e += s;
	const double o = *e >= L / 2 ? L : *e <= -L / 2 ? -L : 0;
	*e -= o;
	return o;
}
static int gun_s8 (unsigned a) { const int v = e6809_read8 (a); return v > 127 ? v - 256 : v; }

/* one frame's input, before the frame runs: the stick player 1 gives (m[0] X, m[1] Y, 128 the middle), steered or held */
void vt_gun_frame (unsigned char *m)
{
	if (!gun_mode) return;
	if (gun_pos) {                                                     /* (a position game: the stick under the pointer) */
		if (gun_teach > 0) {                                            /* (first the whole range: right-up, left-down) */
			m[0] = m[1] = gun_teach-- > 3 ? 255 : 1;
			gun_mx = gun_my = gun_ex = gun_ey = 0;
			return;
		}
		const double dx = gun_x - gun_ox, dy = gun_oy - gun_y;          /* (up: the lines' y falls) */
		double sx = dx / (dx > 0 ? gun_kr : gun_kl), sy = dy / (dy > 0 ? gun_ku : gun_kd);
		if (gun_g > 1.01) {                                              /* (speed-up: past where the glide is) */
			sx = gun_mx + gun_g * (sx - gun_mx); sy = gun_my + gun_g * (sy - gun_my);
		}
		sx = sx > 127 ? 127 : sx < -127 ? -127 : sx; sy = sy > 127 ? 127 : sy < -127 ? -127 : sy;
		gun_mx += GUN_GLIDE * (sx - gun_mx); gun_my += GUN_GLIDE * (sy - gun_my);   /* (the glide, as the game makes it) */
		sx = gun_dither (sx, &gun_ex); sy = gun_dither (sy, &gun_ey);
		m[0] = (unsigned char) (int) floor (sx + 128.5); m[1] = (unsigned char) (int) floor (sy + 128.5);
		return;
	}
	if (gun_seen == -2) gun_seen = gun_find ();
	if (gun_seen < 0) return;
	const gun_prof *p = &gun_profs[gun_seen];
	gun_px = gun_px * (gun_mode == 1); gun_py = gun_py * (gun_mode == 1);
	if (e6809_read8 (p->act) != p->actv) { gun_px = gun_py = 0; return; }   /* (not in play: the stick as it is) */
	const int x = gun_s8 (p->ax[0]), y = gun_s8 (p->ay[0]);
	if (x != gun_s8 (p->ax[1]) || y != gun_s8 (p->ay[1]) || x < p->lo || x > p->hi || y < p->lo || y > p->hi) { gun_px = gun_py = 0; return; }   /* (not the sight) */
	double tx = (gun_x - p->cx) / p->k, ty = (p->cy - gun_y) / p->k;   /* (where the pointer is, in the sight's units) */
	tx = tx < p->lo ? p->lo : tx > p->hi ? p->hi : tx; ty = ty < p->lo ? p->lo : ty > p->hi ? p->hi : ty;
	const int ix = (int) floor (tx + 0.5), iy = (int) floor (ty + 0.5);
	if (gun_mode == 2) {                                               /* place: there, now */
		for (int k = 0; k < 2; k++) { e6809_write8 (p->ax[k], (unsigned char) ix); e6809_write8 (p->ay[k], (unsigned char) iy); }
		m[0] = m[1] = 128;
		return;
	}
	/* steer: from where the sight will be once last frame's move is made, the move that brings it there - as many units
	 * as are left, vmax at most - and the stick that makes exactly that move; centred once there */
	int dx = ix - (x + gun_px), dy = iy - (y + gun_py);
	dx = dx > p->vmax ? p->vmax : dx < -p->vmax ? -p->vmax : dx; dy = dy > p->vmax ? p->vmax : dy < -p->vmax ? -p->vmax : dy;
	const int ax_ = dx < 0 ? -dx : dx, ay_ = dy < 0 ? -dy : dy;
	int sx = ax_ ? p->base + p->step * ax_ : 0, sy = ay_ ? p->base + p->step * ay_ : 0;
	sx = sx > 127 ? 127 : sx; sy = sy > 127 ? 127 : sy;
	if (dx < 0) sx = -sx; if (dy < 0) sy = -sy;
	gun_px = dx; gun_py = dy;
	m[0] = (unsigned char) (sx + 128); m[1] = (unsigned char) (sy + 128);
}
