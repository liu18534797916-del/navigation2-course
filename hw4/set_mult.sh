#!/bin/bash
# 改三处的 wheel_separation_multiplier（源码 + nav_ws/src + install）。
# 用法: set_mult.sh <mult>
source "$(dirname "$0")/env.sh"

M=$1
if [ -z "$M" ]; then
    echo "用法: set_mult.sh <mult>" >&2
    exit 1
fi

for F in \
    /home/shuai/navigation2-course/scout_control/config/controllers.yaml \
    /home/shuai/nav_ws/src/scout_control/config/controllers.yaml \
    /home/shuai/nav_ws/install/scout_control/share/scout_control/config/controllers.yaml
do
    if [ ! -f "$F" ]; then
        echo "!! 缺文件 $F" >&2
        continue
    fi
    sed -i -E "s|^([[:space:]]*wheel_separation_multiplier:[[:space:]]*).*|\1${M}|" "$F"
    echo "  $(grep -E 'wheel_separation_multiplier' "$F" | sed 's/^[[:space:]]*//')   $F"
done
