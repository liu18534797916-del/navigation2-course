#!/bin/bash
# 起一栈完整环境（Gazebo GUI + 控制 + SLAM 指定参数 + RViz），供录视频。
# 用法: hw4_start.sh <base|loop_off|interval_2|both>
source "$(dirname "$0")/env.sh"

MODE=${1:-base}
case "$MODE" in
    base)       LC=true;  MTI=0.5 ;;
    loop_off)   LC=false; MTI=0.5 ;;
    interval_2) LC=true;  MTI=2.0 ;;
    both)       LC=false; MTI=2.0 ;;
    interval_0) LC=true;  MTI=0.0 ;;
    *) echo "用法: $0 <base|loop_off|interval_2|both|interval_0>"; exit 1 ;;
esac

echo "=================================================="
echo "  MODE = $MODE"
echo "  do_loop_closing        = $LC"
echo "  minimum_time_interval  = $MTI"
echo "=================================================="

kill_all

# 1) Gazebo（带 GUI）+ 生成机器人 + 控制器
# 起点固定 (1.5, 1.0) 与实验脚本一致，否则录的视频和表格数据对不上。
ros2 launch scout_gazebo scout_gazebo.launch.py \
    world_path:="$WORLD" x:=1.5 y:=1.0 > "$LOG/vid_${MODE}_gz.log" 2>&1 &
sleep 12
ros2 launch scout_control control.launch.py > "$LOG/vid_${MODE}_ctl.log" 2>&1 &
sleep 12

# 2) SLAM
ros2 launch scout_navigation slam.launch.py \
    do_loop_closing:="$LC" minimum_time_interval:="$MTI" \
    > "$LOG/vid_${MODE}_slam.log" 2>&1 &

NPARAM=0
for i in $(seq 1 45); do
    NPARAM=$(ros2 param list /scout/slam_toolbox 2>/dev/null | wc -l)
    [ "$NPARAM" -gt 60 ] && break
    sleep 2
done
echo "[slam] params=$NPARAM"

if [ "$NPARAM" -le 60 ]; then
    echo "[slam] 配置失败，查看 $LOG/vid_${MODE}_slam.log"
    exit 1
fi

# 3) RViz（命名空间重映射，见 HW2/HW3 经验）
CFG=$WS/install/scout_navigation/share/scout_navigation/config/nav_rviz.rviz
rviz2 -d "$CFG" --ros-args \
    -r /tf:=/scout/tf -r /tf_static:=/scout/tf_static \
    -r /goal_pose:=/scout/goal_pose \
    -r /initialpose:=/scout/initialpose \
    > "$LOG/vid_${MODE}_rviz.log" 2>&1 &

sleep 3
echo
echo "=================== 就绪 ==================="
echo "  Mode: $MODE  (do_loop_closing=$LC, minimum_time_interval=$MTI)"
echo "  按 Ctrl-C 不会关掉后台栈；结束后跑 stop_all.sh"
echo "  遥控:  ./run_teleop.sh   （另开终端）"
echo "  导航:  ./run_nav.sh      （另开终端）"
echo "  存图:  ./save_map.sh $MODE"
echo "============================================"
