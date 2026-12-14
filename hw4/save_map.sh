#!/bin/bash
# 保存当前地图并统计面积。
# 用法: save_map.sh <tag>
source "$(dirname "$0")/env.sh"

TAG=${1:-video}
OUT=$STG/maps/$TAG
mkdir -p "$OUT"

ros2 run nav2_map_server map_saver_cli -f "$OUT/map" \
    --ros-args -r map:=/scout/map -p use_sim_time:=true \
    -p save_map_timeout:=30.0

if [ -f "$OUT/map.yaml" ]; then
    "$PY" "$STG/map_stats.py" "$OUT/map" | tee "$OUT/stats.txt"
    "$PY" "$STG/mapview.py" "$OUT/map"
else
    echo "!! 存图失败，检查 /scout/map 是否有数据"
fi
