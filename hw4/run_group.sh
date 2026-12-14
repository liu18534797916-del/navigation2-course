#!/bin/bash
# 跑一组 SLAM 对照实验：起全栈 -> 等 slam 就绪 -> 固定闭环轨迹 -> 存图 -> 统计
# 用法: run_group.sh <tag> <do_loop_closing> <minimum_time_interval>
source "$(dirname "$0")/env.sh"

TAG=$1
LC=$2
MTI=$3
if [ -z "$TAG" ] || [ -z "$LC" ] || [ -z "$MTI" ]; then
    echo "用法: run_group.sh <tag> <do_loop_closing> <minimum_time_interval>" >&2
    exit 2
fi
OUT=$STG/maps/$TAG
mkdir -p "$OUT"
rm -f "$OUT"/map.pgm "$OUT"/map.yaml "$OUT"/map_view.png

echo
echo "############################################################"
echo "#  $TAG   do_loop_closing=$LC   minimum_time_interval=$MTI"
echo "############################################################"

kill_all
bringup "$TAG"

# ---------- slam ----------
ros2 launch scout_navigation slam.launch.py \
    do_loop_closing:="$LC" minimum_time_interval:="$MTI" \
    > "$LOG/${TAG}_slam.log" 2>&1 &
echo "[slam] launched"

NPARAM=0
for i in $(seq 1 45); do
    NPARAM=$(ros2 param list /scout/slam_toolbox 2>/dev/null | wc -l)
    if [ "$NPARAM" -gt 60 ]; then break; fi
    sleep 2
done
echo "[slam] params=$NPARAM after ~$((i * 2))s"

if [ "$NPARAM" -le 60 ]; then
    echo "[slam] *** CONFIGURE FAILED ***"
    tail -30 "$LOG/${TAG}_slam.log"
    kill_all
    echo "$TAG FAILED params=$NPARAM" >> "$LOG/groups.status"
    exit 1
fi

{
    echo "tag=$TAG"
    echo "launch_arg do_loop_closing=$LC"
    echo "launch_arg minimum_time_interval=$MTI"
    ros2 param get /scout/slam_toolbox do_loop_closing
    ros2 param get /scout/slam_toolbox minimum_time_interval
    ros2 param get /scout/slam_toolbox resolution
    ros2 param get /scout/slam_toolbox use_scan_matching
    ros2 param get /scout/slam_toolbox minimum_travel_distance
} > "$OUT/params.txt" 2>&1
cat "$OUT/params.txt"

# ---------- 轨迹（真值闭环，保证各组走同一条路）----------
# 8 圈 32 个航点实测 366 s；给 720 s 余量，可用 ROUTE_TMO 覆盖。
echo "[route] start $(date +%H:%M:%S)  laps=${ROUTE_LAPS:-8}"
timeout "${ROUTE_TMO:-720}" "$PY" "$STG/route_ctl.py" > "$LOG/${TAG}_route.log" 2>&1
RC=$?
echo "[route] exit=$RC $(date +%H:%M:%S)"
cat "$LOG/${TAG}_route.log"
if [ "$RC" -ne 0 ]; then
    echo "[route] *** FAILED rc=$RC ***"
    kill_all
    echo "$TAG ROUTE_FAIL" >> "$LOG/groups.status"
    exit 1
fi
sleep 3
measure "${TAG}_end"

# ---------- 存图 ----------
echo "[map] saving"
ros2 run nav2_map_server map_saver_cli -f "$OUT/map" \
    --ros-args -r map:=/scout/map -p use_sim_time:=true \
    -p save_map_timeout:=30.0 > "$LOG/${TAG}_mapsave.log" 2>&1
echo "[map] save exit=$?"
ls -l "$OUT"

# ---------- 统计 ----------
if [ -f "$OUT/map.yaml" ]; then
    "$PY" "$STG/map_stats.py" "$OUT/map" | tee "$OUT/stats.txt"
    "$PY" "$STG/mapview.py" "$OUT/map" > /dev/null 2>&1
    echo "$TAG OK" >> "$LOG/groups.status"
else
    echo "[map] *** MAP NOT SAVED ***"
    tail -20 "$LOG/${TAG}_mapsave.log"
    echo "$TAG NOMAP" >> "$LOG/groups.status"
fi

kill_all
echo "#  $TAG DONE"
