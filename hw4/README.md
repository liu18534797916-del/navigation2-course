# HW4 实验：SCOUT 的 SLAM 参数对照

> **这份目录是从本地实验环境 `~/桌面/.scout_hw4_staging/` 打包进仓库的**，方便助教核对
> 方法与原始数据。脚本里的绝对路径（`WS=/home/shuai/nav_ws`、`STG=~/桌面/.scout_hw4_staging`）
> 指向那台实验机，在本仓库里直接跑需要先改 `env.sh` 的 `WS` / `STG`。
>
> 提交的三个包改动（`scout_navigation/config/slam_toolbox.yaml`、`launch/slam.launch.py`、
> `package.xml` 等）才是作业本体；本目录是实验记录 + 复现脚本 + 原始统计。
> `maps/*/` 只保留 `stats.txt` / `params.txt` / `map.yaml` / `map_view.png`，
> PGM 原图和日志没有提交（每个 22 KB × 数十组，仓库没必要背）。

---

## 一、录视频（这部分你自己做）

### 准备

```bash
cd /home/shuai/桌面/.scout_hw4_staging
./stop_all.sh          # 先清干净，复查应无输出
```

录屏建议只框 Gazebo 窗口；RViz 单独开一个窗口，两段画面可以用 OBS 合并。

### 视频①：默认参数 + 键盘遥控建图

终端 A：

```bash
cd /home/shuai/桌面/.scout_hw4_staging
./hw4_start.sh base          # do_loop_closing=true, minimum_time_interval=0.5
```

等它打印 `=== 就绪 ===`（约 25 s，Gazebo + RViz 都会起来）。

终端 B：

```bash
cd /home/shuai/桌面/.scout_hw4_staging
./run_teleop.sh
```

用 `i` 前进、`j` / `l` 转向，沿下面这条矩形走廊走一圈回到起点：

```
(1.5,1.0) → 东 → (4.0,1.0) → 北 → (4.0,3.3) → 西 → (1.5,3.3) → 南 → (1.5,1.0)
```

走完在终端 B 按 `Ctrl-C` 退出遥控，然后：

```bash
./save_map.sh video_default
```

地图存到 `maps/video_default/`，`map_view.png` 就是可视化。

```bash
./stop_all.sh
```

### 视频②：Nav2 发目标点导航

```bash
./hw4_start.sh base
```

等打印 `=== 就绪 ===` 后，另开终端：

```bash
./run_nav.sh                 # 轮询到 bt_navigator 变 active 才返回
```

`run_nav.sh` 会打印 `bt_navigator: active [3]`。**GUI 在跑时约需 40 s** —— 不要看没动静就重跑。

RViz 里点工具栏的 **2D Goal Pose**，在**地图里已建出的灰色/白色区域**点一个目标，车会自动规划并过去。

> **目标点是 map 坐标系，原点 = 机器人启动位置 (world 1.5, 1.0)，不是 world 坐标。**
> 地图只有已知区域 7.55×7.55 m（激光量程限制），点到地图外会直接 ABORTED。
> 想让它跑远一点：目标点在起点东北方向约 2–3 m（即 map 约 (2.0, 0.5)～(3.0, 1.5)）。

如果 RViz 里点不动，用命令行自检（map 坐标，起点朝东）：

```bash
ros2 action send_goal /scout/navigate_to_pose nav2_msgs/action/NavigateToPose \
  "{pose: {header: {frame_id: map}, pose: {position: {x: 2.5, y: 0.0}, orientation: {w: 1.0}}}}"
```

期望最后一行是 `Goal finished with status: SUCCEEDED`（实测终点误差 25 cm，在 goal_checker 的
0.25 m 容差内）。录完：

```bash
./stop_all.sh
```

### 视频③：改参数后重跑

```bash
./hw4_start.sh loop_off      # do_loop_closing=false
./run_teleop.sh              # 同一条矩形走廊再走一圈
./save_map.sh video_loop_off
./stop_all.sh
```

也可以录 `interval_2`（`minimum_time_interval=2.0`）作为第三组对比。

> **录之前先有心理准备：这一遍的图和视频① 几乎看不出区别。**
> 这不是录错了 —— 8 圈主实验里四组的 occupied 都在 0.59–0.73 m²、墙厚都是
> 0.100 m（2 px 单线），差异在噪声量级且不单调。参数真正显形需要把 odom 漂移
> 累积到 39.9°（8 圈 76.8 m），手遥控一圈只有 4.4°，远不够。
> 视频③ 的作用是「展示参数确实换了、栈能跑」，不是展示视觉差异；
> 量化对比在第 6–9 页和第二节的表格里。

---

## 二、实验结果（已跑完，无需重跑）

`run_group.sh` 用**真值闭环**驱动，四组走的是完全相同的物理轨迹。
8 圈 = 76.8 m，odom 累积漂移 39.9°，已超出 scan matcher 的 ±20° 粗搜索窗口。

### 主实验：8 圈（76.8 m，odom 漂 39.9°）

| 组 | do_loop_closing | minimum_time_interval | free m² | occupied m² | unknown m² | 覆盖率 % | 耗时 s |
|---|---|---|---|---|---|---|---|
| base8 | true | 0.5 | 41.48 | 0.59 | 7.64 | 84.63 | 365.2 |
| loopoff8 | false | 0.5 | 41.36 | 0.61 | 7.73 | 84.45 | 367.4 |
| interval2_8 | true | 2.0 | 41.73 | 0.73 | 7.24 | 85.43 | 366.2 |
| both_8 | false | 2.0 | 41.80 | 0.61 | 7.29 | 85.33 | 366.7 |

### 附表：4 圈（38.4 m，odom 漂 19.6°）

| 组 | lc / mti | free m² | occupied m² | unknown m² | 覆盖率 % | 耗时 s |
|---|---|---|---|---|---|---|
| base | true / 0.5 | 40.64 | 0.71 | 8.35 | 83.19 | 184.8 |
| loop_off | false / 0.5 | 40.63 | 0.75 | 8.33 | 83.24 | 184.6 |
| interval_2 | true / 2.0 | 41.25 | 0.68 | 8.13 | 83.76 | 184.4 |

四组 odom 都漂 39.8–39.9°，终点误差都是 3.5 cm —— 轨迹确实重合。

### 怎么读这些数

1. **四组的图几乎一模一样。** occupied 0.59–0.73 m²，极差 24%，但**不单调**：
   interval2_8 最大（0.73），而同 mti=2.0 只把 lc 关掉的 both_8 又回到 0.61。
   如果 loop closure 真在修重影，关掉它应该更大而不是更小 —— 所以这 24% 是噪声。
2. **没有重影。** 四组平均墙厚都是 0.100 m（2 px 单线），厚墙像素占比 0–1%
   （见 `analyze_maps.py`）。
3. **原因：** scan matching 每 0.5 m 修正一次，8 圈共 154 次，单次只需吃掉
   0.26°，从未逼近 ±20° 的搜索上限。loop closure 没有可补的东西。

### 测量口径（重要）

- 面积在**固定世界窗口** x∈[-1.0,6.0] y∈[-0.6,6.5] 内统计。四张图的 origin
  各不相同（每张差 1–2 cm），绝对面积不能直接横比。
- `map_saver` 在栅格最外 3 圈补的 occupied 不是墙体（ring0 / ring1 是满行满列，
  ring2 以后骤降到个位数），已排除；`mapview.py` 里染成 unknown 灰。
- 激光量程约 3.5 m，所以已知区域只有 7.55×7.55 m，右墙（x = 7.75）和上墙
  （y = 7.75）扫不到 —— 图里本来就没有它们，不是建图失败。`report/fig_field.png`
  把场地、轨迹和这个已知区域画在了一起。

结果：`maps/<tag>/`（map.pgm / map.yaml / map_view.png / stats.txt / params.txt）

重新出表和图：

```bash
/usr/bin/python3 summarize.py       # -> report/report.csv / report.md / fig_area.png / fig_maps.png
/usr/bin/python3 analyze_maps.py    # -> report/fig_wall.png（墙厚 / 连通域 / 悬空点）
/usr/bin/python3 gen_field_fig.py   # -> report/fig_field.png（场地 + 轨迹 + 已知区域）
/home/shuai/桌面/.venv_pptx/bin/python make_pptx.py    # -> ~/桌面/HW4.M2.AANS.2026.SCOUT.pptx
/home/shuai/桌面/.venv_pptx/bin/python check_pptx.py   # 文字溢出估算
/home/shuai/桌面/.venv_pptx/bin/python render_pptx.py  # -> _preview/slide_*.png
```

重跑全部实验（约半小时）：

```bash
bash run_all.sh              # 4 圈系列（base / loop_off / interval_2 / both / interval_0）
bash run_matrix8.sh          # 8 圈系列（base8 / loopoff8 / interval2_8 / both_8，约 25 min）
```

两者都会跳过 `logs/groups.status` 里已 OK 的组；删那一行可强制重跑。
圈数由 `route_ctl.py` 的 `ROUTE_LAPS` 环境变量控制（默认 8），`run_all.sh`
通过设置它跑 4 圈。

---

## 三、为什么轨迹用真值闭环

skid-steer 在 Gazebo 里每次转向的实际幅度都会漂。按时间开环发速度时实测：

| | 开环 | 真值闭环 |
|---|---|---|
| 起点→终点物理偏差 | 2.8 m | 0.035 m |
| 终点朝向偏差 | 51° | 2° |
| 地图结果 | 多层墙重叠、斜向撕裂 | 墙体单线、无重影 |

开环那版的结果留在 `maps/_broken_openloop/` 作为对照。

实现：`bridge.yaml` 把 gz 的 `/world/default/dynamic_pose/info` 桥成
`/scout/gt_pose`（`tf2_msgs/TFMessage`），`route_ctl.py` 订阅它做 go-to-goal。
**SLAM 用的仍然是 `diff_drive_controller` 的 odom**，真值只用来驱动实验轨迹，
否则就等于把答案喂给算法。

---

## 四、物理标定（改动都在源码里）

`scout_description/urdf/components/wheels/wheel.urdf.xacro`：

```
mu1 = mu2 = 1.0, kp = 1e7, kd = 100, maxVel = 1.0
```

`scout_control/config/controllers.yaml`：

```
wheel_separation_multiplier: 1.59
```

标定目标不是「命令角 = 真值角」，而是「**odom 角 = 真值角**」，因为
slam_toolbox 用 odom 当运动先验：

| multiplier | 真值/命令 | odom/命令 | 结果 |
|---|---|---|---|
| 2.27 | 0.98 | 0.71 | odom 少报 29%，地图撕裂 |
| 1.63 | 0.98 | 0.96 | 可接受 |
| **1.59** | 0.98 | 0.96 | 采用 |

重标定：`bash calib.sh <mult> 3 0.45 90`（会起栈、转 3 次 90°、打印建议值）。

---

## 五、脚本清单

| 脚本 | 作用 |
|---|---|
| `env.sh` | 公共环境变量 + `kill_all` / `bringup` / `measure` |
| `hw4_start.sh <mode>` | 一键起 Gazebo(GUI) + 控制 + SLAM + RViz（`base` / `loop_off` / `interval_2` / `both_off`） |
| `run_teleop.sh` | 键盘遥控（经 relay 转 TwistStamped） |
| `run_nav.sh` | 起 Nav2，等生命周期到 active |
| `save_map.sh <tag>` | 存图 + 统计面积 + 出可视化 |
| `stop_all.sh` | 清理全部进程并复查残留 |
| `run_all.sh` | 依次跑 4 圈系列（base / loop_off / interval_2 / both / interval_0） |
| `run_matrix8.sh` | 依次跑 8 圈主实验矩阵（base8 / loopoff8 / interval2_8 / both_8） |
| `run_group.sh <tag> <lc> <mti>` | 单组：起栈→等 slam→真值闭环轨迹→存图→统计 |
| `route_ctl.py` | 真值闭环 go-to-goal，圈数由 `ROUTE_LAPS` 控制（默认 8） |
| `spin.py` / `calib.sh` / `calib_spin.sh` | wheel_separation_multiplier 标定 |
| `set_mult.sh <mult>` | 改三处的 multiplier |
| `set_phys.sh <kp> <kd> <maxVel>` / `phys_check.sh` / `quick_phys.sh` | 改 / 验证轮子物理参数 |
| `measure.py` | 读真值 + odom，打印偏差 |
| `map_stats.py` | PGM 面积统计（固定世界窗口，排除伪边框） |
| `mapview.py` | PGM → PNG 可视化（伪边框染灰） |
| `analyze_maps.py` | 墙厚 / free 连通域 / 悬空点（比重影更敏感的三个指标） |
| `gen_field_fig.py` | 场地 + 单圈轨迹 + 已知区域示意图（`report/fig_field.png`） |
| `summarize.py` | 汇总 8 圈主实验 + 4 圈附表，出 CSV / Markdown / 三张图 |
| `make_pptx.py` | 生成 `HW4.M2.AANS.2026.SCOUT.pptx`（10 页） |
| `check_pptx.py` | 文本框溢出估算（本机没有 libreoffice-impress） |
| `render_pptx.py` | python-pptx + PIL 把 PPTX 渲染成 PNG，肉眼检查排版 |

`route.py`、`drive.py` 是早期探索开环轨迹时用的，保留备查（`route.py` 已被
`route_ctl.py` 取代）—— 开环那版的结果在 `maps/_broken_openloop/`，是第 4 页的反例。

---

## 六、已知注意点

- **进程清理**：后台起过 `gz sim` / `ros2 launch`，用完必须 `./stop_all.sh`
  并确认「残留复查」下面没有输出，否则下一组会因为双栈冲突起不来。
- **python 环境**：当前 shell 可能激活了 `.venv_pptx`（没有 rclpy），
  所有 ROS 脚本里都用 `/usr/bin/python3` 绝对路径。
- **地图灰度**：`254=free`、`0=occupied`、`205=unknown`（nav2 map_saver 约定）。
  判断 free 必须用 `>= 250`，用 `> 200` 会把 unknown 算进去。
- **`map_saver` 会在栅格外圈补伪 occupied**：实测最外 2–3 圈是满行满列，
  `ring2` 以后骤降到个位数（见第二节「测量口径」）。统计时必须排除，
  可视化时 `mapview.py` / `summarize.py` 都染成 205 灰。
- **激光量程约 3.5 m**（`gz_lidar.urdf.xacro` 写的是 `<max>10.0</max>`，实测有效
  量程远小于此）：所以地图只有 151×151 px（7.55 m），右墙 / 上墙扫不到。
  这是量程的自然结果，不是建图失败。
- **`np.frombuffer` 返回只读数组**：要原地改灰度必须先 `.copy()`，
  否则报 `assignment destination is read-only`。
- **matplotlib 认不出 `Noto Sans CJK SC`**：`.ttc` 只按第一个 face 注册，
  用 `'Noto Sans CJK JP'`（同样覆盖简体汉字）。写 SC 会静默回落到 DejaVu 变方块。
- **PPT 预览**：本机只有 `libreoffice-writer`，`soffice --convert-to pdf` 会报
  `source file could not be loaded`。用 `render_pptx.py` 代替。
- **Gazebo GUI 会把 CPU 吃满，直接把 Nav2 饿死**（本轮实测）：
  `gz sim -g` + server 各占 ~135% CPU，12 核 load 到 10 以上时 `controller_server`
  的 MPPI 算不出轨迹，`cmd_vel` 完全断流，于是 progress_checker 超时 → recovery
  不断后退 → 目标 ABORTED（实测 14 次 recovery，机器人被推向墙）。
  **已通过降负载解决**（`scout_navigation/config/navigation.yaml`）：
  `controller_frequency 20→10` + `model_dt 0.05→0.1`（MPPI 要求前者 >= 1/后者）、
  `time_steps 56→40`、`batch_size 2000→600`（算量降到 21%）、
  `expected_planner_frequency 20→2`、local_costmap `update/publish 5/2→3/1`。
  改完实测：GUI 全开时 `cmd_vel` 从「完全断流」恢复到稳定 10 Hz，目标 SUCCEEDED。
  这些参数只影响算力分配，不影响功能；无 GUI 的 headless 实验数据仍是 20 Hz 时代的。
- **目标点是 map 帧**：slam_toolbox 的 map 原点 = 机器人启动位姿，所以 world
  (1.5, 1.0) 在 map 里是 (0, 0)。命令行测导航时不要直接填 world 坐标。
- **`run_nav.sh` 在 GUI 下要等 ~40 s**：lifecycle 配置比 headless 慢一倍，
  脚本已改成最多轮询 120 s，失败时会打 `vid_nav.log` 里的 ERROR。
