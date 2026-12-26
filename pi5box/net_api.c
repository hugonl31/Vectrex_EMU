/* net_api.c - the Raspberry Pi 5's core only: the online play's calls (libretro/netvx.c, hidden in the libretro core) for vxbox, by name.
 * Built in by build_core.sh / build_core_pgo.sh.
 * Copyright (c) 2026 Hugo Bokhorst. Part of Vectrex_EMU; see LICENSE.md. */
#include <string.h>
#define F(X) X (vx_net_host) X (vx_net_join) X (vx_net_accept) X (vx_net_prepare) X (vx_net_prepare_hot) X (vx_net_go) X (vx_net_go_hot) X (vx_net_leave) X (vx_net_chat) X (vx_net_pause) X (vx_net_room) \
	X (vx_net_lan) X (vx_net_status) X (vx_net_regame_answer) X (vx_net_take_port) X (vx_net_claim) X (vx_net_md5_file) X (vx_net_playing_now) X (vx_app_load) X (vx_app_game)
#define D(n) extern void n (void);
F (D)
__attribute__ ((visibility ("default"))) void *vxbox_core_fn (const char *name)
{
	#define L(n) if (!strcmp (name, #n)) return (void *) n;
	F (L)
	return 0;
}
