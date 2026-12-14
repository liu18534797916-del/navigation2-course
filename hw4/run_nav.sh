#!/bin/bash
# 起 Nav2 导航栈（在 SLAM 已经运行时调用）。
# 起完后在 RViz 里用 "2D Goal Pose" 点目标。
source "$(dirname "$0")/env.sh"

pkill -f "navigation.launch.py" 2>/dev/null
sleep 1
ros2 launch scout_navigation navigation.launch.py > "$LOG/vid_nav.log" 2>&1 &
echo "[nav] launched, 等待节点激活（GUI 满载时要 ~40 s）"

# 实测：Gazebo GUI 在跑时 CPU 接近满载，lifecycle 配置会比 headless 慢一倍。
# 4 轮 x 2 s 不够，给 60 轮（120 s）。
for i in $(seq 1 60); do
    n=$(ros2 lifecycle get /scout/bt_navigator 2>/dev/null | grep -c active)
    [ "$n" -eq 1 ] && break
    sleep 2
done

st=$(ros2 lifecycle get /scout/bt_navigator 2>/dev/null)
echo "[nav] bt_navigator: $st"
case "$st" in
    active*)
        echo "[nav] 现在在 RViz 里点 '2D Goal Pose' 发目标"
        echo "[nav] 注意：地图只有已知区域 7.55x7.55 m，目标点必须点在有地图的地方"
        ;;
    *)
        echo "[nav] *** 未激活，看 $LOG/vid_nav.log 里的 ERROR ***"
        grep -E "\[ERROR\]|\[FATAL\]" "$LOG/vid_nav.log" | tail -5
        exit 1
        ;;
esac
