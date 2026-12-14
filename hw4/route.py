#!/usr/bin/env python3
"""沿固定闭环轨迹驱动 SCOUT，保证 4 组对照实验走同一条路线。

路线（起点 (1,1) 朝 +x，全程避开 world 内所有障碍）：
  (1.0,1.0) --东3.0--> (4.0,1.0) --北2.3--> (4.0,3.3)
            --西2.5--> (1.5,3.3) --南2.3--> (1.5,1.0) --西0.5--> (1.0,1.0)
4 次左转 90 度后回到起点同一朝向，构成闭环 —— 这是 do_loop_closing 能
产生可见差异的前提。段间插入 0.4 s 零速停顿，避免转向惯性污染下一段。

用法: route.py [vx] [wz]     默认 0.3 m/s, 0.4 rad/s
"""
import sys

import rclpy
from geometry_msgs.msg import TwistStamped
from rclpy.node import Node
from rosgraph_msgs.msg import Clock

OUT = '/scout/diff_drive_controller/cmd_vel'
PERIOD = 0.05


def build(v, w):
    pause = (0.0, 0.0, 0.4)
    seg = [
        (v, 0.0, 3.0 / v),
        (0.0, w, 1.5708 / w),
        (v, 0.0, 2.3 / v),
        (0.0, w, 1.5708 / w),
        (v, 0.0, 2.5 / v),
        (0.0, w, 1.5708 / w),
        (v, 0.0, 2.3 / v),
        (0.0, w, 1.5708 / w),
        (v, 0.0, 0.5 / v),
    ]
    out = []
    for i, s in enumerate(seg):
        out.append(s)
        if i < len(seg) - 1:
            out.append(pause)
    out.append((0.0, 0.0, 1.0))
    return out


class Route(Node):

    def __init__(self, segments):
        super().__init__('route_driver')
        self.segs = segments
        self.idx = 0
        self.t0 = None
        self.last_pub = None
        self.done = False
        self.total = sum(s[2] for s in segments)
        self.pub = self.create_publisher(TwistStamped, OUT, 10)
        self.create_subscription(Clock, '/clock', self.on_clock, 10)
        self.get_logger().info(
            f'route: {len(segments)} segments, {self.total:.1f} sim s')

    def send(self, vx, wz, stamp):
        m = TwistStamped()
        m.header.stamp = stamp
        m.header.frame_id = 'base_link'
        m.twist.linear.x = vx
        m.twist.angular.z = wz
        self.pub.publish(m)

    def on_clock(self, msg):
        sim = msg.clock.sec + msg.clock.nanosec * 1e-9
        if self.t0 is None:
            self.t0 = sim
            self.seg_t0 = sim
            self.get_logger().info(f'start sim={sim:.2f}')

        if self.idx >= len(self.segs):
            for _ in range(5):
                self.send(0.0, 0.0, msg.clock)
            if not self.done:
                self.get_logger().info(f'route done at sim={sim:.2f}')
                self.done = True
            return

        vx, wz, dur = self.segs[self.idx]
        if sim - self.seg_t0 >= dur:
            self.idx += 1
            self.seg_t0 = sim
            self.get_logger().info(
                f'segment {self.idx}/{len(self.segs)} done, '
                f'elapsed={sim - self.t0:.1f}/{self.total:.1f} s')
            return

        if self.last_pub is not None and sim - self.last_pub < PERIOD - 1e-9:
            return
        self.last_pub = sim
        self.send(vx, wz, msg.clock)


def main():
    v = float(sys.argv[1]) if len(sys.argv) > 1 else 0.3
    w = float(sys.argv[2]) if len(sys.argv) > 2 else 0.4
    segs = build(v, w)
    print(f'segments={len(segs)} total={sum(s[2] for s in segs):.1f} sim s',
          flush=True)
    rclpy.init()
    node = Route(segs)
    try:
        while rclpy.ok() and not node.done:
            rclpy.spin_once(node, timeout_sec=0.5)
    finally:
        empty = TwistStamped()
        empty.header.frame_id = 'base_link'
        for _ in range(5):
            node.pub.publish(empty)
            rclpy.spin_once(node, timeout_sec=0.05)
        node.destroy_node()
        rclpy.shutdown()


main()
