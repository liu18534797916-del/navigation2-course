#!/usr/bin/env python3
"""标定 wheel_separation_multiplier：发精确的原地转命令，量真值转了多少。

按仿真时间积分命令角度（acc += wz * dt），累计到 target_deg 就停。
配合 measure.py 前后对比 truth yaw 增量，得到物理转向效率
    eff = truth_delta / target_deg
要让命令角等于真值角，新 mult = 旧 mult / eff（一次近似，滑移非线性
时需要再迭代一轮）。

只在原地转，不前进：skid-steer 原地转的滑移最大，正好是这个标定要压
住的误差来源。

用法: spin.py [wz] [deg]     默认 0.45 rad/s, 90 deg
"""
import math
import sys

import rclpy
from geometry_msgs.msg import TwistStamped
from rclpy.node import Node
from rclpy.parameter import Parameter

OUT = '/scout/diff_drive_controller/cmd_vel'
PERIOD = 0.05
TAIL = 0.6          # 停下后再发这么久的零速，确保控制器收到


class Spin(Node):
    def __init__(self, wz, deg):
        super().__init__(
            'spin',
            parameter_overrides=[Parameter('use_sim_time', Parameter.Type.BOOL, True)])
        self.wz = wz
        self.target = math.radians(deg)
        self.acc = 0.0
        self.t_last = None
        self.tail_left = None
        self.pub = self.create_publisher(TwistStamped, OUT, 10)
        self.create_timer(PERIOD, self.step)
        self.get_logger().info(
            f'原地转 {deg:.1f} deg，wz={wz:.3f}，需仿真时间 {self.target / wz:.2f}s')

    def send(self, wz):
        m = TwistStamped()
        m.header.stamp = self.get_clock().now().to_msg()
        m.twist.angular.z = float(wz)
        self.pub.publish(m)

    def step(self):
        now = self.get_clock().now()
        if self.t_last is not None:
            dt = (now - self.t_last).nanoseconds * 1e-9
        else:
            dt = 0.0
        self.t_last = now

        if self.tail_left is not None:
            self.send(0.0)
            self.tail_left -= dt
            if self.tail_left <= 0.0:
                self.get_logger().info(f'完成：命令累计 {math.degrees(self.acc):.2f} deg')
                raise SystemExit(0)
            return

        if self.target - self.acc <= 1e-6:
            self.tail_left = TAIL
            self.send(0.0)
            return

        # 最后一步别超调
        step = min(self.wz * dt, self.target - self.acc)
        self.acc += step
        self.send(step / dt if dt > 1e-6 else self.wz)


def main():
    rclpy.init()
    wz = float(sys.argv[1]) if len(sys.argv) > 1 else 0.45
    deg = float(sys.argv[2]) if len(sys.argv) > 2 else 90.0
    node = Spin(wz, deg)
    try:
        rclpy.spin(node)
    except SystemExit:
        pass
    finally:
        node.send(0.0)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
