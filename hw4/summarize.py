#!/usr/bin/env python3
"""汇总 5 组 SLAM 对照实验，出 CSV / Markdown / 两张对比图。

数据来源（run_group.sh 产出）：
  maps/<tag>/stats.txt     地图面积统计
  maps/<tag>/params.txt    实际生效的 slam 参数
  maps/<tag>/map.pgm       栅格图
  maps/<tag>/map_view.png  可视化
  logs/<tag>_route.log     闭环轨迹日志（含总用时与终点真值）

跑在系统 python3（有 matplotlib + PIL）上：
  /usr/bin/python3 summarize.py
"""
import csv
import os
import re
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

STG = '/home/shuai/桌面/.scout_hw4_staging'
MAPS = f'{STG}/maps'
LOGS = f'{STG}/logs'
OUT = f'{STG}/report'

GROUPS = [
    ('base8',       'true',  '0.5', 'baseline'),
    ('loopoff8',    'false', '0.5', 'loop_closing off'),
    ('interval2_8', 'true',  '2.0', 'interval 2.0 s'),
    ('both_8',      'false', '2.0', 'both changed'),
]

# 圈数决定漂移能否累积到「scan matching 修不回来」的量级。1 圈时 odom
# 只漂 4.4 度，三组地图几乎完全一样；4 圈漂到 19.6 度，8 圈漂到 39.9 度
# （已超出 CSM 的 +/-20 度粗搜索窗口）。8 圈是主实验，1/4 圈留作对比。
GROUPS_4 = [
    ('base',       'true',  '0.5', 'baseline'),
    ('loop_off',   'false', '0.5', 'loop_closing off'),
    ('interval_2', 'true',  '2.0', 'interval 2.0 s'),
]

LAPS = {t: 8 for t in ['base8', 'loopoff8', 'interval2_8', 'both_8']}

COLORS = ['#2a6fdb', '#e08b1e', '#3fa14a', '#c8392b', '#7a4fbf']


def parse_stats(path):
    if not os.path.isfile(path):
        return None
    txt = open(path).read()
    d = {}

    def grab(pat, key, cast=float):
        m = re.search(pat, txt)
        if m:
            d[key] = cast(m.group(1))

    grab(r'原图\s+(\d+) x (\d+) px', 'w', int)
    m = re.search(r'原图\s+(\d+) x (\d+) px', txt)
    if m:
        d['w'] = int(m.group(1))
        d['h'] = int(m.group(2))
    grab(r'@\s*([\d.]+)\s*m/px', 'res')
    grab(r'free\s+\d+ px =\s*([\d.]+) m2', 'free')
    grab(r'occupied\s+\d+ px =\s*([\d.]+) m2', 'occ')
    grab(r'unknown\s+\d+ px =\s*([\d.]+) m2', 'unk')
    grab(r'覆盖率\s+([\d.]+) %', 'cov')
    return d if 'free' in d else None


def parse_route(path):
    """从 route 日志里取总用时和终点真值。"""
    if not os.path.isfile(path):
        return None
    txt = open(path).read()
    m = re.search(r'闭环结束：真值 \(([-\d.]+),([-\d.]+)\) yaw=([-\d.]+)deg\s+总用时 ([\d.]+)s', txt)
    if not m:
        return None
    return {'x': float(m.group(1)), 'y': float(m.group(2)),
            'yaw': float(m.group(3)), 'sec': float(m.group(4))}


def parse_params(path):
    """从 params.txt 取实际生效的两个参数（ros2 param get 的输出）。"""
    if not os.path.isfile(path):
        return {}
    lines = [l.strip() for l in open(path) if l.strip()]
    out = {}
    vals = [l for l in lines if l.startswith(('Boolean value', 'Double value'))]
    # 顺序与 run_group.sh 里的 param get 一致
    keys = ['do_loop_closing', 'minimum_time_interval', 'resolution',
            'use_scan_matching', 'minimum_travel_distance']
    for k, v in zip(keys, vals):
        out[k] = v.split(':')[-1].strip()
    return out


def pgm_to_array(path):
    """读 P5 二进制 PGM（map_saver 的默认输出）。"""
    with open(path, 'rb') as f:
        data = f.read()
    # 跳过魔数、注释、尺寸、最大灰度
    idx = 0
    fields = []
    while len(fields) < 4:
        # 跳过空白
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
    idx += 1  # 最后一个分隔符
    w, h = int(fields[1]), int(fields[2])
    a = np.frombuffer(data[idx:idx + w * h], dtype=np.uint8)
    # frombuffer 是只读视图，调用方要原地改灰度（比如把栅格边界的伪 occupied
    # 染成 unknown），所以这里先拷贝一份。
    return a.reshape(h, w).copy()


def collect(groups):
    rows = []
    for tag, lc, mti, label in groups:
        st = parse_stats(f'{MAPS}/{tag}/stats.txt')
        rt = parse_route(f'{LOGS}/{tag}_route.log')
        pr = parse_params(f'{MAPS}/{tag}/params.txt')
        rows.append({
            'tag': tag, 'label': label,
            'loop_arg': lc, 'interval_arg': mti,
            'lc_eff': pr.get('do_loop_closing', '?'),
            'mti_eff': pr.get('minimum_time_interval', '?'),
            'res': st['res'] if st else None,
            'w': st.get('w') if st else None,
            'h': st.get('h') if st else None,
            'free': st['free'] if st else None,
            'occ': st['occ'] if st else None,
            'unk': st['unk'] if st else None,
            'cov': st['cov'] if st else None,
            'sec': rt['sec'] if rt else None,
            'end_x': rt['x'] if rt else None,
            'end_y': rt['y'] if rt else None,
            'end_yaw': rt['yaw'] if rt else None,
        })
    return rows


def md_table(rows):
    lines = [
        '| 组 | do_loop_closing | minimum_time_interval | 地图尺寸 | free m² | occupied m² | unknown m² | 覆盖率 % | 耗时 s | 终点误差 cm |',
        '|---|---|---|---|---|---|---|---|---|---|',
    ]
    for r in rows:
        if r['free'] is None:
            lines.append(f"| {r['tag']} | {r['loop_arg']} | {r['interval_arg']} | — | — | — | — | — | — | — |")
            continue
        err = '—'
        if r['end_x'] is not None:
            ex = (r['end_x'] - 1.5) * 100
            ey = (r['end_y'] - 1.0) * 100
            err = f'{np.hypot(ex, ey):.1f}'
        lines.append(
            f"| {r['tag']} | {r['lc_eff']} | {r['mti_eff']} | {r['w']}x{r['h']} | "
            f"{r['free']:.2f} | {r['occ']:.2f} | {r['unk']:.2f} | {r['cov']:.2f} | "
            f"{r['sec']:.1f} | {err} |")
    return '\n'.join(lines) + '\n'


def draw_maps(rows):
    imgs = []
    for r in rows:
        p = f"{MAPS}/{r['tag']}/map.pgm"
        if not os.path.isfile(p):
            continue
        a = pgm_to_array(p)
        # map_saver 在栅格最外两圈补的 occupied 不是墙体（实测占全图 occupied 的
        # 70% 以上：ring0 / ring1 是满行满列，ring2 以后骤降到个位数）。留黑会让
        # 人以为是四面围墙；真墙离边界至少 20 px，染灰不会误伤。
        for k in range(3):
            for sl in (a[k], a[-1 - k], a[:, k], a[:, -1 - k]):
                sl[sl < 50] = 205
        rgb = np.stack([a, a, a], axis=-1)
        im = Image.fromarray(rgb)
        target_h = 420
        im = im.resize((max(1, int(im.width * target_h / im.height)), target_h),
                       Image.NEAREST)
        imgs.append((r['tag'], np.asarray(im)))
    if not imgs:
        return
    pad = 24
    label_h = 26
    total_w = sum(a.shape[1] for _, a in imgs) + pad * (len(imgs) + 1)
    canvas = np.full((420 + label_h + pad * 2, total_w, 3), 255, dtype=np.uint8)
    xoff = pad
    for _, a in imgs:
        canvas[pad + label_h:pad + label_h + 420, xoff:xoff + a.shape[1]] = a
        xoff += a.shape[1] + pad
    out_im = Image.fromarray(canvas)
    fig2, ax2 = plt.subplots(figsize=(out_im.width / 150, out_im.height / 150), dpi=150)
    ax2.imshow(out_im)
    ax2.axis('off')
    xoff = pad
    for tag, a in imgs:
        cx = (xoff + a.shape[1] / 2) / out_im.width
        ax2.text(cx, 0.985, tag, transform=ax2.transAxes,
                 ha='center', va='top', fontsize=11)
        xoff += a.shape[1] + pad
    fig2.tight_layout(pad=0.2)
    fig2.savefig(f'{OUT}/fig_maps.png')
    plt.close(fig2)


def main():
    os.makedirs(OUT, exist_ok=True)
    rows8 = collect(GROUPS)
    rows4 = collect(GROUPS_4)

    # ---------- CSV ----------
    keys = ['tag', 'label', 'loop_arg', 'interval_arg', 'lc_eff', 'mti_eff',
            'res', 'w', 'h', 'free', 'occ', 'unk', 'cov', 'sec',
            'end_x', 'end_y', 'end_yaw']
    with open(f'{OUT}/report.csv', 'w', newline='') as f:
        wtr = csv.DictWriter(f, fieldnames=keys)
        wtr.writeheader()
        for r in rows8 + rows4:
            wtr.writerow({k: r[k] for k in keys})

    # ---------- Markdown ----------
    md = ('## 主实验：8 圈（76.8 m，odom 漂 39.9°）\n\n'
          + md_table(rows8) +
          '\n## 圈数对比：同参数下 1 / 4 / 8 圈\n\n'
          + md_table(rows4))
    open(f'{OUT}/report.md', 'w').write(md)
    print(md)

    ok8 = [r for r in rows8 if r['free'] is not None]
    ok4 = [r for r in rows4 if r['free'] is not None]
    if not ok8 and not ok4:
        print('!! 没有任何一组成图，跳过画图')
        return 1

    # ---------- 四格：每项单独缩放 ----------
    # 四个指标的量级差 70 倍（free 41 m² vs occupied 0.6 m²），画在同一根
    # y 轴上 occupied 就只剩一条线，什么都看不出来。所以拆成 2x2，每格
    # 用自己的 y 轴；只画 8 圈主实验。
    ok = ok8 or ok4
    fig, axes = plt.subplots(2, 2, figsize=(10.5, 6.4), dpi=150)
    panels = [
        ('free area, m²', 'free', '#3fa14a'),
        ('occupied area, m²', 'occ', '#c8392b'),
        ('unknown area, m²', 'unk', '#9aa0a6'),
        ('coverage, %', 'cov', '#2a6fdb'),
    ]
    tags = [r['tag'] for r in ok]
    xpos = np.arange(len(ok))
    for ax, (ylab, key, color) in zip(axes.flat, panels):
        vals = [r[key] for r in ok]
        ax.bar(xpos, vals, 0.55, color=color)
        ax.set_xticks(xpos)
        ax.set_xticklabels(tags, fontsize=9)
        ax.set_ylabel(ylab, fontsize=9)
        ax.grid(axis='y', alpha=0.3)
        lo, hi = min(vals), max(vals)
        span = max(hi - lo, hi * 0.02)
        ax.set_ylim(lo - span * 0.8, hi + span * 0.8)
        for i, v in enumerate(vals):
            ax.text(i, v, f'{v:.2f}', ha='center', va='bottom', fontsize=8)
    fig.suptitle('8 laps / 76.8 m / odom drift 39.9° — same physical trajectory, '
                 'only two SLAM parameters changed', fontsize=10)
    fig.tight_layout()
    fig.savefig(f'{OUT}/fig_area.png')
    plt.close(fig)

    # ---------- 覆盖率 + 耗时 ----------
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.8), dpi=150)
    tags = [r['tag'] for r in ok]
    a1.bar(tags, [r['cov'] for r in ok], color=COLORS[:len(ok)])
    a1.set_ylabel('coverage, %')
    a1.set_title('Coverage (free+occupied)')
    a1.grid(axis='y', alpha=0.3)
    a1.set_ylim(min(r['cov'] for r in ok) - 3, max(r['cov'] for r in ok) + 2)
    for i, r in enumerate(ok):
        a1.text(i, r['cov'] + 0.1, f"{r['cov']:.2f}", ha='center', fontsize=8)
    secs = [r['sec'] if r['sec'] is not None else 0 for r in ok]
    a2.bar(tags, secs, color=COLORS[:len(ok)])
    a2.set_ylabel('route time, s')
    a2.set_title('Closed-loop run time')
    a2.grid(axis='y', alpha=0.3)
    for i, s in enumerate(secs):
        a2.text(i, s + 1, f'{s:.0f}', ha='center', fontsize=8)
    fig.tight_layout()
    fig.savefig(f'{OUT}/fig_cov_time.png')
    plt.close(fig)

    # ---------- 地图并排 ----------
    draw_maps(ok8 or ok4)

    print(f'图表已写入 {OUT}/')
    return 0


if __name__ == '__main__':
    sys.exit(main())
