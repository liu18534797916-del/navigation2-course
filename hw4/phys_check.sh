#!/bin/bash
# 物理参数验证：直线精度 + 连续 4 次 90° 左转 + 连续 4 次 90° 右转 + 翻车检查
source "$(dirname "$0")/env.sh"

TAG=phy
kill_all
bringup "$TAG"

echo
echo "############ 起点 ############"
measure ${TAG}_00_start

echo
echo "############ 直线 5 s @0.3 (期望 +1.5 m x) ############"
"$PY" "$STG/drive.py" 0.3 0.0 5.0 2>&1 | tail -2
sleep 2
measure ${TAG}_01_straight

for i in 1 2 3 4; do
    echo
    echo "############ 左转 3.927 s @0.4 (期望 +90 deg) #$i ############"
    "$PY" "$STG/drive.py" 0.0 0.4 3.927 2>&1 | tail -2
    sleep 2
    measure "${TAG}_02_left$i"
done

echo
echo "############ 直线 5 s @0.3 ############"
"$PY" "$STG/drive.py" 0.3 0.0 5.0 2>&1 | tail -2
sleep 2
measure ${TAG}_03_straight2

for i in 1 2 3 4; do
    echo
    echo "############ 右转 3.927 s @-0.4 (期望 -90 deg) #$i ############"
    "$PY" "$STG/drive.py" 0.0 -0.4 3.927 2>&1 | tail -2
    sleep 2
    measure "${TAG}_04_right$i"
done

echo
echo "############ 收尾 ############"
kill_all
echo "PHYS_CHECK_DONE"
