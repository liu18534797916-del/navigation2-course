#!/bin/bash
# 标定 wheel_separation_multiplier：连续 n 次原地 90 度，看真值实际转多少。
# 用法: calib_spin.sh [次数] [wz] [deg]
source "$(dirname "$0")/env.sh"

N=${1:-3}
WZ=${2:-0.45}
DEG=${3:-90}
TAG=cal

kill_all
bringup "$TAG"
measure "${TAG}_0"

for i in $(seq 1 "$N"); do
    echo "----- spin #$i -----"
    timeout 60 "$PY" "$STG/spin.py" "$WZ" "$DEG" 2>&1 | tail -6
    sleep 1
    measure "${TAG}_$i"
done

kill_all
echo "# calib DONE"
