/* vp.c - a pretend USB device (uinput): vp x360|dragon|raphnet|unknown|keyboard - there after 2 s, its buttons pressed one by one, gone again */
#include <linux/uinput.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <sys/ioctl.h>
static int fd; static void ev (int t, int c, int v) { struct input_event e = { .type = t, .code = c, .value = v }; if (write (fd, &e, sizeof e)) { } e = (struct input_event) { 0 }; if (write (fd, &e, sizeof e)) { } }
int main (int n, char **a)
{
	struct uinput_user_dev d = { 0 }; int k[24], nk = 0, ax[8], na = 0; const char *w = a[1]; fd = open ("/dev/uinput", O_WRONLY); if (fd < 0) { perror ("uinput"); return 1; } d.id.bustype = 3; d.id.version = 0x110;
	if (!strcmp (w, "x360")) { static const int K[] = { 304,305,307,308,310,311,314,315,316,317,318 }, A[] = { 0,1,2,3,4,5,16,17 }; for (int i = 0; i < 11; i++) k[nk++] = K[i]; for (int i = 0; i < 8; i++) ax[na++] = A[i]; d.id.vendor = 0x45e; d.id.product = 0x28e; strcpy (d.name, "Microsoft X-Box 360 pad"); }
	else if (!strcmp (w, "keyboard")) { static const int K[] = { 30,17,31,32,105,24 }; for (int i = 0; i < 6; i++) k[nk++] = K[i]; d.id.vendor = 0x46d; d.id.product = 0xc31c; strcpy (d.name, "Test Keyboard"); }
	else if (!strcmp (w, "vectrex")) { for (int i = 0; i < 4; i++) k[nk++] = 304 + i; ax[na++] = 0; ax[na++] = 1; d.id.vendor = 0x2341; d.id.product = 0x8037; strcpy (d.name, "Arduino LLC Arduino Micro"); }
	else { nk = !strcmp (w, "raphnet") ? 16 : 12; for (int i = 0; i < nk; i++) k[i] = 288 + i; na = !strcmp (w, "raphnet") ? 6 : 2; for (int i = 0; i < na; i++) ax[i] = i;
		if (!strcmp (w, "dragon")) { d.id.vendor = 0x79; d.id.product = 6; strcpy (d.name, "DragonRise Inc.   Generic   USB  Joystick  "); } else if (!strcmp (w, "raphnet")) { d.id.vendor = 0x289b; d.id.product = 4; strcpy (d.name, "raphnet.net GC/N64_USB"); } else { d.id.vendor = 0x1234; d.id.product = 0x5678; strcpy (d.name, "Home made board"); } }
	ioctl (fd, UI_SET_EVBIT, EV_KEY); for (int i = 0; i < nk; i++) ioctl (fd, UI_SET_KEYBIT, k[i]);
	if (!strcmp (w, "keyboard")) for (int i = 1; i < 120; i++) ioctl (fd, UI_SET_KEYBIT, i);
	if (na) ioctl (fd, UI_SET_EVBIT, EV_ABS); for (int i = 0; i < na; i++) { ioctl (fd, UI_SET_ABSBIT, ax[i]); d.absmin[ax[i]] = ax[i] > 15 ? -1 : 0; d.absmax[ax[i]] = ax[i] > 15 ? 1 : 255; }
	if (write (fd, &d, sizeof d) != sizeof d || ioctl (fd, UI_DEV_CREATE)) { perror ("create"); return 1; }
	for (int i = 0; i < na; i++) if (ax[i] < 16) ev (3, ax[i], 128); if (n < 3 || *a[2] != 'H') usleep (1300000);
	if (n < 3) for (int i = 0; i < nk; i++) { ev (1, k[i], 1); usleep (90000); ev (1, k[i], 0); usleep (60000); }
	if (na && n < 3) { ev (3, 0, 0); usleep (90000); ev (3, 0, 128); usleep (60000); ev (3, 1, 0); usleep (90000); ev (3, 1, 128); usleep (60000); }
	if (n > 2) {   /* (moves of ones own: l r u d the stick once, L R U D held 0.8 s, 1 - 4 the buttons, M the menu, H all four held 3.5 s, w a wait) */
		for (const char *q = a[2]; *q; q++) { const char *S = "lrudLRUD", *f = strchr (S, *q); if (f) { const int i = (int) (f - S), c = (i & 3) > 1, v = i & 1 ? 255 : 0; ev (3, c, v); usleep (i > 3 ? 800000 : 60000); ev (3, c, 128); usleep (70000); }
			else if (*q >= '1' && *q <= '4') { ev (1, k[*q - '1'], 1); usleep (60000); ev (1, k[*q - '1'], 0); usleep (70000); } else if (*q == 'H') { for (int i = 0; i < 4; i++) ev (1, k[i], 1); usleep (3500000); for (int i = 0; i < 4; i++) ev (1, k[i], 0); usleep (200000); } else if (*q == 'M') { ev (3, 0, 0); for (int i = 0; i < 4; i++) ev (1, k[i], 1); usleep (1150000); for (int i = 0; i < 4; i++) ev (1, k[i], 0); ev (3, 0, 128); usleep (200000); } else usleep (400000); }
		usleep (100000); ioctl (fd, UI_DEV_DESTROY); return 0; }
	if (!strcmp (w, "vectrex")) { static const int D[4][2] = { { 0, 255 }, { 1, 255 }, { 1, 0 }, { 0, 0 } };   /* (the TV mode shortcuts: right, down, up, left) */
		for (int t = 0; t < 4; t++) { ev (3, D[t][0], D[t][1]); for (int i = 0; i < 4; i++) ev (1, k[i], 1); usleep (1250000); for (int i = 0; i < 4; i++) ev (1, k[i], 0); ev (3, D[t][0], 128); usleep (400000); if (t == 2) { ev (3, 1, 255); usleep (90000); ev (3, 1, 128); usleep (200000); ev (1, k[3], 1); usleep (90000); ev (1, k[3], 0); usleep (1500000); } } }
	if (na > 6) { ev (3, 17, -1); usleep (90000); ev (3, 17, 0); usleep (60000); }
	usleep (200000); ioctl (fd, UI_DEV_DESTROY); usleep (300000); return 0;
}
