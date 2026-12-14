#!/usr/bin/env python3
"""Сравнивает временные метки /clock, /scout/scan и свежего TF.

Печатает для каждой свежей скан-посылки: stamp скана, текущее sim-время,
разницу и результат tf2-запроса odom -> lidar_link ровно на stamp скана.
"""
import time

import rclpy
import tf2_ros
from rclpy.node import Node
from rclpy.qos import QoSProfile, QoSReliabilityPolicy
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import LaserScan


class Probe(Node):
    def __init__(self):
        super().__init__('scan_tf_probe')
        self.set_parameters([rclpy.parameter.Parameter(
            'use_sim_time', rclpy.parameter.Parameter.Type.BOOL, True)])
        self.buf = tf2_ros.Buffer(cache_time=rclpy.duration.Duration(seconds=60))
        self.listener = tf2_ros.TransformListener(self.buf, self)
        self.clock = None
        self.n = 0
        qos = QoSProfile(depth=10, reliability=QoSReliabilityPolicy.BEST_EFFORT)
        self.create_subscription(Clock, '/clock', self.on_clock, 10)
        self.create_subscription(LaserScan, '/scout/scan', self.on_scan, qos)

    def on_clock(self, m):
        self.clock = m.clock

    def on_scan(self, m):
        self.n += 1
        if self.n > 6:
            return
        st = m.header.stamp
        stamp_s = st.sec + st.nanosec * 1e-9
        clk = self.clock
        clk_s = (clk.sec + clk.nanosec * 1e-9) if clk else float('nan')
        print(f'\n--- scan #{self.n} ---')
        print(f'  scan stamp = {stamp_s:.3f}   clock = {clk_s:.3f}   '
              f'clock - scan = {clk_s - stamp_s:+.3f} s')
        # 缓存里最新能查到的时间
        try:
            t_latest = self.buf.lookup_transform(
                'odom', 'lidar_link', rclpy.time.Time(),
                timeout=rclpy.duration.Duration(seconds=0.1))
            print(f'  TF latest available (odom->lidar_link): ok')
        except Exception as e:
            print(f'  TF latest: FAIL {type(e).__name__}: {str(e)[:90]}')
        # 精确查 scan 时间戳那一刻
        for tag, t in (('scan stamp', rclpy.time.Time.from_msg(st)),
                       ('scan +0.25s', rclpy.time.Time.from_msg(st) +
                        rclpy.duration.Duration(seconds=0.25))):
            try:
                tr = self.buf.lookup_transform(
                    'odom', 'lidar_link', t,
                    timeout=rclpy.duration.Duration(seconds=0.15))
                p = tr.transform.translation
                print(f'  TF @ {tag}: OK  xyz=({p.x:+.3f},{p.y:+.3f},{p.z:+.3f})')
            except Exception as e:
                print(f'  TF @ {tag}: FAIL {type(e).__name__}: {str(e)[:90]}')


def main():
    rclpy.init()
    n = Probe()
    end = time.monotonic() + 12
    while rclpy.ok() and time.monotonic() < end:
        rclpy.spin_once(n, timeout_sec=0.1)
    rclpy.shutdown()


if __name__ == '__main__':
    main()
