#!/usr/bin/env python3
"""把 pptx 渲染成 PNG，用来肉眼检查排版。

本机只有 libreoffice-writer，没有 impress，soffice 转不了 pptx，
所以用 python-pptx 读形状几何 + PIL 画一遍，近似还原版面。
不追求像素级还原，只要看得出「图文有没有打架、有没有出血」。

用法:
  /home/shuai/桌面/.venv_pptx/bin/python render_pptx.py [deck.pptx] [outdir]
"""
import io
import os
import sys

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN

EMU_IN = 914400.0
FONT_REG = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
FONT_BOLD = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
DPI = 110


def px(emu):
    return int(round(emu / EMU_IN * DPI))


def font(size_pt, bold=False):
    # 1 pt = 1/72 in，图片 1 in = DPI px
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG,
                              max(6, int(round(size_pt / 72.0 * DPI))))


def rgb(color, default=(0, 0, 0)):
    try:
        c = color.rgb
        return (c[0], c[1], c[2])
    except Exception:
        return default


def fill_rgb(sh):
    try:
        if sh.fill.type is None:
            return None
        if sh.fill.type == 5:       # background / none
            return None
        return rgb(sh.fill.fore_color, None)
    except Exception:
        return None


def wrap(draw, text, fnt, max_w):
    """按像素宽度折行。先按字符切，对 CJK 已经够用。"""
    if not text:
        return ['']
    lines, cur = [], ''
    for ch in text:
        if ch == '\n':
            lines.append(cur)
            cur = ''
            continue
        trial = cur + ch
        if draw.textlength(trial, font=fnt) > max_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur = trial
    lines.append(cur)
    return lines


def draw_text(draw, sh, ox, oy):
    tf = sh.text_frame
    x0 = ox + px(sh.left) + int(0.06 * DPI)
    w = px(sh.width) - int(0.12 * DPI)

    # 先排一遍，算出总高，才知道垂直居中 / 靠底时从哪里起笔
    blocks = []
    for p in tf.paragraphs:
        txt = ''.join(r.text for r in p.runs)
        size, bold, color = 14.0, False, (0, 0, 0)
        for r in p.runs:
            if r.font.size:
                size = r.font.size.pt
            bold = bool(r.font.bold)
            try:
                if r.font.color and r.font.color.rgb:
                    color = rgb(r.font.color)
            except Exception:
                pass
            break
        fnt = font(size, bold)
        indent = int(0.25 * DPI * (p.level or 0))
        lines = wrap(draw, txt, fnt, max(10, w - indent))
        lh = int(size / 72.0 * DPI * 1.3)
        sa = int((p.space_after.pt if p.space_after else 0) / 72.0 * DPI)
        blocks.append((lines, fnt, color, indent, lh, sa))

    total = sum(len(b[0]) * b[4] + b[5] for b in blocks)
    y = oy + px(sh.top) + int(0.03 * DPI)
    anchor = tf.vertical_anchor
    if anchor == MSO_ANCHOR.MIDDLE:
        y = oy + px(sh.top) + max(0, (px(sh.height) - total) // 2)
    elif anchor == MSO_ANCHOR.BOTTOM:
        y = oy + px(sh.top) + px(sh.height) - total - int(0.03 * DPI)

    for lines, fnt, color, indent, lh, sa in blocks:
        for ln in lines:
            draw.text((x0 + indent, y), ln, font=fnt, fill=color)
            y += lh
        y += sa


def draw_table(draw, sh, ox, oy):
    tbl = sh.table
    x = ox + px(sh.left)
    y = oy + px(sh.top)
    for i, row in enumerate(tbl.rows):
        rh = px(row.height) if row.height else int(0.3 * DPI)
        for j, cell in enumerate(row.cells):
            cw = px(tbl.columns[j].width)
            try:
                fill = rgb(cell.fill.fore_color, (255, 255, 255))
            except Exception:
                fill = (255, 255, 255)
            draw.rectangle([x, y, x + cw, y + rh], fill=fill,
                           outline=(200, 205, 212))
            txt = cell.text.strip()
            if txt:
                size = 11.0
                color = (255, 255, 255)
                bold = (i == 0)
                for p in cell.text_frame.paragraphs:
                    for r in p.runs:
                        if r.font.size:
                            size = r.font.size.pt
                        try:
                            if r.font.color and r.font.color.rgb:
                                color = rgb(r.font.color)
                        except Exception:
                            pass
                        break
                fnt = font(size, bold)
                tw = draw.textlength(txt, font=fnt)
                draw.text((x + max(2, (cw - tw) // 2), y + max(1, (rh - size) // 2)),
                          txt, font=fnt, fill=color)
            x += cw
        x = ox + px(sh.left)
        y += rh


def render(path, outdir):
    prs = Presentation(path)
    os.makedirs(outdir, exist_ok=True)
    W, H = px(prs.slide_width), px(prs.slide_height)
    outs = []
    for idx, slide in enumerate(prs.slides, 1):
        # 背景：从 slide 的 background.fill 取，取不到就用白
        bgcolor = (255, 255, 255)
        try:
            if slide.background.fill.type == 1:
                bgcolor = rgb(slide.background.fill.fore_color, (255, 255, 255))
        except Exception:
            pass
        img = Image.new('RGB', (W, H), bgcolor)
        draw = ImageDraw.Draw(img)

        for sh in slide.shapes:
            st = sh.shape_type
            # 先画填充形状（文本框没有填充）
            if st in (MSO_SHAPE_TYPE.AUTO_SHAPE, MSO_SHAPE_TYPE.FREEFORM):
                f = fill_rgb(sh)
                if f:
                    try:
                        lc = rgb(sh.line.color, (210, 215, 222))
                    except Exception:
                        lc = (210, 215, 222)
                    draw.rectangle(
                        [px(sh.left), px(sh.top),
                         px(sh.left) + px(sh.width), px(sh.top) + px(sh.height)],
                        fill=f, outline=lc)
            elif st == MSO_SHAPE_TYPE.PICTURE:
                try:
                    blob = sh.image.blob
                    im = Image.open(io.BytesIO(blob)).convert('RGB')
                    im = im.resize((px(sh.width), px(sh.height)))
                    img.paste(im, (px(sh.left), px(sh.top)))
                except Exception as e:
                    draw.rectangle([px(sh.left), px(sh.top),
                                    px(sh.left) + px(sh.width),
                                    px(sh.top) + px(sh.height)],
                                   outline=(255, 0, 0), width=2)
                    draw.text((px(sh.left) + 4, px(sh.top) + 4),
                              f'pic {e}'[:40], font=font(9), fill=(255, 0, 0))
            elif st == MSO_SHAPE_TYPE.TABLE:
                draw_table(draw, sh, 0, 0)

        # 文字最后画，避免被形状盖住
        for sh in slide.shapes:
            if sh.has_text_frame and sh.text_frame.text.strip():
                draw_text(draw, sh, 0, 0)

        p = f'{outdir}/slide_{idx:02d}.png'
        img.save(p)
        outs.append(p)
        print('wrote', p)

    # 拼成两张总览
    cols = 2
    rows = (len(outs) + cols - 1) // cols
    tw, th = 760, int(760 * H / W)
    sheet = Image.new('RGB', (tw * cols + 12 * (cols + 1),
                              th * rows + 12 * (rows + 1)), (235, 238, 242))
    for k, p in enumerate(outs):
        im = Image.open(p).resize((tw, th))
        r, c = divmod(k, cols)
        sheet.paste(im, (12 + c * (tw + 12), 12 + r * (th + 12)))
    sp = f'{outdir}/_contact_sheet.png'
    sheet.save(sp)
    print('wrote', sp)


if __name__ == '__main__':
    deck = sys.argv[1] if len(sys.argv) > 1 else \
        '/home/shuai/桌面/HW4.M2.AANS.2026.SCOUT.pptx'
    od = sys.argv[2] if len(sys.argv) > 2 else \
        '/home/shuai/桌面/.scout_hw4_staging/_preview'
    render(deck, od)
