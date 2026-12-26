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
	else { nk = !strcmp (w, "raphnet") ? 16 : 12; for (int i = 0; i < nk; i++) k[i] = 288 + i; na = !strcmp (w, "raphnet") ? 6 : 2; for (int i = 0; i < na; i++) ax[i] = i;
		if (!strcmp (w, "dragon")) { d.id.vendor = 0x79; d.id.product = 6; strcpy (d.name, "DragonRise Inc.   Generic   USB  Joystick  "); } else if (!strcmp (w, "raphnet")) { d.id.vendor = 0x289b; d.id.product = 4; strcpy (d.name, "raphnet.net GC/N64_USB"); } else { d.id.vendor = 0x1234; d.id.product = 0x5678; strcpy (d.name, "Home made board"); } }
	ioctl (fd, UI_SET_EVBIT, EV_KEY); for (int i = 0; i < nk; i++) ioctl (fd, UI_SET_KEYBIT, k[i]);
	if (!strcmp (w, "keyboard")) for (int i = 1; i < 120; i++) ioctl (fd, UI_SET_KEYBIT, i);
	if (na) ioctl (fd, UI_SET_EVBIT, EV_ABS); for (int i = 0; i < na; i++) { ioctl (fd, UI_SET_ABSBIT, ax[i]); d.absmin[ax[i]] = ax[i] > 15 ? -1 : 0; d.absmax[ax[i]] = ax[i] > 15 ? 1 : 255; }
	if (write (fd, &d, sizeof d) != sizeof d || ioctl (fd, UI_DEV_CREATE)) { perror ("create"); return 1; }
	for (int i = 0; i < na; i++) if (ax[i] < 16) ev (3, ax[i], 128); usleep (1300000);
	for (int i = 0; i < nk; i++) { ev (1, k[i], 1); usleep (90000); ev (1, k[i], 0); usleep (60000); }
	if (na) { ev (3, 0, 0); usleep (90000); ev (3, 0, 128); usleep (60000); ev (3, 1, 0); usleep (90000); ev (3, 1, 128); usleep (60000); }
	if (na > 6) { ev (3, 17, -1); usleep (90000); ev (3, 17, 0); usleep (60000); }
	usleep (200000); ioctl (fd, UI_DEV_DESTROY); usleep (300000); return 0;
}
