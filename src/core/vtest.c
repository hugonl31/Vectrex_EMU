#include <ctype.h>
/* vtest - headless scripted Vectrex test harness (vecx core, GPL).
 *
 * Models the Last Human cartridge: 64 KiB image, PB6 -> A15 with a pull-up
 * (bank = DDRB.6 ? ORB.6 : 1).
 *
 * usage: vtest bios.bin cart.bin script.txt [outdir]
 *
 * script commands (one per line, '#' comments):
 *   run N            run N game frames (a frame ends at each Wait_Recal call;
 *                    falls back to 30000 cycles if Wait_Recal is not called)
 *   cycles N         run N CPU cycles
 *   joy X Y          joystick 1 analog value, -128..127 (Y positive = up)
 *   btn MASK         buttons held, bit0..3 = controller 1 buttons 1..4
 *   shot FILE.png    write the vectors of the last completed frame
 *   wav FILE.wav     start recording PSG audio
 *   wavend           stop recording
 *   peek ADDR [N]    print N RAM bytes (hex address)
 *   stats            print frame/bank statistics
 *   expectbank B     fail unless current cart bank == B
 *   bot SYM N [SKILL] simulated player for N frames (see bot.c)
 *
 * or: vtest bios cart --live REC.bin [SYM]          interactive play over a pipe (see live.c)
 *     vtest bios cart --replay REC.bin SYM OUT.csv  replay a recording, per-frame telemetry
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#define _USE_MATH_DEFINES
#include <math.h>
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif
#ifdef _WIN32                           /* (also builds with MSVC: the standalone Windows core) */
#include <io.h>
#include <fcntl.h>
#define dup _dup
#define dup2 _dup2
#define fdopen _fdopen
#else
#include <unistd.h>
#endif
#include "vecx.h"
#if defined(_M_X64) || defined(__x86_64__)              /* (the time-stamp counter, for the test timings) */
#ifdef _MSC_VER
#include <intrin.h>
#else
#include <x86intrin.h>
#endif
#define VT_TSC() __rdtsc ()
#else
#define VT_TSC() 0ull
#endif
#include "e8910.h"

unsigned e6809_get_pc (void);
unsigned e6809_get_s (void);
unsigned e6809_get_x (void);
unsigned e6809_get_u (void);
unsigned e6809_get_y (void);
unsigned e6809_get_a (void);
unsigned e6809_get_b (void);
void e8910_init_headless (void);
void e8910_render (unsigned char *buf, int len);
extern unsigned char (*e6809_read8) (unsigned address);

/* ---------- line capture ---------- */
typedef struct { long x0, y0, x1, y1; unsigned char c, rgb; unsigned cyc, t0; } line_t;   /* (rgb: the 3D Imager's filter, imager.c) */
#define MAXL 40000
static line_t cur[MAXL], last[MAXL];
/* (the 3D Imager's centre view: the strokes as the game draws them - vecx.c id_step - and each piece's two moments) */
typedef struct { long x0, y0, x1, y1; unsigned long long t0, t1; unsigned char c, rgb; unsigned run, tag; } iline_t;
static iline_t icur[MAXL]; static int nicur;                 /* (left out of the run-ahead saves - live.c: a picture only, megabytes) */
unsigned long long vt_line_ta, vt_line_tb; static unsigned long long cta[MAXL], ctb[MAXL];
void vt_iline (long x0, long y0, long x1, long y1, unsigned char c, unsigned char rgb, unsigned long long t0, unsigned long long t1, unsigned run, unsigned tag)
{
	if (nicur < MAXL) { iline_t *l = &icur[nicur++]; l->x0 = x0; l->y0 = y0; l->x1 = x1; l->y1 = y1; l->c = c; l->rgb = rgb; l->t0 = t0; l->t1 = t1; l->run = run; l->tag = tag; }
}
static int ncur, nlast;

/* ---------- beam trace (VT_BEAMTRACE=1, the beam-trace renderer): the lit cycles of a frame ---------- */
typedef struct { float x, y, lev; unsigned char z; unsigned t; } beam_t;
#define MAXB 400000
static beam_t *bcur, *blast; static int nbcur, nblast;
extern void (*vt_beam_hook) (double x, double y, double lev, unsigned char z, unsigned long long t);
static void beam_take (double x, double y, double lev, unsigned char z, unsigned long long t)
{
	extern unsigned long long vt_frame_t0;
	if (lev <= 0.0 || nbcur >= MAXB) return;
	beam_t *b = &bcur[nbcur++]; b->x = (float) x; b->y = (float) y; b->lev = (float) lev; b->z = z;
	b->t = (unsigned) (t > vt_frame_t0 ? t - vt_frame_t0 : 0);
}
/* ---------- the 3D Imager's centre view (vt_imager_centre - live setting 30, the libretro option): one picture as from between
 * the eyes, for aiming (Tony, 2026-11-26: in 3D Narrow Escape the ship moves sideways between the eyes' pictures). The games
 * draw each eye the same lines in the same order, every object moved sideways by its own depth (3D Narrow Escape: its text 1918
 * units, its ship 3169, the rest 3968). So the left eye's lines (rgb bit 3) each go halfway to their partner - the right eye's
 * line of the same colour drawn as many lines into its pass, of the same shape and height (a few lines' slip allowed); a line
 * with no partner stays the left eye's. The frontends then show the left eye's lines alone. The right eye's last pass of each
 * colour is kept here (not in a save: a picture only) */
int vt_imager_centre;
#define IMC_N (MAXL / 4)
#define IMC_Y 1500                                             /* (how far a piece may have moved up or down between the passes) */
#define IMC_K 2500                                             /* (a shift unlike the last pair's counts up to this: the next object may
                                                                  be at another depth - 3D Crazy Coaster's flat cactus after its bar) */
#define IMC_W 0.5                                              /* (a move up or down, a unit's cost: the same height first) */
static long lmin_ (long a, long b) { return a < b ? a : b; }
static line_t imc_r[3][IMC_N]; static int imc_nr[3];         /* (the right eye's last pass of each colour) */
static unsigned char imc_u[3][IMC_N];                         /* (its pieces already paired in the left eye's pass now) */
static line_t imc_lp[3][IMC_N], imc_la[3][IMC_N]; static int imc_nlp[3], imc_nla[3];   /* (the left eye's last whole pass, the one going on - as drawn) */
static unsigned char imc_lu[3][IMC_N];                        /* (the last pass's pieces already paired) */
static line_t *imc_P; static int imc_np, imc_w; static unsigned char *imc_U;   /* (the partner pass in use: 0 the right eye's, 1 the left eye's last) */
static int imc_key = -1, imc_j[2][3], imc_hp[2][3]; static long imc_ps[2][3], imc_py[2][3];   /* (the pass going on; each colour's place in its partner, the last shifts) */
static unsigned char imc_pl[MAXL]; static float imc_s0[MAXL], imc_s1[MAXL]; static int imc_jt, imc_hpt; static long imc_pst, imc_pyt;   /* (this frame's left-eye pieces: paired, the shift found at each end) */
/* (each eye's picture paired as one whole, all its colours together - the colour a strong preference, not a wall: the owner,
 * 2026-11-27, "we need to merge left and right as separate entities with recognizable colors, then only color the merged image" -
 * an object's pieces fall into the colour passes differently in the two eyes; paired colour by colour, the rest of the one pass
 * took a wrong partner. Tried 2026-11-27 and set aside: see imc_col) */
static int imc_whole = -1;
#define IMC_CC 3000                                            /* (a partner of another colour: this much more) */
static int imc_col (unsigned char rgb)
{
	const int c = rgb & 7, k = c == 1 ? 0 : c == 2 ? 1 : c == 4 ? 2 : -1;
	if (imc_whole < 0) { const char *e = getenv ("VT_IMC_WHOLE"); imc_whole = e && atoi (e); }   /* (colour by colour - the default again: paired
	                                              whole, an object took a partner of another colour now and then and jumped from frame to frame -
	                                              the owner's PC, 2026-11-27, "total mess now"; VT_IMC_WHOLE=1: whole, a test) */
	return k < 0 ? -1 : imc_whole ? 0 : k;
}
/* (key, index) pairs sorted by the key - qsort: the pieces come in no useful order */
typedef struct { long k; int i; } imc_ki;
static int imc_kicmp (const void *a, const void *b) { const long x = ((const imc_ki *) a)->k, y = ((const imc_ki *) b)->k; return x < y ? -1 : x > y; }
/* shifts and their weights sorted together by the shift (a median weighed by length) - qsort: a corridor's chain has hundreds */
typedef struct { float v, w; } imc_vw;
static int imc_vwcmp (const void *a, const void *b) { const float x = ((const imc_vw *) a)->v, y = ((const imc_vw *) b)->v; return x < y ? -1 : x > y; }
static void imc_wsort (float *v, float *w, int n)
{
	static imc_vw t[MAXL]; if (n > MAXL) n = MAXL;
	for (int i = 0; i < n; i++) { t[i].v = v[i]; t[i].w = w[i]; }
	qsort (t, (size_t) n, sizeof t[0], imc_vwcmp);
	for (int i = 0; i < n; i++) { v[i] = t[i].v; w[i] = t[i].w; }
}
/* step 2's strokes: pieces in a row that join and go on straight; their ends in order (low y first, a level one low x first) */
typedef struct { int i0, i1, cl; double ax, ay, bx, by; } imc_stroke;
static int imc_strokes (line_t *const *P, int n, imc_stroke *S, int smax)
{
	int ns = 0, s0 = 0;
	for (int i = 1; i <= n && ns < smax; i++) {
		if (i < n) {
			const line_t *a = P[i - 1], *b = P[i];
			const double ax = a->x1 - a->x0, ay = a->y1 - a->y0, bx = b->x1 - b->x0, by = b->y1 - b->y0;
			const double na = sqrt (ax * ax + ay * ay), nb = sqrt (bx * bx + by * by);
			const int joined = labs (b->x0 - a->x1) <= 2 && labs (b->y0 - a->y1) <= 2;
			const int straight = na < 1 || nb < 1 || (fabs (ax * by - ay * bx) <= 0.08 * na * nb && ax * bx + ay * by > 0);   /* (a line's start bends a little: the beam's lag) */
			if (joined && straight && (a->rgb & 7) == (b->rgb & 7)) continue;   /* (a colour change ends a stroke) */
		}
		imc_stroke *t = &S[ns++]; t->i0 = s0; t->i1 = i - 1; s0 = i; t->cl = P[t->i0]->rgb & 7;
		double x0 = (double) P[t->i0]->x0, y0 = (double) P[t->i0]->y0, x1 = (double) P[t->i1]->x1, y1 = (double) P[t->i1]->y1;
		const int flip = fabs (y0 - y1) > 2 ? y0 > y1 : x0 > x1;
		if (flip) { t->ax = x1; t->ay = y1; t->bx = x0; t->by = y0; } else { t->ax = x0; t->ay = y0; t->bx = x1; t->by = y1; }
	}
	return ns;
}
/* step 2: the left eye's pieces step 1 left, by strokes - each to the partner pass's stroke at about the same height, every point
 * moved by the shift there along it (a rail going into the distance: its near end moves more than its far one). The strokes are
 * paired in order with a few strokes' slip (the shifts most like the last pair's), else the smallest shift anywhere - and the
 * order tried both ways: a pass drawn the other way round (3D Crazy Coaster's blue, the 3D Imager Test's page 2) pairs in reverse */
#define IMC_S 4096
static imc_stroke imc_sl[IMC_S], imc_sr[IMC_S];
static int imc_sri[IMC_S]; static double imc_sray[IMC_S];   /* (the partner strokes by their low end ay - imc_step2 sorts them) */
static int imc_match (int nsl, int nsr, int dir, int *pm, double *p0s, double *p1s, double *score)
{
	static unsigned char su[IMC_S]; memset (su, 0, (size_t) nsr);
	int j = 0, hp = 0, n = 0; double p0 = 0, p1 = 0, py = 0, tot = 0;
	for (int k = 0; k < nsl; k++) {
		const imc_stroke *a = &imc_sl[k]; int got = -1, gq = -1; double g0 = 0, g1 = 0, gy = 0, gc = 0;
		if (fabs (a->bx - a->ax) + fabs (a->by - a->ay) < 48) { pm[k] = -1; continue; }   /* (a dot or a line's slow tail: its neighbours' shift) */
		int zlo = 0, zhi = nsr; { const double yl = a->ay - IMC_Y; while (zlo < zhi) { const int md = (zlo + zhi) / 2; if (imc_sray[md] < yl) zlo = md + 1; else zhi = md; } }
			for (int zz = zlo; zz < nsr && imc_sray[zz] <= a->ay + IMC_Y; zz++) {   /* (only those whose low end is near: the window) */
				const int m = imc_sri[zz], q = dir > 0 ? m : nsr - 1 - m; const imc_stroke *b = &imc_sr[m];
				if (su[m] || fabs (b->ay - a->ay) > IMC_Y || fabs (b->by - a->by) > IMC_Y) continue;
				const double s0 = b->ax - a->ax, s1 = b->bx - a->bx, sy = 0.5 * (b->ay - a->ay + b->by - a->by);
				const double dl = fabs (hypot (b->bx - b->ax, b->by - b->ay) - hypot (a->bx - a->ax, a->by - a->ay));   /* (its length unlike: a cost -
				                                              3D Narrow Escape's ring side took a shorter one, 2043 less, its ends one up, one down; a near
				                                              ring grows much between the pictures, so no rule) */
				if (fabs (s0) > 16000 || fabs (s1) > 16000) continue;
				{ const double ln = sqrt ((a->bx - a->ax) * (a->bx - a->ax) + (a->by - a->ay) * (a->by - a->ay));
				  if (fabs (s1 - s0) > 0.5 * ln + 200) continue; }   /* (its ends' shifts as far apart as its length allows) */
				const double cst = (hp ? fmin (fabs (s0 - p0) + fabs (s1 - p1) + fabs (sy - py), IMC_K) : 0) + (q >= j && q < j + 8 ? (q - j) * 20.0 : 300.0)
				                   + (fabs (s0) + fabs (s1)) / 20 + fabs (sy) * IMC_W + dl + (a->cl != b->cl ? IMC_CC : 0);   /* (as step 1) */
				if (got < 0 || cst < gc) { got = m; g0 = s0; g1 = s1; gy = sy; gc = cst; gq = q; }
			}
		if (gq >= 0) j = gq + 1;
		pm[k] = got;
		if (got < 0) continue;
		tot += fabs (hypot (imc_sr[got].bx - imc_sr[got].ax, imc_sr[got].by - imc_sr[got].ay) - hypot (a->bx - a->ax, a->by - a->ay));
		if (hp) tot += fmin (fabs (g0 - p0) + fabs (g1 - p1) + fabs (gy - py), IMC_K);
		tot += 0.1 * (fabs (g0) + fabs (g1)) + IMC_W * fabs (gy) + (a->cl != imc_sr[got].cl ? IMC_CC : 0);
		su[got] = 1; hp = 1; p0 = g0; p1 = g1; py = gy; p0s[k] = g0; p1s[k] = g1; n++;
	}
	*score = n * 1e7 - tot;
	return n;
}
static void imc_step2 (line_t **LP, int nl)
{
	static line_t *RP[IMC_N]; static int RI[IMC_N]; static int pm[2][IMC_S]; static double ps0[2][IMC_S], ps1[2][IMC_S];
	int nr = 0;
	for (int k = 0; k < imc_np; k++) if (!imc_U[k]) { RI[nr] = k; RP[nr++] = &imc_P[k]; }
	if (!nl || !nr) return;
	const int nsl = imc_strokes (LP, nl, imc_sl, IMC_S), nsr = imc_strokes (RP, nr, imc_sr, IMC_S);
	{ static imc_ki t[IMC_S]; for (int k = 0; k < nsr; k++) { t[k].k = (long) floor (imc_sr[k].ay); t[k].i = k; }
	  qsort (t, (size_t) nsr, sizeof t[0], imc_kicmp); for (int k = 0; k < nsr; k++) { imc_sri[k] = t[k].i; imc_sray[k] = imc_sr[t[k].i].ay; } }
	double sc[2]; imc_match (nsl, nsr, 1, pm[0], ps0[0], ps1[0], &sc[0]); imc_match (nsl, nsr, -1, pm[1], ps0[1], ps1[1], &sc[1]);
	const int w = sc[1] > sc[0];
	/* (two strokes side by side keep their order in the other eye: a pair the other way round - the arch's posts each paired with
	 *  the other's, 3D Crazy Coaster - swapped back, when that brings their shifts much nearer) */
	static imc_ki lo_[IMC_S]; for (int k = 0; k < nsl; k++) { lo_[k].k = (long) floor (imc_sl[k].ay); lo_[k].i = k; }
	qsort (lo_, (size_t) nsl, sizeof lo_[0], imc_kicmp);
	for (int z1 = 0; z1 < nsl; z1++) for (int z2 = z1 + 1; z2 < nsl && lo_[z2].k < imc_sl[lo_[z1].i].by; z2++) {   /* (only strokes whose heights overlap) */
		const int k1 = lo_[z1].i < lo_[z2].i ? lo_[z1].i : lo_[z2].i, k2 = lo_[z1].i < lo_[z2].i ? lo_[z2].i : lo_[z1].i;
		const int m1 = pm[w][k1], m2 = pm[w][k2]; if (m1 < 0 || m2 < 0) continue;
		const imc_stroke *A1 = &imc_sl[k1], *A2 = &imc_sl[k2], *B1 = &imc_sr[m1], *B2 = &imc_sr[m2];
		if (A1->by - A1->ay < 200 || A2->by - A2->ay < 200 || fmax (A1->ay, A2->ay) >= fmin (A1->by, A2->by)) continue;
		if ((A1->ax + A1->bx < A2->ax + A2->bx) == (B1->ax + B1->bx < B2->ax + B2->bx)) continue;
		if (fabs (B2->ay - A1->ay) > IMC_Y || fabs (B2->by - A1->by) > IMC_Y || fabs (B1->ay - A2->ay) > IMC_Y || fabs (B1->by - A2->by) > IMC_Y) continue;
		const double n10 = B2->ax - A1->ax, n11 = B2->bx - A1->bx, n20 = B1->ax - A2->ax, n21 = B1->bx - A2->bx;
		const double l1 = sqrt ((A1->bx - A1->ax) * (A1->bx - A1->ax) + (A1->by - A1->ay) * (A1->by - A1->ay)), l2 = sqrt ((A2->bx - A2->ax) * (A2->bx - A2->ax) + (A2->by - A2->ay) * (A2->by - A2->ay));
		if (fabs (n11 - n10) > 0.5 * l1 + 200 || fabs (n21 - n20) > 0.5 * l2 + 200) continue;
		if (fabs (0.5 * (n10 + n11) - 0.5 * (n20 + n21)) >= 0.3 * fabs (0.5 * (ps0[w][k1] + ps1[w][k1]) - 0.5 * (ps0[w][k2] + ps1[w][k2]))) continue;   /* (only when that
		                                              makes them much nearer: things at two depths side by side may change places - 3D Narrow Escape's
		                                              bowtie in front of a ring, 45 units apart) */
		pm[w][k1] = m2; pm[w][k2] = m1; ps0[w][k1] = n10; ps1[w][k1] = n11; ps0[w][k2] = n20; ps1[w][k2] = n21;
	}
	for (int k = 0; k < nsl; k++) {
		const int got = pm[w][k]; if (got < 0) continue;
		const imc_stroke *a = &imc_sl[k]; const double g0 = ps0[w][k], g1 = ps1[w][k];
		for (int i = imc_sr[got].i0; i <= imc_sr[got].i1; i++) imc_U[RI[i]] = 1;
		const double vx = a->bx - a->ax, vy = a->by - a->ay, vv = vx * vx + vy * vy;
		for (int i = a->i0; i <= a->i1; i++) {
			const line_t *l = LP[i]; const int q = (int) (l - last);
			double t = vv > 0 ? ((l->x0 - a->ax) * vx + (l->y0 - a->ay) * vy) / vv : 0; t = t < 0 ? 0 : t > 1 ? 1 : t;
			imc_s0[q] = (float) (g0 + (g1 - g0) * t);
			t = vv > 0 ? ((l->x1 - a->ax) * vx + (l->y1 - a->ay) * vy) / vv : 0; t = t < 0 ? 0 : t > 1 ? 1 : t;
			imc_s1[q] = (float) (g0 + (g1 - g0) * t); imc_pl[q] = 1;
		}
	}
}
/* step 1 for one order (dir 1: as drawn, -1: the partner pass the other way round): each left-eye piece of last[i0..i1] to a
 * partner piece of the same shape and about the same height - drawn the same way or the other way (a box drawn the other way round: its
 * left side goes up where the other eye's goes down) - within a few pieces of the last pair's (the shifts most like it; the
 * first: the next in order), else the smallest shift anywhere. Its pairs (pm: the partner, sh0 / sh1: the shift at each end) and
 * its score: the pairs, then the steadier shifts - an object is moved whole, so right pairs keep the shift from piece to piece
 * (the smallest shift is no rule: a box nearer than it is wide finds its other side, drawn the other way, closer) */
static int imc_yi[IMC_N], imc_ny; static long imc_yk[IMC_N];   /* (the partner pass's pieces sorted by their shape - dx, dy in 16-unit cells) */
static long imc_shk (long dx, long dy) { return ((long) floor (dx / 16.0) + 8192) * 16384 + ((long) floor (dy / 16.0) + 8192); }
static const line_t *imc_yp; static int imc_yn = -1; static long imc_ys;
static void imc_yindex (void)
{
	const long sig = imc_np ? imc_P[0].x0 * 31 + imc_P[imc_np - 1].y1 : 0;
	if (imc_yp == imc_P && imc_yn == imc_np && imc_ys == sig) return;   /* (the same pass: as it was) */
	imc_yp = imc_P; imc_yn = imc_np; imc_ys = sig; imc_ny = imc_np;
	{ static imc_ki t[IMC_N]; for (int k = 0; k < imc_np; k++) { t[k].k = imc_shk (imc_P[k].x1 - imc_P[k].x0, imc_P[k].y1 - imc_P[k].y0); t[k].i = k; }
	  qsort (t, (size_t) imc_np, sizeof t[0], imc_kicmp); for (int k = 0; k < imc_np; k++) { imc_yi[k] = t[k].i; imc_yk[k] = t[k].k; } }
}
static double imc_step1 (int c, int i0, int i1, int dir, int *pm, long *sh0, long *sh1, unsigned char *used)
{
	const int nr = imc_np; int j = dir > 0 ? imc_j[imc_w][c] : 0, hp = dir > 0 ? imc_hp[imc_w][c] : 0, n = 0;
	long ps = dir > 0 ? imc_ps[imc_w][c] : 0, py = dir > 0 ? imc_py[imc_w][c] : 0; double tot = 0;
	for (int i = i0; i <= i1; i++) {
		pm[i - i0] = -1;
		const line_t *a = &last[i];
		if (imc_col (a->rgb) != c || !(a->rgb & 8)) continue;
		const long adx = a->x1 - a->x0, ady = a->y1 - a->y0;
		if (labs (adx) + labs (ady) < 48) continue;         /* (a dot has no shape to know its partner by: it takes its neighbours' shift - up
		                                                       to 48 units: a line's slow last pieces, 8 x 8, took any small piece near and stood
		                                                       off its line - single dots flashing, the owner 2026-11-27) */
		int got = -1, gq = -1; long g0 = 0, g1 = 0, gy = 0, gc = 0;
		/* (the partners within the height window only: the pass's pieces sorted by their lower end - a whole eye's pieces against a
		 *  whole eye's, every pair, made the picture stutter; the owner 2026-11-27) */
		/* (only the partners of the same shape - drawn the same way: its dx, dy; the other way: -dx, -dy -, from the cells round it:
		 *  a whole eye against a whole eye, every pair, made the picture stutter - the owner 2026-11-27) */
		for (int e = 0; e < 6; e++) {
			const long sx = e < 3 ? adx : -adx, sy_ = e < 3 ? ady : -ady, cx = (long) floor (sx / 16.0) + (e % 3) - 1, cyl = (long) floor (sy_ / 16.0) - 1;
			const long klo = (cx + 8192) * 16384 + (cyl + 8192), khi = klo + 2;
			int lo = 0, hi = imc_ny; while (lo < hi) { const int md = (lo + hi) / 2; if (imc_yk[md] < klo) lo = md + 1; else hi = md; }
			for (int zz = lo; zz < imc_ny && imc_yk[zz] <= khi; zz++) {
				const int m = imc_yi[zz], q = dir > 0 ? m : nr - 1 - m; const line_t *b = &imc_P[m];
				if (used[m]) continue;
				const long bdx = b->x1 - b->x0, bdy = b->y1 - b->y0; long s0, s1, sy;
				if (labs (adx - bdx) <= 8 && labs (ady - bdy) <= 8 && labs (a->y0 - b->y0) <= IMC_Y) { s0 = b->x0 - a->x0; s1 = b->x1 - a->x1; sy = b->y0 - a->y0; }   /* (drawn the same way) */
				else if (labs (adx + bdx) <= 8 && labs (ady + bdy) <= 8 && labs (a->y0 - b->y1) <= IMC_Y) { s0 = b->x1 - a->x0; s1 = b->x0 - a->x1; sy = b->y1 - a->y0; }   /* (the other way) */
				else continue;
				if (labs (s0) > 16000) continue;
				/* (the cost: the shifts unlike the last pair's - an object moves whole -, then the order - the next few pieces
				 *  as drawn cost little, the rest more -, and a little the shifts themselves - a depth's offset is small, a
				 *  move up or down smaller) */
				const long cst = (hp ? lmin_ (labs (s0 - ps) + labs (sy - py), IMC_K) : 0) + (q >= j && q < j + 8 ? (long) (q - j) * 20 : 300) + labs (s0) / 10 + (long) (labs (sy) * IMC_W) + ((a->rgb & 7) != (b->rgb & 7) ? IMC_CC : 0);
				if (got < 0 || cst < gc || (cst == gc && q < gq)) { got = m; g0 = s0; g1 = s1; gy = sy; gc = cst; gq = q; }   /* (a tie: the first in order, as before) */
			}
		}
		if (got < 0) continue;
		j = gq + 1;
		if (hp) tot += lmin_ (labs (g0 - ps) + labs (gy - py), IMC_K);   /* (an object's pieces all moved alike: right pairs keep the shift) */
		tot += 0.1 * labs (g0) + IMC_W * labs (gy) + ((a->rgb & 7) != (imc_P[got].rgb & 7) ? IMC_CC : 0);          /* (and a little for the shift itself: two objects alike at one height
		                                                       paired the wrong way round are as steady - but moved far; more
		                                                       for a move up or down - text rows alike: the same row first) */
		used[got] = 1; hp = 1; ps = g1; py = gy; pm[i - i0] = got; sh0[i - i0] = g0; sh1[i - i0] = g1; n++;
	}
	if (dir > 0) { imc_jt = j; imc_hpt = hp; imc_pst = ps; imc_pyt = py; }
	return n * 1e7 - tot;
}
/* a solution's cost: the jumps in shift where joined pieces meet (an object moves whole), and pieces long enough to know with no
 * partner */
static double imc_cost (int c, int i0, int i1)
{
	double cost = 0; int prev = -1;
	for (int k = i0; k <= i1; k++) {
		const line_t *l = &last[k];
		if (imc_col (l->rgb) != c || !(l->rgb & 8)) { prev = -1; continue; }
		if (!imc_pl[k]) { if (labs (l->x1 - l->x0) + labs (l->y1 - l->y0) >= 16) cost += 500; }
		else if (prev >= 0 && imc_pl[prev] && labs (l->x0 - last[prev].x1) <= 2 && labs (l->y0 - last[prev].y1) <= 2) cost += fabsf (imc_s0[k] - imc_s1[prev]);
		prev = k;
	}
	return cost;
}
/* the left eye's lines of one pass in this frame (last[i0..i1] of colour c) to the partner pass in use, two ways: A - step 1 both
 * ways round, the better kept, then step 2 for what it left; B - step 2 alone (a box drawn the other way round: its sides' pieces
 * cut otherwise - the first pieces of a line are the short ones, as the beam gets going -, so piece by piece only its other side,
 * drawn the same way, looks like its partner; as whole strokes the sides pair right). The one with the steadier shifts kept; then
 * each chain of joined pieces as one. The shifts found: imc_s0 / imc_s1 (imc_pl: known) */
static void imc_pair (int c, int i0, int i1)
{
	static line_t *LP[MAXL]; static int pm[2][MAXL]; static long sh0[2][MAXL], sh1[2][MAXL]; static unsigned char used[2][IMC_N], u0[IMC_N], uA[IMC_N];
	static float sA0[MAXL], sA1[MAXL]; static unsigned char pA[MAXL];
	const int n = i1 - i0 + 1; int nl = 0;
	memcpy (u0, imc_U, (size_t) imc_np);
	/* A */
	for (int i = i0; i <= i1; i++) imc_pl[i] = 0;
	double sc[2];
	imc_yindex ();
	for (int d = 0; d < 2; d++) { memcpy (used[d], u0, (size_t) imc_np); sc[d] = imc_step1 (c, i0, i1, d ? -1 : 1, pm[d], sh0[d], sh1[d], used[d]); }
	const int w = sc[1] > sc[0];
	const int jt = imc_jt, hpt = imc_hpt; const long pst = imc_pst, pyt = imc_pyt;
	memcpy (imc_U, used[w], (size_t) imc_np);
	for (int i = i0; i <= i1; i++) {
		line_t *a = &last[i];
		if (imc_col (a->rgb) != c || !(a->rgb & 8)) continue;
		if (pm[w][i - i0] >= 0) { imc_s0[i] = (float) sh0[w][i - i0]; imc_s1[i] = (float) sh1[w][i - i0]; imc_pl[i] = 1; }
		else LP[nl++] = a;
	}
	imc_step2 (LP, nl);
	const double cA = imc_cost (c, i0, i1);
	memcpy (sA0, imc_s0 + i0, sizeof (float) * (size_t) n); memcpy (sA1, imc_s1 + i0, sizeof (float) * (size_t) n); memcpy (pA, imc_pl + i0, (size_t) n);
	memcpy (uA, imc_U, (size_t) imc_np);
	/* B */
	memcpy (imc_U, u0, (size_t) imc_np); nl = 0;
	for (int i = i0; i <= i1; i++) { imc_pl[i] = 0; if (imc_col (last[i].rgb) == c && (last[i].rgb & 8)) LP[nl++] = &last[i]; }
	imc_step2 (LP, nl);
	const double cB = imc_cost (c, i0, i1);
	if (cA <= cB) {                                         /* (A kept: its shifts, its partners used, its place in the pass) */
		memcpy (imc_s0 + i0, sA0, sizeof (float) * (size_t) n); memcpy (imc_s1 + i0, sA1, sizeof (float) * (size_t) n); memcpy (imc_pl + i0, pA, (size_t) n);
		memcpy (imc_U, uA, (size_t) imc_np);
		if (!w) { imc_j[imc_w][c] = jt; imc_hp[imc_w][c] = hpt; imc_ps[imc_w][c] = pst; imc_py[imc_w][c] = pyt; }
	}
	/* then each chain of joined pieces as one: a piece with no partner takes its neighbours' shift (a tumbling figure is not the
	 * same shape in the two half turns), and where two pieces meet both ends get one shift - so a shape stays whole; a path into
	 * the distance (a corridor's walls) keeps its shifts as found */
	for (int k0 = i0; k0 <= i1; ) {
		if (imc_col (last[k0].rgb) != c || !(last[k0].rgb & 8)) { k0++; continue; }
		int k1 = k0;
		while (k1 + 1 <= i1 && imc_col (last[k1 + 1].rgb) == c && (last[k1 + 1].rgb & 8)
		       && labs (last[k1 + 1].x0 - last[k1].x1) <= 2 && labs (last[k1 + 1].y0 - last[k1].y1) <= 2) k1++;
		int known = 0; for (int k = k0; k <= k1; k++) known += imc_pl[k];
		if (known) {
			static float m[MAXL];
			for (int k = k0; k <= k1; k++) m[k] = imc_pl[k] ? 0.5f * (imc_s0[k] + imc_s1[k]) : 1e30f;
			for (int k = k0; k <= k1; k++) {                /* (the neighbours' shift: the median of up to 7 round it) */
				float w[7]; int nw = 0;
				for (int q = k - 3; q <= k + 3; q++) if (q >= k0 && q <= k1 && m[q] < 1e29f) w[nw++] = m[q];
				if (!nw) {                                  /* (none near: the nearest known along the chain) */
					for (int d = 4; d <= k1 - k0 && !nw; d++) { if (k - d >= k0 && m[k - d] < 1e29f) w[nw++] = m[k - d]; else if (k + d <= k1 && m[k + d] < 1e29f) w[nw++] = m[k + d]; }
				}
				for (int a1 = 1; a1 < nw; a1++) for (int b1 = a1; b1 > 0 && w[b1 - 1] > w[b1]; b1--) { float t = w[b1]; w[b1] = w[b1 - 1]; w[b1 - 1] = t; }
				const float med = nw ? w[nw / 2] : 0;
				if (!imc_pl[k]) { imc_s0[k] = imc_s1[k] = med; imc_pl[k] = 1; }
			}
			{                                               /* (a piece far off its chain's shift - weighed by length - takes it: 3D Crazy
			                                                   Coaster's arch, its posts paired each with the other's: the bar decides) */
				static float sv[MAXL], sw[MAXL]; int nv = 0; double wt = 0;
				for (int k = k0; k <= k1; k++) { sv[nv] = 0.5f * (imc_s0[k] + imc_s1[k]); sw[nv] = (float) (labs (last[k].x1 - last[k].x0) + labs (last[k].y1 - last[k].y0) + 1); wt += sw[nv++]; }
				imc_wsort (sv, sw, nv);
				double acc = 0; float med = nv ? sv[nv - 1] : 0; for (int q = 0; q < nv; q++) { acc += sw[q]; if (acc >= 0.5 * wt) { med = sv[q]; break; } }
				for (int k = k0; k <= k1; k++) if (fabsf (0.5f * (imc_s0[k] + imc_s1[k]) - med) > 4000) imc_s0[k] = imc_s1[k] = med;
			}
			{                                               /* (a stretch of the chain off the stretches either side of it, which agree: it
			                                                   takes theirs - 3D Narrow Escape's ring, its side paired with another ring's;
			                                                   a rail's shift changes smoothly, no stretch stands out) */
				static int sg0[MAXL], sg1[MAXL]; int ns = 0, a0 = k0;
				for (int k = k0; k <= k1; k++) if (k == k1 || fabsf (imc_s1[k] - imc_s0[k + 1]) > 800) { sg0[ns] = a0; sg1[ns++] = k; a0 = k + 1; }
				for (int q = 1; q + 1 < ns; q++) {
					const float pe = imc_s1[sg1[q - 1]], ns0 = imc_s0[sg0[q + 1]];
					float mid = 0; int nm = 0; for (int k = sg0[q]; k <= sg1[q]; k++) { mid += 0.5f * (imc_s0[k] + imc_s1[k]); nm++; } mid /= nm;
					if (fabsf (pe - ns0) <= 800 && fabsf (mid - 0.5f * (pe + ns0)) > 800)
						for (int k = sg0[q]; k <= sg1[q]; k++) { const float t0 = (float) (k - sg0[q]) / (float) (sg1[q] - sg0[q] + 1), t1 = (float) (k - sg0[q] + 1) / (float) (sg1[q] - sg0[q] + 1);
							imc_s0[k] = pe + (ns0 - pe) * t0; imc_s1[k] = pe + (ns0 - pe) * t1; }
				}
			}
			for (int k = k0; k < k1; k++) if (fabsf (imc_s1[k] - imc_s0[k + 1]) <= 400) { const float v = 0.5f * (imc_s1[k] + imc_s0[k + 1]); imc_s1[k] = imc_s0[k + 1] = v; }
		}
		k0 = k1 + 1;
	}
}
/* the left eye's lines of one pass in this frame (last[i0..i1] of colour c). The games move the picture between the half turns
 * (3D Crazy Coaster: an arch comes nearer - lower and wider - from the left eye's pass to the right eye's and on to the next left
 * one), so the right eye's pass is of a moment halfway between the left eye's last pass and this one: its offset from this pass is
 * the depth's plus half a turn's move. The move is taken out by pairing this pass with the left eye's last one too - the depth's
 * offset: to the right eye's pass from halfway between the two left ones (the owner, 2026-11-27: the arches drifted off the rails
 * as the ride went on - standing still, they sat right) */
/* small objects, whole: the pieces of a pass grouped by their ends lying near (60 units - a square drawn with small gaps is one);
 * each group's box, centre (weighed by length) and length */
typedef struct { double cx, cy, len, x0, y0, x1, y1; } imc_obj;
static int imc_uf[MAXL];
static int imc_find (int a) { while (imc_uf[a] != a) a = imc_uf[a] = imc_uf[imc_uf[a]]; return a; }
static int imc_group (const line_t *const *P, int n, int *lab, imc_obj *O)
{
	for (int i = 0; i < n; i++) imc_uf[i] = i;
	{   /* (the ends sorted by x, each joined with those within 60 units: a sweep, not every pair - a whole eye's 2000 pieces every frame
	     *  made the picture stutter, the owner 2026-11-27) */
		static long ek[2 * MAXL]; static int ei[2 * MAXL]; const int ne = 2 * n;
		for (int i = 0; i < n; i++) { ek[2 * i] = P[i]->x0; ei[2 * i] = 2 * i; ek[2 * i + 1] = P[i]->x1; ei[2 * i + 1] = 2 * i + 1; }
		{ static imc_ki t[2 * MAXL]; for (int a1 = 0; a1 < ne; a1++) { t[a1].k = ek[a1]; t[a1].i = ei[a1]; }
		  qsort (t, (size_t) ne, sizeof t[0], imc_kicmp); for (int a1 = 0; a1 < ne; a1++) { ek[a1] = t[a1].k; ei[a1] = t[a1].i; } }
		for (int a1 = 0; a1 < ne; a1++) {
			const int pa = ei[a1] >> 1; const long ya = (ei[a1] & 1) ? P[pa]->y1 : P[pa]->y0;
			for (int b1 = a1 + 1; b1 < ne && ek[b1] - ek[a1] <= 60; b1++) {
				const int pb = ei[b1] >> 1; if (pb == pa) continue;
				const long yb = (ei[b1] & 1) ? P[pb]->y1 : P[pb]->y0;
				if (labs (ya - yb) <= 60) { const int ra = imc_find (pa), rb = imc_find (pb); if (ra != rb) imc_uf[ra] = rb; }
			}
		}
	}
	int no = 0; static int idx[MAXL];
	for (int i = 0; i < n; i++) idx[i] = -1;
	for (int i = 0; i < n; i++) {
		const int r = imc_find (i); if (idx[r] < 0) { idx[r] = no; imc_obj *o = &O[no++]; o->cx = o->cy = o->len = 0; o->x0 = o->y0 = 1e30; o->x1 = o->y1 = -1e30; }
		const int k = idx[r]; lab[i] = k; imc_obj *o = &O[k]; const line_t *l = P[i];
		const double L = hypot ((double) (l->x1 - l->x0), (double) (l->y1 - l->y0)) + 1;
		o->cx += L * 0.5 * (l->x0 + l->x1); o->cy += L * 0.5 * (l->y0 + l->y1); o->len += L;
		o->x0 = fmin (o->x0, fmin (l->x0, l->x1)); o->x1 = fmax (o->x1, fmax (l->x0, l->x1)); o->y0 = fmin (o->y0, fmin (l->y0, l->y1)); o->y1 = fmax (o->y1, fmax (l->y0, l->y1));
	}
	for (int k = 0; k < no; k++) { O[k].cx /= O[k].len; O[k].cy /= O[k].len; }
	return no;
}
/* a small object's partner in another pass: about the same height, size and length - the shift between their centres (or no partner) */
static int imc_obj_match (const imc_obj *a, const imc_obj *B, int nb, double *sh)
{
	int got = -1; double gc = 0; const double aw = a->x1 - a->x0, ah = a->y1 - a->y0;
	for (int m = 0; m < nb; m++) {
		const imc_obj *b = &B[m]; const double bw = b->x1 - b->x0, bh = b->y1 - b->y0, dx = b->cx - a->cx, dy = b->cy - a->cy;
		if (fabs (dy) > IMC_Y || fabs (dx) > 16000 || fabs (bw - aw) > 0.3 * aw + 150 || fabs (bh - ah) > 0.3 * ah + 150 || fabs (b->len - a->len) > 0.3 * a->len + 200) continue;
		const double cst = fabs (dy) + fabs (bw - aw) + fabs (bh - ah) + 0.5 * fabs (b->len - a->len) + fabs (dx) / 10;
		if (got < 0 || cst < gc) { got = m; gc = cst; *sh = dx; }
	}
	return got;
}
/* the left eye's pieces already placed this turn (their place as drawn, their shift at each end, their colour): a small object of
 * another colour that touches one takes its shift there - 3D Narrow Escape's doorway, red on one side and green on the others, its
 * red corner came loose from the green ring and floated (the owner's PC recording, 2026-11-27) */
typedef struct { long x0, y0, x1, y1; float d0, d1; int c; } imc_done_t;
static imc_done_t imc_done[IMC_N]; static int imc_ndone;
static void imc_left (int c, int i0, int i1)
{

	static float d0[MAXL], d1[MAXL]; static unsigned char dl[MAXL];
	for (int i = i0; i <= i1; i++) if (imc_col (last[i].rgb) == c && (last[i].rgb & 8) && imc_nla[c] < IMC_N) imc_la[c][imc_nla[c]++] = last[i];
	imc_w = 0; imc_P = imc_r[c]; imc_np = imc_nr[c]; imc_U = imc_u[c];
	imc_pair (c, i0, i1);
	for (int i = i0; i <= i1; i++) { d0[i] = imc_s0[i]; d1[i] = imc_s1[i]; dl[i] = imc_pl[i]; }
	if (imc_nlp[c]) {
		imc_w = 1; imc_P = imc_lp[c]; imc_np = imc_nlp[c]; imc_U = imc_lu[c];
		imc_pair (c, i0, i1);
		for (int i = i0; i <= i1; i++) if (dl[i] && imc_pl[i]) { d0[i] -= 0.5f * imc_s0[i]; d1[i] -= 0.5f * imc_s1[i]; }
	}
	/* (then each small object - under 4000 units across - come apart, paired whole: to the right eye's object of about its height,
	 *  size and length, the shift between their centres; the move taken out by the left eye's last pass as above. Its pieces then move
	 *  alike - 3D Narrow Escape's small squares, drawn with gaps between their sides, came apart side by side) */
	{
		static const line_t *LQ[MAXL], *RQ[IMC_N], *PQ[IMC_N]; static int li[MAXL], lab[MAXL], rlab[IMC_N], plab[IMC_N];
		static imc_obj LO[MAXL], RO[IMC_N], PO[IMC_N]; int nl = 0;
		for (int i = i0; i <= i1; i++) if (imc_col (last[i].rgb) == c && (last[i].rgb & 8)) { li[nl] = i; LQ[nl++] = &last[i]; }
		for (int k = 0; k < imc_nr[c]; k++) RQ[k] = &imc_r[c][k];
		for (int k = 0; k < imc_nlp[c]; k++) PQ[k] = &imc_lp[c][k];
		if (nl && imc_nr[c]) {
			/* (the right eye's pass and the last pass grouped once - kept while they are the same passes: a pass the frames cut in two
			 *  came here twice, each time grouping both whole passes again) */
			static int nro, npo, rk_n = -1, pk_n = -1, rk_c = -1, pk_c = -1; static const line_t *rk_p, *pk_p; static long rk_s = -1, pk_s = -1;
			{ const long sr = imc_nr[c] ? imc_r[c][0].x0 * 31 + imc_r[c][imc_nr[c] - 1].y1 : 0;
			  if (rk_n != imc_nr[c] || rk_c != c || rk_p != imc_r[c] || rk_s != sr) { nro = imc_group (RQ, imc_nr[c], rlab, RO); rk_n = imc_nr[c]; rk_c = c; rk_p = imc_r[c]; rk_s = sr; } }
			{ const long sp = imc_nlp[c] ? imc_lp[c][0].x0 * 31 + imc_lp[c][imc_nlp[c] - 1].y1 : 0;
			  if (pk_n != imc_nlp[c] || pk_c != c || pk_p != imc_lp[c] || pk_s != sp) { npo = imc_nlp[c] ? imc_group (PQ, imc_nlp[c], plab, PO) : 0; pk_n = imc_nlp[c]; pk_c = c; pk_p = imc_lp[c]; pk_s = sp; } }
			const int nlo = imc_group (LQ, nl, lab, LO);
			/* (each object's pieces listed once - not all the pass's pieces looked through for each object) */
			static int ost[MAXL + 1], omem[MAXL];
			for (int o = 0; o <= nlo; o++) ost[o] = 0;
			for (int q = 0; q < nl; q++) ost[lab[q] + 1]++;
			for (int o = 0; o < nlo; o++) ost[o + 1] += ost[o];
			{ static int fill[MAXL]; for (int o = 0; o < nlo; o++) fill[o] = ost[o]; for (int q = 0; q < nl; q++) omem[fill[lab[q]]++] = q; }
			#define IMC_MEMBERS(o, q) for (int z_ = ost[o], q; z_ < ost[(o) + 1] && ((q = omem[z_]), 1); z_++)
			for (int o = 0; o < nlo; o++) {
				const imc_obj *a = &LO[o];
				if (a->x1 - a->x0 >= 4000 || a->y1 - a->y0 >= 4000 || a->len < 150) continue;
				{ float lo = 1e30f, hi = -1e30f; int unk = 0;   /* (only an object come apart: its pieces' shifts unalike, or some unknown -
				                                                   letters alike side by side keep their pieces' own pairs) */
				  IMC_MEMBERS (o, q) { const int i = li[q]; if (!dl[i]) unk = 1; else { const float m = 0.5f * (d0[i] + d1[i]); if (m < lo) lo = m; if (m > hi) hi = m; } }
				  if (!unk && hi - lo <= 400) {                /* (its pieces agree: moved whole by their shift weighed by length - a letter's
				                                                   strokes by a few units apart bent it: 3D Narrow Escape's SHIPS, the owner's PC) */
				    static float sv[MAXL], sw[MAXL]; int nv = 0; double wt = 0;
				    IMC_MEMBERS (o, q) { const int i = li[q]; sv[nv] = 0.5f * (d0[i] + d1[i]); sw[nv] = (float) (labs (last[i].x1 - last[i].x0) + labs (last[i].y1 - last[i].y0) + 1); wt += sw[nv++]; }
				    imc_wsort (sv, sw, nv);
				    double acc = 0; float med = nv ? sv[nv - 1] : 0; for (int q2 = 0; q2 < nv; q2++) { acc += sw[q2]; if (acc >= 0.5 * wt) { med = sv[q2]; break; } }
				    IMC_MEMBERS (o, q) { d0[li[q]] = d1[li[q]] = med; }
				    continue; } }
				double sr = 0, sp = 0; if (imc_obj_match (a, RO, nro, &sr) < 0) continue;
				const double d = npo && imc_obj_match (a, PO, npo, &sp) >= 0 ? sr - 0.5 * sp : sr;
				IMC_MEMBERS (o, q) { d0[li[q]] = d1[li[q]] = (float) d; dl[li[q]] = 1; }
			}
			#undef IMC_MEMBERS
		}
	}
	{                                                   /* (a piece left without a shift - a dot, the beam at rest where a line starts or
		                                                   ends, a gap from its line - takes the nearest placed piece's of its pass within 300
		                                                   units: left where it was drawn it stood off its line in one picture and the next -
		                                                   single dots flashing, the owner 2026-11-27) */
		/* (passed on piece by piece - a line's tail cut by the frame's end, a dozen pieces with no partner, took it from the joined
		 *  piece before it, that one from the one before: one step reached only the first; the ends' nearest distance, not the middle's) */
		/* (along the joined pieces, forward and back - a line's cut-off tail takes it piece by piece; then each one left takes the nearest
		 *  placed piece's within 300 units, once - the stutter, the owner 2026-11-27: 64 rounds of every pair) */
		#define IMC_SAMEC(k) (imc_col (last[k].rgb) == c && (last[k].rgb & 8))
		for (int i = i0 + 1; i <= i1; i++) if (!dl[i] && IMC_SAMEC (i) && dl[i - 1] && IMC_SAMEC (i - 1)
		    && labs (last[i].x0 - last[i - 1].x1) <= 60 && labs (last[i].y0 - last[i - 1].y1) <= 60) { d0[i] = d1[i] = d1[i - 1]; dl[i] = 2; }
		for (int i = i1 - 1; i >= i0; i--) if (!dl[i] && IMC_SAMEC (i) && dl[i + 1] && IMC_SAMEC (i + 1)
		    && labs (last[i + 1].x0 - last[i].x1) <= 60 && labs (last[i + 1].y0 - last[i].y1) <= 60) { d0[i] = d1[i] = d0[i + 1]; dl[i] = 2; }
		for (int i = i0; i <= i1; i++) {
			if (!IMC_SAMEC (i) || dl[i]) continue;
			const long ex[2] = { last[i].x0, last[i].x1 }, ey[2] = { last[i].y0, last[i].y1 }; long bd = 301; float bs = 0;
			for (int k = i0; k <= i1; k++) {
				if (k == i || dl[k] != 1 || !IMC_SAMEC (k)) continue;
				for (int u = 0; u < 2; u++) {
					const long a0_ = labs (last[k].x0 - ex[u]) + labs (last[k].y0 - ey[u]), a1_ = labs (last[k].x1 - ex[u]) + labs (last[k].y1 - ey[u]);
					if (a0_ < bd) { bd = a0_; bs = d0[k]; } if (a1_ < bd) { bd = a1_; bs = d1[k]; }
				}
			}
			if (bd <= 300) { d0[i] = d1[i] = bs; dl[i] = 2; }
		}
		#undef IMC_SAMEC
		for (int i = i0; i <= i1; i++) if (dl[i] == 2) dl[i] = 1;
	}
	if (imc_ndone && !imc_whole) {                      /* (a small object touching another colour's placed piece: that piece's shift there -
	                                                   colour by colour only: paired whole, an object's colours are one pass) */
		static const line_t *LQ[MAXL]; static int li[MAXL], lab[MAXL]; static imc_obj LO[MAXL]; int nl = 0;
		for (int i = i0; i <= i1; i++) if (imc_col (last[i].rgb) == c && (last[i].rgb & 8)) { li[nl] = i; LQ[nl++] = &last[i]; }
		const int nlo = nl ? imc_group (LQ, nl, lab, LO) : 0;
		for (int o = 0; o < nlo; o++) {
			const imc_obj *ob = &LO[o]; if (ob->x1 - ob->x0 >= 4000 || ob->y1 - ob->y0 >= 4000) continue;
			float sum = 0; int nt = 0;
			for (int q = 0; q < nl && nt < 64; q++) if (lab[q] == o) {
				const line_t *l = LQ[q]; const long ex[2] = { l->x0, l->x1 }, ey[2] = { l->y0, l->y1 };
				for (int u = 0; u < 2; u++) for (int k = 0; k < imc_ndone; k++) {
					const imc_done_t *dn = &imc_done[k]; if (dn->c == c) continue;
					if (labs (ex[u] - dn->x0) <= 60 && labs (ey[u] - dn->y0) <= 60) { sum += dn->d0; nt++; }
					else if (labs (ex[u] - dn->x1) <= 60 && labs (ey[u] - dn->y1) <= 60) { sum += dn->d1; nt++; }
				}
			}
			if (nt) { const float d = sum / nt; for (int q = 0; q < nl; q++) if (lab[q] == o) { d0[li[q]] = d1[li[q]] = d; dl[li[q]] = 1; } }
		}
	}
	for (int i = i0; i <= i1; i++) if (imc_col (last[i].rgb) == c && (last[i].rgb & 8) && dl[i] && imc_ndone < IMC_N) {   /* (the placed ones kept) */
		imc_done_t *dn = &imc_done[imc_ndone++]; dn->x0 = last[i].x0; dn->y0 = last[i].y0; dn->x1 = last[i].x1; dn->y1 = last[i].y1;
		dn->d0 = d0[i]; dn->d1 = d1[i]; dn->c = c;
	}
	for (int i = i0; i <= i1; i++) if (imc_col (last[i].rgb) == c && (last[i].rgb & 8) && dl[i]) {
		last[i].x0 += (long) floor (d0[i] / 2 + 0.5f); last[i].x1 += (long) floor (d1[i] / 2 + 0.5f);
	}
}
static int imc_prev_left;
static void imager_centre_pairs (void)
{
	extern int vt_imager;
	if (!vt_imager || !vt_imager_centre || !nlast) return;
	int run = -1, r0 = 0;                                  /* (this frame's run of left-eye lines of one colour) */
	for (int i = 0; i <= nlast; i++) {
		const int c = i < nlast ? imc_col (last[i].rgb) : -1, left = i < nlast && (last[i].rgb & 8);
		const int key = i < nlast && c >= 0 ? left * 4 + c : -1;
		if (run >= 0 && (key != run || i == nlast)) {   /* (a left run ends here: its pieces paired) */
			imc_left (run - 4, r0, i - 1); run = -1;
		}
		if (key < 0) continue;
		const int fresh = key != imc_key; imc_key = key;
		if (!left) {                                        /* (the right eye's pass: kept - a new one in place of the last) */
			if (fresh && imc_prev_left) imc_ndone = 0;      /* (a new turn: the left eye's placed pieces forgotten) */
			imc_prev_left = 0;
			if (fresh) imc_nr[c] = 0;
			if (imc_nr[c] < IMC_N) { imc_u[c][imc_nr[c]] = 0; imc_r[c][imc_nr[c]++] = last[i]; }
			continue;
		}
		if (fresh) {                                        /* (a new left pass: its partners' pieces all free; the one before kept) */
			for (int w = 0; w < 2; w++) { imc_j[w][c] = 0; imc_hp[w][c] = 0; }
			memset (imc_u[c], 0, (size_t) imc_nr[c]);
			if (imc_nla[c]) { memcpy (imc_lp[c], imc_la[c], sizeof (line_t) * (size_t) imc_nla[c]); imc_nlp[c] = imc_nla[c]; }
			imc_nla[c] = 0; memset (imc_lu[c], 0, (size_t) imc_nlp[c]);
		}
		imc_prev_left = 1;
		if (run < 0) { run = key; r0 = i; }
	}
}
/* the centre view, take 12 (the owner, 2026-11-27: "match the eyes first and then render them as one"): the two eyes' strokes
 * paired - the integrators' own path, the same strokes in both eyes moved sideways - and then each piece of the beam (its
 * corners' chords, its rests, its ends) moved by the shift of the stroke drawn at its moment: nothing parts from its line.
 * Paired piece by piece before, a corner's chords and rests came out different in the two eyes and some found a wrong
 * partner - a dot or a dash off its line for a frame. VT_IMC_PIECES=1: the pieces paired, as before (a test) */
static int imc_bystroke = -1;
static line_t imc_real[MAXL]; static int imc_pi[MAXL]; static float imc_ss0[MAXL], imc_ss1[MAXL]; static unsigned char imc_inp[MAXL];   /* (imager_centre's: live.c leaves them out of a save) */
#define IMC_LAG 6                                              /* (the spot follows the integrators this many cycles late - vecx.c LAG_TAU) */
#define IMC_GAP 400                                            /* (a moment between strokes: the nearer one's end, this near) */
static int imc_nofit;                                          /* (pieces no stroke was near: VT_IMC_LOG) */
static float imc_shift_at (const float *s0, const float *s1, int ni, unsigned long long t)
{
	int lo = 0, hi = ni;                                       /* (the last stroke begun by t) */
	while (lo < hi) { const int md = (lo + hi) / 2; if (icur[md].t0 <= t) lo = md + 1; else hi = md; }
	const int k = lo - 1;
	if (k >= 0 && t <= icur[k].t1) {
		const double f = icur[k].t1 > icur[k].t0 ? (double) (t - icur[k].t0) / (double) (icur[k].t1 - icur[k].t0) : 0.0;
		return (float) (s0[k] + (s1[k] - s0[k]) * f);
	}
	const unsigned long long da = k >= 0 ? t - icur[k].t1 : ~0ull, db = k + 1 < ni ? icur[k + 1].t0 - t : ~0ull;
	if (da <= db && da <= IMC_GAP) return s1[k];
	if (db < da && db <= IMC_GAP) return s0[k + 1];
	imc_nofit++; return 0.0f;
}
/* the centre view, take 13 (the owner, 2026-11-28: the shots in 3D Narrow Escape did not fly where the ship aimed): the eyes paired by
 * the game's own drawing, not by the strokes' shapes. A 3D Imager game draws both eyes with the same code in the same order - each
 * stroke's tag (the 6809's PC and stack pointer as it began) is the same in both - but each in its own perspective: a near object is
 * another shape in each eye (3D Narrow Escape's bowtie, its shots), so pairing by shape failed there. Logged (both games, 20 s each):
 * 98 % of 3D Narrow Escape's strokes line up by their tags alone, 99.3 % of them at the same height; its shots 97 %.
 * Each pass is cut into its objects (the beam lit without a break); the objects are lined up between the eyes by their tags - the same
 * tags in the same order - their size and height (an alignment: an object only in one eye is left out, 3D Crazy Coaster's arch coming
 * into the picture); a matched object's strokes pair one by one, and each goes halfway to its partner, sideways and up or down: the
 * picture between the two eyes' pictures, each object whole (the right eye's moment half a turn before - the centre a quarter turn
 * behind; moving the right eye's strokes on to the left eye's moment, as takes 4 to 12, misjudged an object's move now and then and
 * tore it apart). The partner comes from the right eye's latest pass of that colour that has one: a game may draw its picture over
 * several turns (3D Crazy Coaster: its score in one turn's blue, its horizon in another's). An object with no partner takes the shift
 * of the nearest that has one. Each eye's picture is one pass, all its colours together (the owner, 2026-11-28: a wall red, off the green
 * walls - the game late, the wall's end drawn as the red filter came round: paired colour by colour it found no partner in the right
 * eye's red; the drawing's order knows no colours - the pictures merged first, the colour after). VT_IMC_TAKE12=1: the strokes paired by their shapes, as in take 12 (a test) */
#define IMT_N 4096                                             /* (a pass's strokes at most) */
#define IMT_O 600                                              /* (its objects lined up at most) */
#define IMT_H 4                                                /* (the right eye's passes of a colour kept) */
#define IMT_G 6000.0f                                          /* (an object left out of the alignment: its cost) */
#define IMT_CMAX 9000.0f                                       /* (two objects this unlike are never a pair) */
typedef struct { long x0, y0, x1, y1; unsigned tag, run; int k; float s0, s1, v0, v1; unsigned char pm; } imt_s;   /* (pm: it had a partner) */   /* (k: the stroke in this frame's list,
                                                                  else -1; s: its shift sideways, v: up or down) */
typedef struct { int n; imt_s s[IMT_N]; } imt_pass;
typedef struct { int a, n; long x0, y0, x1, y1; unsigned h; } imt_obj;
static float imt_v0[MAXL], imt_v1[MAXL];                       /* (the frame's strokes' up/down shifts) */
static imt_pass imt_R[3][IMT_H], imt_Lp[3], imt_acc; static int imt_rh[3], imt_rn[3], imt_key = -1;   /* (each colour's last right passes - a
                                                                  ring; its last left pass, with the shifts it got; the pass going on) */
static imt_obj imt_oL[IMT_O], imt_oR[IMT_O], imt_oP[IMT_O]; static int imt_mR[IMT_O], imt_mP[IMT_O]; static const imt_s *imt_pb[IMT_O];
static float imt_best[IMT_O], imt_dprev[IMT_O]; static unsigned char imt_hasprev[IMT_O];
#define IMT_CMAXP 40000.0f                                     /* (the left eye's last pass: its objects may have moved and grown a lot) */
#define IMT_KT 0.5f                                            /* (a partner whose shift is unlike the object's last: this much a unit) */
#define IMT_JUMP 3000.0f                                       /* (a partner that moves the object this much more than a turn ago: none) */
#define IMT_KH 500.0f                                          /* (a partner from an older pass: this much a pass) */
#define IMT_KD 0.15f                                           /* (a partner farther sideways: this much a unit of its shift - two the same
                                                                  but where: 3D Crazy Coaster's score, drawn by one routine) */
static float imt_dp[(IMT_O + 1) * (IMT_O + 1)]; static unsigned char imt_tb[(IMT_O + 1) * (IMT_O + 1)];
static int imt_objects (const imt_pass *p, imt_obj *o)
{
	int n = 0;
	for (int a = 0, b; a < p->n && n < IMT_O; a = b) {
		imt_obj *q = &o[n++]; q->a = a; q->h = 2166136261u; q->x0 = q->x1 = p->s[a].x0; q->y0 = q->y1 = p->s[a].y0;
		for (b = a; b < p->n && p->s[b].run == p->s[a].run; b++) { const imt_s *s = &p->s[b];
			q->h = (q->h ^ s->tag) * 16777619u;
			if (s->x0 < q->x0) q->x0 = s->x0; if (s->x1 < q->x0) q->x0 = s->x1; if (s->x0 > q->x1) q->x1 = s->x0; if (s->x1 > q->x1) q->x1 = s->x1;
			if (s->y0 < q->y0) q->y0 = s->y0; if (s->y1 < q->y0) q->y0 = s->y1; if (s->y0 > q->y1) q->y1 = s->y0; if (s->y1 > q->y1) q->y1 = s->y1; }
		q->n = b - a;
	}
	return n;
}
static int imt_samex;                                          /* (imt_align: the same eye - where sideways counts too) */
static float imt_cost (const imt_obj *a, const imt_obj *b)    /* (how unlike: their size, their height - between the eyes not where sideways:
                                                                  that is the depth) */
{
	if (a->h != b->h || a->n != b->n) return -1.0f;
	const float w = (float) labs ((a->x1 - a->x0) - (b->x1 - b->x0)), h = (float) labs ((a->y1 - a->y0) - (b->y1 - b->y0));
	const float cy = (float) labs ((a->y0 + a->y1) - (b->y0 + b->y1)) / 2, cx = imt_samex ? (float) labs ((a->x0 + a->x1) - (b->x0 + b->x1)) / 2 : 0.0f;
	const float c = h + 0.5f * w + 0.5f * cy + 0.5f * cx;
	return c > (imt_samex ? IMT_CMAXP : IMT_CMAX) ? -1.0f : c;
}
/* the objects of A lined up with those of B in order (m[i]: B's partner of A's object i, or -1) - the cheapest: a pair costs how unlike
 * they are, an object left out IMT_G */
static int imt_prefix;                                         /* (imt_align: A is only begun - B's objects after its last partner left out free) */
static void imt_align (const imt_obj *A, int na, const imt_obj *B, int nb, int *m)
{
	const int W = nb + 1;
	for (int i = 0; i < na; i++) m[i] = -1;
	if (!na || !nb) return;
	for (int i = 0; i <= na; i++) for (int j = 0; j <= nb; j++) {
		float best; unsigned char t;
		if (!i && !j) { imt_dp[0] = 0; imt_tb[0] = 0; continue; }
		if (!i) { best = imt_dp[j - 1] + IMT_G; t = 2; }
		else if (!j) { best = imt_dp[(i - 1) * W] + IMT_G; t = 1; }
		else {
			best = imt_dp[(i - 1) * W + j] + IMT_G; t = 1;
			const float b2 = imt_dp[i * W + j - 1] + IMT_G; if (b2 < best) { best = b2; t = 2; }
			const float c = imt_cost (&A[i - 1], &B[j - 1]);
			if (c >= 0) { const float b3 = imt_dp[(i - 1) * W + j - 1] + c; if (b3 <= best) { best = b3; t = 3; } }
		}
		imt_dp[i * W + j] = best; imt_tb[i * W + j] = t;
	}
	int jend = nb;
	if (imt_prefix) for (int j = 0; j < nb; j++) if (imt_dp[na * W + j] < imt_dp[na * W + jend]) jend = j;   /* (the
	                                                       end of B's left-out tail free: as if A's tail were still to come) */
	for (int i = na, j = jend; i > 0 || j > 0; ) {
		const unsigned char t = imt_tb[i * W + j];
		if (t == 3) { m[i - 1] = j - 1; i--; j--; } else if (t == 1) i--; else j--;
	}
}
/* a left pass (whole, or as far as drawn): each stroke's shift */
static void imt_unpaired (imt_pass *L, int nl);
static void imt_left (int c, imt_pass *L, int partial)
{
	const int nl = imt_objects (L, imt_oL);
	{ const imt_pass *P = &imt_Lp[c]; const int np = imt_objects (P, imt_oP);   /* (each object's shift a turn ago: the left eye's last pass) */
	  imt_samex = 1; imt_align (imt_oL, nl, imt_oP, np, imt_mP); imt_samex = 0;
	  for (int i = 0; i < nl; i++) { imt_hasprev[i] = 0; imt_pb[i] = NULL; imt_best[i] = 1e30f;
		if (imt_mP[i] < 0) continue;
		const imt_obj *g = &imt_oP[imt_mP[i]]; double t = 0; int ok = 0;
		for (int q = 0; q < g->n; q++) { const imt_s *w = &P->s[g->a + q]; t += w->s0 + w->s1; if (w->pm) ok = 1; }
		if (ok) { imt_dprev[i] = (float) (t / (2 * g->n)); imt_hasprev[i] = 1; } } }
	/* (each kept right pass lined up whole; the pass that pairs best is the partner of all it can pair - one moment, each object whole and
	 *  with its neighbours: partners taken object by object from several passes put a wall's line from another moment; only an object that
	 *  pass has no partner for takes one from the next best. A partner is: alike, its shift as a turn ago, a recent pass) */
	static const imt_s *cand[IMT_H][IMT_O]; static float csc[IMT_H][IMT_O]; float tot[IMT_H]; int nh = 0;
	for (int hh = 0; hh < IMT_H && hh < imt_rn[c]; hh++, nh++) {
		const imt_pass *R = &imt_R[c][(imt_rh[c] + IMT_H - 1 - hh) % IMT_H];
		const int nr = imt_objects (R, imt_oR);
		imt_prefix = partial; imt_align (imt_oL, nl, imt_oR, nr, imt_mR); imt_prefix = 0;
		if (partial && nl > 0 && imt_mR[nl - 1] < 0) {        /* (the last object only begun: the right eye's next after its neighbour's partner,
			                                                       if it begins with the same strokes) */
			int j = 0; for (int i = nl - 2; i >= 0; i--) if (imt_mR[i] >= 0) { j = imt_mR[i] + 1; break; }
			const imt_obj *o = &imt_oL[nl - 1];
			if (j < nr && imt_oR[j].n >= o->n) { int same = 1;
				for (int q = 0; q < o->n && same; q++) if (L->s[o->a + q].tag != R->s[imt_oR[j].a + q].tag) same = 0;
				if (same) imt_mR[nl - 1] = j; } }
		tot[hh] = IMT_KH * (float) hh;
		for (int i = 0; i < nl; i++) { cand[hh][i] = NULL; csc[hh][i] = 0.0f;
			if (imt_mR[i] >= 0) {
				const imt_obj *o = &imt_oL[i], *r = &imt_oR[imt_mR[i]];
				const float d = (float) ((r->x0 + r->x1) - (o->x0 + o->x1)) / 4;   /* (its shift: half the way between their middles) */
				if (!(imt_hasprev[i] && fabsf (d - imt_dprev[i]) > IMT_JUMP)) {   /* (a jump from its shift a turn ago: not its partner - 3D Crazy
				                                                       Coaster's score: a row of 260 took one of 2-man's, in no kept pass) */
					cand[hh][i] = &R->s[r->a];
					csc[hh][i] = imt_cost (o, r) + IMT_KD * fabsf (d) + (imt_hasprev[i] ? IMT_KT * fabsf (d - imt_dprev[i]) : 0.0f); } }
			tot[hh] += cand[hh][i] ? csc[hh][i] * (float) imt_oL[i].n : IMT_G * (float) imt_oL[i].n; }
	}
	for (int k = 0; k < nh; k++) {                             /* (the passes best first: each object's partner from the first that has one) */
		int bh = -1; for (int hh = 0; hh < nh; hh++) if (tot[hh] >= 0 && (bh < 0 || tot[hh] < tot[bh])) bh = hh;
		if (bh < 0) break;
		for (int i = 0; i < nl; i++) if (!imt_pb[i] && cand[bh][i]) imt_pb[i] = cand[bh][i];
		tot[bh] = -1.0f;
	}
	for (int i = 0; i < nl; i++) {
		const imt_obj *o = &imt_oL[i]; const imt_s *b = imt_pb[i];
		if (!b) continue;
		for (int q = 0; q < o->n; q++) L->s[o->a + q].pm = 1;
		/* (drawn the other way in the other eye - 3D Crazy Coaster's horizon, left to right in one eye, right to left in the other: its
		 *  strokes pair back to front, each one's start with the other's end - else the two ends met halfway, a dash) */
		double fw = 0.0, rv = 0.0;
		for (int q = 0; q < o->n; q++) { const imt_s *a = &L->s[o->a + q], *f = &b[q], *r = &b[o->n - 1 - q];
			const double ax = (double) (a->x1 - a->x0), ay = (double) (a->y1 - a->y0);
			fw += ax * (double) (f->x1 - f->x0) + ay * (double) (f->y1 - f->y0); rv -= ax * (double) (r->x1 - r->x0) + ay * (double) (r->y1 - r->y0); }
		const int back = rv > fw;
		for (int q = 0; q < o->n; q++) { imt_s *a = &L->s[o->a + q];
			if (!back) { const imt_s *f = &b[q]; a->s0 = (float) (f->x0 - a->x0) / 2; a->s1 = (float) (f->x1 - a->x1) / 2; a->v0 = (float) (f->y0 - a->y0) / 2; a->v1 = (float) (f->y1 - a->y1) / 2; }
			else { const imt_s *r = &b[o->n - 1 - q]; a->s0 = (float) (r->x1 - a->x0) / 2; a->s1 = (float) (r->x0 - a->x1) / 2; a->v0 = (float) (r->y1 - a->y0) / 2; a->v1 = (float) (r->y0 - a->y1) / 2; } }
	}
	imt_unpaired (L, nl);
}
/* the left eye's objects that touch stay together (the owner's walls: a line clipped at the screen's edge - in the other eye another
 * number of strokes, no partner - stood off its corner): an object with no partner takes, at each end that meets another object's, that
 * one's shift there, its other ends the mean of those (along a chain: a wall's lines one from the next); one that meets none, the nearest
 * object's. Then two that meet and part when merged: the one most of whose neighbours part from it, while one of them agrees with others,
 * is moved the same way, from the neighbours it meets */
#define IMT_TOUCH 64                                           /* (ends this near: they meet) */
#define IMT_PART 300.0f                                        /* (shifts this unlike: they part) */
typedef struct { int i, j; unsigned char ei, ej; } imt_ct;    /* (strokes i and j of two objects meet: i's end ei, j's end ej) */
static imt_ct imt_cts[8192]; static int imt_nc, imt_oo[IMT_N], imt_ag[IMT_O], imt_ds[IMT_O]; static unsigned char imt_known[IMT_O], imt_em[IMT_N];
static void imt_contacts (const imt_pass *L, int nl)
{
	for (int i = 0; i < nl; i++) for (int q = 0; q < imt_oL[i].n; q++) imt_oo[imt_oL[i].a + q] = i;
	imt_nc = 0;
	for (int i = 0; i < L->n && imt_nc < 8192; i++) for (int j = i + 1; j < L->n && imt_nc < 8192; j++) {
		const imt_s *a = &L->s[i], *b = &L->s[j]; if (imt_oo[i] == imt_oo[j]) continue;
		for (int e = 0; e < 4; e++) {
			const long ax = e & 1 ? a->x1 : a->x0, ay = e & 1 ? a->y1 : a->y0, bx = e & 2 ? b->x1 : b->x0, by = e & 2 ? b->y1 : b->y0;
			if (labs (ax - bx) + labs (ay - by) > IMT_TOUCH) continue;
			imt_ct *c = &imt_cts[imt_nc++]; c->i = i; c->j = j; c->ei = (unsigned char) (e & 1); c->ej = (unsigned char) (e >> 1); } }
}
static void imt_shget (const imt_pass *L, int i, int e, float *x, float *y) { const imt_s *w = &L->s[i]; *x = e ? w->s1 : w->s0; *y = e ? w->v1 : w->v0; }
static void imt_shset (imt_pass *L, int i, int e, float x, float y) { imt_s *w = &L->s[i]; if (e) { w->s1 = x; w->v1 = y; } else { w->s0 = x; w->v0 = y; } }
static int imt_from_touch (imt_pass *L, int o)                 /* (object o's shifts from the known objects it meets - 0: it meets none) */
{
	const imt_obj *g = &imt_oL[o]; double sx = 0, sy = 0; int n = 0;
	for (int q = 0; q < g->n; q++) imt_em[g->a + q] = 0;
	for (int k = 0; k < imt_nc; k++) { const imt_ct *c = &imt_cts[k]; int mine, me, oth, oe;
		if (imt_oo[c->i] == o && imt_known[imt_oo[c->j]]) { mine = c->i; me = c->ei; oth = c->j; oe = c->ej; }
		else if (imt_oo[c->j] == o && imt_known[imt_oo[c->i]]) { mine = c->j; me = c->ej; oth = c->i; oe = c->ei; }
		else continue;
		float x, y; imt_shget (L, oth, oe, &x, &y); imt_shset (L, mine, me, x, y); imt_em[mine] |= (unsigned char) (1 << me); sx += x; sy += y; n++; }
	if (!n) return 0;
	for (int q = 0; q < g->n; q++) for (int e = 0; e < 2; e++) if (!(imt_em[g->a + q] & (1 << e))) imt_shset (L, g->a + q, e, (float) (sx / n), (float) (sy / n));
	return 1;
}
static void imt_unpaired (imt_pass *L, int nl)
{
	imt_contacts (L, nl);
	int any = 0;
	for (int o = 0; o < nl; o++) { imt_known[o] = imt_pb[o] != NULL; if (imt_known[o]) any = 1; }
	for (int it = 0; it < nl; it++) {                          /* (along the chains: each round, those that meet a known one) */
		int ch = 0;
		for (int o = 0; o < nl; o++) if (!imt_known[o] && imt_from_touch (L, o)) { imt_known[o] = 2; ch = 1; }
		for (int o = 0; o < nl; o++) if (imt_known[o] == 2) imt_known[o] = 1;
		if (!ch) break;
	}
	for (int i = 0; i < nl; i++) {                             /* (meets none: the nearest object's shift that has one) */
		const imt_obj *o = &imt_oL[i];
		if (imt_known[i]) continue;
		float sh = 0.0f, sv = 0.0f;
		if (any) { double bd = 1e30; int bi = -1;
			for (int k = 0; k < nl; k++) if (imt_pb[k]) { const imt_obj *g = &imt_oL[k];
				const double dx = (double) ((g->x0 + g->x1) - (o->x0 + o->x1)) / 2, dy = (double) ((g->y0 + g->y1) - (o->y0 + o->y1)) / 2, d = dx * dx + dy * dy;
				if (d < bd) { bd = d; bi = k; } }
			const imt_obj *g = &imt_oL[bi]; double t = 0, u = 0;
			for (int q = 0; q < g->n; q++) { t += L->s[g->a + q].s0 + L->s[g->a + q].s1; u += L->s[g->a + q].v0 + L->s[g->a + q].v1; }
			sh = (float) (t / (2 * g->n)); sv = (float) (u / (2 * g->n)); }
		for (int q = 0; q < o->n; q++) { L->s[o->a + q].s0 = L->s[o->a + q].s1 = sh; L->s[o->a + q].v0 = L->s[o->a + q].v1 = sv; }
	}
	for (int it = 0; it < 2; it++) {                           /* (two that meet and part: the odd one out moved from its neighbours) */
		for (int o = 0; o < nl; o++) imt_ag[o] = imt_ds[o] = 0;
		for (int k = 0; k < imt_nc; k++) { const imt_ct *c = &imt_cts[k]; float ax, ay, bx, by;
			imt_shget (L, c->i, c->ei, &ax, &ay); imt_shget (L, c->j, c->ej, &bx, &by);
			if (fabsf (ax - bx) + fabsf (ay - by) > IMT_PART) { imt_ds[imt_oo[c->i]]++; imt_ds[imt_oo[c->j]]++; } else { imt_ag[imt_oo[c->i]]++; imt_ag[imt_oo[c->j]]++; } }
		int ch = 0;
		for (int o = 0; o < nl; o++) imt_known[o] = !(imt_ds[o] > imt_ag[o]) && imt_ag[o] > 0;   /* (the trusted: agree with others) */
		for (int o = 0; o < nl; o++) if (imt_ds[o] > imt_ag[o] && imt_from_touch (L, o)) ch = 1;
		if (!ch) break;
	}
}
static void imt_end (void)                                     /* (the pass going on has ended) */
{
	if (imt_key < 0 || !imt_acc.n) return;
	const int c = 0;                                           /* (one pass an eye: all its colours - see imt_left's note) */
	if (imt_key & 8) { imt_left (c, &imt_acc, 0); imt_Lp[c].n = imt_acc.n; memcpy (imt_Lp[c].s, imt_acc.s, sizeof (imt_s) * (size_t) imt_acc.n); return; }
	imt_pass *dst = &imt_R[c][imt_rh[c]]; imt_rh[c] = (imt_rh[c] + 1) % IMT_H; if (imt_rn[c] < IMT_H) imt_rn[c]++;
	dst->n = imt_acc.n; memcpy (dst->s, imt_acc.s, sizeof (imt_s) * (size_t) imt_acc.n);
}
static int imt_take12 = -1;
static void imager_centre (void)
{
	extern int vt_imager;
	const int ni = nicur; nicur = 0;
	if (imc_bystroke < 0) { const char *e = getenv ("VT_IMC_PIECES"); imc_bystroke = !(e && atoi (e)); }
	if (!imc_bystroke || !vt_imager || !vt_imager_centre) { imager_centre_pairs (); return; }
	if (!nlast || !ni) return;                         /* (no strokes this frame: the pieces as drawn) */
	line_t *const real = imc_real; int *const pi = imc_pi; float *const s0 = imc_ss0, *const s1 = imc_ss1; unsigned char *const inp = imc_inp;
	const int nr = nlast;
	if (imt_take12 < 0) { const char *e = getenv ("VT_IMC_TAKE12"); imt_take12 = e && atoi (e); }
	if (!imt_take12) {                                         /* (take 13: by the game's drawing - see imt_left) */
		float *const v0 = imt_v0, *const v1 = imt_v1;
		for (int k = 0; k < ni; k++) s0[k] = s1[k] = v0[k] = v1[k] = 0.0f;
		for (int q = 0; q < imt_acc.n; q++) imt_acc.s[q].k = -1;   /* (the pass going on: its strokes of the frames before - shifted then) */
		for (int k = 0; k < ni; k++) {
			const iline_t *q = &icur[k];
			if (imc_col (q->rgb) < 0) continue;
			if ((q->rgb & 8) != imt_key) { imt_end (); for (int z = 0; z < imt_acc.n; z++) if (imt_acc.s[z].k >= 0) { const imt_s *w = &imt_acc.s[z]; s0[w->k] = w->s0; s1[w->k] = w->s1; v0[w->k] = w->v0; v1[w->k] = w->v1; }
			                         imt_key = q->rgb & 8; imt_acc.n = 0; }
			if (imt_acc.n < IMT_N) { imt_s *s = &imt_acc.s[imt_acc.n++];
				s->x0 = q->x0; s->y0 = q->y0; s->x1 = q->x1; s->y1 = q->y1; s->tag = q->tag; s->run = q->run; s->k = k; s->s0 = s->s1 = s->v0 = s->v1 = 0.0f; s->pm = 0; }
		}
		if (imt_key >= 0 && (imt_key & 8)) imt_left (0, &imt_acc, 1);   /* (as far as drawn) */
		for (int z = 0; z < imt_acc.n; z++) if (imt_acc.s[z].k >= 0) { const imt_s *w = &imt_acc.s[z]; s0[w->k] = w->s0; s1[w->k] = w->s1; v0[w->k] = w->v0; v1[w->k] = w->v1; }
		imc_nofit = 0;
		for (int i = 0; i < nr; i++) {
			const unsigned long long ta = cta[i] > IMC_LAG ? cta[i] - IMC_LAG : 0, tb = ctb[i] > IMC_LAG ? ctb[i] - IMC_LAG : 0;
			last[i].x0 += (long) floor (imc_shift_at (s0, s1, ni, ta) + 0.5f); last[i].x1 += (long) floor (imc_shift_at (s0, s1, ni, tb) + 0.5f);
			last[i].y0 += (long) floor (imc_shift_at (v0, v1, ni, ta) + 0.5f); last[i].y1 += (long) floor (imc_shift_at (v0, v1, ni, tb) + 0.5f);
		}
		{ static int lg = -1; if (lg < 0) { const char *e = getenv ("VT_IMC_LOG"); lg = e && atoi (e); }
		  if (lg) fprintf (stderr, "imt: %d pieces, %d strokes, %d with no stroke near\n", nr, ni, imc_nofit); }
		return;
	}
	memcpy (real, last, sizeof (line_t) * (size_t) nr);
	int np = 0;                                                /* (the strokes to pair: a rest inside a shape left out - a dot of its own kept) */
	for (int a = 0, b; a < ni; a = b) {
		int mv = 0; for (b = a; b < ni && icur[b].run == icur[a].run; b++) if (icur[b].x0 != icur[b].x1 || icur[b].y0 != icur[b].y1) mv = 1;
		for (int k = a; k < b; k++) {
			const iline_t *q = &icur[k]; inp[k] = !(mv && q->x0 == q->x1 && q->y0 == q->y1);
			if (!inp[k]) continue;
			line_t *l = &last[np]; pi[np++] = k;
			l->x0 = q->x0; l->y0 = q->y0; l->x1 = q->x1; l->y1 = q->y1; l->c = q->c; l->rgb = q->rgb;
			l->cyc = (unsigned) ((q->t1 - q->t0) * 8); l->t0 = 0;
		}
	}
	nlast = np; imager_centre_pairs ();
	for (int m = 0; m < np; m++) { const iline_t *q = &icur[pi[m]]; s0[pi[m]] = (float) (last[m].x0 - q->x0); s1[pi[m]] = (float) (last[m].x1 - q->x1); }
	for (int k = 0; k < ni; k++) if (!inp[k]) {                /* (a rest: the shift where its shape's stroke before it ended, else where the next begins) */
		int j = k - 1; while (j >= 0 && icur[j].run == icur[k].run && !inp[j]) j--;
		if (j >= 0 && icur[j].run == icur[k].run) { s0[k] = s1[k] = s1[j]; continue; }
		j = k + 1; while (j < ni && icur[j].run == icur[k].run && !inp[j]) j++;
		s0[k] = s1[k] = j < ni && icur[j].run == icur[k].run ? s0[j] : 0.0f;
	}
	memcpy (last, real, sizeof (line_t) * (size_t) nr); nlast = nr;
	imc_nofit = 0;
	for (int i = 0; i < nr; i++) {                             /* (each piece: the shift at its start and at its end) */
		const unsigned long long ta = cta[i] > IMC_LAG ? cta[i] - IMC_LAG : 0, tb = ctb[i] > IMC_LAG ? ctb[i] - IMC_LAG : 0;
		last[i].x0 += (long) floor (imc_shift_at (s0, s1, ni, ta) + 0.5f); last[i].x1 += (long) floor (imc_shift_at (s0, s1, ni, tb) + 0.5f);
	}
	{ static int lg = -1; if (lg < 0) { const char *e = getenv ("VT_IMC_LOG"); lg = e && atoi (e); }
	  if (lg) fprintf (stderr, "imc: %d pieces, %d strokes (%d paired), %d with no stroke near\n", nr, ni, np, imc_nofit); }
}
static void beam_swap (void)
{
	imager_centre ();                                       /* (every frame's end comes here) */
	if (!bcur) return;
	beam_t *k = blast; blast = bcur; bcur = k; nblast = nbcur; nbcur = 0;
}

unsigned long vt_nlines;
void vt_line (long x0, long y0, long x1, long y1, unsigned char c, unsigned cyc, unsigned t0)
{
	vt_nlines++;
	extern unsigned char vt_line_rgb;
	if (ncur < MAXL) { cta[ncur] = vt_line_ta; ctb[ncur] = vt_line_tb;
		line_t *l = &cur[ncur++]; l->x0 = x0; l->y0 = y0; l->x1 = x1; l->y1 = y1; l->c = c; l->rgb = vt_line_rgb; l->cyc = cyc; l->t0 = t0; }
}

/* ---------- stats ---------- */
static unsigned long long total_cycles;
static unsigned long long frame_start_cycles;
static unsigned long long last_busframe;  /* (a UVMC2's / PiTrex's own frame end: run_frame's budget) */
static unsigned long frames;          /* Wait_Recal entries */
static unsigned long long idle_cycles, idle_frame;
static unsigned long long busy_max, busy_sum;
static unsigned long frames_over;     /* frames whose busy time > 30000 */
static int frame_done, in_wait;
int vt_slice_frame;                         /* (online VecLink slices: a game frame ended in the last one) */
int vt_t2w_new;                       /* cartridge code restarted timer 2 (vecx.c) */
static unsigned long long last_recal; /* the last Wait_Recal (cycles) */
static int crashed;
static unsigned crash_pc;
static unsigned long bankchg_log;
static int verbose_bank;
static uint32_t prof[5][65536];   /* [cart bank 0-3][pc < $C000], [4][pc >= $C000] */ static int prof_on;
extern int vt_cur_bank (void);

/* bank switches made by code outside the common areas ($0000-$00FF, VT_COMMON..$7FFF, default
   $7F00): the instructions after such a switch come from the other bank = a banking bug */
static unsigned long bad_switches; static unsigned bad_switch_pc; static unsigned common_base = 0x7F00;
void vt_bankchange (int from, int to)
{
	unsigned pc0 = e6809_get_pc () & 0xFFFF;
	if (pc0 >= 0x100 && pc0 < common_base) { if (!bad_switches) bad_switch_pc = pc0; bad_switches++; }
	if (verbose_bank && bankchg_log < 50)
		printf ("  bank %d -> %d at PC=%04X cyc=%llu\n", from, to, e6809_get_pc (), total_cycles);
	bankchg_log++;
}

/* a UVMC2 game made with its SDK starts every frame's list with DDRB = $9F (vecx.c): that frame is over, the whole
 * picture, as at a 6809 game's Wait_Recal (the bus frame is ~32000-55000 cycles, not 30000) */
void vt_u2_frame (void)
{
	if (total_cycles - frame_start_cycles < 15000) return;
	extern unsigned long long alg_cycles, vt_frame_t0;
	frame_start_cycles = total_cycles;
	idle_frame = 0;
	frames++;
	memcpy (last, cur, sizeof (line_t) * ncur);
	nlast = ncur; ncur = 0; beam_swap ();
	frame_done = 1;
	last_busframe = total_cycles;
	vt_frame_t0 = alg_cycles;
	{ extern unsigned long long vt_piece_t0; vt_piece_t0 = alg_cycles; }
}
void vt_step (unsigned icycles)
{
	unsigned pc = e6809_get_pc () & 0xFFFF;
	total_cycles += icycles;
	if (prof_on) {
		if (pc < 0xC000) prof[vt_cur_bank () & 3][pc] += icycles;
		else prof[4][pc] += icycles;
		static int tpc = -2;                    /* VT_TRACEPC=hex: while profiling, X, U, S and the caller at that PC */
		if (tpc == -2) { const char *z = getenv ("VT_TRACEPC"); tpc = z ? (int) strtol (z, 0, 16) : -1; }
		static int tall = -1;                   /* VT_TRACEALL=1: every instruction in $E000-$EFFF (Mine Storm) */
		if (tall < 0) tall = getenv ("VT_TRACEALL") != NULL;
		if (tall && pc >= 0xE000 && pc < 0xF000)
			printf ("T %04X A=%02X B=%02X X=%04X Y=%04X U=%04X S=%04X op=%02X %02X %02X\n", pc, e6809_get_a (), e6809_get_b (), e6809_get_x (), e6809_get_y (), e6809_get_u (), e6809_get_s (), e6809_read8 (pc), e6809_read8 (pc + 1), e6809_read8 (pc + 2));
		if ((int) pc == tpc) {
			unsigned s = e6809_get_s ();
			printf ("trace %04X: X=%04X U=%04X S=%04X ret=%02X%02X  X->", pc, e6809_get_x (), e6809_get_u (), s, e6809_read8 (s), e6809_read8 (s + 1));
			for (int i = 0; i < 12; i++) printf (" %02X", e6809_read8 ((e6809_get_x () + i) & 0xFFFF));
			printf ("\n");
		}
	}
	/* Wait_Recal busy-waits on T2 inside the BIOS ($F192..$F1AE region) */
	if (pc >= 0xF192 && pc < 0xF1AF) { idle_cycles += icycles; idle_frame += icycles; in_wait = 1; }
	else if (in_wait) {                  /* Wait_Recal's T2 wait is over: the frame's drawing starts */
		extern unsigned long long alg_cycles, vt_frame_t0;
		in_wait = 0; vt_frame_t0 = alg_cycles;
	}
	if (pc == 0xF192) {
		unsigned long long len = total_cycles - frame_start_cycles;
		unsigned long long busy = len > idle_frame ? len - idle_frame : 0;
		if (frames > 0) {
			busy_sum += busy;
			if (busy > busy_max) busy_max = busy;
			if (busy > 30000) frames_over++;
		}
		frame_start_cycles = total_cycles;
		idle_frame = 0;
		frames++;
		{ /* (a frame longer than the BIOS's 20 ms - the Full Grid Test, 25 a second: on the tube it flickers and the eye sees the whole
		   *  picture, each part at its average light; a screen showing one picture per game frame (G-Sync) showed the frame's end, its
		   *  first lines ~35 ms old and gone (the owner's PC, 2026-11-25: the lower left missing). So its lines' times go into its last
		   *  20 ms, in their order - every line at most 20 ms old when the frame is shown, as in a 50 fps game - and their light is
		   *  scaled by 20 ms / the frame: the eye's average of the slower flicker (the dwell's light ~ dwell^0.75). VT_LONGFRAME=0: off */
		  extern unsigned long long vt_piece_t0, alg_cycles; extern int vt_uvm2, vt_pitrex; static int lf = -1;
		  if (lf < 0) { const char *z = getenv ("VT_LONGFRAME"); lf = z ? atoi (z) : 1; }
		  const unsigned long long D = alg_cycles > vt_piece_t0 ? alg_cycles - vt_piece_t0 : 0; const double W = 30000.0;
		  if (lf && !vt_uvm2 && !vt_pitrex && D > 30000 && D < 400000) {   /* (from 20 ms on, smoothly: no step in a busy game) */
			const double k = W / (double) D, kc = pow (k, 1.0 / 0.75);
			for (int i = 0; i < ncur; i++) { line_t *l = &cur[i];
				const double t = l->t0 < D ? (double) l->t0 : (double) D; l->t0 = (unsigned) ((double) D - W + t * k + 0.5);
				l->cyc = (unsigned) (l->cyc * kc + 0.5); if (!l->cyc) l->cyc = 1; } } }
		memcpy (last, cur, sizeof (line_t) * ncur);
		nlast = ncur; ncur = 0; beam_swap ();
		frame_done = 1;
		last_recal = total_cycles;
		{ extern unsigned long long vt_piece_t0, alg_cycles; vt_piece_t0 = alg_cycles; }   /* (the next piece begins) */
	}
	/* a game that paces itself without Wait_Recal (Vectorblade) restarts timer 2 once a frame from its
	 * own code, as Wait_Recal does: its frame ends there, at its own rate (50 fps) - not cut every
	 * frame_budget cycles (45 fps: the display then held the last copy of what moved too long, and a
	 * rising title shook). Only without a Wait_Recal in the last 100000 cycles, at least 15000 apart. */
	if (vt_t2w_new) {
		vt_t2w_new = 0;
		if (total_cycles - last_recal > 100000 && total_cycles - frame_start_cycles >= 15000) {
			extern unsigned long long alg_cycles, vt_frame_t0;
			if (getenv ("VT_LOG_T2FRAME")) fprintf (stderr, "T2 frame %llu cycles\n", total_cycles - frame_start_cycles);
			frame_start_cycles = total_cycles;
			idle_frame = 0;
			frames++;
			memcpy (last, cur, sizeof (line_t) * ncur);
			nlast = ncur; ncur = 0; beam_swap ();
			frame_done = 1;
			{ extern int vt_uvm2, vt_pitrex; if (vt_uvm2 || vt_pitrex) last_busframe = total_cycles; }   /* (a PiTrex: its frame) */
			vt_frame_t0 = alg_cycles;
			{ extern unsigned long long vt_piece_t0; vt_piece_t0 = alg_cycles; }
		}
	}
	/* crash detection: execution outside cart window / BIOS */
	{ extern int vt_vb; if (vt_vb && pc >= 0x8000 && pc < 0xC000) return; }   /* (the 48K cartridge) */
	if (!crashed && ((pc >= 0x8000 && pc < 0xC800) || (pc >= 0xD000 && pc < 0xE000))) {
		crashed = 1; crash_pc = pc;
		printf ("CRASH: PC=%04X at cycle %llu frame %lu\n", pc, total_cycles, frames);
	}
}

/* ---------- PNG writer (stored deflate) ---------- */
static uint32_t crc_table[256];
static void crc_init (void) { for (uint32_t n = 0; n < 256; n++) { uint32_t c = n; for (int k = 0; k < 8; k++) c = c & 1 ? 0xedb88320u ^ (c >> 1) : c >> 1; crc_table[n] = c; } }
static uint32_t crc (const unsigned char *b, size_t n, uint32_t c) { c ^= 0xffffffffu; while (n--) c = crc_table[(c ^ *b++) & 0xff] ^ (c >> 8); return c ^ 0xffffffffu; }
static void be32 (unsigned char *p, uint32_t v) { p[0] = v >> 24; p[1] = v >> 16; p[2] = v >> 8; p[3] = v; }
static void chunk (FILE *f, const char *t, const unsigned char *d, uint32_t n)
{
	unsigned char h[8]; be32 (h, n); memcpy (h + 4, t, 4); fwrite (h, 1, 8, f);
	if (n) fwrite (d, 1, n, f);
	uint32_t c = crc ((const unsigned char *) t, 4, 0); c = crc (d, n, c);
	unsigned char cc[4]; be32 (cc, c); fwrite (cc, 1, 4, f);
}
static void write_png (const char *fn, const unsigned char *rgb, int w, int h)
{
	FILE *f = fopen (fn, "wb"); if (!f) { perror (fn); return; }
	static const unsigned char sig[8] = { 137, 80, 78, 71, 13, 10, 26, 10 };
	fwrite (sig, 1, 8, f);
	unsigned char ihdr[13]; be32 (ihdr, w); be32 (ihdr + 4, h); ihdr[8] = 8; ihdr[9] = 2; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
	chunk (f, "IHDR", ihdr, 13);
	size_t raw_n = (size_t) h * (w * 3 + 1);
	unsigned char *raw = malloc (raw_n);
	for (int y = 0; y < h; y++) { raw[y * (w * 3 + 1)] = 0; memcpy (raw + y * (w * 3 + 1) + 1, rgb + (size_t) y * w * 3, w * 3); }
	size_t nblk = (raw_n + 65534) / 65535;
	size_t z_n = 2 + raw_n + nblk * 5 + 4;
	unsigned char *z = malloc (z_n), *p = z;
	*p++ = 0x78; *p++ = 0x01;
	size_t off = 0; uint32_t a = 1, b = 0;
	for (size_t i = 0; i < raw_n; i++) { a = (a + raw[i]) % 65521; b = (b + a) % 65521; }
	while (off < raw_n) {
		size_t n = raw_n - off > 65535 ? 65535 : raw_n - off;
		*p++ = off + n == raw_n; *p++ = n & 0xff; *p++ = n >> 8; *p++ = ~n & 0xff; *p++ = (~n >> 8) & 0xff;
		memcpy (p, raw + off, n); p += n; off += n;
	}
	be32 (p, (b << 16) | a); p += 4;
	chunk (f, "IDAT", z, (uint32_t) (p - z));
	chunk (f, "IEND", NULL, 0);
	fclose (f); free (raw); free (z);
}

#define IW 495
#define IH 615
static float acc[IH][IW];
static void plot (int x, int y, float v) { if (x >= 0 && y >= 0 && x < IW && y < IH) acc[y][x] += v; }
/* shothr: anti-aliased high-resolution shot (k x the 495 x 615 size): each line is sampled every
 * 1/4 px and splatted bilinearly with a 1.2 px beam, so fine text shows its real shape. */
static void render_shot_hr (const char *fn, double k)
{
	int w = (int) (IW * k), h = (int) (IH * k);
	float *a = calloc ((size_t) w * h, sizeof (float));
	const double sx = (double) w / ALG_MAX_X, sy = (double) h / ALG_MAX_Y;
	double beam = 0.6 * k;                                   /* beam radius in px */
	for (int i = 0; i < nlast; i++) {
		line_t *l = &last[i];
		float v = 0.35f + l->c / 127.0f;
		double x0 = l->x0 * sx, y0 = l->y0 * sy, x1 = l->x1 * sx, y1 = l->y1 * sy;
		double len = hypot (x1 - x0, y1 - y0);
		int n = 1 + (int) (len * 4);
		for (int s = 0; s <= n; s++) {
			double t = (double) s / n, px = x0 + (x1 - x0) * t, py = y0 + (y1 - y0) * t;
			int r = (int) ceil (beam) + 1;
			for (int yy = (int) py - r; yy <= (int) py + r; yy++)
				for (int xx = (int) px - r; xx <= (int) px + r; xx++) {
					if (xx < 0 || yy < 0 || xx >= w || yy >= h) continue;
					double d = hypot (xx + 0.5 - px, yy + 0.5 - py);
					if (d < beam + 1) a[(size_t) yy * w + xx] += v * (float) (d < beam ? 1.0 : beam + 1 - d) * 0.25f;
				}
		}
	}
	unsigned char *rgb = malloc ((size_t) w * h * 3);
	for (size_t p = 0; p < (size_t) w * h; p++) {
		float v = a[p]; if (v > 1) v = 1;
		rgb[p * 3] = (unsigned char) (v * 210); rgb[p * 3 + 1] = (unsigned char) (v * 235); rgb[p * 3 + 2] = (unsigned char) (v * 255);
	}
	write_png (fn, rgb, w, h); free (rgb); free (a);
	printf ("shothr %s (%d vectors)\n", fn, nlast);
}

static void render_shot (const char *fn)
{
	memset (acc, 0, sizeof acc);
	const double sx = (double) IW / ALG_MAX_X, sy = (double) IH / ALG_MAX_Y;
	for (int i = 0; i < nlast; i++) {
		line_t *l = &last[i];
		float v = 0.25f + l->c / 127.0f * 1.2f;
		double x0 = l->x0 * sx, y0 = l->y0 * sy, x1 = l->x1 * sx, y1 = l->y1 * sy;
		double dx = x1 - x0, dy = y1 - y0;
		double len = dx * dx + dy * dy; int n = 1 + (int) (len > 0 ? sqrt (len) * 2 : 0);
		if (n == 1) { /* dot */ for (int oy = -1; oy <= 1; oy++) for (int ox = -1; ox <= 1; ox++) plot ((int) x0 + ox, (int) y0 + oy, v * (ox || oy ? 0.5f : 1.5f)); continue; }
		for (int k = 0; k <= n; k++) {
			double t = (double) k / n; int px = (int) (x0 + dx * t), py = (int) (y0 + dy * t);
			plot (px, py, v * 0.6f); plot (px + 1, py, v * 0.2f); plot (px, py + 1, v * 0.2f);
		}
	}
	unsigned char *rgb = malloc (IW * IH * 3);
	for (int y = 0; y < IH; y++) for (int x = 0; x < IW; x++) {
		float v = acc[y][x]; if (v > 1) v = 1;
		unsigned char *p = rgb + (y * IW + x) * 3;
		p[0] = (unsigned char) (v * 200); p[1] = (unsigned char) (v * 230); p[2] = (unsigned char) (v * 255);
	}
	write_png (fn, rgb, IW, IH); free (rgb);
	printf ("shot %s (%d vectors)\n", fn, nlast);
}

/* ---------- audio ---------- */
static FILE *wavf; static long wav_bytes; static double snd_acc;
static void wav_hdr (FILE *f, long n)
{
	unsigned char h[44] = "RIFF\0\0\0\0WAVEfmt \x10\0\0\0\x01\0\x01\0\0\0\0\0\0\0\0\0\x02\0\x10\0data";
	long r = 44100, br = 88200;                   /* 16-bit mono 44.1 kHz (psg.c) */
	h[24] = r; h[25] = r >> 8; h[26] = r >> 16; h[28] = br; h[29] = br >> 8; h[30] = br >> 16;
	long t = n + 36; h[4] = t; h[5] = t >> 8; h[6] = t >> 16; h[7] = t >> 24;
	fseek (f, 0, SEEK_SET); fwrite (h, 1, 40, f);
	unsigned char d[4] = { n, n >> 8, n >> 16, n >> 24 }; fwrite (d, 1, 4, f);
}

static void live_audio (const unsigned char *b, int n);

/* run until frame end or cycle budget */
static void emu_chunk (long cyc)
{
	vecx_emu (cyc);
	static int16_t buf[4096];
	extern int psg_take (int16_t *buf, int max);
	int ns = psg_take (buf, 4096);
	if (ns > 0) {
		extern int vt_speech_sep, vt_vecvoice; extern int psg_take_speech (int16_t *buf, int max);
		extern int vt_uvm2, vt_uvm2_cart; extern int uvm2_jack44 (int16_t *, int);
		extern int vt_imager;
		if ((vt_speech_sep && vt_vecvoice) || vt_uvm2_cart || vt_imager) {   /* (a UVMC2: two channels in its intro too, the jack silent) */     /* (two channels: the console, the speech module /
		                                                                     the UVMC2's jack / the 3D Imager's motor) */
			static int16_t sb[4096], st[8192];
			if (vt_uvm2) uvm2_jack44 (sb, ns); else if (vt_uvm2_cart) memset (sb, 0, ns * sizeof sb[0]); else psg_take_speech (sb, ns);
			for (int i = 0; i < ns; i++) { st[2 * i] = buf[i]; st[2 * i + 1] = sb[i]; }
			if (wavf) { for (int i = 0; i < ns; i++) { int v = buf[i] + sb[i]; buf[i] = (int16_t) (v > 32767 ? 32767 : v < -32768 ? -32768 : v); }
			            fwrite (buf, 2, ns, wavf); wav_bytes += ns * 2; }
			live_audio ((const unsigned char *) st, ns * 4);
		} else {
			if (wavf) { fwrite (buf, 2, ns, wavf); wav_bytes += ns * 2; }
			live_audio ((const unsigned char *) buf, ns * 2);
		}
	}
}
static FILE *recf;                      /* "recstart": log every frame's input like --live */
/* a frame ends at Wait_Recal; code that never calls it (Mine Storm's warp between levels paces
 * itself) ends one after frame_budget cycles: 200000 in scripts (frame counts stay as they were),
 * 33000 in --live play, so such effects show at ~45 Hz like on the tube instead of 7.5 Hz */
static long frame_budget = 200000;
/* how the last piece (run_frame) ended: 0 the game's own frame end (Wait_Recal, its timer 2, a card's frame), 1 cut by the
 * budget, 2 cut by the budget while the game ends its own frames (one in the last 100000 cycles) - the game's frame goes on in
 * the next piece: the display joins the two (libretro_vx.c frame_push, vectrex_emu.py's frame queue - the same rule). The Test
 * Cartridge Rev. 4's screen 1 times its 42000-cycle frames with timer 2 and was cut at 33000: the cut moved through its
 * picture, and a joined frame had a line twice and the next none (the owner, 2026-11-23: steady on the real Vectrex) */
int vt_piece_cut;
static void run_frame (void)
{
	if (recf) {
		unsigned char m[4] = { alg_jch0, alg_jch1, (~snd_regs[14]) & 15, 0 };
		fwrite (m, 1, 4, recf);
	}
	frame_done = 0; vt_piece_cut = 0;
	/* online VecLink: a slice of the cable's clock, not the game's frame - both consoles of a PC stop at the same
	 * cable time (veclink.c) */
	{ extern int vt_veclink; extern long vl_slice;
	  if (vt_veclink && vl_slice > 0) {
		extern unsigned long long alg_cycles, vl_slice_begin (void); extern void vl_slice_park (void); extern int vt_slice_frame;
		unsigned long long end = vl_slice_begin (); int any = 0;
		while (alg_cycles < end) { unsigned long long left = end - alg_cycles; emu_chunk (left > 500 ? 500 : (long) left); if (frame_done) any = 1; }
		vl_slice_park ();
		{ extern unsigned long long vt_frame_t0;
		  if (!any && alg_cycles - vt_frame_t0 > 66000) {   /* (a game without Wait_Recal - Berzerk Arena: its frame cut here,
			                                                as the budget does in the game's own frames) */
			memcpy (last, cur, sizeof (line_t) * ncur); nlast = ncur; ncur = 0; beam_swap ();
			vt_frame_t0 = alg_cycles;
			{ extern unsigned long long vt_piece_t0; vt_piece_t0 = alg_cycles; }
			any = 1;
		  } }
		vt_slice_frame = any;                       /* (a game frame ended in it: its picture is new - else nothing to send) */
		return;
	  } }
	/* a game that calls Wait_Recal ends its frames itself (the BIOS's timer 2: at most 65535 cycles): the whole
	 * frame, so its picture is never cut in two - a slow game (Armor Attack's helicopter, a 30 fps game) was cut
	 * at frame_budget in the middle of its drawing, and the display could not tell its pictures apart (flicker).
	 * A game without it (Mine Storm's warp) or a UVMC2 / PiTrex bus frame: frame_budget, as before */
	long budget = frame_budget;
	{ extern int vt_uvm2, vt_pitrex;
	  if (!vt_uvm2 && !vt_pitrex && last_recal && total_cycles - last_recal < 100000) budget = 70000;
	  /* a UVMC2 game / a PiTrex that ends its own frames (vt_u2_frame, timer 2): the whole frame, as with Wait_Recal -
	   * cut at 30000 a UVMC2 frame lost a moving slice of its picture, and a PiTrex's 30006-cycle frame came out empty
	   * every ~85 frames */
	  if ((vt_uvm2 || vt_pitrex) && last_busframe && total_cycles - last_busframe < 100000) budget = 70000; }
	{ static int ht = -1; if (ht < 0) ht = getenv ("VT_HANGTRACE") != NULL;
	  if (ht) { while (!frame_done && budget > 0) { fprintf (stderr, "chunk pc=%04X s=%X budget=%ld\n", e6809_get_pc () & 0xffff, e6809_get_s (), budget); emu_chunk (500); budget -= 500; } }
	  else
	while (!frame_done && budget > 0) { emu_chunk (500); budget -= 500; } }
	{ static int pl = -1; if (pl < 0) pl = getenv ("VT_PROTLOG") != NULL;   /* (debugging the deflection protect: frames it dimmed) */
	  if (pl) { extern double vt_protect_f (void), vt_protect_v (void); static unsigned long fno; fno++;
	    if (vt_protect_f () < 0.98) { long ymin = 1 << 30, ymax = -1, xmin = 1 << 30, xmax = -1; for (int i = 0; i < ncur; i++) { if (cur[i].y0 < ymin) ymin = cur[i].y0; if (cur[i].y1 < ymin) ymin = cur[i].y1; if (cur[i].y0 > ymax) ymax = cur[i].y0; if (cur[i].y1 > ymax) ymax = cur[i].y1; if (cur[i].x0 < xmin) xmin = cur[i].x0; if (cur[i].x0 > xmax) xmax = cur[i].x0; }
	      fprintf (stderr, "PROT frame %lu f=%.2f v=%.2f lines=%d y %ld..%ld x %ld..%ld\n", fno, vt_protect_f (), vt_protect_v (), ncur, ymin, ymax, xmin, xmax); } } }
	if (!frame_done) {                  /* no Wait_Recal: show what was drawn and start a new frame */
		extern unsigned long long alg_cycles, vt_frame_t0; extern int vt_uvm2, vt_pitrex, vt_imager;
		vt_piece_cut = !vt_uvm2 && !vt_pitrex && !vt_imager && frames > 0 && total_cycles - frame_start_cycles < 100000 ? 2 : 1;   /* (see vt_piece_cut) */
		memcpy (last, cur, sizeof (line_t) * ncur); nlast = ncur; ncur = 0; beam_swap ();
		vt_frame_t0 = alg_cycles;
		{ extern unsigned long long vt_piece_t0; vt_piece_t0 = alg_cycles; }
	}
}

#include "bot.c"
#include "live.c"

static void stats (void)
{
	extern unsigned long vt_via_mirror; extern unsigned vt_via_mirror_pc, vt_via_mirror_addr;
	printf ("stats: cycles=%llu frames=%lu bankswitches=%lu crashed=%d", total_cycles, frames, vt_bank_switches, crashed);
	printf (" badswitches=%lu", bad_switches);
	if (bad_switches) printf (" (first at PC=%04X)", bad_switch_pc);
	printf (" viamirror=%lu", vt_via_mirror);
	if (vt_via_mirror) printf (" (first at PC=%04X addr=%04X)", vt_via_mirror_pc, vt_via_mirror_addr);
	if (frames > 1) printf (" avgbusy=%llu maxbusy=%llu over30000=%lu", busy_sum / (frames - 1), busy_max, frames_over);
	{ extern double vt_protect_min (void); extern void vt_protect_stats (unsigned long *, unsigned long *, double *, unsigned long long *); unsigned long pl, pd; double pm; unsigned long long pt; vt_protect_stats (&pl, &pd, &pm, &pt);
	  printf (" protmin=%.2f protdim=%lu/%lu dimmin=%.2f dimat=%.1fs", vt_protect_min (), pd, pl, pm, pt / 1500000.0); }   /* (the deflection protect: 1.00 = never dimmed) */
	{ extern double vt_alg_skipped (void); printf (" algskip=%.2f", vt_alg_skipped ()); }   /* (the analog side's cycles that were only counted) */
	printf (" ram=%08x\n", ram_sum ());
	{ extern void arm11_jit_stats (void); extern int vt_pitrex; if (vt_pitrex) { extern void pitrex_digest (void); arm11_jit_stats (); pitrex_digest (); } }
}

/* the game's title in the cartridge header (the first 64 bytes): does it hold this word? */
/* (tests, hitch: the wall clock in seconds) */
#ifdef _WIN32
#include <windows.h>
static double vt_wall (void) { LARGE_INTEGER f, t; QueryPerformanceFrequency (&f); QueryPerformanceCounter (&t); return (double) t.QuadPart / (double) f.QuadPart; }
#else
#include <time.h>
static double vt_wall (void) { struct timespec ts; clock_gettime (CLOCK_MONOTONIC, &ts); return ts.tv_sec + ts.tv_nsec * 1e-9; }
#endif
static int sc_jx = 128, sc_jy = 128;      /* (the script's stick: "joy") */
static int memmem_title (const unsigned char *c, size_t n, const char *w)
{
	size_t L = strlen (w), m = n < 64 ? n : 64;
	for (size_t i = 0; i + L <= m; i++) if (!memcmp (c + i, w, L)) return 1;
	return 0;
}

int main (int argc, char **argv)
{
	if (argc < 4) { fprintf (stderr, "usage: vtest bios cart script [outdir]\n"); return 2; }
	const char *outdir = argc > 4 ? argv[4] : ".";
	crc_init ();
	FILE *f = fopen (argv[1], "rb"); if (!f || fread (rom, 1, 8192, f) != 8192) { fprintf (stderr, "bad bios\n"); return 2; } fclose (f);
	memset (cart, 0xff, sizeof cart);
	f = fopen (argv[2], "rb"); if (!f) { perror (argv[2]); return 2; }
	size_t n = fread (cart, 1, sizeof cart, f); fclose (f); { extern int vt_nocart; vt_nocart = (n == 0); }   /* (an empty slot: open bus) */
	{ size_t L = strlen (argv[2]);                  /* a UVMC2 game (.um2): native ARM on the cartridge (uvm2_cart.c) */
	  if (L > 4 && argv[2][L - 4] == '.' && (argv[2][L - 3] | 32) == 'u' && (argv[2][L - 2] | 32) == 'm' && argv[2][L - 1] == '2') {
		extern int uvm2_open (const char *); extern int vt_nocart;
		memset (cart, 0xff, sizeof cart); n = 0; vt_nocart = 1;
		if (uvm2_open (argv[2])) return 2;
	  }
	  /* a PiTrex program (.img / .pit): a Raspberry Pi Zero on the cartridge (pitrex_cart.c) */
	  if (L > 4 && argv[2][L - 4] == '.' && (((argv[2][L - 3] | 32) == 'i' && (argv[2][L - 2] | 32) == 'm' && (argv[2][L - 1] | 32) == 'g')
	                                    || ((argv[2][L - 3] | 32) == 'p' && (argv[2][L - 2] | 32) == 'i' && (argv[2][L - 1] | 32) == 't'))) {
		extern int pitrex_open (const char *); extern int vt_nocart;
		memset (cart, 0xff, sizeof cart); n = 0; vt_nocart = 1;
		if (pitrex_open (argv[2])) return 2;
	  } }
	if (n <= 32768) memcpy (cart + 32768, cart, 32768); /* 32K image: both halves */
	/* VT_CARTHW=0: a bone-stock Vectrex with a plain 32K cartridge - the first 32K of any image, no
	 * bank switching of any kind (PB6, Vectorblade's IRQ, multicart latch) */
	/* VT_CARTHW: 1 (or unset) = by the image's size, or a board by name: pb6 (64K), vb (Vectorblade's
	 * 4 x 48K flash), hb512 (the 512K latch flash), multi (Sean Kelly's Multi-Cart) */
	const char *hw = getenv ("VT_CARTHW");
	int kind = n == 524288 ? 'r' : n > 262144 ? 'm' : n > 65536 ? 'v' : 'p';   /* (the 512K latch cart: exactly 512K; other big images: the Multi-Cart) */
	if (hw && !strcmp (hw, "pb6")) kind = 'p';
	else if (hw && !strcmp (hw, "vb")) kind = 'v';
	else if (hw && !strcmp (hw, "hb512")) kind = 'r';
	else if (hw && !strcmp (hw, "multi")) kind = 'm';
	else if (hw && atoi (hw) == 0 && isdigit ((unsigned char) hw[0])) kind = 0;
	{ /* a cartridge with 8K RAM at $2000 (vecx.c vt_cart_ram): by name, or Auto by the title in the header (AnimAction) */
	  extern int vt_cart_ram; extern unsigned char vt_cram[0x2000];
	  int auto_hw = !hw || (isdigit ((unsigned char) hw[0]) && atoi (hw) == 1);
	  vt_cart_ram = (hw && !strcmp (hw, "ram")) || (auto_hw && n >= 48 && memmem_title (cart, n, "ANIMACTION"));
	  if (hw && !strcmp (hw, "ram")) kind = 'p';
	  memset (vt_cram, 0, sizeof vt_cram); }
	if (kind == 0) {
		memcpy (cart + 32768, cart, 32768); memset (cart + 65536, 0xff, sizeof cart - 65536);
	} else if (kind == 'm') {                           /* Sean Kelly's Multi-Cart (latch at $7FFF) */
		extern int vt_multicart; vt_multicart = 1;
	} else if (kind == 'v' || kind == 'r') {            /* the flash cartridges: Vectorblade's 4 x 48K, the 512K latch cart */
		extern int vt_vb, vt_hb512; extern const char *vt_flash_file; extern size_t vt_cart_len;
		if (kind == 'v') { vt_vb = 1; vt_cart_len = n > 65536 ? n : 262144; }
		else { vt_hb512 = 1; vt_cart_len = 524288; }  /* (the whole chip: a game may save anywhere) */
		/* the flash's saved state (high scores, settings) - next to the ROM, the dump stays as it is */
		static char sav[4096]; snprintf (sav, sizeof sav, "%s.sav", argv[2]); vt_flash_file = sav;
		const char *fc = getenv ("VT_FLASH_CLEAN"), *fi = getenv ("VT_FLASH_IMG");   /* (online: the host's flash on both sides (fi) or as it came -
		                                                  each player's own differed; none written) */
		if (fc && fc[0] && fc[0] != '0') vt_flash_file = NULL;
		{ extern unsigned vt_cart_crc; unsigned c = ~0u; for (size_t k = 0; k < vt_cart_len; k++) { c ^= cart[k]; for (int b = 0; b < 8; b++) c = c & 1 ? (c >> 1) ^ 0xEDB88320u : c >> 1; } vt_cart_crc = ~c; }
		if (vt_flash_file) { extern void vt_flash_id (const char *, int); vt_flash_id (sav, 0); }
		FILE *fs = fi && fi[0] ? fopen (fi, "rb") : vt_flash_file ? fopen (sav, "rb") : NULL;
		if (fs) { unsigned char *tmp = malloc (524288); size_t m = tmp ? fread (tmp, 1, 524288, fs) : 0; fclose (fs);   /* (on the heap: not in a save) */
		          if (m == vt_cart_len) memcpy (cart, tmp, m);
		          free (tmp); }
	}
	{ extern int vt_cart_mirror; vt_cart_mirror = !memcmp (cart, cart + 32768, 32768); }
	{ extern int vt_speech_sep; vt_speech_sep = getenv ("VT_SPEECHOUT") != NULL; }
	{ /* VT_VECVOICE = the SP0256-AL2 ROM file: a speech accessory on controller port 2 - the VecVoice (SP0256),
	   * or with VT_SPEECHDEV=vecvox the VecVox (SpeakJet, spoken with the SP0256) */
	  const char *dev = getenv ("VT_SPEECHDEV"), *z = getenv ("VT_VECVOICE");
	  extern int sp_load (const char *); extern void sp_start (const char *);
	  if (z && *z) { int e = sp_load (z);              /* (the ROM loaded whenever it is there: a module can be plugged
	                                                    in while the game runs - VT_SPEECHDEV says one is in now) */
	                      if (!e && dev && *dev) sp_start (dev);
	                      else if (e) fprintf (stderr, "VecVoice: %s\n", e == -1 ? "no SP0256-AL2 ROM file" : "the file is not the SP0256-AL2 ROM"); } }   /* (loaded, no
	                                                    module plugged in: nothing to say - it said the ROM was wrong) */
	if (getenv ("VT_BANKLOG")) verbose_bank = 1;
	if (getenv ("VT_BEAMTRACE")) { bcur = malloc (sizeof (beam_t) * MAXB); blast = malloc (sizeof (beam_t) * MAXB); vt_beam_hook = beam_take; }
	{ extern long vt_text_shift; extern double vt_text_shift_w; if (getenv ("VT_TEXTSHIFT")) vt_text_shift = atol (getenv ("VT_TEXTSHIFT")); if (getenv ("VT_TEXTSHIFTW")) vt_text_shift_w = atof (getenv ("VT_TEXTSHIFTW")); }
	if (getenv ("VT_COMMON")) common_base = (unsigned) strtol (getenv ("VT_COMMON"), 0, 16);
	e8910_init_headless ();
	vecx_reset ();
	alg_jch0 = alg_jch1 = 128;
	if (!strcmp (argv[3], "--live")) {
		/* stdout carries the binary frame stream; anything printed goes to stderr */
		int fd = dup (1); dup2 (2, 1);
#ifdef _WIN32
		_setmode (fd, _O_BINARY); _setmode (_fileno (stdin), _O_BINARY);
#endif
		stdout_bin = fdopen (fd, "wb");
		return live_main (argc > 4 ? argv[4] : "session.rec", argc > 5 ? argv[5] : NULL);
	}
	if (!strcmp (argv[3], "--replay")) {
		if (argc < 7) { fprintf (stderr, "usage: vtest bios cart --replay REC SYM OUT.csv\n"); return 2; }
		return replay_main (argv[4], argv[5], argv[6]);
	}
	FILE *s = fopen (argv[3], "r"); if (!s) { perror (argv[3]); return 2; }
	char line[512]; int fail = 0;
	while (fgets (line, sizeof line, s)) {
		char cmd[64], a1[256] = "", a2[256] = "";
		char *h = strchr (line, '#'); if (h) *h = 0;
		if (sscanf (line, "%63s %255s %255s", cmd, a1, a2) < 1) continue;
		char path[600];
		if (!strcmp (cmd, "run")) { long k = atol (a1);
			for (long i = 0; i < k; i++) {                   /* (the lightgun - "analog 31 / 32 / 33" - steers the stick each frame, as live.c) */
				extern void vt_gun_frame (unsigned char *m); unsigned char gm[7] = { (unsigned char) sc_jx, (unsigned char) sc_jy, 0, 0, 0, 0, 0 };
				vt_gun_frame (gm); alg_jch0 = gm[0]; alg_jch1 = gm[1];
				run_frame (); } }
		else if (!strcmp (cmd, "cycles")) { long k = atol (a1); while (k > 0) { emu_chunk (k > 1000 ? 1000 : k); k -= 1000; } }
		else if (!strcmp (cmd, "joy")) { int x = atoi (a1), y = atoi (a2); alg_jch0 = (unsigned) (x + 128); alg_jch1 = (unsigned) (y + 128); sc_jx = (int) alg_jch0; sc_jy = (int) alg_jch1; }
		else if (!strcmp (cmd, "btn")) { int m = (int) strtol (a1, 0, 0); snd_regs[14] = 0xff & ~m; }
		else if (!strcmp (cmd, "shot")) { snprintf (path, sizeof path, "%s/%s", outdir, a1); render_shot (path); }
		else if (!strcmp (cmd, "analog")) { extern void vt_set_analog (int id, double v); vt_set_analog (atoi (a1), atof (a2)); }   /* analog ID V: a live setting, as --live sends it */
		else if (!strcmp (cmd, "reset")) { extern void vecx_reset_button (void); vecx_reset_button (); }   /* the RESET button (RAM kept), as --live flags bit 2 */
		else if (!strcmp (cmd, "poke")) {       /* poke ADDR VALUE (hex): set a RAM byte */
			e6809_write8 ((unsigned) strtol (a1, 0, 16), (unsigned char) strtol (a2, 0, 16));
		}
		else if (!strcmp (cmd, "dumpbeam")) {   /* the last frame's lit cycles (VT_BEAMTRACE=1): x y lev z t, binary */
			snprintf (path, sizeof path, "%s/%s", outdir, a1);
			FILE *bf = fopen (path, "wb");
			if (bf) { if (nblast) fwrite (blast, sizeof (beam_t), nblast, bf); fclose (bf); }
		}
		else if (!strcmp (cmd, "dumpvec")) {    /* the last frame's vectors as text: x0 y0 x1 y1 c */
			snprintf (path, sizeof path, "%s/%s", outdir, a1);
			FILE *vf = fopen (path, "w");
			if (!vf) { perror (path); continue; }
			{ extern int vt_imager;                 /* (with the 3D Imager: each line's colour as an 8th column) */
			  for (int i = 0; i < nlast; i++) {
				fprintf (vf, "%ld %ld %ld %ld %d %u %u", last[i].x0, last[i].y0, last[i].x1, last[i].y1, last[i].c, last[i].cyc, last[i].t0);
				if (vt_imager) fprintf (vf, " %d", last[i].rgb);
				fprintf (vf, "\n");
			  } }
			fclose (vf);
		}
		else if (!strcmp (cmd, "slope")) {      /* mean tilt of the horizontal vectors (zero-ref drift) */
			double sum = 0, wsum = 0;
			for (int i = 0; i < nlast; i++) {
				double dx = last[i].x1 - last[i].x0, dy = last[i].y1 - last[i].y0;
				if (fabs (dx) > 3 * fabs (dy) && fabs (dx) > 200) { sum += dy; wsum += fabs (dx) * (dx > 0 ? 1 : -1); }
			}
			printf ("slope %.5f (%d vectors)\n", wsum ? sum / wsum : 0.0, nlast);
		}
		else if (!strcmp (cmd, "shothr")) { snprintf (path, sizeof path, "%s/%s", outdir, a1); render_shot_hr (path, a2[0] ? atof (a2) : 3); }
		else if (!strcmp (cmd, "wav")) { snprintf (path, sizeof path, "%s/%s", outdir, a1); wavf = fopen (path, "wb"); wav_bytes = 0; wav_hdr (wavf, 0); }
		else if (!strcmp (cmd, "wavend")) { if (wavf) { wav_hdr (wavf, wav_bytes); fclose (wavf); wavf = 0; } }
		else if (!strcmp (cmd, "peek")) { unsigned a = (unsigned) strtol (a1, 0, 16); int k = a2[0] ? atoi (a2) : 1; printf ("peek %04X:", a); for (int i = 0; i < k; i++) printf (" %02X", e6809_read8 (a + i)); printf ("\n"); }
		else if (!strcmp (cmd, "stats")) stats ();
		else if (!strcmp (cmd, "sigrun")) {      /* sigrun N: run N frames; per frame the online state checksum and the vectors, folded into one hash (exactness tests) */
			extern int vt_uvm2, vt_pitrex; extern uint32_t uvm2_sig (void), pitrex_sig (void); long k = atol (a1); uint64_t h = 1469598103934665603ull;
			for (long i = 0; i < k; i++) { run_frame (); uint32_t s = ram_sum () ^ (uint32_t) total_cycles * 2654435761u; if (vt_uvm2) s ^= uvm2_sig (); else if (vt_pitrex) s ^= pitrex_sig ();
			  h = (h ^ s) * 1099511628211ull; h = (h ^ (uint64_t) nlast) * 1099511628211ull;
			  for (int j = 0; j < nlast; j++) {          /* (the coordinates as 32-bit words: the same on every system, whatever the size of a long) */
				h = (h ^ ((uint64_t) (uint32_t) last[j].x0 << 32 | (uint32_t) last[j].y0)) * 1099511628211ull;
				h = (h ^ ((uint64_t) (uint32_t) last[j].x1 << 32 | (uint32_t) last[j].y1)) * 1099511628211ull;
				h = (h ^ (last[j].c | (uint64_t) last[j].cyc << 8 | (uint64_t) last[j].t0 << 32)) * 1099511628211ull; } }
			printf ("sigrun %ld frames: %016llx cycles=%llu\n", k, (unsigned long long) h, (unsigned long long) total_cycles); fflush (stdout);
		}
		else if (!strcmp (cmd, "hitch")) {       /* hitch N: run N frames, each one's wall time against its own length (tests: stalls) */
			long k = atol (a1); double worst = 0, sum = 0; long late = 0, late2 = 0; double *r = malloc (100000 * sizeof (double)); long nr = 0;   /* (on the heap: not in a save) */
			long fb0 = frame_budget; frame_budget = 30000;  /* (the frames as --live makes them for a UVMC2 / PiTrex: 50 a second) */
			for (long i = 0; i < k; i++) {
				unsigned long long c0 = total_cycles; double t0 = vt_wall ();
				run_frame ();
				double dt = vt_wall () - t0, et = (double) (total_cycles - c0) / 1500000.0;
				double q = et > 0 ? dt / et : 0; sum += dt; if (q > worst) worst = q; if (q > 1.0) late++; if (q > 2.0) late2++; if (nr < 100000) r[nr++] = q;
			}
			frame_budget = fb0;
			for (long i = 1; i < nr; i++) { double x = r[i]; long j = i - 1; while (j >= 0 && r[j] > x) { r[j + 1] = r[j]; j--; } r[j + 1] = x; }
			printf ("hitch %ld frames: wall %.3f s, frame time / its length: median %.3f p99 %.3f max %.3f, over 1x %ld, over 2x %ld\n", k, sum,
			        nr ? r[nr / 2] : 0, nr ? r[(nr * 99) / 100] : 0, worst, late, late2); fflush (stdout); free (r);
		}
		else if (!strcmp (cmd, "memsig")) {      /* memsig: the cartridge computer's whole RAM in one hash (the RP2350's SRAM + PSRAM, the Pi's RAM) */
			extern int vt_uvm2, vt_pitrex; extern uint64_t uvm2_memsig (void), pitrex_memsig (void);
			printf ("memsig %016llx\n", (unsigned long long) (vt_uvm2 ? uvm2_memsig () : vt_pitrex ? pitrex_memsig () : 0)); fflush (stdout);
		}
		else if (!strcmp (cmd, "tsc")) { extern unsigned long long px_tsc_arm; static unsigned long long l0, a0; unsigned long long n = VT_TSC ();
			printf ("tsc: all %.3f G arm %.3f G\n", (n - l0) / 1e9, (px_tsc_arm - a0) / 1e9); l0 = n; a0 = px_tsc_arm; }
		else if (!strcmp (cmd, "pxram")) { extern void pitrex_ramdump (const char *); snprintf (path, sizeof path, "%s/%s", outdir, a1); pitrex_ramdump (path); }
		else if (!strcmp (cmd, "jitmap")) { extern void arm11_jit_map (const char *); snprintf (path, sizeof path, "%s/%s", outdir, a1); arm11_jit_map (path); }
		else if (!strcmp (cmd, "pxprof")) { extern void pitrex_prof_dump (const char *); snprintf (path, sizeof path, "%s/%s", outdir, a1); pitrex_prof_dump (path); }
		else if (!strcmp (cmd, "pen")) {         /* pen X Y TOUCH: the light pen (VT_LIGHTPEN) at X, Y (the lines' units), touching or not */
			extern void vt_set_analog (int id, double v);
			char a3[64] = "1"; sscanf (line, "%*s %*s %*s %63s", a3);
			vt_set_analog (24, atof (a1)); vt_set_analog (25, atof (a2)); vt_set_analog (26, atof (a3));
		}
		else if (!strcmp (cmd, "usbkey")) {      /* usbkey MODS KEY (hex HID usages; 0 0: all keys up): a USB keyboard report */
			extern void vt_usb_report (int id, const unsigned char *b);
			unsigned char r[4] = { (unsigned char) strtol (a1, 0, 16), (unsigned char) strtol (a2, 0, 16), 0, 0 };
			vt_usb_report (0x80, r);
		}
		else if (!strcmp (cmd, "usbmouse")) {    /* usbmouse BUTTONS DX [DY]: a USB mouse report */
			extern void vt_usb_report (int id, const unsigned char *b);
			char a3[64] = "0"; sscanf (line, "%*s %*s %*s %63s", a3);
			unsigned char r[4] = { (unsigned char) atoi (a1), (unsigned char) (signed char) atoi (a2), (unsigned char) (signed char) atoi (a3), 0 };
			vt_usb_report (0x81, r);
		}
		else if (!strcmp (cmd, "bot")) { char a3[64] = ""; sscanf (line, "%*s %*s %*s %63s", a3); bot_run (a1, atol (a2), a3[0] ? atoi (a3) : 2); }
		else if (!strcmp (cmd, "regs")) printf ("PC=%04X X=%04X Y=%04X U=%04X S=%04X bank=%d\n", e6809_get_pc () & 0xFFFF, e6809_get_x (), e6809_get_y (), e6809_get_u (), e6809_get_s (), vt_cur_bank ());
		else if (!strcmp (cmd, "recstart")) {   /* must be the first command: replays start at reset */
			recf = fopen (a1, "wb"); uint32_t sum = cart_sum ();
			fwrite (REC_MAGIC, 1, 6, recf); fwrite (&sum, 4, 1, recf);
		}
		else if (!strcmp (cmd, "recplay")) {    /* recplay REC [N]: play N more frames of a --live recording (0 = the rest; the
		                                           same file again continues where it stopped), reporting frames with a lit
		                                           vector over 16000 units long or lit 300+ cycles (a runaway beam) */
			static FILE *rf; static char rname[600]; static long f; char mag[6]; uint32_t sum; unsigned char m[8]; long nmax = a2[0] ? atol (a2) : 0, n = 0;
			frame_budget = getenv ("VT_FRAMEMAX") ? atol (getenv ("VT_FRAMEMAX")) : 33000;   /* (as in --live: the frames end where they did) */
			if (!rf || strcmp (rname, a1)) {
				if (rf) fclose (rf);
				rf = fopen (a1, "rb"); f = 0; snprintf (rname, sizeof rname, "%s", a1);
				if (rf && (fread (mag, 1, 6, rf) != 6 || fread (&sum, 4, 1, rf) != 1)) { fclose (rf); rf = 0; }
			}
			if (!rf) printf ("recplay: cannot read %s\n", a1);
			else {
				while ((!nmax || n < nmax) && fread (m, 1, 4, rf) == 4) {
					if ((m[3] & 0x40) && fread (m + 4, 1, 3, rf) != 3) break;
					apply_input (m); run_frame (); f++; n++; if (getenv ("VT_RECTRACE")) { extern unsigned long long vt_frame_t0; unsigned long xs = 0; for (int i = 0; i < nlast; i++) xs += (unsigned) last[i].x0; printf ("F %ld %d %u %lu\n", f, nlast, (unsigned) vt_frame_t0, xs); }
					int chain = 0;
					for (int i = 0; i < nlast; i++) {
						double dx = (double) last[i].x1 - last[i].x0, dy = (double) last[i].y1 - last[i].y0, d = sqrt (dx * dx + dy * dy);
						if ((last[i].c & 127) && d >= 10 && d <= 40) chain++;
					}
					if (chain > 150) printf ("frame %ld: dot chain, %d short lit moves\n", f, chain);
					for (int i = 0; i < nlast; i++) {
						double dx = (double) last[i].x1 - last[i].x0, dy = (double) last[i].y1 - last[i].y0, d = sqrt (dx * dx + dy * dy);
						if ((d > 16000 || last[i].cyc > 8 * 300) && (last[i].c & 127)) { printf ("frame %ld: line %d of %d, length %.0f, (%ld,%ld)-(%ld,%ld) bright %d cyc %u t0 %u\n", f, i, nlast, d, last[i].x0, last[i].y0, last[i].x1, last[i].y1, last[i].c, last[i].cyc / 8, last[i].t0); break; }
					}
				}
				printf ("recplay: frame %ld\n", f);
			}
		}
		else if (!strcmp (cmd, "chains")) {     /* chains N: run N frames (input as set), counting frames with a dot chain: over
		                                           150 lit moves of 10-40 units (a beam walking across the screen) */
			long nf = atol (a1), hits = 0, first = -1;
			frame_budget = 33000;
			for (long f = 0; f < nf; f++) {
				run_frame ();
				int k = 0;
				for (int i = 0; i < nlast; i++) {
					double dx = (double) last[i].x1 - last[i].x0, dy = (double) last[i].y1 - last[i].y0, d = sqrt (dx * dx + dy * dy);
					if ((last[i].c & 127) && d >= 10 && d <= 40) k++;
				}
				if (k > 150) { hits++; if (first < 0) first = f; }
			}
			printf ("chains: %ld of %ld frames (first at %ld)\n", hits, nf, first);
		}
		else if (!strcmp (cmd, "profon")) { memset (prof, 0, sizeof prof); prof_on = 1; }
		else if (!strcmp (cmd, "profdump")) { snprintf (path, sizeof path, "%s/%s", outdir, a1); FILE *pf = fopen (path, "wb"); fwrite (prof, 1, sizeof prof, pf); fclose (pf); prof_on = 0; }
		else if (!strcmp (cmd, "resetstats")) { busy_sum = 0; busy_max = 0; frames_over = 0; frames = 1; }
		else if (!strcmp (cmd, "expectbank")) {
			int b = e6809_read8 (0xD002) & 0x40 ? (e6809_read8 (0xD000) >> 6) & 1 : 1;
			b = (e6809_read8 (0xD000) >> 6) & 1; /* port B read returns pin level */
			printf ("bank=%d expected=%s %s\n", b, a1, b == atoi (a1) ? "OK" : "FAIL");
			if (b != atoi (a1)) fail = 1;
		}
		else printf ("unknown command %s\n", cmd);
		if (crashed) fail = 1;
	}
	if (wavf) { wav_hdr (wavf, wav_bytes); fclose (wavf); }
	if (recf) fclose (recf);
	stats ();
	return fail;
}
