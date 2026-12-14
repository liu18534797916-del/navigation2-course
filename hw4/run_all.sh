#!/bin/bash
# 跑 4 圈系列的对照实验组；已成功（groups.status 里 OK）的组自动跳过。
#
# 4 圈 38.4 m 时 odom 只漂 19.6 度，四组地图的差异在噪声量级 —— 这组数据
# 留在 README 的附表里作为「漂移未超粗搜索窗口」的对照。主结论看
# run_matrix8.sh 的 8 圈结果（漂移 39.9 度，超出 ±20 度窗口）。
source "$(dirname "$0")/env.sh"

# 注意：变量不能叫 GROUPS —— 那是 bash 的只读内置数组（当前用户的组 ID
# 列表），赋值会被静默忽略，循环就变成了遍历 1000/4/24/... 这些组号。
EXPS=(
  "base        true  0.5"
  "loop_off    false 0.5"
  "interval_2  true  2.0"
  "both        false 2.0"
  "interval_0  true  0.0"
)

for g in "${EXPS[@]}"; do
    read -r tag lc mti <<< "$g"
    if [ -z "$tag" ] || [ -z "$lc" ] || [ -z "$mti" ]; then
        echo "!! 解析失败: '$g'" >&2
        exit 1
    fi
    if grep -qx "$tag OK" "$LOG/groups.status" 2>/dev/null; then
        echo "[skip] $tag 已 OK"
        continue
    fi
    ROUTE_LAPS=4 ROUTE_TMO=360 bash "$STG/run_group.sh" "$tag" "$lc" "$mti"
done

echo
echo "================= 汇总 ================="
cat "$LOG/groups.status" 2>/dev/null
echo
for d in "$STG"/maps/*/; do
    [ -f "$d/stats.txt" ] || continue
    echo "--- $(basename "$d") ---"
    grep -E "free|occupied|覆盖率" "$d/stats.txt"
done
echo "RUN_ALL_DONE"
