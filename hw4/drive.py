#!/usr/bin/env python3
"""Drive SCOUT by publishing TwistStamped with the SIM clock stamp.

Replaces twist_relay + `ros2 topic pub` for experiments: no /clock
subscription storm (publishes at 20 Hz of SIM time, not 965 Hz).

Usage:
    drive.py <vx> <wz> <duration_sim_s>
"""
import sys

import rclpy
from geometry_msgs.msg import TwistStamped
from rclpy.node import Node
from rosgraph_msgs.msg import Clock

OUT = '/scout/diff_drive_controller/cmd_vel'
PERIOD = 0.05          # 20 Hz in sim time, well inside cmd_vel_timeout 0.5


class Driver(Node):

    def __init__(self, vx, wz, dur):
        super().__init__('drive_probe')
        self.vx = vx
        self.wz = wz
        self.dur = dur
        self.t0 = None
        self.last_pub = None
        self.next_log = 0.0
        self.done = False
        self.pub = self.create_publisher(TwistStamped, OUT, 10)
        self.create_subscription(Clock, '/clock', self.on_clock, 10)

    def send(self, vx, wz, stamp):
        msg = TwistStamped()
        msg.header.stamp = stamp
        msg.header.frame_id = 'base_link'
        msg.twist.linear.x = vx
        msg.twist.angular.z = wz
        self.pub.publish(msg)

    def on_clock(self, m):
        sim = m.clock.sec + m.clock.nanosec * 1e-9
        if self.t0 is None:
            self.t0 = sim
            self.get_logger().info(
                f'start sim={sim:.2f} vx={self.vx} wz={self.wz} dur={self.dur}')
        elapsed = sim - self.t0

        if elapsed >= self.dur:
            for _ in range(5):
                self.send(0.0, 0.0, m.clock)
            self.get_logger().info(f'done elapsed={elapsed:.2f} sim s')
            self.done = True
            return

        if self.last_pub is not None and sim - self.last_pub < PERIOD - 1e-9:
            return
        self.last_pub = sim
        self.send(self.vx, self.wz, m.clock)

        if elapsed >= self.next_log:
            self.get_logger().info(f't={elapsed:.1f}/{self.dur} sim s')
            self.next_log = elapsed + 1.0


def main():
    vx, wz, dur = float(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
    rclpy.init()
    node = Driver(vx, wz, dur)
    try:
        while rclpy.ok() and not node.done:
            rclpy.spin_once(node, timeout_sec=0.5)
    finally:
        # never leave a latched command behind
        empty = TwistStamped()
        empty.header.frame_id = 'base_link'
        for _ in range(5):
            node.pub.publish(empty)
            rclpy.spin_once(node, timeout_sec=0.05)
        node.destroy_node()
        rclpy.shutdown()


main()
