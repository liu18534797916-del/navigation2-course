#!/bin/bash
# 键盘遥控：teleop_twist_keyboard -> relay -> diff_drive_controller
# 单独开一个终端跑，按 Ctrl-C 退出。
source "$(dirname "$0")/env.sh"

pkill -f twist_relay.py 2>/dev/null
"$PY" "$STG/twist_relay.py" > "$LOG/relay.log" 2>&1 &
sleep 2

echo "=== 遥控已就绪 ==="
echo "  i/k : 前进/后退      j/l : 左转/右转"
echo "  u/o : 左上/右上      m/. : 左下/右下"
echo "  q/z : 加速/减速      w/x : 只调线速度/角速度"
echo "  空格或 k : 停车      Ctrl-C : 退出遥控"
echo "=================="
ros2 run teleop_twist_keyboard teleop_twist_keyboard \
    --ros-args -r cmd_vel:=/teleop/twist_raw
