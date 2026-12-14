#!/usr/bin/env python3
"""统计 slam_toolbox / map_saver 保存的 PGM 地图。

灰度约定（nav2 map_saver 与 slam_toolbox 一致）：
    0            = occupied（黑）
    254          = free（白）
    205          = unknown（灰）

**为什么要裁窗口**：map_saver 保存时会在栅格的最外两圈补上 occupied
伪影（不是真实墙体）。实测 base8 全图 821 个 occupied 像素里有约 600 个
是这两圈边框，真实墙体只有 235 个 —— 边框占了 73%，会把参数差异淹掉。
所以面积统计统一在固定的世界坐标窗口内进行，窗口选在伪影边框以内、
同时又能完整包含左墙（x∈[-0.25,0.25]）和下墙（y∈[-0.25,0.25]）。

用法: map_stats.py <map_basename_without_ext> [...]
"""
import os
import sys

import numpy as np
import yaml
from PIL import Image

# 统计窗口（世界坐标，m）。场地的围墙在 x=0 / x=8 / y=0 / y=8 处，
# 厚 0.5 m，所以左墙占 x∈[-0.25,0.25]。地图边界在 x≈-1.28 / y≈-0.80，
# 留出的这 1 m 左右就是伪影边框所在的位置。
WINDOW = (-1.0, 6.0, -0.6, 6.5)


def crop_window(a, meta, win=WINDOW):
    """按世界坐标裁剪栅格。PGM 第 0 行对应 y 最大的位置。"""
    res = float(meta['resolution'])
    ox, oy = float(meta['origin'][0]), float(meta['origin'][1])
    h, w = a.shape
    xmin, xmax, ymin, ymax = win
    c0 = max(0, int(round((xmin - ox) / res)))
    c1 = min(w, int(round((xmax - ox) / res)))
    r0 = max(0, int(round((oy + h * res - ymax) / res)))
    r1 = min(h, int(round((oy + h * res - ymin) / res)))
    if c1 <= c0 or r1 <= r0:
        return None, (0, 0, 0, 0)
    return a[r0:r1, c0:c1], (r0, r1, c0, c1)


def stats(base):
    meta = yaml.safe_load(open(base + '.yaml'))
    img_path = meta['image']
    if not os.path.isabs(img_path):
        img_path = os.path.join(os.path.dirname(base), img_path)
    full = np.array(Image.open(img_path).convert('L'))
    res = float(meta['resolution'])
    cell = res * res
    h, w = full.shape

    a, (r0, r1, c0, c1) = crop_window(full, meta)
    if a is None:
        a = full
        r0, r1, c0, c1 = 0, h, 0, w
    ch, cw = a.shape

    # 用阈值而不是相等判断，容忍 map_saver 的平滑
    occ = int((a < 100).sum())
    free = int((a >= 250).sum())
    unk = int(((a >= 100) & (a < 250)).sum())
    ox, oy = float(meta['origin'][0]), float(meta['origin'][1])
    return dict(
        base=os.path.basename(base),
        w=w, h=h, res=res,
        cw=cw, ch=ch,
        win_x=(ox + c0 * res, ox + c1 * res),
        win_y=(oy + (h - r1) * res, oy + (h - r0) * res),
        free=free, occ=occ, unk=unk,
        free_m2=free * cell, occ_m2=occ * cell, unk_m2=unk * cell,
        total_m2=cw * ch * cell,
        coverage=100.0 * (free + occ) / (cw * ch),
        xmin=ox, xmax=ox + w * res,
        ymin=oy, ymax=oy + h * res,
    )


def main():
    for base in sys.argv[1:]:
        base = base[:-4] if base.endswith(('.pgm', '.yaml')) else base
        if not os.path.exists(base + '.yaml'):
            print(f'!! 缺少 {base}.yaml')
            continue
        s = stats(base)
        print(f'=== {s["base"]} ===')
        print(f'  原图     {s["w"]} x {s["h"]} px @ {s["res"]} m/px')
        print(f'  统计窗口 x {s["win_x"][0]:.2f}..{s["win_x"][1]:.2f}  '
              f'y {s["win_y"][0]:.2f}..{s["win_y"][1]:.2f}  '
              f'({s["cw"]} x {s["ch"]} px = {s["total_m2"]:.1f} m2)')
        print(f'  free     {s["free"]:7d} px = {s["free_m2"]:7.2f} m2')
        print(f'  occupied {s["occ"]:7d} px = {s["occ_m2"]:7.2f} m2')
        print(f'  unknown  {s["unk"]:7d} px = {s["unk_m2"]:7.2f} m2')
        print(f'  覆盖率   {s["coverage"]:.2f} %  (窗口内 free+occupied)')


if __name__ == '__main__':
    main()
