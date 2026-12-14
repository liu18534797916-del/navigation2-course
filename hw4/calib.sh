#!/bin/bash
# 一轮 mult 标定：改 mult -> 起栈 -> n 次原地转 deg -> 汇总 truth/odom 增量。
# 用法: calib.sh <mult> [次数] [wz] [deg]
source "$(dirname "$0")/env.sh"

MULT=$1
N=${2:-3}
WZ=${3:-0.45}
DEG=${4:-90}
TAG=cal
OUT=$LOG/calib_m${MULT}.txt

if [ -z "$MULT" ]; then
    echo "用法: calib.sh <mult> [次数] [wz] [deg]" >&2
    exit 1
fi

echo "### mult=$MULT  n=$N  wz=$WZ  deg=$DEG"
bash "$STG/set_mult.sh" "$MULT"

kill_all
bringup "$TAG"
{ measure "${TAG}_0"; } | tee "$OUT"

for i in $(seq 1 "$N"); do
    timeout 60 "$PY" "$STG/spin.py" "$WZ" "$DEG" > "$LOG/${TAG}_spin$i.log" 2>&1
    sleep 1
    { measure "${TAG}_$i"; } | tee -a "$OUT"
done

kill_all

echo "### 汇总"
"$PY" - "$OUT" "$MULT" "$DEG" <<'PYEOF'
import re
import sys

path, mult, deg = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
rows = []
cur = None
for line in open(path):
    m = re.match(r'=== (\S+) ===', line)
    if m:
        cur = {'tag': m.group(1)}
        rows.append(cur)
        continue
    m = re.search(r'truth\s+x=\s*(\S+)\s+y=\s*(\S+).*?yaw=\s*(\S+)', line)
    if m and cur is not None:
        cur['tx'], cur['ty'], cur['tyaw'] = float(m.group(1)), float(m.group(2)), float(m.group(3))
        continue
    m = re.search(r'odom\s+x=\s*(\S+)\s+y=\s*(\S+).*?yaw=\s*(\S+)', line)
    if m and cur is not None:
        cur['ox'], cur['oy'], cur['oyaw'] = float(m.group(1)), float(m.group(2)), float(m.group(3))


def du(a, b):
    d = b - a
    while d > 180.0:
        d -= 360.0
    while d < -180.0:
        d += 360.0
    return d


if len(rows) < 2:
    print('数据不足')
    sys.exit(1)

tt = oo = 0.0
print(f'{"次":>3}  {"truth Δ":>9}  {"odom Δ":>8}  {"eff_t":>6}  {"k_o":>6}')
for i in range(1, len(rows)):
    dt = du(rows[i - 1]['tyaw'], rows[i]['tyaw'])
    do = du(rows[i - 1]['oyaw'], rows[i]['oyaw'])
    tt += dt
    oo += do
    print(f'{i:>3}  {dt:>9.1f}  {do:>8.1f}  {dt / deg:>6.2f}  {do / deg:>6.2f}')
n = len(rows) - 1
print(f'{"均":>3}  {tt / n:>9.1f}  {oo / n:>8.1f}  {tt / n / deg:>6.2f}  {oo / n / deg:>6.2f}')
print()
print(f'物理效率 truth/命令      = {tt / n / deg:.3f}')
print(f'odom 跟随  odom/命令     = {oo / n / deg:.3f}')
print(f'有效轮距 sep_eff         = {0.58306 * mult * (oo / tt):.4f} m' if tt else '')
print(f'建议 mult（让 odom=truth）= {mult * (oo / tt):.3f}')
PYEOF
