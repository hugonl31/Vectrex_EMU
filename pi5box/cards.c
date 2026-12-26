/* cards.c - the UVMC2's and PiTrex's SD card folders on the Raspberry Pi's card: the player's files are on the games part, which is only read; what a
 * game writes on its card has to stay. So the core gets a folder on the saves part: a link for each file of the games part, and beside them, as files,
 * what games wrote. <saves>/<name>.links says which files were linked, with their sizes and times: a file changed or new on the games part (on the PC)
 * counts again, one a game deleted stays deleted. Included by vxbox.c.
 * Copyright (c) 2026 Hugo Bokhorst. Part of Vectrex_EMU; see LICENSE.md. */
#include <dirent.h>
#include <sys/stat.h>
typedef struct { char *rel; long long size, mtime; int seen; } clink; static clink *cl; static int ncl, ccl;
static clink *cl_find (const char *rel) { for (int i = 0; i < ncl; i++) if (!strcmp (cl[i].rel, rel)) return &cl[i]; return NULL; }
static clink *cl_add (const char *rel, long long size, long long mtime)
{
	if (ncl == ccl) { ccl = ccl ? ccl * 2 : 256; clink *n = realloc (cl, (size_t) ccl * sizeof *n); if (!n) { ccl = ncl; return NULL; } cl = n; }
	cl[ncl] = (clink) { strdup (rel), size, mtime, 0 }; return cl[ncl].rel ? &cl[ncl++] : NULL;
}
static int cl_new;
static void card_walk (const char *src, const char *dst, const char *rel, int depth)
{
	char s[2300], d[2300], r[1100], t[2300]; snprintf (s, sizeof s, "%s%s%s", src, *rel ? "/" : "", rel); DIR *h = opendir (s); if (!h || depth > 12) { if (h) closedir (h); return; }
	snprintf (d, sizeof d, "%s%s%s", dst, *rel ? "/" : "", rel); if (mkdir (d, 0755)) { }
	for (struct dirent *e; (e = readdir (h)); ) { if (e->d_name[0] == '.' && (!e->d_name[1] || !strcmp (e->d_name, ".."))) continue;
		snprintf (r, sizeof r, "%s%s%s", rel, *rel ? "/" : "", e->d_name); snprintf (s, sizeof s, "%s/%s", src, r); snprintf (d, sizeof d, "%s/%s", dst, r); struct stat a, b; if (stat (s, &a)) continue;
		if (S_ISDIR (a.st_mode)) { card_walk (src, dst, r, depth + 1); continue; }
		clink *c = cl_find (r); const int same = c && c->size == (long long) a.st_size && c->mtime == (long long) a.st_mtime; if (c) c->seen = 1;
		if (same) continue;                                          /* (linked before: still so, or a game wrote or deleted it since) */
		if (!lstat (d, &b)) { if (!c && !S_ISLNK (b.st_mode)) { cl_add (r, a.st_size, a.st_mtime)->seen = 1; cl_new++; continue; }   /* (no note of it, but a file a game wrote: kept) */
			if (S_ISDIR (b.st_mode)) continue; }
		snprintf (t, sizeof t, "%s.vxnew", d); unlink (t); if (symlink (s, t) || rename (t, d)) { unlink (t); continue; }
		if (c) { c->size = a.st_size; c->mtime = a.st_mtime; } else if ((c = cl_add (r, a.st_size, a.st_mtime))) c->seen = 1; cl_new++; }
	closedir (h);
}
static void card_links (const char *name)
{
	char src[1100], dst[1100], lf[1200], tf[1210], l[1400]; snprintf (src, sizeof src, "%s/%s", games_dir, name); snprintf (dst, sizeof dst, "%s/%s", save_dir, name); snprintf (lf, sizeof lf, "%s/%s.links", save_dir, name); snprintf (tf, sizeof tf, "%s.new", lf);
	struct stat st; if (stat (src, &st) || !S_ISDIR (st.st_mode)) return;   /* (no games part: as it was) */
	for (int i = 0; i < ncl; i++) free (cl[i].rel); ncl = cl_new = 0; FILE *f = fopen (lf, "r"); int gone = 0;
	if (f) { while (fgets (l, sizeof l, f)) { long long a, b; int n = 0; l[strcspn (l, "\n")] = 0; if (sscanf (l, "%lld %lld %n", &a, &b, &n) >= 2 && n) cl_add (l + n, a, b); } fclose (f); }
	card_walk (src, dst, "", 0);
	for (int i = 0; i < ncl; i++) if (!cl[i].seen) { char d[2300]; struct stat b; gone++; snprintf (d, sizeof d, "%s/%s", dst, cl[i].rel); if (!lstat (d, &b) && S_ISLNK (b.st_mode)) unlink (d); }   /* (taken off the games part: its link too) */
	if (!cl_new && !gone) return;
	if ((f = fopen (tf, "w"))) { for (int i = 0; i < ncl; i++) if (cl[i].seen) fprintf (f, "%lld %lld %s\n", cl[i].size, cl[i].mtime, cl[i].rel); fflush (f); fsync (fileno (f)); fclose (f); if (rename (tf, lf)) { } }
	say ("the %s card: %d files, %d new or changed, %d gone", name, ncl - gone, cl_new, gone);
}
static void *cards_run (void *u) { (void) u; static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER; pthread_mutex_lock (&m); card_links ("uvmc2"); card_links ("pitrex"); pthread_mutex_unlock (&m); return NULL; }   /* (again when files came over the network) */
