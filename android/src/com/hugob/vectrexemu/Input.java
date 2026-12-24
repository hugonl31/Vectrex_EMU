/* Input.java - controllers and keyboards, as the iOS app: the Vectrex's buttons 1-4 (the core's RetroPad Y X B A) on a
 * modern pad's diamond as the Vectrex controller's row - 1 left (X), 2 top (Y), 3 bottom (A), 4 right (B) - or the
 * player's own (Settings > Controls); the first controller port 1, the second port 2. Over a screen: the stick / pad
 * moves the highlight, button 4 picks, button 1 goes back (the owner: one button for back everywhere, button 1 on every
 * platform - 2 and 3 stay free: held while button 4 starts a UVMC2 game they reach it, its calibration), L / R a page.
 * A keyboard: the core's keys (Keyboard as on the PC), M the game menu.
 * Copyright (c) 2026 Hugo Bokhorst. Part of Vectrex_EMU; see LICENSE.md. */
package com.hugob.vectrexemu;

import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import java.util.ArrayList;

final class Input {
	static final int B = 0, Y = 1, SELECT = 2, START = 3, UP = 4, DOWN = 5, LEFT = 6, RIGHT = 7, A = 8, X = 9, L = 10, R = 11, L2 = 12, R2 = 13, L3 = 14, R3 = 15;
	static final String[] PHYS = { "A (bottom)", "B (right)", "X (left)", "Y (top)", "L1", "R1", "L2", "R2" };
	static final int[] PHYS_KEY = { KeyEvent.KEYCODE_BUTTON_A, KeyEvent.KEYCODE_BUTTON_B, KeyEvent.KEYCODE_BUTTON_X, KeyEvent.KEYCODE_BUTTON_Y, KeyEvent.KEYCODE_BUTTON_L1, KeyEvent.KEYCODE_BUTTON_R1, KeyEvent.KEYCODE_BUTTON_L2, KeyEvent.KEYCODE_BUTTON_R2 };
	static final int[] DEF = { 2, 3, 0, 1 };                    /* (Vectrex 1-4 on: X, Y, A, B - the buttons' places on an Xbox-style pad: left, top, bottom, right) */
	static final int[] DEF_N = { 3, 2, 1, 0 };                  /* (a Nintendo-style pad - the Retroid's own: Y left, X top, B bottom, A right - the same places, the 8BitDo's) */
	static boolean nintendo;                                    /* (the pad last pressed is one) */
	static boolean nintendoPad (InputDevice d) { String n = d != null ? d.getName ().toLowerCase (java.util.Locale.ROOT) : ""; return n.contains ("retroid") || n.contains ("nintendo") || n.contains ("pro controller") || n.contains ("joy-con"); }
	static final int[] VID = { Y, X, B, A };                    /* (Vectrex 1-4: the RetroPad's) */
	static final ArrayList<Integer> devs = new ArrayList<> ();  /* (the controllers seen, in order: ports 1, 2) */
	static final int[] btn = new int[2], hat = new int[2], trig = new int[2]; static final int[][] ax = new int[2][4];
	static final boolean[] builtIn = new boolean[2]; static int rot;   /* (a handheld's own controls: they turn with the screen; rot: Surface.ROTATION_*) */
	/* a direction as the player pushes it on a handheld's own controls, turned to the screen (Android's own rule, as its
	 * sensors: ROTATION_90 - the screen's x the device's y, its y the device's -x); a separate controller is not turned */
	static int[] turn (int p, int x, int y)
	{
		if (p < 0 || p > 1 || !builtIn[p] || rot == 0) return new int[] { x, y };
		return rot == 1 ? new int[] { y, -x } : rot == 2 ? new int[] { -x, -y } : new int[] { -y, x };   /* (left side up: the top edge points right) */
	}
	/* a handheld's face buttons turned with it: the Vectrex's 1-4 by their place as the player now sees them - left, top,
	 * bottom, right - whichever button is there (the player's own map in Settings is left as it is) */
	static int turnButton (int p, int code, int b)
	{
		if (p < 0 || p > 1 || !builtIn[p] || rot == 0 || b < 0) return b;
		for (int v = 0; v < 4; v++) if (Main.me.prefs.contains ("bind." + v)) return b;
		final int[] place = nintendo ? new int[] { KeyEvent.KEYCODE_BUTTON_Y, KeyEvent.KEYCODE_BUTTON_X, KeyEvent.KEYCODE_BUTTON_B, KeyEvent.KEYCODE_BUTTON_A }
		                             : new int[] { KeyEvent.KEYCODE_BUTTON_X, KeyEvent.KEYCODE_BUTTON_Y, KeyEvent.KEYCODE_BUTTON_A, KeyEvent.KEYCODE_BUTTON_B };   /* (left, top, bottom, right) */
		final int[][] vec = { { -1, 0 }, { 0, -1 }, { 0, 1 }, { 1, 0 } };
		for (int k = 0; k < 4; k++) if (place[k] == code) { int[] t = turn (p, vec[k][0], vec[k][1]);
			for (int j = 0; j < 4; j++) if (vec[j][0] == t[0] && vec[j][1] == t[1]) return VID[j]; }
		return b;
	}
	static int turnBits (int p, int b)
	{
		int x = ((b >> RIGHT) & 1) - ((b >> LEFT) & 1), y = ((b >> DOWN) & 1) - ((b >> UP) & 1); int[] t = turn (p, x, y);
		b &= ~((1 << UP) | (1 << DOWN) | (1 << LEFT) | (1 << RIGHT));
		if (t[1] < 0) b |= 1 << UP; if (t[1] > 0) b |= 1 << DOWN; if (t[0] < 0) b |= 1 << LEFT; if (t[0] > 0) b |= 1 << RIGHT; return b;
	}
	/* what a controller's buttons can do, each on the button the player chose (Settings > Controls: pressed there on the
	 * controller itself): "bind.N" a key code, 0 none; none kept: the default. RESET, pause and the overlay reach the core
	 * as the RetroPad buttons its own settings have for them (L, L2, START), the rest the app does itself */
	static final String[] FN = { "Button 1", "Button 2", "Button 3", "Button 4", "RESET", "Pause", "Overlay on / off", "Game menu", "Games list", "Eject / insert cartridge", "Save (slot 1)", "Load (slot 1)" };
	static final int RESET = 4, PAUSE = 5, OVERLAY = 6, MENU = 7, GAMES = 8, EJECT = 9, SAVE = 10, LOAD = 11;
	static int def (int f)
	{
		return f < 4 ? PHYS_KEY[(nintendo ? DEF_N : DEF)[f]] : f == RESET ? KeyEvent.KEYCODE_BUTTON_L1 : f == PAUSE ? KeyEvent.KEYCODE_BUTTON_L2
			: f == OVERLAY ? KeyEvent.KEYCODE_BUTTON_START : f == MENU ? KeyEvent.KEYCODE_BUTTON_MODE : f == GAMES ? KeyEvent.KEYCODE_BUTTON_THUMBL : 0;   /* (L3: the core's ROM browser button until now) */
	}
	static int bound (int f) { return Main.me.prefs.getInt ("bind." + f, def (f)); }
	static int fn (int code)                                    /* (the function on a button, -1 none: the player's own first) */
	{
		if (code == 0) return -1;
		for (int f = 0; f < FN.length; f++) if (Main.me.prefs.contains ("bind." + f) && bound (f) == code) return f;
		for (int f = 0; f < FN.length; f++) if (bound (f) == code) return f;
		return -1;
	}
	static String keyName (int code)
	{
		for (int i = 0; i < 8; i++) if (PHYS_KEY[i] == code) return i < 4 ? PHYS[i].substring (0, 1) + (nintendo ? new String[] { " (right)", " (bottom)", " (top)", " (left)" } : new String[] { " (bottom)", " (right)", " (left)", " (top)" })[i] : PHYS[i];
		switch (code) { case 0: return "-"; case KeyEvent.KEYCODE_BUTTON_START: return "Start"; case KeyEvent.KEYCODE_BUTTON_SELECT: return "Select"; case KeyEvent.KEYCODE_BUTTON_MODE: return "Home";
			case KeyEvent.KEYCODE_BUTTON_THUMBL: return "L3 (left stick pressed)"; case KeyEvent.KEYCODE_BUTTON_THUMBR: return "R3 (right stick pressed)"; }
		String s = KeyEvent.keyCodeToString (code).replace ("KEYCODE_", "").replace ("BUTTON_", "Button ").replace ('_', ' '); return s;
	}
	/* a function put on a button: one that had it takes this one's old button in exchange (null: done; else why not) */
	static String assign (int f, int code)
	{
		final int old = bound (f), g = fn (code); if (old == code) return null;
		if (g >= 0 && g < 4 && g != f && old == 0) return "That is " + FN[g] + ": give " + FN[g] + " another button first";
		android.content.SharedPreferences.Editor e = Main.me.prefs.edit (); e.putInt ("bind." + f, code); if (g >= 0 && g != f) e.putInt ("bind." + g, old); e.apply ();
		Main.log ("controls: " + FN[f] + " on " + keyName (code) + (g >= 0 && g != f ? ", " + FN[g] + " on " + keyName (old) : "")); letGo (); return null;
	}
	static void letGo () { for (int p = 0; p < 2; p++) { btn[p] = trig[p] = trigK[p] = 0; send (p); } }
	interface Got { void go (int code); }
	static int swallow;                                         /* (the button just assigned: nothing more until it is let go) */
	static Got capture;                                         /* (Controls waiting for a button: the next one pressed goes there) */
	static final int[] trigK = new int[2];                      /* (L2 / R2 as keys, bits 1 and 2; trig: the same as axes - many pads send both) */
	static boolean dpad (int code) { return code >= KeyEvent.KEYCODE_DPAD_UP && code <= KeyEvent.KEYCODE_DPAD_CENTER || code >= KeyEvent.KEYCODE_DPAD_UP_LEFT && code <= KeyEvent.KEYCODE_DPAD_DOWN_RIGHT; }
	static boolean isPad (InputDevice d) { if (d == null || d.isVirtual ()) return false; int s = d.getSources ();
		return (s & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD || (s & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK; }
	/* a handheld's own controls (they turn with the device): Android's "not external" - or a handheld maker's name, as the
	 * Nova's are wired inside over USB and Android calls them external ("Retroid Pocket Controller") */
	static boolean handheld (InputDevice d)
	{
		if (d == null) return false;
		if (android.os.Build.VERSION.SDK_INT >= 29 && !d.isExternal ()) return true;
		final String n = (d.getName () + " " + android.os.Build.MANUFACTURER + " " + android.os.Build.MODEL).toLowerCase (java.util.Locale.ROOT);
		return d.getName ().toLowerCase (java.util.Locale.ROOT).matches (".*(retroid|odin|ayn|anbernic|ayaneo|gpd|handheld).*")
			|| (n.matches (".*(retroid|ayn|anbernic|ayaneo|odin).*") && d.getName ().toLowerCase (java.util.Locale.ROOT).matches (".*(pocket|controller|gamepad|internal|builtin|built-in).*"));
	}
	static int pads () { int n = 0; for (int id : InputDevice.getDeviceIds ()) if (isPad (InputDevice.getDevice (id))) n++; return n; }
	/* (a controller gone leaves its place: one that dropped out and came back - with a new id - was player 2 then, dead to who
	 *  plays alone, 2026-12-23; the other player keeps theirs) */
	static void gone ()
	{
		for (int i = 0; i < devs.size (); i++) { if (devs.get (i) < 0 || InputDevice.getDevice (devs.get (i)) != null) continue;
			devs.set (i, -9); if (i < 2) { java.util.Arrays.fill (ax[i], 0); btn[i] = hat[i] = trig[i] = trigK[i] = 0; send (i); Main.log ("controller of port " + (i + 1) + " gone: its place free"); } }
	}
	static int port (int dev) { int i = devs.indexOf (dev); if (i < 0) { gone (); i = devs.indexOf (-9); if (i < 0) { devs.add (dev); i = devs.size () - 1; } else devs.set (i, dev); InputDevice d = InputDevice.getDevice (dev);
		boolean bi = handheld (d); if (i < 2) builtIn[i] = bi;
		Main.log ("controller " + (d != null ? d.getName () : "?") + " -> port " + (i + 1) + (bi ? " (this device's own: turns with the screen)" : "")); } return i < 2 ? i : -1; }
	static String bname (int b) { return new String[] { "B(3)", "Y(1)", "Select", "Start", "Up", "Down", "Left", "Right", "A(4)", "X(2)", "L1", "R1", "L2", "R2", "L3", "R3" }[b]; }
	/* the RetroPad button a key is for the game, the player's mapping (-1: none) */
	static int pbit (int code)
	{
		final int f = fn (code); if (f >= 0) return f < 4 ? VID[f] : f == RESET ? L : f == PAUSE ? L2 : f == OVERLAY ? START : -1;
		return code == KeyEvent.KEYCODE_BUTTON_SELECT ? SELECT : dir (code);
	}
	static int dir (int code) { return code == KeyEvent.KEYCODE_DPAD_UP ? UP : code == KeyEvent.KEYCODE_DPAD_DOWN ? DOWN : code == KeyEvent.KEYCODE_DPAD_LEFT ? LEFT : code == KeyEvent.KEYCODE_DPAD_RIGHT ? RIGHT : -1; }
	/* over a screen: buttons 1-4 as the player has them, L1 / R1 a page, the arrows */
	static int nav (int code)
	{
		final int f = fn (code); if (f >= 0 && f < 4) return VID[f];
		return code == KeyEvent.KEYCODE_BUTTON_L1 ? L : code == KeyEvent.KEYCODE_BUTTON_R1 ? R : dir (code) >= 0 ? dir (code) : f >= 0 || code == KeyEvent.KEYCODE_BUTTON_SELECT ? SELECT : -1;
	}
	/* what the app does itself (a button pressed in the game) */
	static boolean action (Main m, int f)
	{
		switch (f) {
		case MENU: Screens.gameMenu (m); return true;
		case GAMES: Library.show (m); return true;
		case EJECT: Main.log ("pad: eject"); VX.act (2, 0); return true;
		case SAVE: m.quick ("save"); return true;
		case LOAD: m.quick ("load"); return true;
		}
		return false;
	}
	/* a button of the game down or up */
	static void press (Main m, int p, int code, boolean down)
	{
		if (down && action (m, fn (code))) return;
		final int b = turnButton (p, code, pbit (code)); if (b < 0) return;
		final int was = btn[p]; if (down) btn[p] |= 1 << b; else btn[p] &= ~(1 << b);
		if (was != btn[p]) Main.log ("in p" + (p + 1) + " " + bname (b) + (down ? " down" : " up"));
		if (down && (btn[p] >> SELECT & 1) != 0 && b == X) { Main.log ("Select + X: the game menu"); btn[p] = 0; send (p); Screens.gameMenu (m); return; }
		send (p);
	}
	/* L2 / R2: a key, an axis or both - one press */
	static void trigger (Main m, int p, int keys, int axes)
	{
		final int was = trigK[p] | trig[p], now = keys | axes; trigK[p] = keys; trig[p] = axes;
		for (int k = 0; k < 2; k++) if (((was ^ now) >> k & 1) != 0) press (m, p, k == 0 ? KeyEvent.KEYCODE_BUTTON_L2 : KeyEvent.KEYCODE_BUTTON_R2, (now >> k & 1) != 0);
	}
	static void send (int p)
	{
		int[] s = turn (p, ax[p][0], ax[p][1]);                   /* (the stick and the pad turned with the screen on a handheld) */
		int b = turnBits (p, btn[p] | hat[p]); if (s[1] < -16000) b |= 1 << UP; if (s[1] > 16000) b |= 1 << DOWN; if (s[0] < -16000) b |= 1 << LEFT; if (s[0] > 16000) b |= 1 << RIGHT;
		int[] r = turn (p, ax[p][2], ax[p][3]);                   /* (the right stick turned too) */
		VX.setPad (p, b, s[0], s[1], r[0], r[1]);
	}
	static boolean key (Main m, KeyEvent e)
	{
		InputDevice d = e.getDevice (); final int code = e.getKeyCode (), act = e.getAction ();
		if (act == KeyEvent.ACTION_MULTIPLE) return false;
		final boolean down = act == KeyEvent.ACTION_DOWN, pad = isPad (d) || KeyEvent.isGamepadButton (code);
		if (pad) nintendo = nintendoPad (d);
		if (down && e.getRepeatCount () == 0 && pbit (code) >= 0) VX.inputMark (e.getEventTime ());   /* (the input delay measurement: the press's own time) */
		if (code == KeyEvent.KEYCODE_BACK || code == KeyEvent.KEYCODE_VOLUME_UP || code == KeyEvent.KEYCODE_VOLUME_DOWN || code == KeyEvent.KEYCODE_VOLUME_MUTE) return false;
		if (pad) {
			if (swallow != 0 && code == swallow) { if (!down) swallow = 0; return true; }
			if (capture != null && !dpad (code)) { if (down && e.getRepeatCount () == 0) { swallow = code; Main.log ("controls: pressed " + KeyEvent.keyCodeToString (code)); capture.go (code); } return true; }
			if (!m.stack.isEmpty ()) return screenKey (m, e, code, down);
			if (!m.started) return false;
			if (Adjust.sizing) { if (e.getRepeatCount () == 0) { final int b = nav (code);   /* (Screen size: left / right move it, buttons 1 and 4 end it - nothing for the game) */
				if (b == LEFT || b == RIGHT) Adjust.sizeDir (m, down ? (b == LEFT ? -1 : 1) : 0); else if (down && (b == Y || b == A)) { swallow = code; Adjust.close (m); } } return true; }
			int p = port (e.getDeviceId ()); if (p < 0) return true;
			if (e.getRepeatCount () > 0) return true;
			if (down) Main.log ("in key " + KeyEvent.keyCodeToString (code) + " (" + (d != null ? d.getName () : "?") + ")");
			final int tk = code == KeyEvent.KEYCODE_BUTTON_L2 ? 1 : code == KeyEvent.KEYCODE_BUTTON_R2 ? 2 : 0;
			if (tk != 0) trigger (m, p, down ? trigK[p] | tk : trigK[p] & ~tk, trig[p]); else press (m, p, code, down);
			return true; }
		/* a keyboard */
		if (!m.stack.isEmpty ()) { if (code == KeyEvent.KEYCODE_ESCAPE && down) { m.pop (); return true; } return false; }
		if (!m.started) return false;
		if (code == KeyEvent.KEYCODE_M && !e.isCtrlPressed ()) { if (down && e.getRepeatCount () == 0) { Main.log ("M: the game menu"); Screens.gameMenu (m); } return true; }
		int k = retrok (code); if (k == 0) return false;
		if (e.getRepeatCount () > 0) return true;
		int ch = down ? e.getUnicodeChar () : 0; int mods = (e.isShiftPressed () ? 1 : 0) | (e.isCtrlPressed () ? 2 : 0) | (e.isAltPressed () ? 4 : 0);
		VX.key (k, down, ch, mods); return true;
	}
	/* over a screen: the pad as the arrows, button 4 picks, button 1 back, L / R a page. The Vectrex's buttons kept as the
	 * game would have them: 2 and 3 pressed here are held when the last screen closes (sendAll) - 2 + 3 held while button 4
	 * starts a UVMC2 game open its calibration, as on the cartridge; 1 and 4 (back, pick) reach the game only pressed anew */
	static boolean screenKey (Main m, KeyEvent e, int code, boolean down)
	{
		int b = nav (code); View root = m.top ();
		if (b == Y || b == X || b == B || b == A) { int p = port (e.getDeviceId ());
			if (p >= 0) { int t = turnButton (p, code, b); if (!down) btn[p] &= ~(1 << t); else if (t == X || t == B) btn[p] |= 1 << t; } }
		if (b == Y) { if (down && e.getRepeatCount () == 0) { Main.log ("pad: back"); Screens.back (m); } return true; }
		if (root instanceof Library && (b == A || b == L || b == R || b == UP || b == DOWN || b == LEFT || b == RIGHT)) return ((Library) root).padKey (e, b);   /* (the library: always its highlight, never the search field) */
		if (b == A) { if (root != null) { View f = root.findFocus (); KeyEvent k = new KeyEvent (e.getDownTime (), e.getEventTime (), e.getAction (), KeyEvent.KEYCODE_DPAD_CENTER, e.getRepeatCount ());
			if (f != null) f.dispatchKeyEvent (k); else root.dispatchKeyEvent (k); } return true; }
		if (b == L || b == R) { KeyEvent k = new KeyEvent (e.getDownTime (), e.getEventTime (), e.getAction (), b == L ? KeyEvent.KEYCODE_PAGE_UP : KeyEvent.KEYCODE_PAGE_DOWN, e.getRepeatCount ());
			View f = root != null ? root.findFocus () : null; if (f != null) f.dispatchKeyEvent (k); return true; }
		if (b == UP || b == DOWN || b == LEFT || b == RIGHT) return false;   /* (the screen's own focus moving) */
		return b >= 0;                                                      /* (the rest: nothing over a screen) */
	}
	static void sendAll () { for (int p = 0; p < 2; p++) send (p); }   /* (the last screen closed: the buttons as held now) */
	static boolean motion (Main m, MotionEvent e)
	{
		if (!isPad (e.getDevice ()) || (e.getSource () & InputDevice.SOURCE_JOYSTICK) != InputDevice.SOURCE_JOYSTICK || e.getAction () != MotionEvent.ACTION_MOVE) return false;
		if (capture != null) { final int t = trigs (e); if (t != 0) { Main.log ("controls: pressed trigger " + t); capture.go ((t & 1) != 0 ? KeyEvent.KEYCODE_BUTTON_L2 : KeyEvent.KEYCODE_BUTTON_R2); return true; } }
		if (!m.stack.isEmpty ()) return false;                               /* (a screen: the system turns the stick into the arrows) */
		if (Adjust.sizing) { final float x = e.getAxisValue (MotionEvent.AXIS_X) + e.getAxisValue (MotionEvent.AXIS_HAT_X); Adjust.sizeDir (m, x < -0.5f ? -1 : x > 0.5f ? 1 : 0); return true; }
		int p = port (e.getDeviceId ()); if (p < 0) return true;
		ax[p][0] = (int) (dz (e.getAxisValue (MotionEvent.AXIS_X)) * 32767); ax[p][1] = (int) (dz (e.getAxisValue (MotionEvent.AXIS_Y)) * 32767);
		ax[p][2] = (int) (dz (e.getAxisValue (MotionEvent.AXIS_Z)) * 32767); ax[p][3] = (int) (dz (e.getAxisValue (MotionEvent.AXIS_RZ)) * 32767);
		float hx = e.getAxisValue (MotionEvent.AXIS_HAT_X), hy = e.getAxisValue (MotionEvent.AXIS_HAT_Y); int hb = 0;
		if (hy < -0.5f) hb |= 1 << UP; if (hy > 0.5f) hb |= 1 << DOWN; if (hx < -0.5f) hb |= 1 << LEFT; if (hx > 0.5f) hb |= 1 << RIGHT; hat[p] = hb;
		trigger (m, p, trigK[p], trigs (e));
		send (p); return true;
	}
	static int trigs (MotionEvent e)                            /* (the triggers as axes: bit 1 L2, 2 R2) */
	{
		return (Math.max (e.getAxisValue (MotionEvent.AXIS_LTRIGGER), e.getAxisValue (MotionEvent.AXIS_BRAKE)) > 0.5f ? 1 : 0)
			| (Math.max (e.getAxisValue (MotionEvent.AXIS_RTRIGGER), e.getAxisValue (MotionEvent.AXIS_GAS)) > 0.5f ? 2 : 0);
	}
	static float dz (float v) { return Math.abs (v) < 0.12f ? 0 : v; }
	static int lastPads = -1; static long lastCheck;
	static void poll (Main m)
	{
		long now = System.currentTimeMillis (); if (now - lastCheck < 1000) return; lastCheck = now;
		{ final boolean f = flipNow (); if (f != flip) { final boolean was = m.barAuto (); flip = f; final boolean is = m.barAuto ();
			Main.log ("FlipPad " + (f ? "attached" : "gone") + ": the top bar " + (is ? "hides itself" : "shown")); if (is != was) m.showBar (); if (Adjust.sizing) Adjust.close (m); m.layout (); } }
		gone (); int n = pads (); if (n != lastPads) { lastPads = n; StringBuilder s = new StringBuilder ();
			for (int id : InputDevice.getDeviceIds ()) { InputDevice d = InputDevice.getDevice (id); if (isPad (d)) s.append (d.getName ()).append ("; "); }
			Main.log ("devices: controllers " + (n > 0 ? s : "none")); if (Adjust.sizing) Adjust.close (m); m.layout (); }
		if (n > 0 && !flipAsk (m)) hello (m);
	}
	/* an 8BitDo FlipPad: plugged in below, it lies over the screen's lower part - the picture as high as it can go. Asked
	 * once whether the top bar hides itself then (app.flipbar: none kept - not answered yet; closed without an answer: asked
	 * again at the next start); only while the FlipPad is there. Known by its name (the owner, 2026-12-24; as iOS) */
	static boolean flip, flipAsked;
	static boolean flipNow ()
	{
		for (int id : InputDevice.getDeviceIds ()) { final InputDevice d = InputDevice.getDevice (id);
			if (d != null && d.getName ().toLowerCase (java.util.Locale.ROOT).replaceAll ("[^a-z0-9]", "").contains ("flippad")) return true; }
		return false;
	}
	/* the controller the picture's size is kept for (Main.sizeKey): a FlipPad, else the first one; "" - none */
	static String padName ()
	{
		String n = ""; for (int id : InputDevice.getDeviceIds ()) { final InputDevice d = InputDevice.getDevice (id); if (!isPad (d)) continue;
			if (d.getName ().toLowerCase (java.util.Locale.ROOT).replaceAll ("[^a-z0-9]", "").contains ("flippad")) return d.getName (); if (n.isEmpty ()) n = d.getName (); }
		return n;
	}
	static void flipSet (Main m, boolean hide, int size) { m.prefs.edit ().putBoolean ("app.flipbar", hide).apply (); m.sizeSet (size); m.showBar (); }
	static boolean flipAsk (Main m)                            /* (true: the question is up) */
	{
		if (!flip || flipAsked || m.landscape || !m.started || !m.stack.isEmpty () || m.welcome.getParent () != null || Online.playing || m.prefs.contains ("app.flipbar") || m.barAuto ()) return false;
		flipAsked = true;
		/* (one row less where the largest picture ends above it anyway: a tall phone) */
		final Object[] fit = { m.flipFits () ? "Auto-hide the top menu" : "Fit the game above the FlipPad", m.flipFits () ? "The whole picture stays above the FlipPad" : "The whole picture in sight, a little smaller. The top menu hides itself", (Runnable) () -> flipSet (m, true, -1) },
			big = { "Biggest picture", "Its bottom edge goes behind the FlipPad. The top menu hides itself", (Runnable) () -> flipSet (m, true, 100) },
			leave = { "Leave it as it is", "The top menu stays, the picture keeps its size", (Runnable) () -> flipSet (m, false, 100) };
		Screens.prompt (m, "FlipPad connected", null, "The menu at the top can hide itself while the FlipPad is attached. That leaves more room for the game.",
			m.flipFits () ? new Object[][] { fit, leave } : new Object[][] { fit, big, leave },
			"Tap the top of the screen to see the hidden menu again. Change it later in Settings > App: Top bar, Screen size.");
		return true;
	}
	/* a controller seen for the first time: one small line over the game - its buttons 1-4, a tap opens Controls. Once for
	 * each controller, gone by itself, the game goes on; never over a screen or online (the owner, 2026-12-23) */
	static void hello (Main m)
	{
		if (!m.started || !m.stack.isEmpty () || m.welcome.getParent () != null || Online.playing) return;
		final java.util.Set<String> seen = m.prefs.getStringSet ("pads.seen", new java.util.HashSet<> ());
		for (int id : InputDevice.getDeviceIds ()) { final InputDevice d = InputDevice.getDevice (id); if (!isPad (d) || seen.contains (d.getName ())) continue;
			final java.util.Set<String> s = new java.util.HashSet<> (seen); s.add (d.getName ()); m.prefs.edit ().putStringSet ("pads.seen", s).apply ();
			nintendo = nintendoPad (d); String b = ""; for (int f = 0; f < 4; f++) b += " " + keyName (bound (f)).replaceAll (" \\(.*", "");
			m.toast (d.getName () + ": buttons 1-4 =" + b + ". Tap to change", 5, () -> { if (m.stack.isEmpty ()) Screens.controls (m); }); return; }
	}
	static int retrok (int c)
	{
		if (c >= KeyEvent.KEYCODE_A && c <= KeyEvent.KEYCODE_Z) return 'a' + (c - KeyEvent.KEYCODE_A);
		if (c >= KeyEvent.KEYCODE_0 && c <= KeyEvent.KEYCODE_9) return '0' + (c - KeyEvent.KEYCODE_0);
		if (c >= KeyEvent.KEYCODE_F1 && c <= KeyEvent.KEYCODE_F12) return 282 + (c - KeyEvent.KEYCODE_F1);
		switch (c) {
		case KeyEvent.KEYCODE_ENTER: case KeyEvent.KEYCODE_NUMPAD_ENTER: return 13; case KeyEvent.KEYCODE_ESCAPE: return 27; case KeyEvent.KEYCODE_DEL: return 8;
		case KeyEvent.KEYCODE_FORWARD_DEL: return 127; case KeyEvent.KEYCODE_TAB: return 9; case KeyEvent.KEYCODE_SPACE: return 32;
		case KeyEvent.KEYCODE_MINUS: return '-'; case KeyEvent.KEYCODE_EQUALS: return '='; case KeyEvent.KEYCODE_GRAVE: return '`'; case KeyEvent.KEYCODE_COMMA: return ',';
		case KeyEvent.KEYCODE_PERIOD: return '.'; case KeyEvent.KEYCODE_SLASH: return '/'; case KeyEvent.KEYCODE_SEMICOLON: return ';'; case KeyEvent.KEYCODE_APOSTROPHE: return '\'';
		case KeyEvent.KEYCODE_LEFT_BRACKET: return '['; case KeyEvent.KEYCODE_RIGHT_BRACKET: return ']'; case KeyEvent.KEYCODE_BACKSLASH: return '\\';
		case KeyEvent.KEYCODE_DPAD_UP: return 273; case KeyEvent.KEYCODE_DPAD_DOWN: return 274; case KeyEvent.KEYCODE_DPAD_RIGHT: return 275; case KeyEvent.KEYCODE_DPAD_LEFT: return 276;
		case KeyEvent.KEYCODE_INSERT: return 277; case KeyEvent.KEYCODE_MOVE_HOME: return 278; case KeyEvent.KEYCODE_MOVE_END: return 279; case KeyEvent.KEYCODE_PAGE_UP: return 280; case KeyEvent.KEYCODE_PAGE_DOWN: return 281;
		case KeyEvent.KEYCODE_SHIFT_RIGHT: return 303; case KeyEvent.KEYCODE_SHIFT_LEFT: return 304; case KeyEvent.KEYCODE_CTRL_RIGHT: return 305; case KeyEvent.KEYCODE_CTRL_LEFT: return 306;
		case KeyEvent.KEYCODE_ALT_RIGHT: return 307; case KeyEvent.KEYCODE_ALT_LEFT: return 308;
		}
		return 0;
	}
}
