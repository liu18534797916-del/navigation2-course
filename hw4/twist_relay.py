#!/usr/bin/env python3
"""Twist -> TwistStamped 中继。

scout_control 的 diff_drive_controller 订阅 TwistStamped
（navigation.yaml 里 enable_stamped_cmd_vel: true），而 teleop_twist_keyboard
发布的是 geometry_msgs/Twist；twist_stamper 包里没装，所以自己转一手。

  输入: /teleop/twist_raw        (geometry_msgs/msg/Twist)
  输出: /scout/diff_drive_controller/cmd_vel (geometry_msgs/msg/TwistStamped)
"""
import rclpy
from geometry_msgs.msg import Twist, TwistStamped
from rclpy.node import Node
from rclpy.parameter import Parameter

OUT = '/scout/diff_drive_controller/cmd_vel'
IN = '/teleop/twist_raw'


class Relay(Node):
    def __init__(self):
        super().__init__('twist_stamper_relay')
        # ВАЖНО: временная метка должна быть в той же шкале, что и у
        # diff_drive_controller (use_sim_time), иначе cmd_vel_timeout не сработает
        # и последняя команда останется в силе навсегда.
        self.set_parameters([Parameter('use_sim_time', Parameter.Type.BOOL, True)])
        self.pub = self.create_publisher(TwistStamped, OUT, 10)
        self.sub = self.create_subscription(Twist, IN, self.cb, 10)
        self.get_logger().info(f'{IN} (Twist) -> {OUT} (TwistStamped)')

    def cb(self, m):
        out = TwistStamped()
        out.header.stamp = self.get_clock().now().to_msg()
        out.header.frame_id = 'base_link'
        out.twist = m
        self.pub.publish(out)


if __name__ == '__main__':
    rclpy.init()
    try:
        rclpy.spin(Relay())
    except KeyboardInterrupt:
        pass
