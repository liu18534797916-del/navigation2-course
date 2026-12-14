#!/bin/bash
# 所有 HW4 实验共用的环境变量与工具函数。
# 注意：不能用 set -u —— ROS 的 setup.bash 会读未定义的 AMENT_TRACE_SETUP_FILES。
WS=/home/shuai/nav_ws
STG=/home/shuai/桌面/.scout_hw4_staging
LOG=$STG/logs
WORLD=$WS/install/scout_gazebo/share/scout_gazebo/worlds/mapping.world
mkdir -p "$LOG"

source /opt/ros/jazzy/setup.bash
source "$WS/install/setup.bash"
export GZ_SIM_RESOURCE_PATH=$WS/install/scout_description/share/scout_description
export RCUTILS_LOGGING_BUFFERED_STREAM=1

# 必须用系统 python：当前 shell 可能激活了 .venv_pptx，那个环境没有 rclpy/yaml
PY=/usr/bin/python3

# 彻底清理：必须覆盖所有子节点名，最后复查输出为空
kill_all() {
    pkill -f "ros2 launch" 2>/dev/null
    pkill -f "gz sim" 2>/dev/null
    pkill -f "gz-sim" 2>/dev/null
    pkill -f "gz_tools" 2>/dev/null
    pkill -f "gz_ros2_control" 2>/dev/null
    pkill -f "sync_slam_toolbox" 2>/dev/null
    pkill -f "map_saver_server" 2>/dev/null
    pkill -f "lifecycle_manager" 2>/dev/null
    pkill -f "nav2_" 2>/dev/null
    pkill -f "controller_manager" 2>/dev/null
    pkill -f "spawner" 2>/dev/null
    pkill -f "parameter_bridge" 2>/dev/null
    pkill -f "robot_state_publisher" 2>/dev/null
    pkill -f "drive.py" 2>/dev/null
    pkill -f "route_ctl.py" 2>/dev/null
    pkill -f "rviz" 2>/dev/null
    sleep 3
    pkill -9 -f "gz sim" 2>/dev/null
    pkill -9 -f "gz-sim" 2>/dev/null
    pkill -9 -f "ruby.*gz" 2>/dev/null
    pkill -9 -f "sync_slam_toolbox" 2>/dev/null
    sleep 1
    echo "--- 残留复查（无输出=干净）---"
    ps -eo pid,comm,args --no-headers | grep -Ei "ros2 launch|gz sim|gz-sim|gz_tools|gz_ros2_control|sync_slam_toolbox|map_saver_server|lifecycle_manager|nav2_|controller_manager|spawner|parameter_bridge|robot_state_publisher|drive\.py|route_ctl\.py|rviz" | grep -v "grep"
    echo "--- 复查结束 ---"
}

# 起点固定 (1.5, 1.0) 朝东：这是矩型闭环的最后一个航点，跑完 4 次
# 左转后能同时回到位置和朝向，do_loop_closing 才有匹配的 scan。
SPAWN_X=1.5
SPAWN_Y=1.0

# 起 gazebo 服务端（headless）+ 生成机器人 + 控制器
bringup() {
    local tag=$1
    gz sim -r -s -v2 "$WORLD" > "$LOG/${tag}_gz.log" 2>&1 &
    sleep 6
    ros2 launch scout_gazebo spawn.launch.py \
        x:="$SPAWN_X" y:="$SPAWN_Y" > "$LOG/${tag}_spawn.log" 2>&1 &
    sleep 9
    ros2 launch scout_control control.launch.py > "$LOG/${tag}_ctl.log" 2>&1 &
    sleep 10
}

# 读 Gazebo 真值：输出 "x y z roll pitch yaw"
truth() {
    gz model -m scout -p 2>/dev/null | tail -1
}

# 一次性打印真值与 odom（委托给 measure.py，避免 ros2 topic echo 解析歧义）
measure() {
    "$PY" "$STG/measure.py" "${1:-probe}"
}
