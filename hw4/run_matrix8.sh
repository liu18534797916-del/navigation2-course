#!/bin/bash
# 跑 8 圈主实验矩阵（base8 / loopoff8 / interval2_8 / both_8）。
#
# 为什么要有 8 圈这一组：4 圈 38.4 m 时 odom 只漂 19.6 度，slam_toolbox 的
# 一级 scan matching（每 0.5 m 修正一次）足以把图建干净，do_loop_closing
# 开与关看不出差别。8 圈 76.8 m 把漂移累计到 39.9 度 —— 超出 ±20 度粗搜索
# 窗口，才有机会暴露二级修正的差异。
#
# 单组 366 s（6 min），四组约 25 min。已 OK 的组会跳过。
# 用法: bash run_matrix8.sh
source "$(dirname "$0")/env.sh"

MATRIX=(
  "base8       true  0.5"
  "loopoff8    false 0.5"
  "interval2_8 true  2.0"
  "both_8      false 2.0"
)

for g in "${MATRIX[@]}"; do
    read -r tag lc mti <<< "$g"
    if [ -z "$tag" ] || [ -z "$lc" ] || [ -z "$mti" ]; then
        echo "!! 解析失败: '$g'" >&2
        exit 1
    fi
    if grep -qx "$tag OK" "$LOG/groups.status" 2>/dev/null; then
        echo "[skip] $tag 已 OK"
        continue
    fi
    ROUTE_LAPS=8 ROUTE_TMO=720 bash "$STG/run_group.sh" "$tag" "$lc" "$mti"
done

echo
echo "================= 8 圈矩阵汇总 ================="
for d in "$STG"/maps/*8/; do
    [ -f "$d/stats.txt" ] || continue
    echo "--- $(basename "$d") ---"
    grep -E "free|occupied|覆盖率" "$d/stats.txt"
done
echo "RUN_MATRIX8_DONE"
