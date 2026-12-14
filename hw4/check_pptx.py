#!/usr/bin/env python3
"""估算 python-pptx 生成的文本框是否溢出。

本机只装了 libreoffice-writer，没有 impress，soffice 无法把 pptx 转 pdf，
所以用一个粗略的排版模型代替肉眼检查：

  中文字符宽度 ≈ 1.0 em，拉丁字符 ≈ 0.55 em
  行高 ≈ 1.25 × 字号
  段间距按 space_after 累加

只报「预计行数 × 行高 > 文本框高度」的情况，作为排版风险的提示。

用法: /home/shuai/桌面/.venv_pptx/bin/python check_pptx.py <file.pptx>
"""
import sys

from pptx import Presentation
from pptx.util import Emu

EMU_IN = 914400.0
PT_IN = 72.0


def char_em(ch):
    """估算一个字符占多少 em。"""
    if ord(ch) < 128:
        return 0.55
    return 1.0


def est_lines(text, width_in, size_pt):
    """按宽度把文本折行，返回行数。"""
    if not text:
        return 1
    per_line = max(1.0, width_in * PT_IN / size_pt)     # 一行的 em 预算
    total = 0
    for seg in text.split('\n'):
        if not seg:
            total += 1
            continue
        em = sum(char_em(c) for c in seg)
        total += max(1, int(-(-em // per_line)))
    return total


def walk(shapes):
    for sh in shapes:
        yield sh
        if sh.shape_type == 6:      # group
            yield from walk(sh.shapes)


def main(path):
    prs = Presentation(path)
    bad = 0
    for idx, slide in enumerate(prs.slides, 1):
        for sh in walk(slide.shapes):
            if not sh.has_text_frame:
                continue
            tf = sh.text_frame
            if not tf.text.strip():
                continue
            w_in = sh.width / EMU_IN
            h_in = sh.height / EMU_IN
            need = 0.0
            for p in tf.paragraphs:
                txt = ''.join(r.text for r in p.runs)
                size = None
                for r in p.runs:
                    if r.font.size:
                        size = r.font.size.pt
                        break
                size = size or 14.0
                # 缩进会吃掉宽度
                avail = w_in - 0.28 * (p.level or 0)
                n = est_lines(txt, avail, size)
                need += n * size * 1.25 / PT_IN
                if p.space_after:
                    need += p.space_after.pt / PT_IN
            # 文本框默认内边距 0.1 in 上下
            slack = h_in - need - 0.06
            if slack < -0.08:
                bad += 1
                print(f'  [溢出] slide {idx:2d}  "{tf.text[:34].strip()}…"  '
                      f'框高 {h_in:.2f}in / 估需 {need:.2f}in  ({slack:+.2f})')
    print(f'\n共 {bad} 处预计溢出' if bad else '\n没有检测到明显的文字溢出')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1
                  else '/home/shuai/桌面/HW4.M2.AANS.2026.SCOUT.pptx'))
