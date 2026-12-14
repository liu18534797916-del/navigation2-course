#!/bin/bash
# 只验证物理轨迹，不起 SLAM：检查 route_ctl 的真值闭环精度，以及
# odom 与 truth 的一致性（后者决定 mult 标定是否到位）。
# 用法: check_route.sh [tag]
source "$(dirname "$0")/env.sh"

TAG=${1:-rc}
kill_all
bringup "$TAG"

echo "=== 检查 gt_pose 桥接 ==="
timeout 20 "$PY" - "$TAG" <<'PYEOF'
import sys
import rclpy
from rclpy.node import Node
from tf2_msgs.msg import TFMessage

tag = sys.argv[1] if len(sys.argv) > 1 else 'rc'
rclpy.init()
n = Node('gt_probe')
got = []
def cb(msg):
    if not got:
        names = [(t.child_frame_id, t.header.frame_id) for t in msg.transforms]
        got.append(names)
n.create_subscription(TFMessage, '/scout/gt_pose', cb, 10)
import time
t0 = time.monotonic()
while rclpy.ok() and not got and time.monotonic() - t0 < 15.0:
    rclpy.spin_once(n, timeout_sec=0.2)
if got:
    print(f'gt_pose OK: {len(got[0])} 个 transform，前 5 个:')
    for c, h in got[0][:5]:
        print(f'  child={c!r} parent={h!r}')
    print('  scout 在列表中:', any(c.strip('/') == 'scout' for c, h in got[0]))
else:
    print('!! gt_pose 15s 内没有消息')
n.destroy_node()
rclpy.shutdown()
PYEOF

measure "${TAG}_start"
echo "[route] start $(date +%H:%M:%S)"
timeout 300 "$PY" "$STG/route_ctl.py" > "$LOG/${TAG}_route.log" 2>&1
RC=$?
echo "[route] exit=$RC $(date +%H:%M:%S)"
cat "$LOG/${TAG}_route.log"
sleep 2
measure "${TAG}_end"

kill_all
echo "# $TAG DONE rc=$RC"
