#!/usr/bin/env python3
"""画「场地 + 单圈轨迹 + 已知区域」示意图，给 PPT 第 3 页用。

为什么不用 map.pgm 直接放：激光量程只有 3.5 m 左右（README 第六节），
所以 slam_toolbox 能看到的已知区域只有 7.55×7.55 m（origin -1.27,-0.80，
151 px @ 0.05 m/px）。右墙 x = 7.75 和上墙 y = 7.75 都在这个范围之外。
直接展示成品图，读者会以为「围墙没建出来」；其实只是量程不够。
这里按 mapping.world 的几何重画一遍，再把实际已知区域用红色虚线框标出来。

用法：
  /usr/bin/python3 gen_field_fig.py
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle

# NotoSansCJK-Regular.ttc 是 TrueType Collection，matplotlib 只按第一个 face
# （Noto Sans CJK JP）注册，写 'Noto Sans CJK SC' 会静默回落到 DejaVu 变成方块。
# JP face 同样覆盖简体汉字字形，用它就行。
plt.rcParams['font.sans-serif'] = ['Noto Sans CJK JP', 'Noto Serif CJK JP',
                                   'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

OUT = '/home/shuai/桌面/.scout_hw4_staging/report/fig_field.png'

WALL_C = '#c9d0da'
OBST_C = '#8d97a6'
PATH_C = '#2a6fdb'
FRAME_C = '#c8392b'

# --- mapping.world 里的几何 -------------------------------------------------
WALLS = [  # (cx, cy, w, h)
    (4.0, 0.0, 8.5, 0.5), (4.0, 8.0, 8.5, 0.5),
    (0.0, 4.0, 0.5, 8.5), (8.0, 4.0, 0.5, 8.5),
]
BOXES = [
    (4.0, 4.0, 2.4, 0.3),                       # 长墙 obstacle_center
    (3.0, 2.5, 0.6, 0.6), (5.0, 2.5, 0.6, 0.6),
    (2.0, 5.5, 0.6, 0.6), (6.0, 5.5, 0.6, 0.6),
]
CYL = (6.5, 1.5, 0.35)                          # column_round

# --- 单圈航点（route_ctl.py 的 LAPS 轨迹）-----------------------------------
WPS = [(1.5, 1.0), (4.0, 1.0), (4.0, 3.3), (1.5, 3.3), (1.5, 1.0)]

# --- base8 的已知区域（maps/base8/map.yaml）----------------------------------
MAP_ORIGIN = (-1.271, -0.801)
MAP_W = MAP_H = 151 * 0.05


def main():
    fig, ax = plt.subplots(figsize=(6.6, 6.6), dpi=150)
    ax.set_aspect('equal')

    for cx, cy, w, h in WALLS:
        ax.add_patch(Rectangle((cx - w / 2, cy - h / 2), w, h,
                               fc=WALL_C, ec='none', zorder=1))
    for cx, cy, w, h in BOXES:
        ax.add_patch(Rectangle((cx - w / 2, cy - h / 2), w, h,
                               fc=OBST_C, ec='none', zorder=2))
    ax.add_patch(Circle((CYL[0], CYL[1]), CYL[2], fc=OBST_C, ec='none',
                        zorder=2))

    # 轨迹：逐段画箭头，避免 annotate 的箭头穿过障碍
    for i in range(len(WPS) - 1):
        (x0, y0), (x1, y1) = WPS[i], WPS[i + 1]
        ax.annotate('', xy=(x1, y1), xytext=(x0, y0),
                    arrowprops=dict(arrowstyle='-|>', color=PATH_C, lw=2.0,
                                    shrinkA=0, shrinkB=0, mutation_scale=14),
                    zorder=4)
    for i, (x, y) in enumerate(WPS[:-1], 1):
        ax.plot([x], [y], 'o', ms=9, mfc='white', mec=PATH_C, mew=2, zorder=5)
        ax.text(x + 0.14, y + 0.18, f'{i}', color=PATH_C, fontsize=12,
                fontweight='bold', zorder=5)

    # 机器人的出发点（同 1 号航点，单独标注）
    ax.text(WPS[0][0] - 0.05, WPS[0][1] - 0.42, '起点 = 终点', color=PATH_C,
            fontsize=9.5, ha='left')

    # 实际被扫描到的范围（激光量程限制所致）
    ax.add_patch(Rectangle(MAP_ORIGIN, MAP_W, MAP_H, fill=False, ec=FRAME_C,
                           lw=1.5, ls=(0, (7, 5)), zorder=3))
    ax.text(MAP_ORIGIN[0] + 0.12, MAP_ORIGIN[1] + MAP_H - 0.45,
            f'已知区域 {MAP_W:.2f}×{MAP_H:.2f} m\n（激光量程 ~3.5 m，右墙/上墙在图外）',
            color=FRAME_C, fontsize=9.5, va='top', zorder=6)

    ax.set_xlim(-1.7, 8.8)
    ax.set_ylim(-1.5, 8.8)
    ax.set_xlabel('x, m', fontsize=10)
    ax.set_ylabel('y, m', fontsize=10)
    ax.set_title('8×8 m 场地 · 单圈 9.6 m · 4 次左转后回到起点', fontsize=11.5)
    ax.grid(alpha=0.22, lw=0.6)
    for sp in ('top', 'right'):
        ax.spines[sp].set_visible(False)

    fig.tight_layout()
    fig.savefig(OUT)
    plt.close(fig)
    print('已生成', OUT)


if __name__ == '__main__':
    main()
