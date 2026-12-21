"""make_store_overlays.py [OUT] - this project's own overlays for the App Store build (ios/overlays, PNG 846 x 1080, the
overlay sheet: alpha 255 printed, 51 the coloured see-through plastic, 0 clear - as the core reads a PNG overlay).

Pole Position: drawn here after the original GCE overlay's layout and plastic colours (the sky, the green verge and the
orange road with its lines, the chequered flags, the bar with 1st GEAR / 2nd GEAR / GAS) with this project's own
lettering - nothing copied from another conversion (the PC's Pole Position.art is Mike Chambers', whom we could not
reach, 2026-12-21). Copyright (c) 2026 Hugo Bokhorst. Part of Vectrex_EMU; see LICENSE.md."""
import os
import sys
from PIL import Image, ImageDraw, ImageFont

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(R, 'ios', 'overlays')
W, H, S = 846, 1080, 4                         # (the sheet; drawn 4 x larger, then scaled down: smooth edges)
SEE = 51                                       # (the plastic's alpha)
SKY, GREEN, ROAD = (0, 209, 255), (0, 156, 0), (255, 165, 0)
FONTS = 'C:/Windows/Fonts' if os.name == 'nt' else '/usr/share/fonts'


def font(name, size):
    for n in name:
        for d in (FONTS, '/Library/Fonts', '/System/Library/Fonts/Supplemental'):
            p = os.path.join(d, n)
            if os.path.isfile(p):
                return ImageFont.truetype(p, size * S)
    return ImageFont.load_default()


def s(*v):
    return [x * S for x in v]


def pole_position():
    im = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 255))
    d = ImageDraw.Draw(im)
    # the frame: a white edge round the window, the window clear for now
    d.rounded_rectangle(s(25, 23, 817, 1052), radius=30 * S, fill=(255, 255, 255, 255))
    d.rounded_rectangle(s(32, 30, 810, 1045), radius=24 * S, fill=(0, 0, 0, 0))
    # the plastic: the sky, the green verge, the orange road - and the lines where they meet, closer together near
    # the horizon (as the original)
    def band(y0, y1, c):
        d.rectangle(s(32, y0, 810, y1), fill=c + (SEE,))
    band(30, 330, SKY)
    for y0, y1, c in ((330, 336, GREEN), (336, 344, SKY), (344, 349, GREEN), (349, 360, SKY), (360, 368, GREEN),
                      (368, 376, SKY), (376, 388, GREEN), (388, 528, GREEN), (528, 533, ROAD), (533, 540, GREEN),
                      (540, 548, ROAD), (548, 1010, ROAD)):
        band(y0, y1, c)
    for y, t in ((562, 3), (583, 3), (608, 3), (642, 3), (694, 3)):     # (the road's lines, wider apart nearer)
        band(y, y + t, GREEN)
    d.rounded_rectangle(s(32, 30, 810, 1045), radius=24 * S, outline=(255, 255, 255, 255), width=1 * S)
    # the notch at the top (the controller cable's place on the real overlay)
    d.ellipse(s(423 - 80, 2 - 80, 423 + 80, 2 + 80), fill=(255, 255, 255, 255))
    d.ellipse(s(423 - 74, 2 - 74, 423 + 74, 2 + 74), fill=(0, 0, 0, 255))
    d.rectangle(s(0, 0, W, 22), fill=(0, 0, 0, 255))
    # the chequered flags in the top corners: a diamond of 4 x 4 squares on a white edge, with its pole
    def flag(cx, cy, pole_dx):
        d.line(s(cx - pole_dx * 0.95, cy - 52, cx + pole_dx * 0.3, cy - 16), fill=(255, 255, 255, 255), width=4 * S)
        half = 48
        d.polygon(s(cx, cy - half - 4, cx + half + 4, cy, cx, cy + half + 4, cx - half - 4, cy), fill=(255, 255, 255, 255))
        step = half / 2.0
        for i in range(4):
            for j in range(4):
                u0, v0 = -half + i * step, -half + j * step                # (a square in the diamond's own axes)
                pts = []
                for du, dv in ((0, 0), (step, 0), (step, step), (0, step)):
                    u, v = u0 + du, v0 + dv
                    pts += [cx + (u - v) / 2.0, cy + (u + v) / 2.0]
                d.polygon(s(*pts), fill=(ROAD + (255,)) if (i + j) % 2 == 0 else (0, 0, 0, 255))
    flag(72, 66, 60)
    flag(774, 66, -60)
    # the bar at the bottom: green, its words white
    d.rectangle(s(33, 1012, 809, 1044), fill=(0, 105, 0, 255))
    small = font(('arialbd.ttf', 'Arial Bold.ttf', 'DejaVuSans-Bold.ttf'), 17)
    for x, word in ((196, '1st  GEAR'), (337, '2nd  GEAR'), (542, 'GAS'), (689, 'GAS')):
        d.text(s(x, 1018), word, font=small, fill=(255, 255, 255, 255))
        tw = d.textlength(word, font=small) / S
        d.ellipse(s(x + tw + 8, 1022, x + tw + 19, 1033), fill=(255, 255, 255, 255))
    # the steering wheel's sign, bottom left: a green disc in a black ring, L <-> R
    d.ellipse(s(68, 970, 146, 1048), fill=(0, 0, 0, 255))
    d.ellipse(s(73, 975, 141, 1043), fill=(0, 105, 0, 255))
    tiny = font(('arialbd.ttf', 'Arial Bold.ttf', 'DejaVuSans-Bold.ttf'), 10)
    d.text(s(78, 1002), 'L', font=tiny, fill=(255, 255, 255, 255))
    d.text(s(131, 1002), 'R', font=tiny, fill=(255, 255, 255, 255))
    d.polygon(s(88, 1009, 98, 1003, 98, 1015), fill=(255, 255, 255, 255))
    d.polygon(s(130, 1009, 120, 1003, 120, 1015), fill=(255, 255, 255, 255))
    d.rectangle(s(98, 1006, 120, 1012), fill=(255, 255, 255, 255))
    # the name: a white sign on two black posts, its letters ours - orange, black edged, leaning forward
    d.rectangle(s(242, 955, 250, 1012), fill=(0, 0, 0, 255))
    d.rectangle(s(643, 955, 651, 1012), fill=(0, 0, 0, 255))
    d.rectangle(s(250, 962, 643, 1008), fill=(255, 255, 255, 255))
    d.rectangle(s(250, 962, 643, 1008), outline=(0, 0, 0, 255), width=3 * S)
    big = font(('ariblk.ttf', 'Arial Black.ttf', 'DejaVuSans-Bold.ttf'), 32)
    name = 'POLE POSITION'
    txt = Image.new('RGBA', (420 * S, 60 * S), (0, 0, 0, 0))
    t = ImageDraw.Draw(txt)
    tw = t.textlength(name, font=big)
    t.text(((420 * S - tw) / 2, 6 * S), name, font=big, fill=ROAD + (255,), stroke_width=3 * S, stroke_fill=(0, 0, 0, 255))
    sh = 0.22                                    # (leaning forward, as a racing name)
    txt = txt.transform(txt.size, Image.AFFINE, (1, sh, -sh * 30 * S, 0, 1, 0), resample=Image.BICUBIC)
    im.alpha_composite(txt, (int(237 * S), int(956 * S)))
    return im.resize((W, H), Image.LANCZOS)


def main():
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, 'Pole Position.png')
    pole_position().save(p)
    print('made', p)


if __name__ == '__main__':
    main()
