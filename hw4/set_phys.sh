#!/bin/bash
# 改 install 目录里 wheel.urdf.xacro 的 Gazebo 接触参数（不动源码，快速扫描用）。
# 用法: set_phys.sh <kp> <kd> <maxVel> <mu1> <mu2> [fdir]
source "$(dirname "$0")/env.sh"
F=$WS/install/scout_description/share/scout_description/urdf/components/wheels/wheel.urdf.xacro

KP=$1; KD=$2; MV=$3; MU1=$4; MU2=$5; FD=$6
sed -i -E "s|<kp>[0-9.eE+-]+</kp>|<kp>${KP}</kp>|"        "$F"
sed -i -E "s|<kd>[0-9.eE+-]+</kd>|<kd>${KD}</kd>|"        "$F"
sed -i -E "s|<maxVel>[0-9.eE+-]+</maxVel>|<maxVel>${MV}</maxVel>|" "$F"
sed -i -E "s|<mu1>[0-9.eE+-]+</mu1>|<mu1>${MU1}</mu1>|"  "$F"
sed -i -E "s|<mu2>[0-9.eE+-]+</mu2>|<mu2>${MU2}</mu2>|"  "$F"

# fdir1：默认关闭，只有传第 6 个参数才启用
if grep -q "<fdir1>" "$F"; then
    sed -i -E "/<fdir1>/d" "$F"
fi
if [ -n "${FD:-}" ]; then
    sed -i -E "s|(<mu2>${MU2}</mu2>)|\\1\n            <fdir1>${FD}</fdir1>|" "$F"
fi

echo "--- $F ---"
grep -E "<mu1>|<mu2>|<fdir1>|<kp>|<kd>|<maxVel>" "$F"
