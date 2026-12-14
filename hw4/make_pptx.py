#!/usr/bin/env python3
"""生成 HW4.M2.AANS.2026.SCOUT.pptx。

读 report/report.csv + report/*.png（由 summarize.py / analyze_maps.py 产出）。

叙事主线是诚实的：8 圈 76.8 m、odom 累积漂移 39.9°，
但 do_loop_closing 开/关的两张地图肉眼几乎一致（occupied 0.59 vs 0.61 m²）。
第 8 页解释为什么 —— scan matching 每 0.5 m 就吃掉了慢变误差，
loop closure 处理的是它吃不掉的突发不一致，本实验里没发生。
这不是「参数没用」，而是「参数的有效性有前置条件」，
而那个前置条件（odom 必须标定）正是第 5 页在做的事。

跑在 .venv_pptx 上（有 python-pptx）：
  /home/shuai/桌面/.venv_pptx/bin/python make_pptx.py
"""
import csv
import os

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

STG = '/home/shuai/桌面/.scout_hw4_staging'
REP = f'{STG}/report'
OUT = '/home/shuai/桌面/HW4.M2.AANS.2026.SCOUT.pptx'

NAVY = RGBColor(0x1a, 0x2b, 0x4a)
ORANGE = RGBColor(0xe0, 0x8b, 0x1e)
GREY = RGBColor(0x5b, 0x64, 0x72)
LIGHT = RGBColor(0xf4, 0xf6, 0xf9)
WHITE = RGBColor(0xff, 0xff, 0xff)
RED = RGBColor(0xc8, 0x39, 0x2b)
GREEN = RGBColor(0x2f, 0x7d, 0x4f)

FONT = 'Noto Sans CJK SC'
W, H = Inches(13.333), Inches(7.5)


def blank(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def bg(slide, color):
    f = slide.background.fill
    f.solid()
    f.fore_color.rgb = color


def box(slide, l, t, w, h, text='', size=14, bold=False, color=NAVY,
        align=PP_ALIGN.LEFT, line_spacing=1.15, italic=False):
    tb = slide.shapes.add_textbox(l, t, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    r.font.name = FONT
    return tb


def bullets(slide, l, t, w, h, items, size=14, color=NAVY, space=8):
    """items: [(text, level, bold), ...]"""
    tb = slide.shapes.add_textbox(l, t, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    first = True
    for txt, lvl, bold in items:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.level = lvl
        p.space_after = Pt(space)
        r = p.add_run()
        r.text = txt
        r.font.size = Pt(size - lvl * 1.5)
        r.font.bold = bold
        r.font.color.rgb = NAVY if bold else color
        r.font.name = FONT
    return tb


def header(slide, title, sub=''):
    bar = slide.shapes.add_shape(1, 0, 0, W, Inches(0.85))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()
    box(slide, Inches(0.55), Inches(0.18), Inches(10.5), Inches(0.5),
        title, size=23, bold=True, color=WHITE)
    if sub:
        box(slide, Inches(0.55), Inches(1.0), Inches(12.3), Inches(0.45),
            sub, size=13, color=GREY)


def pic(slide, path, l, t, w=None, h=None):
    if not os.path.isfile(path):
        return None
    kw = {}
    if w:
        kw['width'] = w
    if h:
        kw['height'] = h
    return slide.shapes.add_picture(path, l, t, **kw)


def note(slide, text):
    box(slide, Inches(0.55), Inches(6.95), Inches(12.2), Inches(0.4),
        text, size=9, color=GREY)


def card(slide, l, t, w, h, title, body, tsize=13, bsize=10,
         accent=NAVY, fill=LIGHT, vcenter=False):
    """卡片。vcenter=True 时正文在卡片内垂直居中，避免短文本堆在顶部。"""
    r = slide.shapes.add_shape(1, l, t, w, h)
    r.fill.solid()
    r.fill.fore_color.rgb = fill
    r.line.color.rgb = RGBColor(0xd5, 0xdb, 0xe5)
    box(slide, l + Inches(0.18), t + Inches(0.10), w - Inches(0.3),
        Inches(0.35), title, size=tsize, bold=True, color=accent)
    tb = box(slide, l + Inches(0.18), t + Inches(0.50), w - Inches(0.3),
             h - Inches(0.6), body, size=bsize, color=GREY, line_spacing=1.2)
    if vcenter:
        tb.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    return tb


def table(slide, rows, l, t, w, col_w=None, fs=11, row_h=0.28):
    nrow, ncol = len(rows), len(rows[0])
    shp = slide.shapes.add_table(nrow, ncol, l, t, w, Inches(row_h) * nrow)
    tbl = shp.table
    if col_w:
        total = sum(col_w)
        for i, cw in enumerate(col_w):
            tbl.columns[i].width = Emu(int(w * cw / total))
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.text = str(val)
            cell.margin_left = Inches(0.05)
            cell.margin_right = Inches(0.05)
            cell.margin_top = Inches(0.01)
            cell.margin_bottom = Inches(0.01)
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.CENTER if j else PP_ALIGN.LEFT
                for r in p.runs:
                    r.font.size = Pt(fs)
                    r.font.name = FONT
                    r.font.bold = (i == 0)
                    r.font.color.rgb = WHITE if i == 0 else NAVY
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if i == 0 else (
                LIGHT if i % 2 else WHITE)
    return tbl


def load_rows():
    p = f'{REP}/report.csv'
    if not os.path.isfile(p):
        return []
    with open(p) as f:
        return list(csv.DictReader(f))


def fmt(v, nd=2, dash='—'):
    try:
        return f'{float(v):.{nd}f}'
    except (TypeError, ValueError):
        return dash


def err_cm(r):
    try:
        ex = (float(r['end_x']) - 1.5) * 100
        ey = (float(r['end_y']) - 1.0) * 100
        return f'{(ex * ex + ey * ey) ** 0.5:.1f}'
    except (TypeError, ValueError):
        return '—'


def main():
    rows = load_rows()
    r8 = [r for r in rows if r['tag'].endswith('8') or r['tag'] == 'both_8']
    r4 = [r for r in rows if r['tag'] in ('base', 'loop_off', 'interval_2')]
    if not r8:
        r8 = rows[:4]

    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H

    # ---------- 1 封面 ----------
    s = blank(prs)
    bg(s, NAVY)
    box(s, Inches(0.9), Inches(1.5), Inches(11.5), Inches(0.4),
        'HW4 · Module 2 · AANS 2026', size=15, color=ORANGE, bold=True)
    box(s, Inches(0.9), Inches(2.0), Inches(11.6), Inches(1.7),
        'SCOUT 的 SLAM 参数对照实验：\ndo_loop_closing 与 minimum_time_interval',
        size=34, bold=True, color=WHITE)
    box(s, Inches(0.9), Inches(3.95), Inches(11.5), Inches(0.5),
        '同一物理轨迹、同一 odom、只改两个参数 · 8 圈 76.8 m',
        size=17, color=RGBColor(0xc9, 0xd4, 0xe6))
    box(s, Inches(0.9), Inches(5.35), Inches(11.5), Inches(0.4),
        'ROS 2 Jazzy · Gazebo Harmonic · slam_toolbox · Nav2',
        size=13, color=RGBColor(0x8a, 0x9b, 0xb8))
    box(s, Inches(0.9), Inches(6.2), Inches(11.5), Inches(0.4),
        'HW4.M2.AANS.2026.SCOUT', size=13, color=ORANGE, bold=True)

    # ---------- 2 任务与实验设计 ----------
    s = blank(prs)
    bg(s, WHITE)
    header(s, '参数分配与实验设计',
           '两个参数各单独改一次、再同时改，四组构成 2×2 矩阵')
    card(s, Inches(0.55), Inches(1.55), Inches(5.9), Inches(1.85),
         'do_loop_closing',
         '是否在检测到「回到已建图区域」时做闭环检测与位姿图优化。\n'
         '开：重访时用历史 scan 约束全局位姿，累积漂移在此被一次性拉回。\n'
         '关：只依赖逐帧 scan matching，全局不一致会留在图里。\n'
         '本组的检验条件：8 圈把 odom 漂到 39.9°，超出 ±20° 粗搜索窗口\n'
         '—— 这是 lc 唯一有机会显形的工况。',
         vcenter=True)
    card(s, Inches(0.55), Inches(3.50), Inches(5.9), Inches(1.45),
         'minimum_time_interval',
         '同步模式下两次处理 scan 之间至少间隔的仿真秒数。\n'
         '0.5 s（默认）：跟得上 0.3 m/s 的慢速闭环，每 15 cm 处理一帧。\n'
         '2.0 s：每 60 cm 才处理一帧，转弯段留给 odom 外推的距离长 4 倍。',
         vcenter=True)
    card(s, Inches(0.55), Inches(5.05), Inches(5.9), Inches(1.45),
         '怎么量',
         'map_saver 存 PGM（0 = occupied / 254 = free / 205 = unknown）。\n'
         '面积在固定世界窗口 x∈[-1.0,6.0] y∈[-0.6,6.5] 内统计 —— 四张图\n'
         'origin 各不相同，绝对面积不能直接横比。已排除最外 2–3 圈伪边框。',
         bsize=10, accent=ORANGE, vcenter=True)

    tbl = [['组', 'do_loop_closing', 'minimum_time_interval', '圈数']]
    for r in r8:
        tbl.append([r['tag'], r['lc_eff'], r['mti_eff'], '8'])
    table(s, tbl, Inches(6.9), Inches(1.6), Inches(5.9),
          col_w=[1.5, 1.4, 1.9, 0.7], fs=12, row_h=0.34)
    box(s, Inches(6.9), Inches(3.3), Inches(5.9), Inches(1.5),
        '为什么跑 8 圈\n'
        '1 圈 9.6 m 时 odom 只漂 4.4°，三组地图肉眼完全一致；\n'
        '4 圈漂 19.6°；8 圈漂到 39.9°，已超出 scan matcher\n'
        '±20°（coarse_search_angle_offset = 0.349 rad）的粗搜索\n'
        '窗口，是能让参数差异显形的量级。',
        size=11, color=GREY, line_spacing=1.3)
    card(s, Inches(6.9), Inches(5.05), Inches(5.9), Inches(1.45),
         '轨迹怎么保证一致',
         '开环按时间发速度，skid-steer 的滑移不可预测 —— 两次实测终点差 2.8 m。\n'
         '所以四组都用 Gazebo 真值做 go-to-goal 闭环，终点差 3.5 cm（第 4 页）。',
         tsize=11.5, bsize=10, accent=ORANGE, vcenter=True)
    note(s, 'lc / mti 两列为运行时 ros2 param get 的实测值，确认 launch 参数真的生效，而不是只写在 yaml 里')

    # ---------- 3 平台与轨迹 ----------
    s = blank(prs)
    bg(s, WHITE)
    header(s, '平台与闭环轨迹',
           '4 次左转后位置与朝向同时回到起点 —— 闭环检测才有可匹配的 scan')
    bullets(s, Inches(0.55), Inches(1.55), Inches(6.3), Inches(4.8), [
        ('仿真栈', 0, True),
        ('Gazebo Harmonic，max_step_size = 1 ms，ros2_control 差速驱动', 1, False),
        ('slam_toolbox online_sync，resolution = 0.05 m/px', 1, False),
        ('地图由 nav2 map_saver 保存后按 PGM 灰度统计面积', 1, False),
        ('', 0, False),
        ('场地与轨迹', 0, True),
        ('8 × 8 m 围墙 + 1 道长墙 + 4 根方柱 + 1 根圆柱', 1, False),
        ('单圈 9.6 m：(1.5,1.0)→(4.0,1.0)→(4.0,3.3)→(1.5,3.3)→(1.5,1.0)', 1, False),
        ('每个航点位置误差 < 6 cm，终点朝向误差 < 2°', 1, False),
        ('', 0, False),
        ('四组走完全相同的物理轨迹', 0, True),
        ('轨迹由 Gazebo 真值闭环驱动（下一页），四组逐点重合', 1, False),
        ('所以地图差异只来自 slam 参数，不含「这次多走了一段」', 1, False),
    ], size=12.5)
    pic(s, f'{REP}/fig_field.png', Inches(7.0), Inches(1.3), h=Inches(5.35))
    note(s, '右图按 mapping.world 重绘：红色虚线是 slam_toolbox 实际扫描到的已知区域（7.55×7.55 m）—— 激光量程约 3.5 m，右墙 / 上墙落在范围外，第 6 页的地图就长这样')

    # ---------- 4 方法学：真值闭环 ----------
    s = blank(prs)
    bg(s, WHITE)
    header(s, '关键工程点：轨迹为什么改用真值闭环',
           '开环按时间发速度时，skid-steer 的滑移不可预测 —— 四组走的不是同一条路')
    tbl2 = [
        ['', '开环（按时间发速度）', '真值闭环（go-to-goal）'],
        ['起点→终点的物理偏差', '2.8 m', '0.035 m'],
        ['终点朝向偏差', '51°', '2°'],
        ['odom 与真值的位置差', '2.9 m', '0.13 m'],
        ['odom 与真值的朝向差', '51°', '4.4°'],
        ['地图结果', '墙被画成多层斜纹', '墙体单线、无重影'],
    ]
    table(s, tbl2, Inches(0.55), Inches(1.65), Inches(7.6),
          col_w=[2.2, 2.7, 2.7], fs=12, row_h=0.42)
    bullets(s, Inches(8.6), Inches(1.6), Inches(4.2), Inches(4.8), [
        ('做法', 0, True),
        ('Gazebo 真值话题 dynamic_pose/info', 1, False),
        ('经 ros_gz_bridge 桥接成 /scout/gt_pose', 1, False),
        ('route_ctl.py 订阅它，go-to-goal 逐点走到 4 个航点', 1, False),
        ('大角度先原地转、小角度边走边转，减少甩尾', 1, False),
        ('', 0, False),
        ('边界', 0, True),
        ('真值只用来驱动实验轨迹', 1, False),
        ('SLAM 的输入仍是 diff_drive_controller 的 odom', 1, False),
        ('否则等于把答案喂给算法，参数对比失去意义', 1, False),
    ], size=11.5)
    pic(s, f'{STG}/maps/_broken_openloop/map_view.png',
        Inches(0.75), Inches(4.45), h=Inches(1.85))
    pic(s, f'{STG}/maps/base8/map_view.png', Inches(3.4), Inches(4.45),
        h=Inches(1.85))
    box(s, Inches(0.55), Inches(6.34), Inches(7.6), Inches(0.32),
        '左：开环 —— 墙被拉成多层斜纹　右：真值闭环 —— 墙体单线、无重影　（两图图幅不同，只比墙的形态）',
        size=9.5, color=GREY)
    note(s, '数字来自同一 world、同一参数的两次实测，日志在 staging/logs/ 下（route 日志 + measure 输出）')

    # ---------- 5 物理标定 ----------
    s = blank(prs)
    bg(s, WHITE)
    header(s, '前提：先把 odom 标到与真值一致',
           'slam_toolbox 把 odom 当运动先验 —— odom 偏 29% 时，scan matcher 的预算全花在补这个偏差上')
    bullets(s, Inches(0.55), Inches(1.55), Inches(6.5), Inches(4.9), [
        ('接触参数（wheel.urdf.xacro）', 0, True),
        ('mu1 = mu2 = 1.0，kp = 1e7，kd = 100，maxVel = 1.0', 1, False),
        ('kp 上限由仿真步长决定：sqrt(kp/m) < 1/(20·dt)，dt = 1 ms', 1, False),
        ('kp = 1e6 时同一「转 90°」命令实测 59…89°，1e7 收窄到 80…94°', 1, False),
        ('', 0, False),
        ('轮距标定（controllers.yaml）', 0, True),
        ('wheel_separation_multiplier = 1.59', 1, False),
        ('skid-steer 四轮侧滑，有效轮距 ≈0.93 m > 几何轮距 0.583 m', 1, False),
        ('标定目标不是「命令角 = 真值角」，而是「odom 角 = 真值角」', 1, False),
        ('', 0, False),
        ('为什么要较这个真', 0, True),
        ('odom 少报的 29% 会变成每帧都要 scan matcher 补的系统误差', 1, False),
        ('补不动的部分才交给 loop closure —— 而那时它往往也补不动了', 1, False),
    ], size=12)
    tbl3 = [
        ['mult', '真值/命令', 'odom/命令', '效果'],
        ['2.27', '0.98', '0.71', 'odom 少报 29%，地图撕裂'],
        ['1.63', '0.98', '0.96', '可接受'],
        ['1.59', '0.98', '0.96', '采用'],
    ]
    table(s, tbl3, Inches(7.3), Inches(1.7), Inches(5.5),
          col_w=[0.8, 1.3, 1.3, 2.2], fs=10.5, row_h=0.32)
    box(s, Inches(7.3), Inches(3.35), Inches(5.5), Inches(2.7),
        '标定方法\n'
        '原地转 90°（按仿真时间积分命令角），用 Gazebo 真值和\n'
        '/scout/odom 分别量实际转角，重复 3 次取均值。\n'
        '脚本 spin.py / calib.sh 可一键重跑。',
        size=10.5, color=GREY, line_spacing=1.3)
    note(s, '四组实验全程使用 mult = 1.59，因此 odom 在 8 圈 76.8 m 里只累积 39.9° 漂移（未标定时约 100°+）')

    # ---------- 6 主结果：地图并排 ----------
    s = blank(prs)
    bg(s, WHITE)
    header(s, '主结果：8 圈 · 四组地图并排',
           '同一轨迹、同一 odom，只改两个参数 —— 肉眼看不出差别')
    pic(s, f'{REP}/fig_maps.png', Inches(0.45), Inches(1.4), w=Inches(12.4))
    pic(s, f'{STG}/maps/_broken_openloop/map_view.png', Inches(0.55),
        Inches(5.05), h=Inches(1.75))
    box(s, Inches(2.45), Inches(5.0), Inches(10.2), Inches(1.9),
        '四张图里真实墙体都是 2 px 单线、没有重影；图幅内 occupied 像素数：'
        'base8 235 / loopoff8 244 / interval2_8 292 / both_8 244 —— 最大的 interval2_8 多出 25%，'
        '但把 loop closing 关掉的 both_8 又回到 244，差异不随参数单调变化。\n\n'
        '8 圈 76.8 m 的累积漂移（39.9°）已经被 scan matching 吃掉，loop closure 没有需要补的东西。'
        '左下小图是反例：开环轨迹（按时间发速度，没走回起点）导致的墙体斜向撕裂 —— '
        '那不是参数差异，是实验方法问题，所以四组实验都改用了真值闭环。',
        size=10.5, color=GREY, line_spacing=1.3)
    note(s, '白 = free，黑 = occupied，灰 = unknown；最外圈灰框是 map_saver 的栅格边界（非墙体）。四张图同为 0.05 m/px，尺寸 151–152 px')

    # ---------- 7 量化指标 ----------
    s = blank(prs)
    bg(s, WHITE)
    header(s, '量化：四项指标单独缩放后的差异',
           '四项量级差 70 倍，画在同一根 y 轴上 occupied 只剩一条线，所以拆成四格各用各的 y 轴')
    pic(s, f'{REP}/fig_area.png', Inches(0.3), Inches(1.45), w=Inches(8.6))
    bullets(s, Inches(9.1), Inches(1.5), Inches(3.9), Inches(5.2), [
        ('读出来的数（8 圈）', 0, True),
        ('free：41.36 ～ 41.80 m²，极差 1.1%', 1, False),
        ('occupied：0.59 ～ 0.73 m²，极差 24%', 1, False),
        ('unknown：7.24 ～ 7.73 m²，极差 6%', 1, False),
        ('覆盖率：84.45 ～ 85.43 %，极差 1 个点', 1, False),
        ('', 0, False),
        ('关键发现：差异不单调', 0, True),
        ('occupied 最大的是 interval2_8（0.73），但同样 mti=2.0、', 1, False),
        ('只把 loop closing 关掉的 both_8 又回到 0.61 —— 如果 lc 真的', 1, False),
        ('在修重影，关掉它应该更大，而不是更小。', 1, False),
        ('', 0, False),
        ('所以这 24% 是待噪声，不是因果。', 0, True),
    ], size=10.5)
    note(s, '面积为 map_stats.py 在固定世界窗口 x∈[-1.0,6.0] y∈[-0.6,6.5] 内的统计值；map_saver 最外两圈的伪 occupied 已排除（那部分占全图 occupied 的 70%+）')

    # ---------- 8 为什么差异这么小 ----------
    s = blank(prs)
    bg(s, WHITE)
    header(s, '为什么差异这么小：两级修正机制的预算分配',
           'scan matching 每 0.5 m 就吃掉一次慢变误差，loop closure 处理的是它吃不掉的突发不一致')
    card(s, Inches(0.55), Inches(1.55), Inches(6.0), Inches(1.68),
         '第一级 · scan matching（每帧）',
         'minimum_travel_distance = 0.5 m → 每 0.5 m 做一次相关匹配\n'
         'coarse_search_angle_offset = 0.349 rad = 20° → 单次可修 ±20°\n'
         '实测：8 圈累计漂 39.9° ÷ 154 次匹配 = 每帧 0.26°\n'
         '→ 一级修正的预算远超需求，慢变误差全被吃掉',
         accent=GREEN, vcenter=True)
    card(s, Inches(0.55), Inches(3.4), Inches(6.0), Inches(1.68),
         '第二级 · loop closure（重访时）',
         '只在「回到旧位置」时触发，对位姿图做全局优化\n'
         '处理的是第一级也修不回来的情形：快速旋转、长廊歧义、odom 严重偏差\n'
         '本实验里一级已经够用，二级开不开都没有可重复的差别',
         accent=ORANGE, vcenter=True)
    card(s, Inches(0.55), Inches(5.25), Inches(6.0), Inches(1.45),
         '怎么验证这里说的「一级在起作用」',
         '本实验只能观测到「两个参数都不显形」；要直接验证一级，\n'
         '应把 minimum_travel_distance 从 0.5 调到 2.0 m —— 那是下一步。',
         tsize=11.5, bsize=10, accent=RED, vcenter=True)
    box(s, Inches(6.9), Inches(1.55), Inches(5.9), Inches(5.1),
        '推论\n\n'
        '① 参数的有效性依赖前置条件。\n'
        '   odom 没标定（mult = 2.27）时，第一级的预算全用来\n'
        '   补系统偏差，地图直接撕裂 —— 那时 loop closure 也\n'
        '   救不回来，因为它需要 scan matching 给出可靠的约束。\n\n'
        '② minimum_time_interval 的影响更弱。\n'
        '   0.5 → 2.0 s 在 0.3 m/s 下只意味着少处理一半的帧，\n'
        '   但 minimum_travel_distance 本身已经限到了 0.5 m，\n'
        '   两者叠加后间隔变化被稀释。\n\n'
        '③ 要让两个参数「显形」，需要更难的环境：\n'
        '   长廊、玻璃、动态障碍，或更快的转速。',
        size=11, color=NAVY, line_spacing=1.35)
    note(s, '参数值取自 scout_navigation/config/slam_toolbox.yaml；每帧漂移 = 总漂移 / 匹配次数，匹配次数 = 76.8 m ÷ 0.5 m')

    # ---------- 9 数据表 ----------
    s = blank(prs)
    bg(s, WHITE)
    header(s, '数据表',
           '面积由 map_stats.py 从 PGM 灰度统计（254 = free / 0 = occupied / 205 = unknown）')
    hdr = ['组', 'lc', 'mti', '尺寸 px', 'free m²', 'occ m²', 'unk m²',
           '覆盖率 %', '耗时 s', '终点误差 cm']
    colw = [1.5, 0.8, 0.7, 1.25, 1.1, 1.1, 1.1, 1.2, 1.0, 1.3]

    def fill(src):
        out = [hdr]
        for r in src:
            out.append([r['tag'], r['lc_eff'], r['mti_eff'],
                        f"{r['w']}x{r['h']}" if r.get('w') else '—',
                        fmt(r['free']), fmt(r['occ']), fmt(r['unk']),
                        fmt(r['cov'], 1), fmt(r['sec'], 1), err_cm(r)])
        return out

    box(s, Inches(0.55), Inches(1.5), Inches(3), Inches(0.3),
        '8 圈（76.8 m，odom 漂 39.9°）', size=12, bold=True)
    table(s, fill(r8), Inches(0.55), Inches(1.85), Inches(12.2),
          col_w=colw, fs=11, row_h=0.32)
    if r4:
        y = Inches(1.85) + Inches(0.32) * (len(r8) + 1) + Inches(0.35)
        box(s, Inches(0.55), y, Inches(6), Inches(0.3),
            '4 圈（38.4 m，odom 漂 19.6°）', size=12, bold=True)
        table(s, fill(r4), Inches(0.55), y + Inches(0.35), Inches(12.2),
              col_w=colw, fs=11, row_h=0.32)

    card(s, Inches(0.55), Inches(5.62), Inches(6.0), Inches(1.2),
         '为什么四组数字这么接近',
         '一级 scan matching 每 0.5 m 修正一次，8 圈共 154 次；\n'
         '单次只需吃掉 0.26°，从未逼近 ±20° 的搜索上限。',
         tsize=11.5, bsize=10, accent=GREEN, vcenter=True)
    card(s, Inches(6.75), Inches(5.62), Inches(6.0), Inches(1.2),
         'interval2_8 的 152×152 是怎么回事',
         '四次运行的栅格尺寸在 151–152 px 之间抖 1 px（grid 边界的量化误差）；\n'
         '面积统计用固定世界窗口，不受这 1 px 影响。',
         tsize=11.5, bsize=10, accent=ORANGE, vcenter=True)
    note(s, 'lc = do_loop_closing，mti = minimum_time_interval；两列均为运行时的实测值。四组终点误差均 < 4 cm，说明轨迹确实重合')

    # ---------- 10 结论 + 视频 ----------
    s = blank(prs)
    bg(s, WHITE)
    header(s, '结论与交付')
    bullets(s, Inches(0.55), Inches(1.45), Inches(7.0), Inches(5.2), [
        ('1. 四组地图在同一物理轨迹下高度一致', 0, True),
        ('8 圈 76.8 m、odom 漂 39.9°，occupied 仅在 0.59–0.73 m² 之间，', 1, False),
        ('且不单调 —— interval2_8 最大，但关掉 lc 的 both_8 又回到 0.61。', 1, False),
        ('', 0, False),
        ('2. 没有观测到墙体重影', 0, True),
        ('四组的平均墙厚都是 0.100 m（2 px 单线），厚墙像素占比 0–1%。', 1, False),
        ('说明 odom 的累积漂移已被 scan matching 全部吃掉。', 1, False),
        ('', 0, False),
        ('3. 两个参数在本场景下都不是决定性的', 0, True),
        ('do_loop_closing 关掉后，both_8 的 occupied 并未变大；', 1, False),
        ('minimum_time_interval 拉到 2.0 s 也没造成可重复的退化。', 1, False),
        ('', 0, False),
        ('4. 真正决定性的是 odom 标定', 0, True),
        ('mult 从 2.27 改到 1.59，墙体从多层斜纹回到 2 px 单线；', 1, False),
        ('这一步的收益远大于两个 slam 参数的调整。', 1, False),
    ], size=12)

    for i, (ttl, desc) in enumerate([
        ('① 默认参数 · 键盘遥控建图',
         'hw4_start.sh base → 另开终端 ./run_teleop.sh\n'
         '录 RViz 地图生长 + Gazebo 跟随视角'),
        ('② Nav2 发目标点导航',
         './run_nav.sh → RViz 里点 2D Goal Pose\n'
         '录机器人从起点导航到已知区域内的目标点\n'
         '（map 原点 = 起点，目标点约 2.5 m）'),
        ('③ 改参数后重跑',
         'hw4_start.sh loop_off → 同一条矩形走廊再走一圈\n'
         '录 loop_closing 关闭下的建图结果'),
    ]):
        y = Inches(1.42) + Inches(1.68) * i
        card(s, Inches(7.9), y, Inches(4.9), Inches(1.58), ttl, desc,
             tsize=12.5, bsize=9.5, accent=ORANGE, vcenter=True)
    note(s, '视频由本人录制；脚本与实验数据在 桌面/.scout_hw4_staging/，README.md 里有完整复现步骤')
    box(s, Inches(7.9), Inches(6.52), Inches(4.9), Inches(0.4),
        'HW4.M2.AANS.2026.SCOUT', size=11, bold=True, color=ORANGE)

    prs.save(OUT)
    print(f'已生成 {OUT}（{len(prs.slides._sldIdLst)} 页）')


if __name__ == '__main__':
    main()
