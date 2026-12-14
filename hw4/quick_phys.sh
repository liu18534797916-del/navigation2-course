#!/bin/bash
# 快速物理测试：直线 5s + 左转 2 次 + 右转 2 次，只报告 truth/odom 差值。
source "$(dirname "$0")/env.sh"

TAG=q
kill_all
bringup "$TAG"

measure ${TAG}_0

echo "## 直线 5s @0.3"
"$PY" "$STG/drive.py" 0.3 0.0 5.0 2>&1 | tail -1
sleep 2
measure ${TAG}_straight

for i in 1 2; do
    echo "## 左转 #$i @+0.4 x 3.927s"
    "$PY" "$STG/drive.py" 0.0 0.4 3.927 2>&1 | tail -1
    sleep 2
    measure "${TAG}_L$i"
done

for i in 1 2; do
    echo "## 右转 #$i @-0.4 x 3.927s"
    "$PY" "$STG/drive.py" 0.0 -0.4 3.927 2>&1 | tail -1
    sleep 2
    measure "${TAG}_R$i"
done

kill_all
echo "QUICK_DONE"
