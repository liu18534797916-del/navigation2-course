#!/usr/bin/env python3
"""Считывает /scout/map и /scout/global_costmap/costmap, печатает
распределение значений и стоимость в ключевых точках.

Нужен, чтобы понять, почему SmacPlanner2D возвращает "no valid path found":
какие клетки помечены unknown (255 / -1) и что стоит в старте и цели.
"""
import sys

import numpy as np
import rclpy
from nav_msgs.msg import OccupancyGrid
from rclpy.node import Node
from rclpy.qos import (QoSDurabilityPolicy, QoSProfile,
                       QoSReliabilityPolicy)

POINTS = [('robot', (0.0, 0.0)), ('goal', (1.5, 1.5)),
          ('robot+0.3x', (0.3, 0.0)), ('goal+0.3x', (1.8, 1.5))]


class Probe(Node):
    def __init__(self):
        super().__init__('costmap_probe')
        qos = QoSProfile(
            depth=1,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
            reliability=QoSReliabilityPolicy.RELIABLE)
        self.got = set()
        self.create_subscription(OccupancyGrid, '/scout/map', self.on_map, qos)
        self.create_subscription(OccupancyGrid, '/scout/global_costmap/costmap',
                                 self.on_cost, qos)

    def dump(self, tag, m):
        w, h = m.info.width, m.info.height
        res = m.info.resolution
        ox = m.info.origin.position.x
        oy = m.info.origin.position.y
        d = np.array(m.data, dtype=np.int16).reshape(h, w)
        print(f'\n=== {tag} ===')
        print(f'size {w}x{h}  res={res:.3f}  origin=({ox:.3f},{oy:.3f})')
        print(f'world x: {ox:.2f}..{ox + w * res:.2f}   '
              f'y: {oy:.2f}..{oy + h * res:.2f}')
        vals, cnts = np.unique(d, return_counts=True)
        for v, c in zip(vals, cnts):
            print(f'  value {v:4d} : {c:8d} ({100.0 * c / d.size:5.1f} %)')

        def at(x, y):
            cx = int((x - ox) / res)
            cy = int((y - oy) / res)
            if 0 <= cx < w and 0 <= cy < h:
                return int(d[cy, cx]), (cx, cy)
            return 'OUT', (cx, cy)

        for name, (x, y) in POINTS:
            v, idx = at(x, y)
            print(f'  {name:12s} ({x:+.2f},{y:+.2f}) -> value={v} cell={idx}')

    def on_map(self, m):
        if 'map' in self.got:
            return
        self.got.add('map')
        self.dump('/scout/map', m)
        self.done()

    def on_cost(self, m):
        if 'cost' in self.got:
            return
        self.got.add('cost')
        self.dump('/scout/global_costmap/costmap', m)
        self.done()

    def done(self):
        if len(self.got) == 2:
            rclpy.shutdown()


def main():
    rclpy.init()
    n = Probe()
    try:
        while rclpy.ok():
            rclpy.spin_once(n, timeout_sec=0.3)
    except (KeyboardInterrupt, Exception):
        pass


if __name__ == '__main__':
    main()
