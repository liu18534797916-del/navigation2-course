#!/usr/bin/env python3
"""量化 SLAM 地图的「墙体重影」，比 occupied 面积更敏感。

为什么不能只看 occupied 面积：
  重影是墙被画成两条平行细线，两条细线的像素总数和一条略粗的线差不多，
  所以 occupied 面积对重影几乎不敏感（实测 8 圈两组只差 7%）。

三个更直接的指标：
  1. 墙厚   —— 每个 occupied 像素到最近非 occupied 的距离，取均值 ×2。
               单线墙约 1-2 px（0.05-0.10 m），重影会把均值推高。
  2. 碎片度 —— free 空间的连通域个数。重影的墙会横切 free 区域，
               把一个大房间切成多块。
  3. 悬空点 —— 4 邻域内非 occupied 的 occupied 像素占比。重影线更细碎、
               孤立点多。

用法：
  /usr/bin/python3 analyze_maps.py                 # 分析全部已完成的组
  /usr/bin/python3 analyze_maps.py base8 loopoff8  # 只看指定组
"""
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from scipy import ndimage

# 图标题里有中文，默认 DejaVu Sans 没有 CJK 字形会画成方块
plt.rcParams['font.sans-serif'] = ['Noto Sans CJK SC', 'Noto Serif CJK SC',
                                   'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

STG = '/home/shuai/桌面/.scout_hw4_staging'
MAPS = f'{STG}/maps'
OUT = f'{STG}/report'

# 四组地图保存时的 origin 各不相同（每张都是紧贴着内容裁的），而且
# map_saver 会在最外两圈补上 occupied 伪影（占全部 occupied 像素的 70%+）。
# 所以与 map_stats.py 用同一个世界坐标窗口，面积才能横比。
sys.path.insert(0, STG)
from map_stats import WINDOW, crop_window   # noqa: E402

# 与 summarize.py 保持一致的组顺序
ALL = ['base8', 'loopoff8', 'interval2_8', 'both_8',
       'base', 'loop_off', 'interval_2']


def read_yaml_origin(path):
    """取 map.yaml 的 resolution 和 origin（每张图保存时的原点不一样）。"""
    res, ox, oy = 0.05, 0.0, 0.0
    if not os.path.isfile(path):
        return res, ox, oy
    for line in open(path):
        line = line.strip()
        if line.startswith('resolution:'):
            res = float(line.split(':')[1])
        elif line.startswith('origin:'):
            parts = line.split('[')[1].split(']')[0].split(',')
            ox, oy = float(parts[0]), float(parts[1])
    return res, ox, oy


# 四组地图保存时的 origin 各不相同（每张都是紧贴着内容裁的），
# 而且 map_saver 会在最外两圈补上 occupied 伪影（占全部 occupied 像素的
# 70%+）。所以与 map_stats.py 用同一个世界坐标窗口，比较才有意义。
def world_crop(a, yaml_path):
    """按世界坐标把栅格图裁到 WINDOW（复用 map_stats 的裁剪函数）。"""
    if not yaml_path or not os.path.isfile(yaml_path):
        return None
    res, ox, oy = read_yaml_origin(yaml_path)
    c, _ = crop_window(a, {'resolution': res, 'origin': [ox, oy, 0]})
    return c


def read_pgm(path):
    with open(path, 'rb') as f:
        data = f.read()
    idx, fields = 0, []
    while len(fields) < 4:
        while idx < len(data) and data[idx:idx + 1].isspace():
            idx += 1
        if data[idx:idx + 1] == b'#':
            while idx < len(data) and data[idx:idx + 1] != b'\n':
                idx += 1
            continue
        start = idx
        while idx < len(data) and not data[idx:idx + 1].isspace():
            idx += 1
        fields.append(data[start:idx])
    idx += 1
    w, h = int(fields[1]), int(fields[2])
    return np.frombuffer(data[idx:idx + w * h], dtype=np.uint8).reshape(h, w)


def metrics(pgm_path, yaml_path=None, res=0.05):
    full = read_pgm(pgm_path)
    # 墙厚/连通域必须基于裁剪后的图：map_saver 的最外两圈伪 occupied
    # 是 2 px 的直线，会把平均墙厚拉低、把 free 切得乱七八糟。
    a = world_crop(full, yaml_path)
    if a is None:
        a = full
    occ = a < 50            # map_saver: 0 = occupied
    free = a >= 250         # 254 = free；205 = unknown 不参与

    if occ.sum() == 0:
        return None

    # 同一世界窗口下的构成 —— 仅这一组能横比
    cropped = {'free': float(free.sum() * res * res),
               'occ': float(occ.sum() * res * res),
               'unk': float((a.shape[0] * a.shape[1] - free.sum()
                             - occ.sum()) * res * res)}

    # --- 1. 墙厚 ---
    # distance_transform 给出到最近零像素的距离；对 occupied 取反再算，
    # 得到每个墙像素到最近非墙像素的步数，×2 近似整条墙的厚度。
    dt = ndimage.distance_transform_edt(occ)
    thick_px = 2.0 * dt[occ]
    thick = {
        'mean_px': float(thick_px.mean()),
        'mean_m': float(thick_px.mean() * res),
        'p90_px': float(np.percentile(thick_px, 90)),
        'thick_frac': float((thick_px > 2.5).mean()),  # 厚于 2.5 px 的比例
    }

    # --- 2. free 连通域 ---
    lbl, ncomp = ndimage.label(free)
    sizes = ndimage.sum(free, lbl, range(1, ncomp + 1))
    big = int((sizes > 200).sum())      # 忽略零星小块
    frag = {'comp_total': int(ncomp), 'comp_big': big,
            'largest_frac': float(sizes.max() / free.sum()) if ncomp else 0.0}

    # --- 3. 悬空点 ---
    # 3x3 邻域里 occupied 邻居 <= 2 的墙像素，属于细碎重影线的典型形态
    nb = ndimage.convolve(occ.astype(np.uint8), np.ones((3, 3), np.uint8),
                          mode='constant') - occ
    sparse = float((nb[occ] <= 2).mean())

    return {'occ_px': int(occ.sum()), 'free_px': int(free.sum()),
            'thick': thick, 'frag': frag, 'sparse': sparse,
            'crop': cropped}


def main():
    tags = sys.argv[1:] or ALL
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for t in tags:
        p = f'{MAPS}/{t}/map.pgm'
        if not os.path.isfile(p):
            continue
        m = metrics(p, f'{MAPS}/{t}/map.yaml')
        if not m:
            continue
        rows.append((t, m))
        cr = m['crop'] or {}
        print(f"{t:12s} occ={m['occ_px']:5d}px  "
              f"墙厚 mean={m['thick']['mean_m']:.3f}m "
              f"p90={m['thick']['p90_px']:.1f}px  "
              f"厚墙占比={m['thick']['thick_frac'] * 100:.1f}%  "
              f"free连通域={m['frag']['comp_big']:3d}  "
              f"同窗口 free={cr.get('free', 0):.2f} "
              f"occ={cr.get('occ', 0):.2f} "
              f"unk={cr.get('unk', 0):.2f} m2")

    if not rows:
        print('!! 没有可分析的地图')
        return 1

    # ---------- 三指标柱状图 ----------
    tags_l = [t for t, _ in rows]
    x = np.arange(len(rows))
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8), dpi=150)
    spec = [
        ([m['crop']['occ'] if m['crop'] else 0 for _, m in rows],
         'occupied area in the same 7.4x7.4 m window, m²', '同窗口 occupied'),
        ([m['thick']['mean_m'] for _, m in rows], 'mean wall thickness, m',
         '平均墙厚'),
        ([m['thick']['thick_frac'] * 100 for _, m in rows],
         'wall px thicker than 2.5 px, %', '厚墙像素占比'),
    ]
    for ax, (vals, ylab, ttl) in zip(axes, spec):
        ax.bar(x, vals, color='#2a6fdb')
        ax.set_xticks(x)
        ax.set_xticklabels(tags_l, rotation=35, ha='right', fontsize=8)
        ax.set_ylabel(ylab, fontsize=9)
        ax.set_title(ttl, fontsize=10)
        ax.grid(axis='y', alpha=0.3)
        for i, v in enumerate(vals):
            ax.text(i, v, f'{v:.2f}' if v < 100 else f'{v:.0f}',
                    ha='center', va='bottom', fontsize=7)
    fig.tight_layout()
    p = f'{OUT}/fig_wall.png'
    fig.savefig(p)
    plt.close(fig)
    print(f'\n图已写入 {p}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
