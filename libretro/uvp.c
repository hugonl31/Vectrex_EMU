/* uvp.c - a Universal Vectrex Package (.uvp: tullulah's uvmc2-sdk, MIT - docs/uvp.md) played as it is: the desktop's
 * uvp.py in C, for the core (included by libretro_vx.c; RetroArch, the Android and iOS apps, EmuVR). Loading one
 * installs it on the UVMC2's card folder (<system>/vectrex_emu/uvmc2) as the card's own installer (installer.um2,
 * uvm2-sdk/uvm2_uvp.c) does - uvmc2/<name>.um2 and gamedata/<path> at the card's top, roms/<path> in roms/, the record
 * .uvp/<id>.toml (the manifest without its [[file]] list, then [installed] files / bytes) - and the installed .um2 is
 * what runs: the installer's list and uninstall know the game.
 * The package stays where it is; a file already on the card as the package has it is not written again (a second load
 * changes nothing, the card's image is not built anew). A new version takes away what the old one had and this one
 * does not, never roms/ (the card's romset, not the game's). Stored entries, and deflated ones (stb_image's zlib) for a
 * package zipped again by hand. */
static uint32_t uvp_crc_tab[256];
static uint32_t uvp_crc (uint32_t c, const unsigned char *p, size_t n)
{
	if (!uvp_crc_tab[1]) for (uint32_t i = 0; i < 256; i++) { uint32_t k = i; for (int j = 0; j < 8; j++) k = k & 1 ? 0xEDB88320u ^ (k >> 1) : k >> 1; uvp_crc_tab[i] = k; }
	c = ~c; while (n--) c = uvp_crc_tab[(c ^ *p++) & 0xff] ^ (c >> 8);
	return ~c;
}
static int uvp_prefix (const char *s, const char *p)   /* (s starts with p, case ignored) */
{
	for (; *p; s++, p++) if (tolower ((unsigned char) *s) != tolower ((unsigned char) *p)) return 0;
	return 1;
}
static unsigned uvp_le16 (const unsigned char *p) { return (unsigned) (p[0] | p[1] << 8); }
static uint32_t uvp_le32 (const unsigned char *p) { return (uint32_t) p[0] | (uint32_t) p[1] << 8 | (uint32_t) p[2] << 16 | (uint32_t) p[3] << 24; }

typedef struct { char name[600], dst[600]; unsigned method; uint32_t crc, csize, usize, local; } uvp_ent;

static int uvp_safe (const char *r)                    /* (a path on the card: relative, '/' between, no '..') */
{
	if (!r[0] || r[0] == '/' || strchr (r, '\\') || strchr (r, ':')) return 0;
	for (const char *s = r; ; ) { const char *e = strchr (s, '/'); size_t k = e ? (size_t) (e - s) : strlen (s);
		if (!k || (k == 1 && s[0] == '.') || (k == 2 && s[0] == '.' && s[1] == '.')) return 0;
		if (!e) return 1; s = e + 1; }
}
static int uvp_dest (const char *in, char *out, size_t n)   /* (the UVMC2's places - uvm2_uvp.c's MAP) */
{
	static const char *const M[3][2] = { { "uvmc2/", "" }, { "gamedata/", "" }, { "roms/", "roms/" } };
	for (int i = 0; i < 3; i++) { size_t k = strlen (M[i][0]);
		if (!strncmp (in, M[i][0], k) && in[k]) return snprintf (out, n, "%s%s", M[i][1], in + k) < (int) n; }
	return 0;
}
/* (a string key of the manifest: [table] key = "value" or 'value'; [[file]] / [[entry]] tables skipped) */
static int uvp_key (const char *t, const char *table, const char *key, char *out, size_t n)
{
	int in = 0; size_t kl = strlen (key);
	for (const char *l = t; l && *l; l = strchr (l, '\n'), l = l ? l + 1 : NULL) {
		while (*l == ' ' || *l == '\t') l++;
		if (*l == '[') { if (l[1] == '[') in = 0; else { const char *e = strchr (l, ']'); size_t k = e ? (size_t) (e - l - 1) : 0;
				const char *s = l + 1; while (k && *s == ' ') { s++; k--; } while (k && s[k - 1] == ' ') k--;
				in = e && k == strlen (table) && !strncmp (s, table, k); } continue; }
		if (!in || strncmp (l, key, kl)) continue;
		const char *p = l + kl; while (*p == ' ' || *p == '\t') p++;
		if (*p++ != '=') continue;
		while (*p == ' ' || *p == '\t') p++;
		const char q = *p; if (q != '"' && q != '\'') continue;
		size_t o = 0; for (p++; *p && *p != q && *p != '\n' && o + 1 < n; p++) {
			if (q == '"' && *p == '\\' && (p[1] == '"' || p[1] == '\\')) p++;
			out[o++] = *p; }
		out[o] = 0; return 1; }
	return 0;
}
static int uvp_file_crc (const char *p, uint32_t size, uint32_t *crc)   /* (a file on the card: its CRC when its size is size) */
{
	sdc_st st; if (sdc_stat (p, &st) || (st.st_mode & S_IFMT) != S_IFREG || (unsigned long long) st.st_size != size) return 0;
	FILE *f = fopen (p, "rb"); if (!f) return 0;
	unsigned char *b = malloc (1 << 20); uint32_t c = 0; size_t k; int ok = b != NULL;
	while (ok && (k = fread (b, 1, 1 << 20, f)) > 0) c = uvp_crc (c, b, k);
	free (b); fclose (f); *crc = c; return ok;
}
static void uvp_remove (const char *fo, const char *rel)   /* (an old version's file, and the folders that leaves empty) */
{
	char p[2400]; snprintf (p, sizeof p, "%s" SEP "%s", fo, rel);
	for (char *q = p + strlen (fo) + 1; *q; q++) if (*q == '/') *q = SEP[0];
	if (remove (p)) return;
	for (char *s = strrchr (p, SEP[0]); s && s > p + strlen (fo); s = strrchr (p, SEP[0])) { *s = 0;
#ifdef _WIN32
		if (_rmdir (p)) break;
#else
		if (rmdir (p)) break;
#endif
	}
}

static const char *uvp_open (const char *path)          /* (the installed .um2 to run; NULL: not playable - said why) */
{
	static char out[2400];
	const char *bad = NULL; char why[700] = "";
	unsigned char *cd = NULL, *tail = NULL; char *man = NULL, *rec = NULL, *old = NULL; uvp_ent *ents = NULL; int ne = 0;
	char fo[1800], id[200], tg[600], game[600] = "";
	FILE *f = fopen (path, "rb");
	if (!f) { bad = "unreadable"; goto done; }
	/* the zip's directory (no zip64: a package is far smaller than 4 GB) */
	fseek (f, 0, SEEK_END); long long len = ftell (f);
	if (len < 22 || len > 0x7fffffffLL) { bad = "not a .uvp package"; goto done; }
	{ long tn = len < 65557 ? (long) len : 65557; tail = malloc ((size_t) tn); fseek (f, (long) (len - tn), SEEK_SET);
	  if (!tail || fread (tail, 1, (size_t) tn, f) != (size_t) tn) { bad = "unreadable"; goto done; }
	  long i = tn - 22; while (i >= 0 && uvp_le32 (tail + i) != 0x06054b50u) i--;
	  if (i < 0) { bad = "not a .uvp package (not a zip)"; goto done; }
	  const uint32_t n = uvp_le16 (tail + i + 10), cs = uvp_le32 (tail + i + 12), co = uvp_le32 (tail + i + 16);
	  if (n > 100000 || (long long) co + cs > len) { bad = "a damaged package"; goto done; }
	  cd = malloc (cs ? cs : 1); ents = calloc (n ? n : 1, sizeof *ents); fseek (f, (long) co, SEEK_SET);
	  if (!cd || !ents || fread (cd, 1, cs, f) != cs) { bad = "unreadable"; goto done; }
	  for (uint32_t at = 0, k = 0; k < n; k++) {
		if (at + 46 > cs || uvp_le32 (cd + at) != 0x02014b50u) { bad = "a damaged package"; goto done; }
		const unsigned char *d = cd + at; const unsigned nl = uvp_le16 (d + 28);
		if (at + 46 + nl > cs || nl >= sizeof ents->name) { bad = "a damaged package"; goto done; }
		uvp_ent *e = &ents[ne++]; memcpy (e->name, d + 46, nl); e->name[nl] = 0;
		e->method = uvp_le16 (d + 10); e->crc = uvp_le32 (d + 16); e->csize = uvp_le32 (d + 20); e->usize = uvp_le32 (d + 24); e->local = uvp_le32 (d + 42);
		at += 46 + nl + uvp_le16 (d + 30) + uvp_le16 (d + 32); } }
	/* an entry's bytes: start of its data */
#define UVP_START(e, st) do { unsigned char h_[30]; fseek (f, (long) (e)->local, SEEK_SET); \
		if (fread (h_, 1, 30, f) != 30 || uvp_le32 (h_) != 0x04034b50u) { bad = "a damaged package"; goto done; } \
		st = (long long) (e)->local + 30 + uvp_le16 (h_ + 26) + uvp_le16 (h_ + 28); } while (0)
	/* (a whole entry in memory - the manifest; a deflated file) */
#define UVP_READ(e, buf) do { long long st_; UVP_START (e, st_); fseek (f, (long) st_, SEEK_SET); \
		unsigned char *c_ = malloc ((e)->csize + 1u); if (!c_ || fread (c_, 1, (e)->csize, f) != (e)->csize) { free (c_); bad = "unreadable"; goto done; } \
		if ((e)->method == 0) buf = c_; \
		else if ((e)->method == 8) { int ol_ = 0; buf = (unsigned char *) stbi_zlib_decode_noheader_malloc ((const char *) c_, (int) (e)->csize, &ol_); free (c_); \
			if (!buf || (uint32_t) ol_ != (e)->usize) { free (buf); buf = NULL; bad = "a damaged package"; goto done; } } \
		else { free (c_); bad = "packed in a way this emulator cannot read"; goto done; } \
		if (uvp_crc (0, buf, (e)->usize) != (e)->crc) { free (buf); buf = NULL; bad = "a damaged package (a wrong checksum)"; goto done; } } while (0)
	{ uvp_ent *m = NULL; for (int k = 0; k < ne; k++) if (!strcmp (ents[k].name, "manifest.toml")) m = &ents[k];
	  if (!m || m->usize > (1u << 20)) { bad = "no manifest.toml in it: not a .uvp package"; goto done; }
	  unsigned char *b = NULL; UVP_READ (m, b);
	  if (!m->method) { b[m->usize] = 0; man = (char *) b; }   /* (stored: read with room for the 0; deflated: copied) */
	  else { man = malloc (m->usize + 1u); if (man) { memcpy (man, b, m->usize); man[m->usize] = 0; } free (b); if (!man) { bad = "out of memory"; goto done; } } }
	if (!uvp_key (man, "package", "id", id, sizeof id) || !uvp_safe (id) || strchr (id, '/')) { bad = "a package without an id"; goto done; }
	if (!uvp_key (man, "targets", "uvmc2", tg, sizeof tg)) { bad = "this package has no UVMC2 game"; goto done; }
	if (!uvp_dest (tg, game, sizeof game)) { bad = "its UVMC2 game is not in it"; goto done; }
	/* where each file goes */
	{ int found = 0; for (int k = 0; k < ne; k++) { uvp_ent *e = &ents[k]; size_t l = strlen (e->name);
		if (!l || e->name[l - 1] == '/' || !uvp_dest (e->name, e->dst, sizeof e->dst)) { e->dst[0] = 0; continue; }
		if (!uvp_safe (e->dst)) { snprintf (why, sizeof why, "a file with a bad path in it: %s", e->name); bad = why; goto done; }
		if (!strcmp (e->dst, game)) found = 1; }
	  if (!found) { bad = "its UVMC2 game is not in it"; goto done; } }
	/* the card folder: made when there is none (with the calibration that comes with the emulator, an old card's files) */
	{ const char *base = g_sys[0] ? g_sys : g_dir; char vd[1760]; snprintf (vd, sizeof vd, "%s" SEP "vectrex_emu", base);
	  snprintf (fo, sizeof fo, "%s" SEP "uvmc2", vd);
	  sdc_st st; if (sdc_stat (fo, &st)) { vx_mkdir (vd); uvm2_cal_force (base, g_dir); vx_mkdir (fo); }
	  if (sdc_stat (fo, &st) || (st.st_mode & S_IFMT) != S_IFDIR) { snprintf (why, sizeof why, "no card folder (%s)", fo); bad = why; goto done; } }
	/* the record, as the installer writes it */
	{ size_t cap = strlen (man) + 64; unsigned long long total = 0;
	  for (int k = 0; k < ne; k++) if (ents[k].dst[0]) { cap += strlen (ents[k].dst) + 4; total += ents[k].usize; }
	  rec = malloc (cap); if (!rec) { bad = "out of memory"; goto done; }
	  char *fl = strstr (man, "\n[[file]]"); size_t hl = fl ? (size_t) (fl - man) + 1 : strlen (man);
	  memcpy (rec, man, hl); size_t r = hl; r += (size_t) sprintf (rec + r, "\n[installed]\nfiles = [");
	  int first = 1; for (int k = 0; k < ne; k++) if (ents[k].dst[0]) { r += (size_t) sprintf (rec + r, "%s\"%s\"", first ? "" : ", ", ents[k].dst); first = 0; }
	  sprintf (rec + r, "]\nbytes = %llu\n", total); }
	char rp[2000]; snprintf (rp, sizeof rp, "%s" SEP ".uvp" SEP "%s.toml", fo, id);
	{ FILE *o = fopen (rp, "rb"); if (o) { fseek (o, 0, SEEK_END); long n = ftell (o); fseek (o, 0, SEEK_SET);
		old = n >= 0 && n < (4L << 20) ? malloc ((size_t) n + 1) : NULL; if (old) { old[fread (old, 1, (size_t) n, o)] = 0; } fclose (o); } }
	if (old) {                                            /* (a new version: the old one's files it no longer has) */
		char *ins = strstr (old, "\n[installed]"), *fl = ins ? strstr (ins, "files") : NULL, *lb = fl ? strchr (fl, '[') : NULL, *rbr = lb ? strchr (lb, ']') : NULL;
		for (char *q = lb; q && rbr && q < rbr; ) { char *a = strchr (q, '"'); if (!a || a > rbr) break; char *b = strchr (a + 1, '"'); if (!b || b > rbr) break;
			char o[600]; size_t k = (size_t) (b - a - 1); if (k < sizeof o) { memcpy (o, a + 1, k); o[k] = 0;
				const char *r = o[0] == '/' ? o + 1 : o; int keep = 0;
				for (int j = 0; j < ne && !keep; j++) if (ents[j].dst[0] && !vx_stricmp (ents[j].dst, r)) keep = 1;
				if (!keep && uvp_safe (r) && !uvp_prefix (r, "roms/")) uvp_remove (fo, r); }
			q = b + 1; } }
	/* the files: what is not there as the package has it */
	{ int wrote = 0;
	  for (int k = 0; k < ne; k++) { uvp_ent *e = &ents[k]; if (!e->dst[0]) continue;
		char dst[2400], tmp[2450]; snprintf (dst, sizeof dst, "%s" SEP "%s", fo, e->dst);
		for (char *q = dst + strlen (fo) + 1; *q; q++) if (*q == '/') *q = SEP[0];
		uint32_t c; if (uvp_file_crc (dst, e->usize, &c) && c == e->crc) continue;
		snprintf (tmp, sizeof tmp, "%s.uvp-part", dst); sdc_mkdirs (dst);
		FILE *o = fopen (tmp, "wb"); if (!o) { snprintf (why, sizeof why, "%s could not be written", e->dst); bad = why; goto done; }
		int ok = 1;
		if (e->method == 0) { long long st; UVP_START (e, st); fseek (f, (long) st, SEEK_SET);
			unsigned char *b = malloc (1 << 20); uint32_t left = e->usize, cc = 0; ok = b != NULL;
			while (ok && left) { size_t w = left < (1u << 20) ? left : (1u << 20); if (fread (b, 1, w, f) != w || fwrite (b, 1, w, o) != w) ok = 0;
				else { cc = uvp_crc (cc, b, w); left -= (uint32_t) w; } }
			free (b); if (ok && cc != e->crc) ok = 0; }
		else { unsigned char *b = NULL; UVP_READ (e, b); ok = fwrite (b, 1, e->usize, o) == e->usize; free (b); }
		if (fclose (o)) ok = 0;
		if (ok) { remove (dst); ok = !rename (tmp, dst); }
		if (!ok) { remove (tmp); snprintf (why, sizeof why, "%s could not be installed", e->dst); bad = why; goto done; }
		wrote++; }
	  if (!old || strncmp (old, rec, strlen (rec))) {        /* (the installer's own record: its timings after it - kept) */
		sdc_mkdirs (rp); FILE *o = fopen (rp, "wb"); if (o) { fputs (rec, o); fclose (o); } }
	  fprintf (stderr, "[vectrex_emu] UVP package %s: %s on the card %s (%d files written)\n", path, id, fo, wrote); }
	snprintf (out, sizeof out, "%s" SEP "%s", fo, game);
	for (char *q = out + strlen (fo) + 1; *q; q++) if (*q == '/') *q = SEP[0];
#undef UVP_READ
#undef UVP_START
  done:
	if (f) fclose (f);
	free (tail); free (cd); free (ents); free (man); free (rec); free (old);
	if (bad) { fprintf (stderr, "[vectrex_emu] %s: %s\n", path, bad);
		static char msg[900]; const char *b = path; for (const char *q = path; *q; q++) if (*q == '/' || *q == '\\') b = q + 1;
		snprintf (msg, sizeof msg, "%s: %s", b, bad); struct retro_message rm = { msg, 300 }; env_cb (RETRO_ENVIRONMENT_SET_MESSAGE, &rm);
		return NULL; }
	return out;
}
