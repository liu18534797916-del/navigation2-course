#!/bin/bash
# 停掉所有 ROS/Gazebo 进程并复查残留。
source "$(dirname "$0")/env.sh"
kill_all
