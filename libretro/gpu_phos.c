/* gpu_phos.c - Vectrex_EMU's libretro core: the tube's light on the GPU (included by libretro_vx.c after gpu_gl.c).
 * The CPU still builds the pieces (build_lines: where each lies, its spot, its light); here they are drawn as capsules
 * into a float image (the fresh light), the phosphor's two afterglow parts updated per pixel, the glow (the CPU's
 * glow_blur: the 1 3 3 1 step down, a Gaussian across and down) and the screen's values (pixel_out: the brightness, the
 * white balance, the overlay, the knee) made - the CPU's model, pixel for pixel. The picture then goes through
 * gpu_present (the glass, the case) as before. Not for the 3D Imager's two pictures side by side (stereo).
 * Copyright (c) 2026 Hugo Bokhorst. Part of Vectrex_EMU; see LICENSE.md. */
#include <stddef.h>

GLFN(void, glGenBuffers, (GLsizei, GLuint *)); GLFN(void, glBindBuffer, (GLenum, GLuint));
GLFN(void, glBufferData, (GLenum, ptrdiff_t, const void *, GLenum));
GLFN(void, glVertexAttribPointer, (GLuint, GLint, GLenum, GLboolean, GLsizei, const void *));
GLFN(void, glEnableVertexAttribArray, (GLuint)); GLFN(void, glVertexAttribDivisor, (GLuint, GLuint));
GLFN(void, glDrawArraysInstanced, (GLenum, GLint, GLsizei, GLsizei));
GLFN(void, glGenFramebuffers, (GLsizei, GLuint *)); GLFN(void, glFramebufferTexture2D, (GLenum, GLenum, GLenum, GLuint, GLint));
GLFN(GLenum, glCheckFramebufferStatus, (GLenum)); GLFN(void, glDrawBuffers, (GLsizei, const GLenum *));
GLFN(void, glEnable, (GLenum)); GLFN(void, glBlendFunc, (GLenum, GLenum)); GLFN(void, glClearColor, (GLfloat, GLfloat, GLfloat, GLfloat));
GLFN(void, glClear, (GLbitfield)); GLFN(void, glUniform1fv, (GLint, GLsizei, const GLfloat *)); GLFN(void, glUniform2fv, (GLint, GLsizei, const GLfloat *)); GLFN(void, glUniform4fv, (GLint, GLsizei, const GLfloat *));
GLFN(void, glFinish, (void)); GLFN(void, glDeleteFramebuffers, (GLsizei, const GLuint *)); GLFN(void, glReadPixels, (GLint, GLint, GLsizei, GLsizei, GLenum, GLenum, void *));
#define GL_ARRAY_BUFFER 0x8892
#define GL_STREAM_DRAW 0x88E0
#define GL_RGBA16F 0x881A
#define GL_COLOR_ATTACHMENT0 0x8CE0
#define GL_FRAMEBUFFER_COMPLETE 0x8CD5
#define GL_COLOR_BUFFER_BIT 0x4000
#define GL_ONE 1
#define GL_NEAREST 0x2600

static uint32_t *br_img; static int br_shown, br_gen; static GLuint ph_ui, ph_uit; static int ph_uigen = -1, ph_uiw, ph_uih;   /* (browser.c) */
static GLuint ph_updf, ph_compf; static int ph_fltry;   /* (the afterglow's display with the faint lift: vx_trail_faint) */
static GLuint ph_cap, ph_upd, ph_comp, ph_down, ph_down2, ph_blurl, ph_blur, ph_out, ph_vbo, ph_vao, ph_fbo;
static GLuint ph_F[2], ph_G1[2], ph_G2[2];   /* (ph_P: gpu_gl.c) */
/* Smooth motion's afterglow (2026-11-22): the in-between pictures move a line 2.4 places a game frame at 120 Hz, and every place
 * it left started an afterglow - 2.4 trail lines where a Vectrex has one (the owner's iPhone, the Test Cart). So the afterglow
 * starts only where the game itself drew: once a game frame its real lines are drawn into ph_E (pieces npl .. npl + ph_ex_n,
 * built after the picture's), and that - not the last picture - is what the afterglow starts from; the other refreshes none
 * (ph_ex_mode: Smooth motion is drawing in-betweens; set by libretro_vx.c each refresh, taken here) */
static int ph_ex_mode, ph_ex_n, ph_rlm; static GLuint ph_E;
static int ph_model (void) { static int rm = -2; if (rm == -2) { const char *z = getenv ("VX_RELIT"); rm = z ? atoi (z) : 1; } return rm; }   /* (the afterglow fitted to the owner's photos, 2026-11-27; VX_RELIT=0: the model before - a test) */
static int ph_hd, ph_hw, ph_hh;   /* (the glass's glow's image: 1 / ph_hd of the light's - ph_halo_div) */
/* (the empty border round a piece's square, and how far its light is drawn: on a Raspberry Pi's GPU no border and 3 sigma + 0.5 px (the
 *  glass's glow: 3 sigma - 0 from there on beside a line) for 1 px and 3.5 sigma + 1 px - on a small screen, the lines' sigma ~0.5 px, most
 *  of what was drawn was that border. VX_PREACH=k,px,border: tests) */
static float ph_rk = 3.5f, ph_rc = 1.0f, ph_mg = 1.0f, ph_hrc = 1.0f; static char ph_mgs[64] = "#define MG 1.0\n";
static GLuint ph_beam, ph_sat, ph_L, ph_H; static float *ph_hbuf; static size_t ph_hbufn;   /* (the beam on the phosphor: the light image, the glass's glow) */
static GLuint ph_beamc; static float *ph_cbuf; static size_t ph_cbufn; static int ph_chain = -1;   /* (the pieces as chains: PH_FS_CH) */
static int ph_pw, ph_ph, ph_fw, ph_fh; static float ph_ps_made = -1; static int ph_lh_made = -1, ph_hdr_made = -1;
float vx_hdr_ee = 1.4f, vx_hdr_eq = 0.31f, vx_hdr_ec = 6.0f, vx_hdr_vs = 0.25f, vx_hdr_vss = 0.15f, vx_hdr_dk = 0.1f, vx_hdr_dx = 2.5f, vx_hdr_lt = 0.3f, vx_hdr_sn = 6.0f, vx_hdr_gb = 1.3f, vx_hdr_hb = 2.75f, vx_hdr_hw = 1.0f, vx_hdr_dw = 1.6f;   /* (the apps: the dots' spot 1.6x wide, their halo x2.75 - the owner: x14 too much, as build 134 + 10 %) */   /* (SDR Vectrex: the dots' glow x2.5, their spot x1.6 wide (the photo: 1.2-1.6x the line's width at white) - at white as the lines, their glare tells them) */   /* (SDR: the lines 0.64 of white, the fat ones clipping at white - the owner, 2026-11-21: the grid too dim at 0.08) */   /* (dx: the dots above the lines, HDR; lt: the lines up to this share of the peak - the rest
                                                  the dots' room: 3.6x a line at every intensity, the owner: the dots not bright enough next to the lines) */   /* (vss: the Vectrex look on an SDR screen -
                                                  the lines lower, the slow ones and the dots up to white) */       /* (HDR, the Vectrex look: a line this slow (cycles a game px: Test Cartridge Rev. 4's grid) as
                                                  before, slower ones brighter by the time the beam spends - its bars 5.8x, the photo 6.8x with
                                                  the edge under them; the lines' scale) */
int vx_gprof = 0;                              /* (the apps' GPU diagnostic: each stage's time, the log) */
int vx_app_dots = 0;                           /* (the own apps: on SDR the dots' glare in Bright too - their spot wider, its glow up) */
float vx_trail_mul = 1.0f;                     /* (the own apps: the trail for the look and the screen's brightness - the owner's
                                                  iPhone and Nova next to a real Vectrex, 2026-11-21) */
float vx_hdr_lift = 0.0f;                      /* (HDR, the own iOS app: 0 the rests above white only (before 2026-11-20), 1 the whole picture
                                                  lifted towards the peak, 2 the measured Vectrex - dots with the slow beam round them, the
                                                  brightest lines a little above white; below the knee as SDR) */
int vx_phone_trail = 0;                        /* (the own phone / tablet apps set it: the afterglow there. The owner matched his iPhone and iPad to the
                                                   PC's Vectrex look by eye, 2026-11-22: the measured afterglow with its bright start 1.5 x as long and
                                                   its faint end twice as long at 0.75 of its level - a phone shows 120 pictures a second, each ghost along
                                                   its whole fade, where the PC shows it fresh. Back on 2026-11-26 (the owner: the iPhone's afterglow too
                                                   dim without it) - the full lift in every look (2026-11-27, the owner: x0.8 / x0.7 in Medium / Bright not enough). The PC and
                                                   RetroArch: the measured one, vecrender.py PHOS_A) */
#define PHOS_LIFT (vx_phone_trail ? 1.0f : 0.0f)
float vx_trail_faint = 1.0f;                   /* (the faint afterglow x this, the bright one as it is - the iOS test build's Faint afterglow
                                                   lift (libretro_vx.c; 1: off - the shaders as before, ph_updf / ph_compf only above it) */
#define TRAIL_FAINT_G0 0.0025f                  /* (its knee, as a share of the afterglow's brightest (acap): Test Cart page 1 on the iOS
                                                   picture (Bright, HDR 2.45) - the trails' brightest ghosts (rows 2 and 3) change < 10 %
                                                   at 4x, the faintest light most. VX_FAINTG0=share: a test) */
#define PHOS_A1 0.1404f
#define AG_WIDE 0.3f                            /* (the afterglow's spot this much wider than the lit one, sigma in units - PH_FS_UPD rlm) */
#define PHOS_T1 (0.0454f * (1.0f + 0.5f * PHOS_LIFT))
#define PHOS_A2 (0.0582f * (1.0f - 0.25f * PHOS_LIFT))
#define PHOS_T2 (0.350f * (1.0f + 1.0f * PHOS_LIFT))
float vx_bright = 0.0f;                        /* (the look: 0 Vectrex - the measured picture; 0.5 Medium - halfway, look_gain / look_width;
                                                   1 Bright, for a small screen whose thin lines
                                                   give little light (the owner, 2026-11-22): the tube's light lifted and the beam 1.3 x wider
                                                   (libretro_vx.c). An ordinary screen: its values x BL_GAIN before the roll-off - the faint lines
                                                   come up, the top is pressed into white. An HDR screen: the ordinary screen's whole picture,
                                                   roll-off and all, x the screen's top - the same range, higher up (tone: bgh). The room's light
                                                   stays as it is) */
#define BL_GAIN 1.5f
/* (the vectors' colour by their own profile - a white core, a blue glow 2 x its light, extra wide - the default everywhere since
 *  2026-11-26: the owner's choice from the test cartridge on his tube; the brightest lines and dots neutral white, ~1.9 x the old
 *  12000 K colour's light in the Full Grid. vecrender.py TINT_GLOW) */
static const int vx_tint_mode = 4; static const float vx_tint_k = 12.0f;   /* (PH_FS_SAT: the mode, the profile's choice - fixed: the vector
                                                   colour options gone, the owner 2026-11-26; the other choices only by the test switch VX_TINTMODE) */
#define BT_GLOW_R 0.62f                            /* (the glow's tint against the core's - the owner's choice from the previews, 2026-11-22; vecrender.py BT_GLOW) */
#define BT_GLOW_G 0.80f
#define BT_HALO_A 3.0f                             /* (the glass's glow beside a line: 0 the Gaussian; else its level at the line and its power - PH_FS_BEAM hsh) */
#define BT_HALO_N 3.0f
float vx_hdr_peak = 1.0f;                       /* (HDR: the brightest lights top, x the screens white - the own iOS app sets it
                                                from the screens headroom; 1: SDR, as everywhere else) */
/* (the look's lift of the tube's light as a screen value, and its beam's width: Vectrex 1, Bright BL_GAIN (an HDR screen: its top)
 *  and BL_WIDTH, Medium (vx_bright 0.5) their geometric mean - halfway by eye: 1.22 x the light, 1.14 x the width on an ordinary
 *  screen. vecrender.py bgain / bwidth) */
static double look_gain (void) { const double g = vx_hdr_peak > 1.0f ? vx_hdr_peak : BL_GAIN; return vx_bright >= 1.0f ? g : vx_bright > 0.0f ? pow (g, vx_bright) : 1.0; }
static double look_width (void) { return vx_bright >= 1.0f ? BL_WIDTH : vx_bright > 0.0f ? pow (BL_WIDTH, vx_bright) : 1.0; }
static int ph_w, ph_h, ph_i, ph_ovgen = -1, ph_made;
static float *ph_buf; static size_t ph_bufn;

static const char *PH_VS_CAP =                  /* (a piece: its box, in picture px - y down, as the CPU's rows) */
	"layout(location = 0) in vec4 ab; layout(location = 1) in vec4 box; layout(location = 2) in vec4 c0;\n"
	"layout(location = 3) in vec4 c1; layout(location = 4) in vec4 rc; layout(location = 5) in vec4 kx;\n"
	"uniform vec2 sz;\n"
	"flat out vec4 vab, vc0, vc1, vrc; flat out float vk, vx, va, vz;\n"
	"void main() { int k = gl_VertexID; vec2 q = vec2((k == 1 || k == 2 || k == 4) ? 1.0 : 0.0, (k == 2 || k == 4 || k == 5) ? 1.0 : 0.0);\n"
	"  vec2 lo = min(box.xy, box.zw) - vec2(rc.x + MG), hi = max(box.xy, box.zw) + vec2(rc.x + MG);\n"
	"  vec2 p = mix(lo, hi, q); vab = ab; vc0 = c0; vc1 = c1; vrc = rc; vk = kx.x; vx = kx.y; va = kx.z; vz = kx.w;\n"
	"  gl_Position = vec4(p / sz * 2.0 - 1.0, 0.0, 1.0); }\n";
static const char *PH_FS_CAP =                  /* (splat_band: the spot's Gaussian round the segment, the joints' cuts) */
	"flat in vec4 vab, vc0, vc1, vrc; flat in float vk, vx, va; out vec4 fragc;\n"
	"void main() { vec2 p = gl_FragCoord.xy, a = vab.xy, d = vab.zw - vab.xy;\n"
	"  float L2 = dot(d, d), t = L2 > 0.0 ? clamp(dot(p - a, d) / L2, 0.0, 1.0) : 0.0;\n"
	"  vec2 e = p - (a + d * t); float d2 = dot(e, e);\n"
	"  if (d2 >= vrc.x * vrc.x) discard;\n"
	"  if (vc0.w > 0.5 && dot(p, vc0.xy) < vc0.z) discard;\n"
	"  if (vc1.w > 0.5 && dot(p, vc1.xy) > vc1.z) discard;\n"
	"  float sh = exp(-d2 * vk); fragc = vec4(vrc.yzw * sh, sh * vx); }\n";
/* The beam on the phosphor (vecrender.py CAPSULE_SHADER, beam): a piece's light spread by the spot - flatter on top and steeper at
 * the sides than a Gaussian, exp(-(d / a)^2.6) (the owner's photo of Vectorblade's logo), along the piece the Gaussian's
 * integral: pieces of one line add up to an even line, ends are soft. The glass's glow (halo 1): a line's a plain Gaussian,
 * a spot's fading out from the spot. vrc.yzw: the peak of the piece's light as a spot's (light / (2 pi sigma^2)), vk: sigma, px */
/* (2026-12-27, the vectors' colour where lines meet - the owner on his 32" screen: blue where a faint line crosses a bright one or two run
 *  close by. PH_FS_SAT judged a pixel's place in its line by the brightest light within 4 px - another line's, there: the faint line's core
 *  was "far down a profile". Now each piece brings its own line's peak along (ph_own: o[23], its light / that peak), and the light image
 *  carries the sum of every piece's place in its own line - 1 on a line's crest, and between two close lines their halves together. A
 *  picture in grey only (own 1): red the light, green that sum. The 3D Imager's colours need the three channels: judged as before.
 *  A thin line's crest between two pixels' middles: against the nearest pixel's light (PL_NEAR), as its brightest pixel was before.
 *  A spot counts a little narrower than its light, its profile ^ SPK: raster text is rows of spots that touch - their halves together
 *  made it all white, without the blue edge it had) */
#define PL_NEAR "const float SPK = 1.5;\n" "float near2(float w2, float sg) { float x = w2 / (1.8387 * sg * sg); return 1.0 - x * (0.5165 + 0.3185 * x); }\n" \
	"float near1(vec2 t, float v, float sg) { if (sg > 1.6) return 1.0; float m = max(abs(t.x), abs(t.y)), w = v - m * floor(v / m + 0.5); return near2(w * w, sg); }\n" \
	"float near0(vec2 a, float sg) { if (sg > 1.6) return 1.0; vec2 e = a - floor(a) - 0.5; return max(near2(dot(e, e), sg), 0.3); }\n"   /* (exp(-(w / a)^2.6) within 0.012, w <= half a pixel, sigma >= 0.5) */
static const char *PH_FS_BEAM =
	"flat in vec4 vab, vc0, vc1, vrc; flat in float vk, vx, va, vz; out vec4 fragc; uniform int halo, own; uniform vec2 hsh;\n" PL_NEAR   /* (hsh: the glass's glow beside a line - x > 0: x (1 - v / 3 sigma)^y, brighter
	                                              at the line and down to black at the same reach as the Gaussian's; 0: the Gaussian) */
	"float Phi(float x) { float z = abs(x) * 0.70710678, t = 1.0 / (1.0 + 0.3275911 * z);\n"
	"  float e = 1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * exp(-z * z);\n"
	"  return 0.5 + 0.5 * (x < 0.0 ? -e : e); }\n"
	"void main() { vec2 p = gl_FragCoord.xy, a = vab.xy, ba = vab.zw - vab.xy, q = p - a; float L = length(ba), sg = vk, g, nr = 1.0;\n"
	"  if (L < 1e-3) { float r = length(q), x = pow(r / (1.356 * sg), 2.6); if (r >= vrc.x) discard; if (own != 0) nr = near0(a, sg) * exp((SPK - 1.0) * x);\n"
	"    g = halo != 0 ? 4.0 * exp(-r / (0.5 * sg)) : 1.177 * exp(-x); }\n"
	"  else { vec2 t = ba / L; float u = dot(q, t), v = abs(q.x * t.y - q.y * t.x);\n"
	"    if (v >= vrc.x || u <= -vrc.x || u >= L + vrc.x) discard; if (own != 0) nr = near1(t, v, sg);\n"
	"    g = 2.5066283 * sg / L * (Phi(u / sg) - Phi((u - L) / sg)) * (halo != 0 ? (hsh.x > 0.0 ? hsh.x * pow(max(1.0 - v / (3.0 * sg), 0.0), hsh.y) : exp(-0.5 * v * v / (sg * sg))) : 1.041 * exp(-pow(v / (1.356 * sg), 2.6))); }\n"
	"  vec3 c = vrc.yzw * g; fragc = own != 0 ? vec4(c.x, vz * g / nr, 0.0, c.x * va) : vec4(c, dot(c, vec3(1.0 / 3.0)) * va); }\n";   /* (alpha: the light x its age, s - PH_FS_SAT: the age) */
/* (2026-11-26: the same pieces drawn up to four in a row as one - a chain. A game that draws its shapes round (Vectrexians' formations,
 *  ~14000 pieces a picture against Last Human's ~1700) gives pieces a fraction of a pixel long, each with its own square of 2 R + 2
 *  px: every pixel near a line was drawn 15 - 20 times over, the glass's glow's ~5000 pieces 36 pictures of its image. A chain is
 *  one square round its pieces (ph_chains: only where that saves at least 40 %); each pixel works out each piece exactly as PH_FS_BEAM
 *  does - its own square and reach, the same formula - and adds them before the one blend. The same light (the sum in 32 bits, not
 *  16 bits a piece: a hair more exact), a third to a quarter of the pixels drawn. VX_CHAIN=0: piece by piece, as before.
 *  c0 - c2.xy: the chain's points (a piece from each to the next; unused ones the last), c2.z: its pieces, c2.w: sigma, c3: each
 *  piece's light, c4: each one's age, c5: R, the colour's channels (1 or 0)) */
static const char *PH_VS_CH =
	"layout(location = 0) in vec4 c0; layout(location = 1) in vec4 c1; layout(location = 2) in vec4 c2;\n"
	"layout(location = 3) in vec4 c3; layout(location = 4) in vec4 c4; layout(location = 5) in vec4 c5;\n"
	"uniform vec2 sz, rkc; uniform int own;\n"   /* (own: c5 the pieces' own peaks - z -, R rkc.x sigma + rkc.y) */
	"flat out vec4 v0, v1, v2, v3, v4, v5;\n"
	"void main() { float R = own != 0 ? rkc.x * c2.w + rkc.y : c5.x; int k = gl_VertexID; vec2 q = vec2((k == 1 || k == 2 || k == 4) ? 1.0 : 0.0, (k == 2 || k == 4 || k == 5) ? 1.0 : 0.0);\n"
	"  vec2 lo = min(min(min(c0.xy, c0.zw), min(c1.xy, c1.zw)), c2.xy) - vec2(R + MG), hi = max(max(max(c0.xy, c0.zw), max(c1.xy, c1.zw)), c2.xy) + vec2(R + MG);\n"
	"  vec2 p = mix(lo, hi, q); v0 = c0; v1 = c1; v2 = c2; v3 = c3; v4 = c4; v5 = c5;\n"
	"  gl_Position = vec4(p / sz * 2.0 - 1.0, 0.0, 1.0); }\n";
static const char *PH_FS_CH =
	"flat in vec4 v0, v1, v2, v3, v4, v5; out vec4 fragc; uniform int halo, own; uniform vec2 hsh, rkc;\n" PL_NEAR
	"float Phi(float x) { float z = abs(x) * 0.70710678, t = 1.0 / (1.0 + 0.3275911 * z);\n"
	"  float e = 1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * exp(-z * z);\n"
	"  return 0.5 + 0.5 * (x < 0.0 ? -e : e); }\n"
	"void main() { vec2 p = gl_FragCoord.xy; float sg = v2.w, R = own != 0 ? rkc.x * sg + rkc.y : v5.x; int n = int(v2.z); vec2 e2 = vec2(R + MG);\n"
	"  vec2 P[5] = vec2[5](v0.xy, v0.zw, v1.xy, v1.zw, v2.xy); float s = 0.0, sa = 0.0, so = 0.0; bool hit = false;\n"
	"  for (int i = 0; i < 4; i++) { if (i >= n) break;\n"
	"    vec2 a = P[i], b = P[i + 1];\n"
	"    if (any(lessThan(p, min(a, b) - e2)) || any(greaterThan(p, max(a, b) + e2))) continue;\n"   /* (outside the piece's own square: not drawn by it before either) */
	"    vec2 ba = b - a, q = p - a; float L = length(ba), g, nr = 1.0;\n"
	"    if (L < 1e-3) { float r = length(q), x = pow(r / (1.356 * sg), 2.6); if (r >= R) continue; if (own != 0) nr = near0(a, sg) * exp((SPK - 1.0) * x);\n"
	"      g = halo != 0 ? 4.0 * exp(-r / (0.5 * sg)) : 1.177 * exp(-x); }\n"
	"    else { vec2 t = ba / L; float u = dot(q, t), v = abs(q.x * t.y - q.y * t.x);\n"
	"      if (v >= R || u <= -R || u >= L + R) continue; if (own != 0) nr = near1(t, v, sg);\n"
	"      if (halo != 0 && hsh.x > 0.0 && v >= 3.0 * sg) continue;\n"   /* (the glass's glow beside a line: 0 from 3 sigma out - nothing to add) */
	"      g = 2.5066283 * sg / L * (Phi(u / sg) - Phi((u - L) / sg)) * (halo != 0 ? (hsh.x > 0.0 ? hsh.x * pow(max(1.0 - v / (3.0 * sg), 0.0), hsh.y) : exp(-0.5 * v * v / (sg * sg))) : 1.041 * exp(-pow(v / (1.356 * sg), 2.6))); }\n"
	"    float w = i == 0 ? v3.x : i == 1 ? v3.y : i == 2 ? v3.z : v3.w, ag = i == 0 ? v4.x : i == 1 ? v4.y : i == 2 ? v4.z : v4.w;\n"
	"    float c = w * g; s += c; sa += c * ag; if (own != 0) so += (i == 0 ? v5.x : i == 1 ? v5.y : i == 2 ? v5.z : v5.w) * g / nr; hit = true; }\n"
	"  if (!hit) discard;\n"
	"  fragc = own != 0 ? vec4(s, so, 0.0, sa) : vec4(v5.yzw * s, dot(v5.yzw, vec3(1.0 / 3.0)) * sa); }\n";
/* (the light as the screen's values - vecrender.py SAT_SHADER: (the exposure x the light)^(1 / 2.2) in the tube's own white; the
 *  glass's glow read from its smaller image) */
static const char *PH_FS_SAT =
	"uniform sampler2D lt, ht; uniform float k, gs, hk; uniform vec3 tint, tintg; uniform vec2 sz; uniform int tm, own; uniform float olift; uniform vec4 tq; uniform vec3 tdim, tcore, thalo; uniform vec2 thr; out vec4 fragc;\n"
	"void main() { vec3 h = max(txb(ht, gl_FragCoord.xy / sz).rgb, 0.0) * hk;\n"
	"  if (own != 0) { vec4 c = max(texelFetch(lt, ivec2(gl_FragCoord.xy), 0), 0.0); vec3 v = pow(k * (vec3(c.r) + h), vec3(1.0 / 2.2));\n"   /* (its own line's profile: PH_FS_BEAM) */
	"    fragc = vec4(v * mix(thalo, tcore, mix(olift, 1.0, smoothstep(thr.x, thr.y, c.g))), c.r > 0.0 ? c.a / c.r : 0.0); return; }\n"
	"  vec3 l = max(texelFetch(lt, ivec2(gl_FragCoord.xy), 0).rgb, 0.0) + h;\n"
	"  if (tm != 3 && l == vec3(0.0)) { fragc = vec4(0.0); return; }\n"   /* (no light here, nor the glass's glow: black, as below gives it - without its
	                                              ~20 reads round the pixel (2026-11-26). tm 3 shows its neighbours' light: not there) */
	"  vec4 lr = texelFetch(lt, ivec2(gl_FragCoord.xy), 0); float ll = dot(max(lr.rgb, 0.0), vec3(1.0 / 3.0)); float age = ll > 0.0 ? max(lr.a, 0.0) / ll : 0.0;\n"
	/* (2026-11-25, the owner: faint vectors were bluer than the tube's - the colour by the line's excitation, as the Photo Test's
	 *  RAWs show it: a faint line warmer and less blue, its skirt its core's colour; a bright line exactly as before. e: the
	 *  line's own light; tq.x the light of a bright line (a slow $7F line: the colour as before from there up), tq.w the
	 *  faintest measured ($40, fast: 0.058 of it) - tdim there. tm 2 (the one in use): the bright lines' skirts in the glow's
	 *  tint as before, fading as the line gets fainter; tm 1: the skirt always the core's colour; tm 3: e as grey (a test)) */
	"  if (tm == 4 && ll <= 0.0) { fragc = vec4(pow(k * l, vec3(1.0 / 2.2)) * thalo, 0.0); return; }\n"   /* (the glass's glow alone, most of a
	                                              picture: no line's own light here - r and rid below 0, the halo's colour, whatever the
	                                              reads round the pixel give; 2026-12-26, the Raspberry Pi 5) */
	"  if (tm != 0) { ivec2 ip = ivec2(gl_FragCoord.xy); float e = 0.0;\n"   /* (the line's own light: the most within +-4 px across - a skirt has its core's) */
	"    for (int i = -4; i <= 4; i += 2) { e = max(e, dot(texelFetch(lt, ip + ivec2(i, 0), 0).rgb, vec3(1.0 / 3.0))); e = max(e, dot(texelFetch(lt, ip + ivec2(0, i), 0).rgb, vec3(1.0 / 3.0))); }\n"
	"    if (tm == 3) { fragc = vec4(vec3(pow(clamp(e * tq.x, 0.0, 1.0), 1.0 / 2.2)), age); return; }\n"
	/* (tm 4 - the owner, 2026-11-25: the tube's vectors one colour at every brightness: the colour by the pixel's place in its
	 *  own line's profile (its light / the line's peak near by), not by its brightness - the core tcore, the thin rim where the
	 *  light falls off thalo; a faint line the same as a bright one, scaled down) */
	"    if (tm == 4) { float lc = dot(max(lr.rgb, 0.0), vec3(1.0 / 3.0)), r = lc / max(e, 1e-6); vec3 v = pow(k * l, vec3(1.0 / 2.2));\n"
	/* (a crest of its own line is its core: brighter than both its neighbours across it in some direction - a line beside a
	 *  brighter dot (a corner, a rest) is not its halo; the owner, 2026-11-25: the dots' round halo showed on the lines as blue) */
	"      float rid = 0.0; const ivec2 D[4] = ivec2[4](ivec2(2, 0), ivec2(0, 2), ivec2(2, 2), ivec2(2, -2));\n"
	"      float bv = -1.0;\n"   /* (judged across: in the direction its light falls off most - a dot's edge is no crest of it) */
	"      for (int j = 0; j < 4; j++) { float a = dot(texelFetch(lt, ip + D[j], 0).rgb, vec3(1.0 / 3.0)), bb = dot(texelFetch(lt, ip - D[j], 0).rgb, vec3(1.0 / 3.0));\n"
	"        float dv = lc - min(a, bb); if (dv > bv) { bv = dv; rid = 1.0 - smoothstep(0.8, 1.0, max(a, bb) / max(lc, 1e-6)); } }\n"
	"      rid *= step(0.05, r);\n"
	"      fragc = vec4(v * mix(thalo, tcore, max(smoothstep(thr.x, thr.y, r), rid)), age); return; }\n"
	/* (t: 0 a bright line (q 1 and up) .. 1 the faintest measured (q tq.w); the colour from the tube's white to tdim - linear in
	 *  mired against the log of the excitation, as the RAWs; the luminance kept) */
	"    float t = clamp(log(max(e / tq.x, 1e-6)) / log(tq.w), 0.0, 1.0);\n"
	/* (as today's rule - in screen values: the bright core in the tube's white, the faint light in the glow's tint -, a bright
	 *  line exactly today's; the fainter the line, the more both go to tdim (luminance kept): its core and its skirt one colour) */
	"    const vec3 Y = vec3(0.2126, 0.7152, 0.0722); vec3 dc = tdim * (dot(tint, Y) / dot(tdim, Y));\n"
	"    vec3 core = mix(tint, dc, t), skirt = tm == 2 ? mix(tintg, core, t) : core;\n"
	"    vec3 v = pow(k * l, vec3(1.0 / 2.2)); float m = max(v.r, max(v.g, v.b)) * gs;\n"
	"    fragc = vec4(v * mix(skirt, core, smoothstep(0.35, 0.9, m)), age); return; }\n"
	"  vec3 v = pow(k * l, vec3(1.0 / 2.2)); float m = max(v.r, max(v.g, v.b)) * gs;\n"   /* (the faint light - the lines' skirts, the glass's glow -
	                                              in the glow's tint, the bright core in the tube's white: vecrender.py SAT_SHADER cold()) */
	"  fragc = vec4(v * mix(tintg, tint, smoothstep(0.35, 0.9, m)), age); }\n";   /* (alpha: the light's age, s - PH_FS_UPD) */
static const char *PH_FS_UPD =                  /* (the CPU's band loop: the afterglow's two parts, one refresh on) */
	"vec3 lift(vec3 g) { return g * (1.0 + 3.0 / (1.0 + g * 1.6 / 0.00625)); }\n"   /* (the afterglow's faint end lifted, everywhere: on black
	                                              as it looked through an overlay - measured, the owner 2026-11-19) */
	"uniform sampler2D fc, fp, g1t, g2t; uniform float a1, a2, t1, t2, dtv, usea, fak, kd1, kd2, acap, pex, exs, bsr, lg; uniform int after, hp, rlm; uniform vec2 gs;\n"
	"layout(location = 0) out vec4 o1; layout(location = 1) out vec4 o2; layout(location = 2) out vec4 os;\n"
	/* (hp - the beam on the phosphor: what is left of a light after a newer one took part of it, in the old light's own colour - the
	 *  same light as channel by channel. Its values carry the vectors' colour by their profile (PH_FS_SAT tm 4: a white core, a
	 *  blue glow): a line's white core less the next copy's blue glow beside it left red and green only - every trail stripe an
	 *  orange edge, the afterglow orange-brown at Afterglow brightness 3x (the owner's iPhone, 2026-11-26). The 3D Imager's
	 *  colours: a channel the newer light does not have keeps its light, as before) */
	"vec3 rest(vec3 a, vec3 r) { if (hp == 0 || r == a) return r; float s = a.r + a.g + a.b; return s > 0.0 ? a * ((r.r + r.g + r.b) / s) : r; }\n"
	"void main() { ivec2 ip = ivec2(gl_FragCoord.xy); vec2 uv = gl_FragCoord.xy / gs; vec3 f = txb(fc, uv).rgb, fs = f;\n"
	"  float fa = txb(fc, uv).a * fak;\n"   /* (fak 0: the beam on the phosphor - alpha is the light's age there, not the HDR rests' light) */
	"  if (after == 0) { o1 = vec4(0.0); o2 = vec4(0.0); os = vec4(f, fa); return; }\n"
	"  vec4 pp = txb(fp, uv), q1 = texelFetch(g1t, ip, 0), q2 = texelFetch(g2t, ip, 0); vec3 p = pp.rgb * pex, g1 = q1.rgb * kd1, g2 = q2.rgb * kd2;\n"
	/* (rlm, the afterglow fitted to the owner's photos of the Test Cart's TRAIL page (2026-11-27) - off: the model before (VX_RELIT=0).
	 *  The spot that glows on is wider than the lit one (bsr: the light that leaves and the light that stays both seen through it - 4
	 *  reads at +-sigma sqrt 2; a still line so still starts none): the tube's trail stripes 1.45 units wide (FWHM) at $7F where the
	 *  lit spot's gave 1.15, 0.9 / 0.7 at $3F) */
	"  if (rlm != 0 && bsr > 0.0) { vec2 ox = vec2(bsr, 0.0) / gs, oy = vec2(0.0, bsr) / gs;\n"
	"    p = 0.25 * (txb(fp, uv + ox).rgb + txb(fp, uv - ox).rgb + txb(fp, uv + oy).rgb + txb(fp, uv - oy).rgb) * pex;\n"
	"    f = 0.25 * (txb(fc, uv + ox).rgb + txb(fc, uv - ox).rgb + txb(fc, uv + oy).rgb + txb(fc, uv - oy).rgb); }\n"
	"  p *= lg; f *= lg;\n"   /* (lg: Medium, Bright - the light as the Vectrex look's: only the lines lifted, their afterglow as the Vectrex look's, the owner 2026-11-27) */
	"  float sl = q1.a * kd2, ts = q2.a + dtv, age = usea * max(pp.a, 0.0) + (rlm != 0 && exs > 0.5 ? 0.0 : dtv);\n"
	"  bool pv = any(greaterThan(p, vec3(0.0))); float lp = dot(p, vec3(1.0 / 3.0)), lf = dot(f, vec3(1.0 / 3.0));\n"
	"  float cap = pv && lp > acap ? acap / lp : 1.0; vec3 l = pv ? rest(p * cap, max(p * cap - f, 0.0)) : vec3(0.0);\n"
	/* (rlm: sl - the light that started the afterglow here (decaying with the slow part), ts - its age. Smooth motion's game-frame lines
	 *  (exs) are lines the beam has left: only the part brighter than what already glows here starts - the brightest light that left a
	 *  spot is its afterglow's, as when it leaves bit by bit at 50 Hz -, taken over only by the same light again (a still line). An
	 *  afterglow continued by a fainter light leaving (the skirt of a line that moved on) is as old as the light that started it) */
	"  if (rlm != 0) {\n"
	"    if (exs > 0.5 && pv && lp >= 0.9 * sl) { g1 = rest(g1, max(g1 - p * cap * a1, 0.0)); g2 = rest(g2, max(g2 - p * cap * a2, 0.0)); sl = 0.0; }\n"
	"    if (exs > 0.5 && pv) { vec3 pe = p * cap * clamp(1.0 - min(sl, acap) / max(lp * cap, 1e-6), 0.0, 1.0); l = lf >= 0.9 * lp ? rest(pe, max(pe - f, 0.0)) : pe; }\n"
	"    if (any(greaterThan(l, vec3(0.0)))) { if (sl > 0.0 && lp <= sl) age = max(age, ts); else ts = age; sl = max(sl, lp); } }\n"
	"  float e1 = a1 * exp(-age / t1), e2 = a2 * exp(-age / t2);\n"
	"  g1 += l * e1; g2 += l * e2;\n"
	"  vec3 lit = vec3(greaterThan(f, vec3(0.0)));\n"
	/* (lit again: its own afterglow under it goes. rlm: only where the light is about as bright as the one that started it, and once a
	 *  game frame - before, every refresh the skirt and the glass's glow of the lines that had moved on took a share off: a slow line's
	 *  trail was wiped out to thin stripes, the Test Cart's slowest bars' 1.1 x the fastest's light where the tube's is 3 x. Smooth motion
	 *  (exs): the lines shown take nothing off - the game frame's own lines do, as at 50 Hz (above: where one is about as bright as the
	 *  light that started the afterglow there, that afterglow goes and its own starts in full). The line shown between two game frames
	 *  starts no afterglow where it is, so it took the trail away under it and left it dark: dark bars across the trail at a high
	 *  rate, the Ship Test's on the owner's PC, 2026-11-27) */
	"  if (rlm != 0) { if (lf < 0.9 * sl || pex < 0.5 || exs > 0.5) lit = vec3(0.0); else sl = 0.0; }\n"
	"  g1 = rest(g1, mix(g1, max(g1 - f * a1, 0.0), lit)); g2 = rest(g2, mix(g2, max(g2 - f * a2, 0.0), lit));\n"
	"  g1 *= vec3(greaterThanEqual(g1, vec3(1e-4))); g2 *= vec3(greaterThanEqual(g2, vec3(1e-4)));\n"
	"  bool on = any(greaterThan(g1 + g2, vec3(0.0))); vec3 gl = LIFT(g1 + g2);\n"
	"  o1 = vec4(g1, on && rlm != 0 ? sl : 0.0); o2 = vec4(g2, on && rlm != 0 ? ts : 0.0);\n"
	/* (rlm: the afterglow added to the lit light as light - as screen values a faint trail beside a line came up to 3 x its own light) */
	"  os = vec4(rlm != 0 ? pow(pow(max(fs, 0.0), vec3(2.2)) + pow(max(gl, 0.0), vec3(2.2)), vec3(1.0 / 2.2)) : fs + gl, fa); }\n";   /* (HDR: the light above white is the spot's own,
	                                              no trail of it - that trail, up to 8x the ordinary one, gave Last Human's ship a long bright tail) */
static const char *PH_FS_COMP =                 /* (Medium, Low, Basic: the phosphor smaller - what it shows, at full size) */
	"vec3 lift(vec3 g) { return g * (1.0 + 3.0 / (1.0 + g * 1.6 / 0.00625)); }\n"   /* (the afterglow's faint end lifted, everywhere: on black
	                                              as it looked through an overlay - measured, the owner 2026-11-19) */
	"uniform sampler2D fc, g1t, g2t; uniform int after, rlm; uniform vec2 sz; uniform float fak; out vec4 fragc;\n"
	"void main() { vec2 uv = gl_FragCoord.xy / sz; vec3 o = txb(fc, uv).rgb;\n"
	"  float a = txb(fc, uv).a * fak;\n"
	"  if (after != 0) { vec3 gl = LIFT(txb(g1t, uv).rgb + txb(g2t, uv).rgb); o = rlm != 0 ? pow(pow(max(o, 0.0), vec3(2.2)) + pow(max(gl, 0.0), vec3(2.2)), vec3(1.0 / 2.2)) : o + gl; }\n"
	"  fragc = vec4(o, a); }\n";
/* (PH_FS_UPD / PH_FS_COMP's afterglow as shown: LIFT. Off - the very code as before; on - the faint afterglow lifted, the bright one
 *  kept: x fl with no light, ~x1 well above fg0 (1 + (fl - 1) fg0 / (fg0 + y)), by its luminance - all channels alike, its colour
 *  kept (rest()). The owner, 2026-11-27: the slow bar's faint trail up, the brighter ones as they are) */
static const char *PH_FL_OFF = "#define LIFT(x) lift(x)\n";
static const char *PH_FL_ON = "uniform float fl, fg0;\n"
	"vec3 flift(vec3 h) { float y = max(dot(h, vec3(1.0 / 3.0)), 0.0); return h * (1.0 + (fl - 1.0) * fg0 / (fg0 + y)); }\n"
	"#define LIFT(x) flift(lift(x))\n";
static const char *PH_FS_UI =                   /* (the ROM browser's panel: premultiplied, over the picture) */
	"uniform sampler2D t; out vec4 fragc; void main() { fragc = texelFetch(t, ivec2(gl_FragCoord.xy), 0); }\n";
static const char *PH_FS_DOWN =                 /* (glow_blur: 2 S x 2 S pixels to a cell, 1 3 3 1 by groups of S) */
	"uniform sampler2D src; uniform int s, gd; uniform ivec2 lim; out vec4 fragc;\n"
	"void main() { ivec2 c = ivec2(gl_FragCoord.xy); vec3 a = vec3(0.0); int nf = 4 * s;\n"
	"  for (int j = 0; j < nf; j++) { int yy = clamp(c.y * gd + j - s, 0, lim.y); float wy = (j / s == 0 || j / s == 3) ? 1.0 : 3.0;\n"
	"    for (int i = 0; i < nf; i++) { int xx = clamp(c.x * gd + i - s, 0, lim.x); float wx = (i / s == 0 || i / s == 3) ? 1.0 : 3.0;\n"
	"      a += wx * wy * texelFetch(src, ivec2(xx, yy), 0).rgb; } }\n"
	"  fragc = vec4(a / (64.0 * float(s * s)), 1.0); }\n";
/* (the same with the GPU's filter, the scale 2: each pair of pixels one read between them - 16 reads a cell for 64;
 *  the glow's first step was the costliest of its three on the iPhone) */
static const char *PH_FS_DOWN2 =
	"uniform sampler2D src; out vec4 fragc;\n"
	"void main() { vec2 c = floor(gl_FragCoord.xy) * 4.0, r = 1.0 / vec2(textureSize(src, 0)); vec3 a = vec3(0.0);\n"
	"  for (int j = 0; j < 4; j++) { float wy = (j == 0 || j == 3) ? 1.0 : 3.0;\n"
	"    for (int i = 0; i < 4; i++) { float wx = (i == 0 || i == 3) ? 1.0 : 3.0;\n"
	"      a += wx * wy * texture(src, (c + vec2(float(2 * i) - 1.0, float(2 * j) - 1.0)) * r).rgb; } }\n"
	"  fragc = vec4(a / 64.0, 1.0); }\n";
/* (the Gaussian with the GPU's filter: two neighbours in one read between them, by their weights - 8 reads for 15) */
static const char *PH_FS_BLURL =
	"uniform sampler2D src; uniform float w[32], o[32]; uniform int m; uniform vec2 dir; out vec4 fragc;\n"
	"void main() { vec2 c = floor(gl_FragCoord.xy) + 0.5, r = 1.0 / vec2(textureSize(src, 0)); vec3 a = vec3(0.0);\n"
	"  for (int k = 0; k < m; k++) a += w[k] * texture(src, (c + dir * o[k]) * r).rgb;\n"
	"  fragc = vec4(a, 1.0); }\n";
static const char *PH_FS_BLUR =                 /* (the Gaussian, one way: gtw) */
	"uniform sampler2D src; uniform float w[63]; uniform int n; uniform ivec2 dir, lim; out vec4 fragc;\n"
	"void main() { ivec2 c = ivec2(gl_FragCoord.xy); vec3 a = vec3(0.0);\n"
	"  for (int k = -n; k <= n; k++) a += w[k + n] * texelFetch(src, clamp(c + dir * k, ivec2(0), lim), 0).rgb;\n"
	"  fragc = vec4(a, 1.0); }\n";
/* (vecrender.py TONE_SHADER: the picture as it is up to 0.55, then rolling off towards white - bright slow shapes keep their detail;
 *  an HDR screen: what the roll-off took given back above it, softly up to the screen's peak hk - the same picture from black to
 *  the middle, the top open. bgh: Bright / Medium on an HDR screen - the ordinary screen's curve x bgh (Bright: the top, hk;
 *  Medium: its square root, the rest given back above it as the Vectrex look's, up to hk) */
#define PH_TONE "uniform int beam; uniform float bgh;\n" \
	"vec3 tone(vec3 c) { if (bgh > 0.0) { vec3 d = c / bgh, e = 0.55 + 0.45 * (1.0 - exp(-(d - 0.55) / 0.6)); vec3 o = mix(d, e, step(0.55, d)) * bgh;\n" \
	"    if (hk > bgh) { vec3 x = max(c - o, 0.0); float m = hk - bgh; o += x / pow(1.0 + pow(x / m, vec3(8.0)), vec3(0.125)); } return o; }\n" \
	"  vec3 k =0.55 + 0.45 * (1.0 - exp(-(c - 0.55) / 0.6)); vec3 o = mix(c, k, step(0.55, c));\n" \
	"  if (hk > 1.0) { vec3 x = max(c - o, 0.0); float m = hk - 1.0; o += x / pow(1.0 + pow(x / m, vec3(8.0)), vec3(0.125)); }\n" \
	"  return o; }\n"
static const char *PH_FS_OUT =                  /* (pixel_out; written B G R: gpu_present reads the CPU's XRGB bytes) */
	"uniform sampler2D s, gt, ovm, ova; uniform int glow, ovon, wbon; uniform vec3 tint, wbg, wbc; uniform float bright, grey;\n"
	"uniform vec2 gsz; uniform float dith; out vec4 fragc;\n"
	"float dh(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }\n"
	"uniform float hk;\n"   /* (HDR: the top, x the screen's white - 1.0 no HDR. The knee as always; above white only the long rests' own light (hx), up to it) */
	"uniform float hl;\n"   /* (HDR, the whole picture (the own iOS app's default): the brighter a part, the closer to the screen's peak -
	                           black stays black, the faint trail nearly as it was; 0: only the rests above white) */
	"vec3 hlift(vec3 k) { if (hl < 0.5 || hl > 1.5 || hk <= 1.0) return k; float m = clamp(max(k.r, max(k.g, k.b)), 0.0, 1.0); return k * (1.0 + (hk - 1.0) * m * m); }\n"
	"uniform float vs, lt, sn, gb;\n"   /* (HDR, the Vectrex look: the bright lines' scale above mid grey - the faint ones and the trail as SDR; a line at white, the slow ones and the dots above) */
	"vec3 vxl(vec3 c) {\n"   /* (the Vectrex look: the tube's light as a real tube gives it - no knee, every part x vs in light (the
	                                                   ratios kept: slow lines, overlaps, dots), softly to the peak only near it; the room's light added after it) */
	"    vec3 l = pow(max(c, 0.0), vec3(2.2)) * vs; float p = pow(max(hk, 1.0), 2.2) * (hk > 1.0 ? lt : 1.0); float kn = hk > 1.0 ? 6.0 : sn; l = l / pow(1.0 + pow(l / p, vec3(kn)), vec3(1.0 / kn));\n"
	"    return pow(l, vec3(1.0 / 2.2)); }\n"
	"vec3 knee(vec3 c) { if (hl > 1.5) return c;\n"   /* (the Vectrex look: mapped before the room's light - vxl) */
	"  return mix(c, 1.0 - 0.25 * exp(-(c - 0.75) / 0.25), step(0.75, c)); }\n"
	PH_TONE
	"vec3 hdrx(vec3 k, float x, vec3 t) { if (hk <= 1.0 || x <= 0.0) return k; float m = hk - 1.0;\n"   /* (the rests' light above white,
	                                                   through the overlay's colour; softly up to the screen's peak) */
	"  return k + t * (x / pow(1.0 + pow(x / m, 8.0), 0.125)); }\n"
	"void main() { ivec2 ip = ivec2(gl_FragCoord.xy); vec3 o = texelFetch(s, ip, 0).rgb; float hx = texelFetch(s, ip, 0).a;\n"
	"  if (glow != 0) o += tint * txc(gt, gl_FragCoord.xy / gsz).rgb * (hl > 1.5 && hk <= 1.0 ? gb : 1.0);\n"   /* (the Vectrex look on SDR: the bloom up - the fat lines' glare) */
	"  o = max(o, 0.0) * bright;\n"
	"  if (wbon != 0) o *= mix(wbg, wbc, smoothstep(0.35, 0.9, max(o.r, max(o.g, o.b))));\n"
	"  if (ovon != 0) { vec2 u = gl_FragCoord.xy / vec2(textureSize(s, 0)); vec3 m = txb(ovm, u).rgb, la = txb(ova, u).rgb;\n"
	"    vec3 l = o * m; if (hl > 1.5) l = vxl(l); o = sqrt(l * l + la * la); }\n"   /* (2026-12-24: the light's own colour through the filter, as the PC app - its mean lost the lines' blue edge) */
	"  else { o *= 1.6; if (hl > 1.5) o = vxl(o); if (grey > 0.0) { vec3 g = grey * vec3(0.92, 0.95, 1.0); o = sqrt(o * o + g * g); } }\n"
	"  vec3 ht = ovon != 0 ? txb(ovm, gl_FragCoord.xy / vec2(textureSize(s, 0))).rgb : vec3(1.0);\n"
	"  fragc = vec4((min(beam != 0 ? tone(o) : hdrx(hlift(knee(o)), hx, ht), vec3(max(hk, 1.0))) + dith * (dh(gl_FragCoord.xy) - dh(gl_FragCoord.xy + 17.31)) / 255.0).bgr, 1.0); }\n";

static GLuint ph_progx (const char *vsrc, const char *pre, const char *fsrc)   /* (pre: before the shader's text - PH_FL_OFF / ON) */
{
	const char *hdr = gpu_es ? "#version 300 es\nprecision highp float;\nprecision highp int;\nprecision highp sampler2D;\n" : "#version 330 core\n";   /* (sampler2D highp: lowp by
	                                              default in ES - Apple's GPUs then read the glow's faint half-floats in coarse steps, banded) */
	const char *vs[3] = { hdr, ph_mgs, vsrc }, *fs[4] = { hdr, g_bl, pre ? pre : "", fsrc };
	GLuint v = gpu_shader (GL_VERTEX_SHADER, vs, 3), f = gpu_shader (GL_FRAGMENT_SHADER, fs, 4);
	if (!v || !f) return 0;
	GLuint p = glCreateProgram_ (); glAttachShader_ (p, v); glAttachShader_ (p, f); glLinkProgram_ (p);
	glDeleteShader_ (v); glDeleteShader_ (f);
	GLint lk = 0; glGetProgramiv_ (p, GL_LINK_STATUS, &lk);
	if (!lk) { char log[2048] = ""; glGetProgramInfoLog_ (p, sizeof log, NULL, log); fprintf (stderr, "[vectrex_emu] GPU: link: %s\n", log); return 0; }
	return p;
}
static GLuint ph_prog (const char *vsrc, const char *fsrc) { return ph_progx (vsrc, NULL, fsrc); }
/* (a uniform's location, kept: the name looked up once per program - by the name's address, the names are literals;
 *  each lookup cost the Nova's driver a good part of the overlay's 15 ms, 2026-11-15) */
static struct { GLuint p; const char *n; GLint l; } ph_uc[512]; static int ph_nuc;
static GLint ph_ul (GLuint p, const char *n)
{
	unsigned h = ((unsigned) p * 2654435761u ^ (unsigned) (size_t) n * 40503u) & 511;
	for (int k = 0; k < 512; k++, h = (h + 1) & 511) {
		if (ph_uc[h].n == n && ph_uc[h].p == p) return ph_uc[h].l;
		if (!ph_uc[h].n) { ph_uc[h].p = p; ph_uc[h].n = n; ph_uc[h].l = glGetUniformLocation_ (p, n); ph_nuc++; return ph_uc[h].l; } }
	return glGetUniformLocation_ (p, n);
}
static GLuint ph_tex (int w, int h, GLint ifmt, GLenum fmt, GLenum type, GLint filt, const void *data);
static void ph_target (GLuint t0, GLuint t1, GLuint t2, int w, int h); static void ph_fb_flush (void); static int ph_keep;
static void ph_bind (GLuint prog, const char *name, int unit, GLuint tex);
static int ph_gw, ph_gh; static GLuint ph_S, ph_B[2], ph_ovm, ph_ova;
#include "gpu_ovfx.c"
/* (gpu_reset's end: the functions, the programs) */
static int ph_v3d (void);
static void ph_reset (void)
{
	int ok = 1; ph_updf = ph_compf = 0; ph_fltry = 0; memset (ph_uc, 0, sizeof ph_uc); ph_ok = 0; ph_w = ph_h = 0; ph_ovgen = -1; ph_made = 0; memset (ph_F, 0, sizeof ph_F); memset (ph_G1, 0, sizeof ph_G1); memset (ph_G2, 0, sizeof ph_G2); memset (ph_B, 0, sizeof ph_B); ph_S = ph_P = 0; ph_L = ph_H = ph_E = 0;   /* (a new context: the old names mean nothing in it) */
	if (getenv ("VX_GPUPHOS") && !atoi (getenv ("VX_GPUPHOS"))) { fprintf (stderr, "[vectrex_emu] GPU: the light on the CPU (VX_GPUPHOS=0)\n"); return; }
	GLLOAD (glGenBuffers); GLLOAD (glBindBuffer); GLLOAD (glBufferData); GLLOAD (glVertexAttribPointer); GLLOAD (glEnableVertexAttribArray);
	GLLOAD (glVertexAttribDivisor); GLLOAD (glDrawArraysInstanced); GLLOAD (glGenFramebuffers); GLLOAD (glFramebufferTexture2D);
	GLLOAD (glCheckFramebufferStatus); GLLOAD (glDrawBuffers); GLLOAD (glEnable); GLLOAD (glBlendFunc); GLLOAD (glClearColor);
	GLLOAD (glClear); GLLOAD (glUniform1fv); GLLOAD (glUniform2fv); GLLOAD (glUniform4fv); GLLOAD (glReadPixels); GLLOAD (glDeleteFramebuffers); GLLOAD (glFinish);
	glInvalidateFramebuffer_ = (pf_glInvalidateFramebuffer) hwr.get_proc_address ("glInvalidateFramebuffer");   /* (optional: GL 4.3 / ES 3) */
	if (!ok) { fprintf (stderr, "[vectrex_emu] GPU: no instancing / framebuffers - the light on the CPU\n"); return; }
	{ const char *z = getenv ("VX_PREACH"); if (ph_v3d ()) { ph_rk = 3.0f; ph_rc = 0.5f; ph_mg = 0.0f; ph_hrc = 0.0f; }
	  if (z && sscanf (z, "%f,%f,%f", &ph_rk, &ph_rc, &ph_mg) == 3) ph_hrc = ph_mg; snprintf (ph_mgs, sizeof ph_mgs, "#define MG %.3f\n", ph_mg); }
	ph_cap = ph_progx (PH_VS_CAP, ph_mgs, PH_FS_CAP); ph_beam = ph_progx (PH_VS_CAP, ph_mgs, PH_FS_BEAM); ph_beamc = ph_progx (PH_VS_CH, ph_mgs, PH_FS_CH); ph_sat = ph_prog (GPU_VS, PH_FS_SAT); ph_upd = ph_progx (GPU_VS, PH_FL_OFF, PH_FS_UPD); ph_down = ph_prog (GPU_VS, PH_FS_DOWN);
	ph_blur = ph_prog (GPU_VS, PH_FS_BLUR); ph_down2 = ph_prog (GPU_VS, PH_FS_DOWN2); ph_blurl = ph_prog (GPU_VS, PH_FS_BLURL); ph_out = ph_prog (GPU_VS, PH_FS_OUT); ph_comp = ph_progx (GPU_VS, PH_FL_OFF, PH_FS_COMP); ph_ui = ph_prog (GPU_VS, PH_FS_UI); ph_uit = 0; ph_uigen = -1;
	if (!ph_cap || !ph_upd || !ph_down || !ph_blur || !ph_out || !ph_comp) return;
	glGenBuffers_ (1, &ph_vbo); glGenVertexArrays_ (1, &ph_vao); glGenFramebuffers_ (1, &ph_fbo);
	glBindVertexArray_ (ph_vao); glBindBuffer_ (GL_ARRAY_BUFFER, ph_vbo);
	for (int i = 0; i < 6; i++) { glEnableVertexAttribArray_ ((GLuint) i);
		glVertexAttribPointer_ ((GLuint) i, 4, GL_FLOAT, 0, 24 * sizeof (float), (const void *) (size_t) (i * 4 * sizeof (float)));
		glVertexAttribDivisor_ ((GLuint) i, 1); }
	glBindVertexArray_ (0); glBindBuffer_ (GL_ARRAY_BUFFER, 0);
	ph_ok = 1;
	ox_reset ();                                       /* (the overlay's effects: gpu_ovfx.c) */
}
static int ph_nfb;
static void ph_lost (void) { ph_updf = ph_compf = 0; ph_fltry = 0; memset (ph_uc, 0, sizeof ph_uc); ox_lost (); ph_nfb = 0; ph_ok = 0; ph_made = 0; ph_ovm = ph_ova = 0; ph_w = ph_h = 0; memset (ph_F, 0, sizeof ph_F); memset (ph_G1, 0, sizeof ph_G1); memset (ph_G2, 0, sizeof ph_G2); memset (ph_B, 0, sizeof ph_B); ph_S = ph_P = 0; ph_L = ph_H = ph_E = 0; }   /* (the context gone: its objects with it) */
static GLuint ph_tex (int w, int h, GLint ifmt, GLenum fmt, GLenum type, GLint filt, const void *data)
{
	GLuint t; glGenTextures_ (1, &t); glBindTexture_ (GL_TEXTURE_2D, t);
	glTexParameteri_ (GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, filt); glTexParameteri_ (GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, filt);
	glTexParameteri_ (GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE); glTexParameteri_ (GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
	glTexImage2D_ (GL_TEXTURE_2D, 0, ifmt, w, h, 0, fmt, type, data);
	return t;
}
/* (an iPhone / iPad: does its GPU filter a half-float texture itself? Read between two texels, 0 and 1 - if so the
 *  shaders use its reads, not txb's by hand; the answer in the log. VX_BLHAND=1: by hand whatever it says) */
static void ph_bltest (void)
{
#if VX_IOS || defined(VX_BLTEST)
	int ok = 1; g_bl = GL_BL_HAND; g_bl_lin = 0;
	GLLOAD (glGenFramebuffers); GLLOAD (glFramebufferTexture2D); GLLOAD (glCheckFramebufferStatus); GLLOAD (glReadPixels); GLLOAD (glDeleteFramebuffers);
	if (!ok) return;
	static const float two[8] = { 0, 0, 0, 0, 1, 1, 1, 1 }; unsigned char px[4] = { 0, 0, 0, 0 };
	const char *hdr = gpu_es ? "#version 300 es\nprecision highp float;\nprecision highp int;\nprecision highp sampler2D;\n" : "#version 330 core\n";
	const char *vs[2] = { hdr, GPU_VS }, *fs[2] = { hdr, "uniform sampler2D t; out vec4 fragc; void main() { fragc = texture(t, vec2(0.5)); }\n" };
	GLuint v = gpu_shader (GL_VERTEX_SHADER, vs, 2), f = gpu_shader (GL_FRAGMENT_SHADER, fs, 2), tp = 0, va = 0, fb = 0;
	if (v && f) { tp = glCreateProgram_ (); glAttachShader_ (tp, v); glAttachShader_ (tp, f); glLinkProgram_ (tp); }
	if (v) glDeleteShader_ (v); if (f) glDeleteShader_ (f);
	if (!tp) return;
	GLuint a = ph_tex (2, 1, GL_RGBA16F, GL_RGBA, GL_FLOAT, GL_LINEAR, two), b = ph_tex (1, 1, 0x8058, GL_RGBA, GL_UNSIGNED_BYTE, GL_NEAREST, NULL), t[2];
	glGenVertexArrays_ (1, &va); glGenFramebuffers_ (1, &fb); glBindFramebuffer_ (GL_FRAMEBUFFER, fb);
	glFramebufferTexture2D_ (GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, b, 0);
	if (glCheckFramebufferStatus_ (GL_FRAMEBUFFER) == 0x8CD5) {
		glViewport_ (0, 0, 1, 1); glDisable_ (GL_BLEND); glDisable_ (GL_SCISSOR_TEST); glUseProgram_ (tp); glBindVertexArray_ (va);
		glActiveTexture_ (GL_TEXTURE0); glBindTexture_ (GL_TEXTURE_2D, a); glUniform1i_ (glGetUniformLocation_ (tp, "t"), 0);
		glDrawArrays_ (GL_TRIANGLES, 0, 3); glReadPixels_ (0, 0, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, px);
		const int filt = px[0] > 118 && px[0] < 138, hand = getenv ("VX_BLHAND") && atoi (getenv ("VX_BLHAND"));
		g_bl_lin = filt && !hand; if (g_bl_lin) g_bl = GL_BL_CUBIC;
		fprintf (stderr, "[vectrex_emu] GPU: a half-float texture read between two texels (0 and 1): %.3f - %s\n", px[0] / 255.0,
			!filt ? "not filtered (nearest): read by hand" : hand ? "filtered by the GPU, read by hand all the same (VX_BLHAND)" : "filtered by the GPU: its own reads"); }
	glBindVertexArray_ (0); glBindFramebuffer_ (GL_FRAMEBUFFER, 0); glDeleteFramebuffers_ (1, &fb); glDeleteVertexArrays_ (1, &va);
	t[0] = a; t[1] = b; glDeleteTextures_ (2, t); glDeleteProgram_ (tp);
#endif
}
/* (each target its own framebuffer, made once: one framebuffer's images changed pass after pass stalled the Nova's
 *  driver - the overlay's passes 9 ms, 2026-11-15) */
static struct { GLuint t0, t1, t2, fbo; } ph_fbs[64];   /* (ph_keep: a pass drawn over what is there) */
static void ph_fb_flush (void) { for (int i = 0; i < ph_nfb; i++) glDeleteFramebuffers_ (1, &ph_fbs[i].fbo); ph_nfb = 0; }
static void ph_target (GLuint t0, GLuint t1, GLuint t2, int w, int h)
{
	static const GLenum db[3] = { GL_COLOR_ATTACHMENT0, GL_COLOR_ATTACHMENT0 + 1, GL_COLOR_ATTACHMENT0 + 2 };
	int i = 0; while (i < ph_nfb && !(ph_fbs[i].t0 == t0 && ph_fbs[i].t1 == t1 && ph_fbs[i].t2 == t2)) i++;
	if (i == ph_nfb) {
		if (ph_nfb == 64) ph_fb_flush (), i = 0;
		GLuint f; glGenFramebuffers_ (1, &f); glBindFramebuffer_ (GL_FRAMEBUFFER, f);
		glFramebufferTexture2D_ (GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, t0, 0);
		if (t1) glFramebufferTexture2D_ (GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0 + 1, GL_TEXTURE_2D, t1, 0);
		if (t2) glFramebufferTexture2D_ (GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0 + 2, GL_TEXTURE_2D, t2, 0);
		glDrawBuffers_ (t2 ? 3 : t1 ? 2 : 1, db);
		ph_fbs[i].t0 = t0; ph_fbs[i].t1 = t1; ph_fbs[i].t2 = t2; ph_fbs[i].fbo = f; ph_nfb = i + 1;
	} else glBindFramebuffer_ (GL_FRAMEBUFFER, ph_fbs[i].fbo);
	glViewport_ (0, 0, w, h);
	/* (every pass writes all of its target: its old contents not needed - a tiled GPU (Adreno, Mali, the Pi's V3D) then
	 *  does not load them into its tile memory first) */
	if (glInvalidateFramebuffer_ && !ph_keep) glInvalidateFramebuffer_ (GL_FRAMEBUFFER, t2 ? 3 : t1 ? 2 : 1, db);
}
static void ph_bind (GLuint prog, const char *name, int unit, GLuint tex)
{
	glActiveTexture_ (GL_TEXTURE0 + unit); glBindTexture_ (GL_TEXTURE_2D, tex); glUniform1i_ (ph_ul (prog, name), unit);
}
#define PU1F(p, n, v) glUniform1f_ (ph_ul (p, n), (v))
#define PU1I(p, n, v) glUniform1i_ (ph_ul (p, n), (v))
/* (the images at the picture's size: new, dark) */
/* (a Raspberry Pi's GPU: V3D, VideoCore) */
static int ph_v3d (void)
{
	const char *(GLAPIENTRY *gs) (GLenum) = (const char *(GLAPIENTRY *) (GLenum)) hwr.get_proc_address ("glGetString");
	const char *r = gs ? gs (0x1F01) : NULL; return r && (strstr (r, "V3D") || strstr (r, "VideoCore"));
}
static void ph_size (void)
{
	ph_fb_flush ();
	if (ph_E) { glDeleteTextures_ (1, &ph_E); ph_E = 0; }
	if (ph_F[0]) {                                      /* (the old images out whenever there are any - not ph_made: a new game and a
	                                                       new profile set it 0 for a dark phosphor, the images stayed: +160 MB a game
	                                                       switch at 1640 x 2096, the iPad 2026-11-19) */
		GLuint t[13] = { ph_F[0], ph_F[1], ph_G1[0], ph_G1[1], ph_G2[0], ph_G2[1], ph_S, ph_B[0], ph_B[1], ph_P, ph_L, ph_H, 0 };
		glDeleteTextures_ (ph_L ? 12 : 10, t); ph_L = ph_H = ph_E = 0; }
	const int gd = 2 * S; ph_gw = FW / gd; ph_gh = FH / gd; if (ph_gw < 2) ph_gw = 2; if (ph_gh < 2) ph_gh = 2;
	ph_pw = (int) (FW * fx_ps + 0.5); ph_ph = (int) (FH * fx_ps + 0.5); if (ph_pw < 2) ph_pw = 2; if (ph_ph < 2) ph_ph = 2;
	ph_fw = fx_lh ? ph_pw : FW; ph_fh = fx_lh ? ph_ph : FH; ph_ps_made = fx_ps; ph_lh_made = fx_lh;
	for (int k = 0; k < 2; k++) {
		ph_F[k] = ph_tex (ph_fw, ph_fh, GL_RGBA16F, GL_RGBA, GL_FLOAT, GL_LINEAR, NULL);
		ph_G1[k] = ph_tex (ph_pw, ph_ph, GL_RGBA16F, GL_RGBA, GL_FLOAT, GL_LINEAR, NULL);
		ph_G2[k] = ph_tex (ph_pw, ph_ph, GL_RGBA16F, GL_RGBA, GL_FLOAT, GL_LINEAR, NULL);
		ph_B[k] = ph_tex (ph_gw, ph_gh, GL_RGBA16F, GL_RGBA, GL_FLOAT, GL_LINEAR, NULL); }
	ph_S = ph_tex (FW, FH, GL_RGBA16F, GL_RGBA, GL_FLOAT, GL_NEAREST, NULL);
	/* (the glass's glow: its image the glow's size - on a Raspberry Pi (VideoCore) as small as its smoothness allows, its sigma there
	 *  still 0.9 px: at most 3 of 255 steps from the picture before, and 25 ms for 43 a picture at 768 x 981 on a Pi 5 - it was drawn
	 *  9 pictures of it over each other a refresh. 2026-12-26. VX_HALODIV: a fixed one - tests) */
	{ static int hd = -1; if (hd < 0) { const char *z = getenv ("VX_HALODIV"); hd = z ? atoi (z) : 0; }
	  ph_hd = gd;
	  if (hd > 0) ph_hd = hd; else if (ph_v3d ()) { const int m = (int) (BT_HALO_S * (134.0 * FH / SHEET_H) / 0.9); if (m > ph_hd) ph_hd = m > 16 ? 16 : m; }
	  ph_hw = FW / ph_hd; ph_hh = FH / ph_hd; if (ph_hw < 2) ph_hw = 2; if (ph_hh < 2) ph_hh = 2; }
	if (ph_beam && ph_sat) { ph_L = ph_tex (ph_fw, ph_fh, GL_RGBA16F, GL_RGBA, GL_FLOAT, GL_NEAREST, NULL); ph_H = ph_tex (ph_hw, ph_hh, GL_RGBA16F, GL_RGBA, GL_FLOAT, GL_LINEAR, NULL); }
	ph_P = (vx_hdr_peak > 1.0f || vx_hdr_lift > 1.5f) ? ph_tex (FW, FH, GL_RGBA16F, GL_RGBA, GL_FLOAT, GL_LINEAR, NULL)   /* (HDR: room above white) */
	                          : ph_tex (FW, FH, GL_RGBA8, GL_RGBA, GL_UNSIGNED_BYTE, GL_LINEAR, NULL); ph_hdr_made = vx_hdr_peak > 1.0f || vx_hdr_lift > 1.5f;
	ph_made = 1; ph_w = FW; ph_h = FH;
	glClearColor_ (0, 0, 0, 0);
	GLuint all[7] = { ph_F[0], ph_F[1], ph_G1[0], ph_G1[1], ph_G2[0], ph_G2[1], ph_S };
	for (int k = 0; k < 7; k++) { ph_target (all[k], 0, 0, k < 2 ? ph_fw : k < 6 ? ph_pw : FW, k < 2 ? ph_fh : k < 6 ? ph_ph : FH);
		if (glCheckFramebufferStatus_ (GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE) {
			fprintf (stderr, "[vectrex_emu] GPU: no float images to draw into - the light on the CPU\n"); ph_ok = 0; return; }
		glClear_ (GL_COLOR_BUFFER_BIT); }
}
/* (the overlay's tables, ov_make's: the lines' gain per filter pixel, the room's light on it) */
static void ph_overlay (void)
{
	if (ph_ovgen == ov_gen) return;
	const size_t n = (size_t) ovw * ovh; float *a = malloc (n * 8 * sizeof (float)); if (!a) return;
	for (size_t i = 0; i < n; i++) { const float *m = ov_lm + i * 6;
		a[4 * i] = m[0]; a[4 * i + 1] = m[1]; a[4 * i + 2] = m[2]; a[4 * i + 3] = 1;
		a[4 * n + 4 * i] = m[3]; a[4 * n + 4 * i + 1] = m[4]; a[4 * n + 4 * i + 2] = m[5]; a[4 * n + 4 * i + 3] = 1; }
	if (ph_ovm) { GLuint t[2] = { ph_ovm, ph_ova }; glDeleteTextures_ (2, t); }
	ph_ovm = ph_tex (ovw, ovh, GL_RGBA16F, GL_RGBA, GL_FLOAT, GL_LINEAR, a);
	ph_ova = ph_tex (ovw, ovh, GL_RGBA16F, GL_RGBA, GL_FLOAT, GL_LINEAR, a + 4 * n);
	free (a); ph_ovgen = ov_gen;
}
/* this refresh's light: the pieces pl[0..npl), the phosphor one refresh on (dt), into ph_P (the screen's values) */
/* (the apps' GPU diagnostic: a timed picture's steps - the lines, the phosphor, the glow, the screen's values) */
int vx_gprof_now; double vx_gpst[4]; static double ph_t0;
extern double vt_wall (void);
#define PHT(k) do { if (vx_gprof_now) { glFinish_ (); const double t_ = vt_wall (); vx_gpst[k] += t_ - ph_t0; ph_t0 = t_; } } while (0)
/* (tests: VX_PHPROF=2 - GPU timestamps between ph_frame's steps (the pieces, the glass's glow pieces, the screen's values, the phosphor,
 *  the glow, the picture), the log every 300 pictures: phprof; VX_PHREP=k each of those draws k times - the GPU's own work, not the
 *  gaps (the picture then wrong: timing only); VX_PHSTAT=1 the pieces a picture, their quads' area and the area they can light) */
static int ph_prof = -1, ph_rep = 1, ph_stat; static GLuint ph_tq[8]; static int ph_tqp; static double ph_tt[7], ph_st[12], ph_cst[12]; static long ph_pn, ph_sn; static pf_ox_qc ph_qc;
#define PHQ(k) do { if (ph_prof == 2 && ph_qc) ph_qc (ph_tq[k], 0x8E28); } while (0)
#define PHREP(call) do { for (int r_ = 0; r_ < ph_rep; r_++) { call; } } while (0)
static void ph_prof_begin (void)
{
	if (ph_prof < 0) { const char *z = getenv ("VX_PHPROF"); ph_prof = z && atoi (z) == 2; z = getenv ("VX_PHREP"); ph_rep = z && atoi (z) > 1 ? atoi (z) : 1; ph_stat = getenv ("VX_PHSTAT") != NULL; ph_prof = ph_prof ? 2 : 0; }
	if (ph_prof == 2 && !ph_qc) { if (!gq_gen || !gq_u64) return; ph_qc = (pf_ox_qc) gq_proc ("glQueryCounterEXT", "glQueryCounter"); if (ph_qc) gq_gen (8, ph_tq); else { ph_prof = 0; return; } }
	if (ph_prof && ph_tqp) { unsigned long long t[7]; for (int k = 0; k < 7; k++) gq_u64 (ph_tq[k], 0x8866, &t[k]);
		for (int k = 0; k < 6; k++) ph_tt[k] += (double) (t[k + 1] - t[k]) * 1e-9 / ph_rep; ph_tqp = 0;
		if (++ph_pn % 300 == 0) { fprintf (stderr, "phprof ms (x%d):", ph_rep); for (int k = 0; k < 6; k++) fprintf (stderr, " %.4f", ph_tt[k] / 300 * 1e3); fprintf (stderr, "\n"); memset (ph_tt, 0, sizeof ph_tt); } }
}
static void ph_stat_add (const float *b, int n, int slot, float sc)   /* (pieces' quads as PH_VS_CAP makes them - the box + R + 1 each side - and the part their light reaches) */
{
	double qa = 0, ca = 0; for (int k = 0; k < n; k++) { const float *o = b + (size_t) k * 24, R = o[16];
		const double w = fabs (o[6] - o[4]) + 2 * (R + 1), h = fabs (o[7] - o[5]) + 2 * (R + 1), L = hypot (o[2] - o[0], o[3] - o[1]);
		qa += w * h; ca += L < 1e-3 ? M_PI * R * R : (L + 2 * R) * 2 * R; }
	ph_st[slot] += n; ph_st[slot + 1] += qa / sc; ph_st[slot + 2] += ca / sc;
}
/* (the pieces - 24 floats each, as ph_frame lays them out - as chains for PH_FS_CH: up to four that follow each other (each starts where
 *  the last ended), with the same spot (sigma, R) and channels, joined while the chain's square stays at most 0.6 x their own squares
 *  together - a long piece's square alone is mostly its own, it stays alone. Returns the chains; sq: their squares' area, px) */
static int ph_own_on;   /* (this pass in PH_FS_BEAM's own-profile way) */
static int ph_chains (const float *in, int n, float *out, double *sq)
{
	#define CMN(a, b) ((a) < (b) ? (a) : (b))
	#define CMX(a, b) ((a) > (b) ? (a) : (b))
	int m = 0;
	for (int k = 0; k < n; ) {
		const float *o = in + (size_t) k * 24; float *c = out + (size_t) m++ * 24;
		const float R = o[16], sg = o[20], e2 = 2 * (R + ph_mg);
		/* (grey - r = g = b, every piece but the 3D Imager's colours: its light W, the channels 1 - may join others grey; else alone, the
		 *  channels as shares of its brightest) */
		const int grey = o[17] == o[18] && o[18] == o[19]; const float W = grey ? o[17] : CMX (o[17], CMX (o[18], o[19]));
		float mk[3] = { 1, 1, 1 }; if (!grey) for (int i = 0; i < 3; i++) mk[i] = W > 0 ? o[17 + i] / W : 0.0f;
		float px[5] = { o[0], o[2] }, py[5] = { o[1], o[3] }, w[4] = { W }, ag[4] = { o[22] }, zz[4] = { o[23] };
		float lx = CMN (o[0], o[2]), hx = CMX (o[0], o[2]), ly = CMN (o[1], o[3]), hy = CMX (o[1], o[3]);
		float own = (hx - lx + e2) * (hy - ly + e2); int j = 1;
		while (grey && j < 4 && k + j < n) {
			const float *q = in + (size_t) (k + j) * 24;
			if (q[16] != R || q[20] != sg || q[0] != px[j] || q[1] != py[j] || q[17] != q[18] || q[18] != q[19]) break;
			const float nlx = CMN (lx, q[2]), nhx = CMX (hx, q[2]), nly = CMN (ly, q[3]), nhy = CMX (hy, q[3]);
			const float qo = ((q[2] > q[0] ? q[2] - q[0] : q[0] - q[2]) + e2) * ((q[3] > q[1] ? q[3] - q[1] : q[1] - q[3]) + e2);
			if ((nhx - nlx + e2) * (nhy - nly + e2) > 0.6f * (own + qo)) break;
			px[j + 1] = q[2]; py[j + 1] = q[3]; w[j] = q[17]; ag[j] = q[22]; zz[j] = q[23]; own += qo; lx = nlx; hx = nhx; ly = nly; hy = nhy; j++;
		}
		for (int i = j + 1; i < 5; i++) { px[i] = px[j]; py[i] = py[j]; }
		for (int i = j; i < 4; i++) w[i] = ag[i] = 0;
		c[0] = px[0]; c[1] = py[0]; c[2] = px[1]; c[3] = py[1]; c[4] = px[2]; c[5] = py[2]; c[6] = px[3]; c[7] = py[3];
		c[8] = px[4]; c[9] = py[4]; c[10] = (float) j; c[11] = sg;
		for (int i = 0; i < 4; i++) { c[12 + i] = w[i]; c[16 + i] = ag[i]; }
		if (ph_own_on) for (int i = 0; i < 4; i++) c[20 + i] = zz[i]; else { c[20] = R; c[21] = mk[0]; c[22] = mk[1]; c[23] = mk[2]; }
		if (sq) *sq += (double) (hx - lx + e2) * (hy - ly + e2);
		k += j;
	}
	#undef CMN
	#undef CMX
	return m;
}
/* (pieces drawn into the bound target, added: as chains (ph_beamc) or one by one (prog); halo: the glass's glow's shape) */
static void ph_pieces (GLuint prog, const float *b, int n, float w, float h, int halo, const float *hs, int slot)
{
	if (ph_chain < 0) ph_chain = !(getenv ("VX_CHAIN") && !atoi (getenv ("VX_CHAIN")));
	const int ch = ph_chain && ph_beamc && prog == ph_beam;
	int m = n; double sq = 0;
	if (ch) { if ((size_t) n * 24 > ph_cbufn) { free (ph_cbuf); ph_cbufn = (size_t) n * 24 + 4096; ph_cbuf = malloc (ph_cbufn * sizeof (float)); }
		m = ph_chains (b, n, ph_cbuf, ph_stat ? &sq : NULL); b = ph_cbuf; prog = ph_beamc; }
	glUseProgram_ (prog); glUniform2f_ (ph_ul (prog, "sz"), w, h);
	if (prog != ph_cap) { PU1I (prog, "own", ph_own_on); if (ch) glUniform2f_ (ph_ul (prog, "rkc"), ph_rk, ph_rc); PU1I (prog, "halo", halo); if (halo) glUniform2f_ (ph_ul (prog, "hsh"), hs[0], hs[1]); }
	glBindVertexArray_ (ph_vao); glBindBuffer_ (GL_ARRAY_BUFFER, ph_vbo);
	glBufferData_ (GL_ARRAY_BUFFER, (ptrdiff_t) ((size_t) m * 24 * sizeof (float)), b, GL_STREAM_DRAW);
	PHREP (glDrawArraysInstanced_ (GL_TRIANGLES, 0, 6, m));
	glBindBuffer_ (GL_ARRAY_BUFFER, 0);
	if (ph_stat && ch) { ph_cst[slot] += m; ph_cst[slot + 1] += sq / (w * h); }
}
/* (a small screen, 2026-12-26: the light's pieces that follow each other within a pixel or so - Vectrexians' round shapes, ~14000 pieces
 *  a picture, most of them a fraction of a pixel long at 480 x 613 - as one piece with their light together, from the first's start to
 *  the last's end. Only pieces of the same spot, in grey, moving, and only while every point between them stays within ph_mdev px of
 *  the one piece, their light's middle within that of its middle, and it is at most ph_mlen px long: less than such a screen can show. b: 24 floats each, in place; returns how many.
 *  A Raspberry Pi's GPU only; VX_MERGE=0: none, =px,px: the two limits - tests) */
static float ph_mlen = -1, ph_mdev = 0.1f;
static int ph_merge (float *b, int n)
{
	int m = 0;
	for (int k = 0; k < n; ) {
		const float *f = b + (size_t) k * 24; float o[24]; memcpy (o, f, sizeof o); int j = 1;
		if (o[17] == o[18] && o[18] == o[19] && (o[0] != o[2] || o[1] != o[3])) {
			float w = o[17], wa = o[17] * o[22], z = o[23], px[16], py[16], cx = w * 0.5f * (o[2] - o[0]), cy = w * 0.5f * (o[3] - o[1]); px[0] = o[2]; py[0] = o[3];
			while (j < 16 && k + j < n) { const float *q = f + (size_t) j * 24;
				if (q[0] != px[j - 1] || q[1] != py[j - 1] || q[16] != o[16] || q[20] != o[20] || q[17] != q[18] || q[18] != q[19] || (q[0] == q[2] && q[1] == q[3])) break;
				const float dx = q[2] - o[0], dy = q[3] - o[1], L2 = dx * dx + dy * dy; if (L2 > ph_mlen * ph_mlen || L2 < 1e-6f) break;
				int ok = 1; for (int i = 0; i < j && ok; i++) { const float ex = px[i] - o[0], ey = py[i] - o[1]; float t = (ex * dx + ey * dy) / L2; t = t < 0 ? 0 : t > 1 ? 1 : t;
					const float gx = ex - t * dx, gy = ey - t * dy; ok = gx * gx + gy * gy <= ph_mdev * ph_mdev; }
				if (!ok) break;
				const float nw = w + q[17], nx = cx + q[17] * (0.5f * (q[0] + q[2]) - o[0]), ny = cy + q[17] * (0.5f * (q[1] + q[3]) - o[1]);
				const float mx = nx - 0.5f * dx * nw, my = ny - 0.5f * dy * nw; if (mx * mx + my * my > ph_mdev * ph_mdev * nw * nw) break;
				cx = nx; cy = ny; px[j] = q[2]; py[j] = q[3]; w += q[17]; wa += q[17] * q[22]; z += q[23]; j++; }
			if (j > 1) { o[2] = px[j - 1]; o[3] = py[j - 1]; o[17] = o[18] = o[19] = w; o[22] = w > 0 ? wa / w : o[22]; o[23] = z;
				o[4] = o[0]; o[5] = o[1]; o[6] = o[2]; o[7] = o[3]; } }
		memcpy (b + (size_t) m++ * 24, o, sizeof o); k += j; }
	return m;
}
/* (each piece's light against its own line's peak there - PH_FS_BEAM's own way -, into o[23]: the line's peak the light it lays down over
 *  a spot's width, sqrt(2 pi) sigma, along it round the piece's middle - a long piece's own, for the short pieces of a round shape or a
 *  line's ends their neighbours' with it. Pieces that follow each other, each from where the last ended; a resting beam: all of its
 *  pieces at that place. Returns 0 when a piece has a colour (the 3D Imager): the picture as before) */
static int ph_own (float *b, int n)
{
	for (int k = 0; k < n; k++) { const float *o = b + (size_t) k * 24; if (o[17] != o[18] || o[18] != o[19]) return 0; }
	#define PO(i) (b + (size_t) (i) * 24)
	#define PLEN(o) sqrtf (((o)[2] - (o)[0]) * ((o)[2] - (o)[0]) + ((o)[3] - (o)[1]) * ((o)[3] - (o)[1]))
	for (int k = 0; k < n; k++) { float *o = PO (k); const float sg = o[20], L = PLEN (o), W = o[17]; o[23] = 0; if (!(W > 0)) continue;
		if (L < 1e-3f) { float e = W;
			for (int d = -1; d <= 1; d += 2) for (int j = k + d; j >= 0 && j < n; j += d) { const float *q = PO (j); if (PLEN (q) >= 1e-3f || fabsf (q[0] - o[0]) > 0.05f || fabsf (q[1] - o[1]) > 0.05f) break; e += q[17]; }
			o[23] = W / (1.177f * e); continue; }
		const float hw = 1.2533f * sg; float e = L > 2 * hw ? W * 2 * hw / L : W;
		if (L < 2 * hw) for (int d = -1; d <= 1; d += 2) { float left = hw - 0.5f * L, x = d > 0 ? o[2] : o[0], y = d > 0 ? o[3] : o[1];
			for (int j = k + d; j >= 0 && j < n && left > 0; j += d) { const float *q = PO (j); if (fabsf ((d > 0 ? q[0] : q[2]) - x) > 0.02f || fabsf ((d > 0 ? q[1] : q[3]) - y) > 0.02f || q[20] != sg) break;
				const float l = PLEN (q); if (l < 1e-3f) continue; e += l > left ? q[17] * left / l : q[17]; left -= l; x = d > 0 ? q[2] : q[0]; y = d > 0 ? q[3] : q[1]; } }
		o[23] = W / (1.041f * e); }
	/* (a short dash with a resting spot at its ends - the raster text of Last Human, Mine Storm - is one core, not three on top of each
	 *  other: each counts by its share of what the others of its stroke lay down at its middle. A brighter neighbour as one alike: a
	 *  faint line beside its bright corner spot keeps its white core) */
	static float *sh; static int shn; if (n > shn) { free (sh); shn = n + 1024; sh = malloc (shn * sizeof (float)); } if (!sh) return 1;
	for (int k = 0; k < n; k++) { const float *o = PO (k); const float sg = o[20], mx = 0.5f * (o[0] + o[2]), my = 0.5f * (o[1] + o[3]), L = PLEN (o), r2 = 6.25f * sg * sg; sh[k] = 1.0f;
		if (!(o[17] > 0) || L > 5 * sg) continue; const int dot = L < 1e-3f; const float pk = o[17] / o[23];
		for (int d = -1; d <= 1; d += 2) { int same = 1; for (int j = k + d, c = 0; j >= 0 && j < n && c < 8; j += d, c++) { const float *q = PO (j); if (!(q[17] > 0)) continue;
			const float dx = q[2] - q[0], dy = q[3] - q[1], l2 = dx * dx + dy * dy; const int qd = l2 < 1e-6f; float t = qd ? 0 : ((mx - q[0]) * dx + (my - q[1]) * dy) / l2; t = t < 0 ? 0 : t > 1 ? 1 : t;
			const float ex = q[0] + t * dx - mx, ey = q[1] + t * dy - my, e2 = ex * ex + ey * ey; if (e2 > r2) break; if (dot && qd && same && e2 < 0.005f) continue; same = 0;
			if (!dot && !qd) continue;   /* (moving pieces of one line: in its peak already) */
			const float x = e2 / (1.8387f * sg * sg), pq = q[17] / q[23]; float w = expf (-x * sqrtf (sqrtf (x))); if (!qd && (t <= 0 || t >= 1)) w *= 0.5f;   /* (a line's end: half its light) */
			sh[k] += (pq < pk ? pq / pk : 1.0f) * w; if (!qd) break; } } }
	for (int k = 0; k < n; k++) PO (k)[23] /= sh[k];
	#undef PO
	#undef PLEN
	return 1;
}
/* (a small picture: the blue edge a little whiter, evenly - the rule before took the pixel beside a thin line's crest for its crest on
 *  screens under ~1300 px across, so its blue was fainter there; measured on Spike, Mine Storm III, Veccy Road and Berzerk, 480 - 1600 px
 *  across, blue less red over the lit pixels: as before at each size) */
static float ph_olift (void) { const float x = 1.0f - ph_fh / 1720.0f; return x > 0 ? 0.78f * x : 0.0f; }
static int ph_frame (int npl, double dt, int glow, int after, int shot)
{
	const int beam = bt_gpu && ph_beam && ph_sat; if (beam) glow = 0;   /* (the beam on the phosphor: the glass's glow is in the light itself) */
	if (!ph_ok) return 0;
	ph_prof_begin (); PHQ (0);
	if (vx_gprof_now) ph_t0 = vt_wall ();
	if (FW != ph_w || FH != ph_h || !ph_made || fx_ps != ph_ps_made || fx_lh != ph_lh_made || (vx_hdr_peak > 1.0f || vx_hdr_lift > 1.5f) != ph_hdr_made) { ph_size (); if (!ph_ok) return 0; }
	const int scaled = ph_pw != FW || ph_ph != FH || ph_fw != FW; const float ls = (float) ph_fw / FW;   /* (the lines' scale: Basic) */
	const int cur = ph_i, prv = ph_i ^ 1; ph_i ^= 1;
	const int ex_mode = ph_ex_mode, ex_n = ph_ex_mode ? ph_ex_n : 0, ntot = npl + ex_n; ph_ex_mode = ph_ex_n = 0;
	if (ex_n && !ph_E) ph_E = ph_tex (ph_fw, ph_fh, GL_RGBA16F, GL_RGBA, GL_FLOAT, GL_LINEAR, NULL);
	/* the pieces: 24 floats each */
	if ((size_t) ntot * 24 > ph_bufn) { free (ph_buf); ph_bufn = (size_t) ntot * 24 + 4096; ph_buf = malloc (ph_bufn * sizeof (float)); }
	for (int k = 0; k < ntot; k++) { const pline *q = &pl[k]; float *o = ph_buf + (size_t) k * 24; const float ox = (float) (q->to * EW);
		o[0] = q->ax + ox; o[1] = q->ay; o[2] = q->bx + ox; o[3] = q->by;
		o[4] = q->x0 + ox; o[5] = q->y0; o[6] = q->x1 + ox; o[7] = q->y1;
		o[8] = q->n0x; o[9] = q->n0y; o[10] = q->c0 + q->n0x * ox; o[11] = (q->cut & 1) ? 1.0f : 0.0f;
		o[12] = q->n1x; o[13] = q->n1y; o[14] = q->c1 + q->n1x * ox; o[15] = (q->cut & 2) ? 1.0f : 0.0f;
		o[16] = q->R; o[17] = q->r; o[18] = q->g; o[19] = q->b; o[20] = q->k2; o[21] = q->hx; o[22] = beam ? q->ag : 0; o[23] = 0;
		if (beam) { if (ls != 1.0f) { for (int i = 0; i < 8; i++) o[i] *= ls; float sw = q->k2 * ls; if (sw < 0.5f) { const float f = (sw / 0.5f) * (sw / 0.5f); o[17] *= f; o[18] *= f; o[19] *= f; sw = 0.5f; }
			o[20] = sw; } o[16] = ph_rk * o[20] + ph_rc; o[21] = 0; continue; }
		if (ls != 1.0f) { for (int i = 0; i < 8; i++) o[i] *= ls; o[10] *= ls; o[14] *= ls;
			float sw = sqrtf (0.5f / q->k2) * ls; if (sw < 0.5f) { o[17] *= sw / 0.5f; o[18] *= sw / 0.5f; o[19] *= sw / 0.5f; o[21] *= sw / 0.5f; sw = 0.5f; }
			o[16] = sw * 3.0f; o[20] = 0.5f / (sw * sw); } }
	glDisable_ (GL_DEPTH_TEST); glDisable_ (GL_SCISSOR_TEST); glDisable_ (GL_CULL_FACE); glDisable_ (GL_STENCIL_TEST);
	/* (a small screen's: the pieces joined - each pass's own) */
	int pn[2] = { npl, ex_n };
	if (ph_mlen < 0) { ph_mlen = ph_v3d () ? 1.0f : 0.0f; const char *z = getenv ("VX_MERGE"); if (z) { ph_mlen = 0; sscanf (z, "%f,%f", &ph_mlen, &ph_mdev); } }
	int own[2] = { 0, 0 }; { static int on = -1; if (on < 0) on = !(getenv ("VX_OWN") && !atoi (getenv ("VX_OWN")));   /* (VX_OWN=0: the colour as before 2026-12-27) */
	  if (beam && on && vx_tint_mode == 4 && !getenv ("VX_TINTMODE")) { own[0] = ph_own (ph_buf, npl); if (ex_n) own[1] = ph_own (ph_buf + (size_t) npl * 24, ex_n); } }
	if (beam && ph_mlen > 0) { pn[0] = ph_merge (ph_buf, npl); if (ex_n) pn[1] = ph_merge (ph_buf + (size_t) npl * 24, ex_n); }
	/* the fresh light */
	if (beam && !ph_L) { ph_made = 0; ph_size (); if (!ph_ok) return 0; }
	const GLuint capp = beam ? ph_beam : ph_cap;
	for (int pass = 0; pass < (ex_n ? 2 : 1); pass++) {   /* (the picture; then, Smooth motion, the game frame's own lines for the afterglow) */
	const int p0 = pass ? npl : 0, pc = pass ? ex_n : npl; const GLuint dstF = pass ? ph_E : ph_F[cur];
	ph_target (beam ? ph_L : dstF, 0, 0, ph_fw, ph_fh); glClearColor_ (0, 0, 0, 0); glClear_ (GL_COLOR_BUFFER_BIT);
	if (pc) {
		glEnable_ (GL_BLEND); glBlendFunc_ (GL_ONE, GL_ONE);
		ph_own_on = own[pass]; ph_pieces (capp, ph_buf + (size_t) p0 * 24, pn[pass], (float) ph_fw, (float) ph_fh, 0, NULL, pass ? 6 : 0); ph_own_on = 0;
		if (ph_stat) ph_stat_add (ph_buf + (size_t) p0 * 24, pn[pass], pass ? 6 : 0, (float) ph_fw * ph_fh);
		glDisable_ (GL_BLEND);
	}
	if (!pass) PHQ (1);
	if (beam) {
		/* the glass's glow: every piece once more, wide and faint (BT_HALO_F of its light, sigma BT_HALO_S units) - into an image the
		 * glow's size (so smooth a light needs no more; at the picture's size it was most of the lines' cost), read into the light below */
		const float hx = (float) ph_hw / FW, hy = (float) ph_hh / FH, hm = 0.5f * (hx + hy), hf = (float) (BT_HALO_F / (1.0 - BT_HALO_F));
		/* (Bright widens the spot, its peak kept (build_lines): the piece's light x BL_WIDTH^2 - the glass's glow is the light of the spot as
		 *  measured, as the PC's (vecrender.py _build_np: the glow's piece from the light before the widening). It came 1.7 x the PC's) */
		const double bw = look_width (); const float bwk = vx_bright > 0.0f ? (float) (1.0 / (bw * bw)) : 1.0f;
		if ((size_t) ntot * 24 > ph_hbufn) { free (ph_hbuf); ph_hbufn = (size_t) ntot * 24 + 4096; ph_hbuf = malloc (ph_hbufn * sizeof (float)); }
		/* (pieces that follow each other along one straight line - a line's ends and middle, its caps, the tube's segments - as one
		 *  piece with their light together: over the glow's width, 2.5 units, where along half a unit the light sat shows nothing - a
		 *  third of the glow's pieces to draw, its caps and ends together, a short dash one piece - within one unit) */
		int nh_ = 0, mh = 0; float ma[2] = { 0, 0 }, mb[2] = { 0, 0 }, mc[3] = { 0, 0, 0 }, ms = 0, ml = 0, md[2] = { 0, 0 }; int mt = 0;
		for (int k = p0; k <= p0 + pc; k++) { const pline *q = k < p0 + pc ? &pl[k] : NULL; if (q && !(q->hx > 0)) continue;
			float len = 0, dx = 0, dy = 0, f = 0; int join = 0;
			if (q) { dx = q->bx - q->ax; dy = q->by - q->ay; len = sqrtf (dx * dx + dy * dy); if (len > 1e-3f) { dx /= len; dy /= len; }
				f = (q->k2 / q->hx) * (q->k2 / q->hx) * hf * bwk;
				join = mh && q->to == mt && q->hx == ms && fabsf (q->ax - mb[0]) < 0.75f && fabsf (q->ay - mb[1]) < 0.75f && ml + len < 0.4f * ms
				       && ((len <= 1e-3f && ml <= 1e-3f) || (len > 1e-3f && ml > 1e-3f && (ph_mlen > 0 || dx * md[0] + dy * md[1] > 0.995f))); }   /* (a spot's glow fades out from it, a line's is a Gaussian: spots with spots, moving pieces with moving ones) */
			if (join) { if (len > 1e-3f) { if (ml <= 1e-3f) { md[0] = dx; md[1] = dy; } mb[0] = q->bx; mb[1] = q->by; ml += len; }
				mc[0] += q->r * f; mc[1] += q->g * f; mc[2] += q->b * f; continue; }
			if (mh) { float *o = ph_hbuf + (size_t) nh_++ * 24; const float ox = (float) (mt * EW);
				float sh = ms * hm; const float c = sh < 0.5f ? (sh / 0.5f) * (sh / 0.5f) : 1.0f; if (sh < 0.5f) sh = 0.5f;
				o[0] = o[4] = (ma[0] + ox) * hx; o[1] = o[5] = ma[1] * hy; o[2] = o[6] = (mb[0] + ox) * hx; o[3] = o[7] = mb[1] * hy;
				for (int i = 8; i < 16; i++) o[i] = 0;
				o[16] = ph_rk * sh + ph_hrc; o[17] = mc[0] * c; o[18] = mc[1] * c; o[19] = mc[2] * c; o[20] = sh; o[21] = o[22] = o[23] = 0; mh = 0; }
			if (q) { mh = 1; mt = q->to; ms = q->hx; ma[0] = q->ax; ma[1] = q->ay; mb[0] = q->bx; mb[1] = q->by; ml = len; md[0] = dx; md[1] = dy;
				mc[0] = q->r * f; mc[1] = q->g * f; mc[2] = q->b * f; } }
		if (ph_stat) ph_stat_add (ph_hbuf, nh_, pass ? 9 : 3, (float) ph_hw * ph_hh);
		ph_target (ph_H, 0, 0, ph_hw, ph_hh); glClearColor_ (0, 0, 0, 0); glClear_ (GL_COLOR_BUFFER_BIT);
		if (nh_) {
			glEnable_ (GL_BLEND); glBlendFunc_ (GL_ONE, GL_ONE);
			static float hs[2] = { BT_HALO_A, BT_HALO_N }; static int rd; if (!rd) { rd = 1; const char *z = getenv ("VX_HALOSHAPE"); if (z) sscanf (z, "%f,%f", &hs[0], &hs[1]); }
			ph_pieces (ph_beam, ph_hbuf, nh_, (float) ph_hw, (float) ph_hh, 1, hs, pass ? 9 : 3);
			glDisable_ (GL_BLEND); }
		if (!pass) PHQ (2);
		/* the light as the screen's values: the exposure, the tube's white (BT_TINT, moved with the White balance) */
		{ float tg[3], t0[3], tn[3], mx = 0; static const float BT_TINT[3] = { 0.65f, 0.86f, 1.0f };
		  white_gain (opt_white, tg); white_gain (12000.0, t0);
		  for (int k = 0; k < 3; k++) { tn[k] = BT_TINT[k] * tg[k] / t0[k]; if (tn[k] > mx) mx = tn[k]; }
		  glBindVertexArray_ (g_vao); ph_target (dstF, 0, 0, ph_fw, ph_fh); glUseProgram_ (ph_sat); PU1I (ph_sat, "own", own[pass]);
		  { static float ol = -2; if (ol == -2) { const char *z = getenv ("VX_OWNLIFT"); ol = z ? (float) atof (z) : -1; } PU1F (ph_sat, "olift", ol >= 0 ? ol : ph_olift ()); }
		  ph_bind (ph_sat, "lt", 0, ph_L); ph_bind (ph_sat, "ht", 1, ph_H);
		  PU1F (ph_sat, "k", (float) (BT_EXPO * BT_SPOT / pow (OV_LINE_GAIN, 2.2) * pow (look_gain (), 2.2)));
		  PU1F (ph_sat, "hk", (float) pow (look_gain (), -2.2));   /* (Medium, Bright: the glass's glow as the Vectrex look's - only the lines lifted, the owner 2026-11-27) */   /* (Bright, Medium: the tube's light lifted here - all that comes of it with it) */   /* (the PC's screen value / OV_LINE_GAIN: the scale the phosphor and the sheet work in) */
		  glUniform3f_ (ph_ul (ph_sat, "tint"), tn[0] / mx, tn[1] / mx, tn[2] / mx);
		  { /* (the glow bluer than the core - the owner, 2026-11-22: next to the tube the phone's vectors looked greenish; BT_GLOW x the tube's white) */
		    static float gt[3] = { BT_GLOW_R, BT_GLOW_G, 1.0f }; static int rd; if (!rd) { rd = 1; const char *z = getenv ("VX_GLOWTINT"); if (z) sscanf (z, "%f,%f,%f", &gt[0], &gt[1], &gt[2]); }
		    glUniform3f_ (ph_ul (ph_sat, "tintg"), tn[0] / mx * gt[0], tn[1] / mx * gt[1], tn[2] / mx * gt[2]);
		    { static int tme = -2; static float tq[4] = { 10.0f, 0.0f, 0.0f, 0.058f }, tde = -1.0f;   /* (the colour by the excitation - PH_FS_SAT; tests: VX_TINTMODE, VX_TINTQ=eref,-,-,qmin, VX_TINTDIM=K) */
		      if (tme == -2) { const char *z = getenv ("VX_TINTMODE"); tme = z ? atoi (z) : -1; z = getenv ("VX_TINTQ"); if (z) sscanf (z, "%f,%f,%f,%f", &tq[0], &tq[1], &tq[2], &tq[3]); z = getenv ("VX_TINTDIM"); if (z) tde = (float) atof (z); }
		      glUniform1i_ (ph_ul (ph_sat, "tm"), tme >= 0 ? tme : vx_tint_mode); glUniform4f_ (ph_ul (ph_sat, "tq"), tq[0], tq[1], tq[2], tq[3]);
		      { const float td = tde >= 0 ? tde : vx_tint_k; float d[3], dm = 0;
		        /* (the faintest lines' white: the tube's own (td 0) - the bright lines' core colour, no extra blue -, or a white of td K on
		         *  the blackbody's line (the tube's white sits a little green of it); moved with the White balance setting as the tube's) */
		        if (td <= 0) { const float x = -td; for (int c = 0; c < 3; c++) d[c] = tn[c] / mx * (1.0f - x + x * gt[c]); dm = 1; }   /* (0: the tube's white; -x: x of the glow's extra blue, its hue kept - the owner, 2026-11-25: any warmer white looked green) */
		        else { float wd[3]; white_gain (td, wd); for (int c = 0; c < 3; c++) { d[c] = wd[c] * tg[c] / t0[c]; if (d[c] > dm) dm = d[c]; } }
		        glUniform3f_ (ph_ul (ph_sat, "tdim"), d[0] / dm, d[1] / dm, d[2] / dm); }
		      { /* (tm 4: the core and the halo by the choice - vx_tint_k 1 15000 K core, today's blue halo; 2 white core, today's blue
		         *  halo, thin; 3 the same, wide; 4 white, a deeper blue (the glow's tint twice), thin; 5 that, wide; 6 that, wide and 1.4 x
		         *  its light - above white on an HDR screen. The white: the screen's, moved with the White balance setting) */
		        float w15[3], c[3], h[3], m15 = 0, wm = 0, wt[3]; white_gain (15000.0, w15);
		        for (int i = 0; i < 3; i++) { w15[i] *= tg[i] / t0[i]; if (w15[i] > m15) m15 = w15[i]; wt[i] = tg[i] / t0[i]; if (wt[i] > wm) wm = wt[i]; }
		        const int sel = (int) (vx_tint_k + 0.5f); const int deep = sel >= 4, wide = sel == 3 || sel >= 5, xwide = sel == 12;
		        /* (7-12, the owner 2026-11-25 - the bright blue glow the most promising: its light 1.4 / 1.7 / 2 / 2.5 / 3 x, and 2 x wider) */
		        static const float GAIN[13] = { 1, 1, 1, 1, 1, 1, 1.4f, 1.4f, 1.7f, 2.0f, 2.5f, 3.0f, 2.0f };
		        for (int i = 0; i < 3; i++) { const float tw = tn[i] / mx;
		          c[i] = sel == 1 ? w15[i] / m15 : wt[i] / wm;
		          h[i] = tw * gt[i] * (deep ? gt[i] : 1.0f) * GAIN[sel < 0 ? 0 : sel > 12 ? 12 : sel]; }
		        glUniform3f_ (ph_ul (ph_sat, "tcore"), c[0], c[1], c[2]); glUniform3f_ (ph_ul (ph_sat, "thalo"), h[0], h[1], h[2]);
		        glUniform2f_ (ph_ul (ph_sat, "thr"), xwide ? 0.25f : wide ? 0.15f : 0.08f, xwide ? 0.9f : wide ? 0.75f : 0.4f); } }
		    PU1F (ph_sat, "gs", (float) (OV_LINE_GAIN / look_gain ())); }   /* (as a screen value of the Vectrex look) */ glUniform2f_ (ph_ul (ph_sat, "sz"), (float) ph_fw, (float) ph_fh);
		  PHREP (glDrawArrays_ (GL_TRIANGLES, 0, 3)); }
	}
	}
	PHQ (3); PHT (0);
	glBindVertexArray_ (g_vao);
	/* the phosphor: the afterglow's parts (into the other pair), what it shows */
	{ extern float vx_trail_mul; const float tk = (ov && ov_on && !sheet_file ? opt_trail_k : opt_trail_k0) * vx_trail_mul;
	  /* (the afterglow's two parts - vecrender.py PHOS_A, on every system) */
	  const float a1 = PHOS_A1 * tk, a2 = PHOS_A2 * tk, ta1 = PHOS_T1 * opt_trail, ta2 = PHOS_T2 * opt_trail;
	  const float kd1 = expf (-(float) dt / ta1), kd2 = expf (-(float) dt / ta2);
	  /* (the faint afterglow lift: its own programs, only while it is on - its knee a share of the afterglow's brightest, acap: the same
	   *  trails lifted in every look and with HDR) */
	  GLuint pu = ph_upd, pc = ph_comp; float fg0 = 0.0f;
	  if (vx_trail_faint > 1.0f) {
		if (!ph_fltry) { ph_fltry = 1; ph_updf = ph_progx (GPU_VS, PH_FL_ON, PH_FS_UPD); ph_compf = ph_progx (GPU_VS, PH_FL_ON, PH_FS_COMP); }
		if (ph_updf && ph_compf) { pu = ph_updf; pc = ph_compf; }
		static float g0 = -1.0f; if (g0 < 0.0f) { const char *z = getenv ("VX_FAINTG0"); g0 = z && atof (z) > 0.0 ? (float) atof (z) : TRAIL_FAINT_G0; }
		fg0 = g0 * (beam ? 1.0f / 1.6f : 1.0f); }
	  if (scaled) ph_target (ph_G1[cur], ph_G2[cur], 0, ph_pw, ph_ph); else ph_target (ph_G1[cur], ph_G2[cur], ph_S, FW, FH);
	  glUseProgram_ (pu); glUniform2f_ (ph_ul (pu, "gs"), (float) ph_pw, (float) ph_ph);
	  PU1F (pu, "pex", ex_mode && !ex_n ? 0.0f : 1.0f);
	  ph_bind (pu, "fc", 0, ph_F[cur]); ph_bind (pu, "fp", 1, ex_n ? ph_E : ph_F[prv]); ph_bind (pu, "g1t", 2, ph_G1[prv]); ph_bind (pu, "g2t", 3, ph_G2[prv]);
	  PU1F (pu, "a1", a1); PU1F (pu, "a2", a2); PU1F (pu, "t1", ta1); PU1F (pu, "t2", ta2); PU1F (pu, "dtv", (float) dt);
	  /* (the afterglow starts at the leaving light's age (its alpha: libretro_vx.c wl_from) + this refresh - vecrender.py GLOW_COMMON;
	   *  Smooth motion's game-frame lines (ph_E): one refresh, as before. VX_PHAGE=0: one refresh always - the core before 2026-11-23) */
	  { static int ua = -1; if (ua < 0) ua = !(getenv ("VX_PHAGE") && !atoi (getenv ("VX_PHAGE")));
	    PU1F (pu, "usea", beam && ua && (!ex_n || ph_model ()) ? 1.0f : 0.0f); }   /* (the fitted model: the game-frame lines' own age too - libretro_vx.c sm_tpic) */
	  PU1F (pu, "fak", beam ? 0.0f : 1.0f);
	  { static int hp = -1; if (hp < 0) hp = !(getenv ("VX_AGHUE") && !atoi (getenv ("VX_AGHUE")));   /* (VX_AGHUE=0: channel by channel - before 2026-11-26) */
	    PU1I (pu, "hp", beam && hp); }
	  PU1F (pu, "acap", beam ? 1.0f / 1.6f : 1.0f);   /* (the afterglow's brightest: a line's - the PC's PHOS_ACAP, 1.0 as a screen value; the values here are 1.6 x smaller. The Vectrex look's in every look - lg) */
	  PU1F (pu, "lg", beam ? (float) (1.0 / (look_gain () * look_width ())) : 1.0f);   /* (and the wider beam's extra light: without it Bright's afterglow 1.38 x the Vectrex look's) */
	  PU1F (pu, "kd1", kd1); PU1F (pu, "kd2", kd2); PU1I (pu, "after", after);
	  { ph_rlm = ph_model (); PU1I (pu, "rlm", ph_rlm); PU1F (pu, "exs", ex_n ? 1.0f : 0.0f); PU1F (pu, "bsr", AG_WIDE * 1.41421f * 134.0f * (float) ph_ph / (float) SHEET_H); }
	  if (pu != ph_upd) { PU1F (pu, "fl", vx_trail_faint); PU1F (pu, "fg0", fg0); }
	  glDrawArrays_ (GL_TRIANGLES, 0, 3);
	  if (scaled) { ph_target (ph_S, 0, 0, FW, FH); glUseProgram_ (pc);
		ph_bind (pc, "fc", 0, ph_F[cur]); ph_bind (pc, "g1t", 1, ph_G1[cur]); ph_bind (pc, "g2t", 2, ph_G2[cur]);
		PU1I (pc, "after", after); PU1I (pc, "rlm", ph_rlm); PU1F (pc, "fak", beam ? 0.0f : 1.0f); if (pc != ph_comp) { PU1F (pc, "fl", vx_trail_faint); PU1F (pc, "fg0", fg0); } glUniform2f_ (ph_ul (pc, "sz"), (float) FW, (float) FH); glDrawArrays_ (GL_TRIANGLES, 0, 3); } }
	PHQ (4); PHT (1);
	/* the glow: down, across, up and down (glow_blur's Gaussian) */
	if (glow) {
		const int gd = 2 * S, nf = 2 * gd; double vd = 0;
		for (int i = 0; i < nf; i++) { static const float k4[4] = { 1, 3, 3, 1 }; double w = k4[i / S] / (8.0 * S), p = i - 2 * S + 0.5; vd += w * p * p; }
		const double sg = (fx_passes >= 2 ? GLOW_WSIG : 7.182) * FH / (0.924 * GLOW_WPH), vu = gd * gd / 6.0, v = sg * sg - vd - vu;
		const double sc = sqrt (v > 0.0625 * gd * gd ? v : 0.0625 * gd * gd) / gd;
		int n = (int) ceil (3.0 * sc); if (n > 31) n = 31; float w[63]; double t = 0;
		for (int k = -n; k <= n; k++) { w[k + n] = (float) exp (-0.5 * k * k / (sc * sc)); t += w[k + n]; }
		for (int k = 0; k <= 2 * n; k++) w[k] = (float) (w[k] / t);
		const int lin = g_bl_lin && ph_down2 && ph_blurl && !(getenv ("VX_GLOWOLD") && atoi (getenv ("VX_GLOWOLD")));   /* (the GPU's filter: fewer reads, the same glow) */
		if (lin && S == 2) { ph_target (ph_B[0], 0, 0, ph_gw, ph_gh); glUseProgram_ (ph_down2); ph_bind (ph_down2, "src", 0, ph_S);
			glTexParameteri_ (GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR); glTexParameteri_ (GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
			glDrawArrays_ (GL_TRIANGLES, 0, 3);
			glBindTexture_ (GL_TEXTURE_2D, ph_S); glTexParameteri_ (GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST); glTexParameteri_ (GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST); }
		else { ph_target (ph_B[0], 0, 0, ph_gw, ph_gh); glUseProgram_ (ph_down); ph_bind (ph_down, "src", 0, ph_S);
			PU1I (ph_down, "s", S); PU1I (ph_down, "gd", gd); glUniform2i_ (ph_ul (ph_down, "lim"), FW - 1, FH - 1);
			glDrawArrays_ (GL_TRIANGLES, 0, 3); }
		if (lin) { float pw[32], po[32]; int m = 0;
			for (int k = -n; k <= n; k += 2, m++) { const float w1 = w[k + n], w2 = k + 1 <= n ? w[k + 1 + n] : 0.0f; pw[m] = w1 + w2; po[m] = (float) k + w2 / (w1 + w2); }
			glUseProgram_ (ph_blurl); glUniform1fv_ (ph_ul (ph_blurl, "w"), m, pw); glUniform1fv_ (ph_ul (ph_blurl, "o"), m, po); PU1I (ph_blurl, "m", m);
			for (int pass = 0; pass < 2; pass++) {
				ph_target (ph_B[pass ^ 1], 0, 0, ph_gw, ph_gh); ph_bind (ph_blurl, "src", 0, ph_B[pass]);
				glUniform2f_ (ph_ul (ph_blurl, "dir"), pass ? 0.0f : 1.0f, pass ? 1.0f : 0.0f); glDrawArrays_ (GL_TRIANGLES, 0, 3); } }
		else {
		glUseProgram_ (ph_blur); glUniform1fv_ (ph_ul (ph_blur, "w"), 2 * n + 1, w); PU1I (ph_blur, "n", n);
		glUniform2i_ (ph_ul (ph_blur, "lim"), ph_gw - 1, ph_gh - 1);
		for (int pass = 0; pass < 2; pass++) {
			ph_target (ph_B[pass ^ 1], 0, 0, ph_gw, ph_gh); ph_bind (ph_blur, "src", 0, ph_B[pass]);
			glUniform2i_ (ph_ul (ph_blur, "dir"), pass ? 0 : 1, pass ? 1 : 0); glDrawArrays_ (GL_TRIANGLES, 0, 3); } }
	}
	PHQ (5); PHT (2);
	/* the screen's values: through the sheet with its effects (gpu_ovfx.c), or as PH_FS_OUT */
	{ const int ovon = ov && ov_on && !sheet_file && ov_lm; if (ovon) ph_overlay ();
	  if (ovon && ph_ovm && ox_draw (glow, dt)) goto done;
	  ph_target (ph_P, 0, 0, FW, FH); glUseProgram_ (ph_out);
	  ph_bind (ph_out, "s", 0, ph_S); ph_bind (ph_out, "gt", 1, ph_B[0]); ph_bind (ph_out, "ovm", 2, ph_ovm); ph_bind (ph_out, "ova", 3, ph_ova);
	  const float gk = GLOW_K * (glow == 2 ? 2.0f : 1.0f);
	  PU1I (ph_out, "glow", glow); PU1I (ph_out, "ovon", ovon && ph_ovm); PU1I (ph_out, "wbon", wb_on && !beam); PU1I (ph_out, "beam", beam);
	  glUniform3f_ (ph_ul (ph_out, "tint"), gk * GLOW_TINT[0], gk * GLOW_TINT[1], gk * GLOW_TINT[2]);
	  glUniform3f_ (ph_ul (ph_out, "wbg"), wb_g[0], wb_g[1], wb_g[2]); glUniform3f_ (ph_ul (ph_out, "wbc"), wb_c[0], wb_c[1], wb_c[2]);
	  PU1F (ph_out, "bright", beam ? 1.0f : opt_bright); PU1F (ph_out, "grey", glass_grey); PU1F (ph_out, "dith", fx_dith ? 1.0 : 0.0); PU1F (ph_out, "hk", vx_hdr_peak > 1.0f ? vx_hdr_peak : 1.0f); PU1F (ph_out, "bgh", beam && vx_bright > 0.0f && vx_hdr_peak > 1.0f ? (float) look_gain () : 0.0f); PU1F (ph_out, "hl", beam ? 0.0f : vx_hdr_lift); PU1F (ph_out, "vs", vx_hdr_peak > 1.0f ? vx_hdr_vs : vx_hdr_vss); PU1F (ph_out, "lt", vx_hdr_lt); PU1F (ph_out, "sn", vx_hdr_sn); PU1F (ph_out, "gb", vx_hdr_gb);
	  glUniform2f_ (ph_ul (ph_out, "gsz"), (float) (ph_gw * 2 * S), (float) (ph_gh * 2 * S));
	  glDrawArrays_ (GL_TRIANGLES, 0, 3); }
done:
	PHQ (6); if (ph_prof == 2 && ph_qc) ph_tqp = 1;
	if (ph_stat && ++ph_sn % 300 == 0) { const double k = 1.0 / 300; fprintf (stderr, "phstat %dx%d (light %dx%d, glass glow %dx%d): pieces %.0f, quads %.3f pictures, lit %.3f | glass glow pieces %.0f, quads %.3f, lit %.3f | afterglow pieces %.0f, quads %.3f, lit %.3f | its glass glow %.0f, %.3f, %.3f\n",
		FW, FH, ph_fw, ph_fh, ph_hw, ph_hh, ph_st[0] * k, ph_st[1] * k, ph_st[2] * k, ph_st[3] * k, ph_st[4] * k, ph_st[5] * k, ph_st[6] * k, ph_st[7] * k, ph_st[8] * k, ph_st[9] * k, ph_st[10] * k, ph_st[11] * k);
		if (ph_cst[0] + ph_cst[3] > 0) fprintf (stderr, "phstat chains: light %.0f, their squares %.3f pictures | glass glow %.0f, %.3f | afterglow %.0f, %.3f | its glass glow %.0f, %.3f\n", ph_cst[0] * k, ph_cst[1] * k, ph_cst[3] * k, ph_cst[4] * k, ph_cst[6] * k, ph_cst[7] * k, ph_cst[9] * k, ph_cst[10] * k);
		memset (ph_st, 0, sizeof ph_st); memset (ph_cst, 0, sizeof ph_cst); }
	PHT (3);
	glActiveTexture_ (GL_TEXTURE0);
	if (shot) glReadPixels_ (0, 0, FW, FH, GL_RGBA, GL_UNSIGNED_BYTE, fb);   /* (test: the picture back, B G R A = the CPU's XRGB) */
	glBindVertexArray_ (0); glUseProgram_ (0); glBindFramebuffer_ (GL_FRAMEBUFFER, 0);
	return 1;
}
