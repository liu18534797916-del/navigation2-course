#!/usr/bin/env python3
"""PGM (карта Nav2) -> PNG с маркерами робота и цели. Для быстрого просмотра."""
import os
import sys
import yaml
from PIL import Image, ImageDraw

base = sys.argv[1]
robot = tuple(float(v) for v in sys.argv[2].split(',')) if len(sys.argv) > 2 else None
goal = tuple(float(v) for v in sys.argv[3].split(',')) if len(sys.argv) > 3 else None

meta = yaml.safe_load(open(base + '.yaml'))
img = Image.open(os.path.join(os.path.dirname(base), meta['image'])).convert('L')
img = img.transpose(Image.FLIP_TOP_BOTTOM)          # PGM: строка 0 — верх
w, h = img.size
res = meta['resolution']
ox, oy = meta['origin'][0], meta['origin'][1]

rgb = Image.new('RGB', (w, h), (255, 255, 255))
px = rgb.load()
src = img.load()


# map_saver 在栅格最外两圈补的 occupied 不是墙体（实测占全图 occupied 的
# 70% 以上：ring0 / ring1 是满行满列，ring2 以后骤降到个位数）。留成黑色
# 会让人以为是四面围墙，而且真墙离边界至少 20 px，不会误伤。
# 染成 unknown 灰，视觉上就只是「栅格边界」。
def unframe(im, rings=3):
    p = im.load()
    iw, ih = im.size
    for k in range(rings):
        for x in range(iw):
            for y in (k, ih - 1 - k):
                if p[x, y] < 50:
                    p[x, y] = 205
        for y in range(ih):
            for x in (k, iw - 1 - k):
                if p[x, y] < 50:
                    p[x, y] = 205
    return im


img = unframe(img)
for y in range(h):
    for x in range(w):
        v = src[x, y]
        # 灰度：254=free（白） 205=unknown（灰） 0=occupied（黑）
        px[x, y] = (255, 255, 255) if v >= 250 else ((0, 0, 0) if v < 100 else (190, 190, 190))

d = ImageDraw.Draw(rgb)


def mark(pt, color, r=9):
    cx = int((pt[0] - ox) / res)
    cy = int((pt[1] - oy) / res)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=4)
    d.line([cx - r * 2, cy, cx + r * 2, cy], fill=color, width=2)
    d.line([cx, cy - r * 2, cx, cy + r * 2], fill=color, width=2)


if robot:
    mark(robot, (0, 160, 0))
if goal:
    mark(goal, (220, 0, 0))

# 补一圈白边，放进 PPT 才不至于贴着文字
pad = 10
framed = Image.new('RGB', (rgb.width + 2 * pad, rgb.height + 2 * pad),
                   (255, 255, 255))
framed.paste(rgb, (pad, pad))
rgb = framed

out = base + '_view.png'
rgb.save(out)
print(f'{out}  {w}x{h} px  res={res}  origin=({ox:.3f},{oy:.3f})')
print(f'  world x: {ox:.2f} .. {ox + w * res:.2f}   y: {oy:.2f} .. {oy + h * res:.2f}')
