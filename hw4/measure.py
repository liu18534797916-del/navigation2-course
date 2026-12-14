#!/usr/bin/env python3
"""打印 Gazebo 真值与 ROS odom 的位姿，供驱动精度验证使用。

用法: measure.py <tag>
输出: truth / odom / delta 三行，便于逐段记录误差。
"""
import math
import re
import subprocess
import sys
import time

import rclpy
from nav_msgs.msg import Odometry
from rclpy.node import Node

MODEL = 'scout'
TOPIC = '/scout/odom'
POSE_TOPIC = '/world/default/pose/info'


def _vec(block, key):
    """取 block 里 key { ... } 的 x/y/z/w，缺字段按 protobuf 默认值 0 处理。"""
    m = re.search(key + r'\s*\{([^}]*)\}', block, re.S)
    if not m:
        return {k: 0.0 for k in 'xyzw'}
    body = m.group(1)
    out = {}
    for k in 'xyzw':
        mm = re.search(r'\b' + k + r':\s*(-?[\d.eE+-]+)', body)
        out[k] = float(mm.group(1)) if mm else 0.0
    return out


def gz_truth():
    """从 /world/default/pose/info 取 scouts 的世界位姿。

    gz model -p 只给 position 而且不带旋转，所以走 topic：
    输出是 protobuf 文本，每个模型一个 pose { ... } 块。
    """
    try:
        r = subprocess.run(
            ['gz', 'topic', '-e', '-t', POSE_TOPIC, '-n', '1'],
            capture_output=True, text=True, timeout=20)
    except Exception as e:                                  # noqa: BLE001
        return None, f'gz topic 调用失败: {e}'
    txt = r.stdout or ''
    if not txt.strip():
        return None, f'gz topic 无输出 rc={r.returncode}'
    blocks = re.findall(r'pose\s*\{(.*?)\n\}', txt, re.S)
    for b in blocks:
        if not re.search(r'name:\s*"' + MODEL + r'"', b):
            continue
        p = _vec(b, 'position')
        o = _vec(b, 'orientation')
        yaw = math.atan2(2.0 * (o['w'] * o['z'] + o['x'] * o['y']),
                         1.0 - 2.0 * (o['y'] ** 2 + o['z'] ** 2))
        roll = math.atan2(2.0 * (o['w'] * o['x'] + o['y'] * o['z']),
                          1.0 - 2.0 * (o['x'] ** 2 + o['y'] ** 2))
        pitch = math.asin(max(-1.0, min(1.0,
                          2.0 * (o['w'] * o['y'] - o['z'] * o['x']))))
        return [p['x'], p['y'], p['z'], roll, pitch, yaw], txt
    return None, f'未找到 model {MODEL}，共 {len(blocks)} 个 pose 块'


def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                      1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class Probe(Node):

    def __init__(self):
        super().__init__('pose_probe')
        self.msg = None
        self.create_subscription(Odometry, TOPIC, self.cb, 10)

    def cb(self, m):
        self.msg = m


def main():
    tag = sys.argv[1] if len(sys.argv) > 1 else 'probe'
    t, raw = gz_truth()

    rclpy.init()
    node = Probe()
    deadline = time.time() + 6.0
    while rclpy.ok() and node.msg is None and time.time() < deadline:
        rclpy.spin_once(node, timeout_sec=0.3)
    o = node.msg
    node.destroy_node()
    rclpy.shutdown()

    print(f'=== {tag} ===')
    if t is None:
        print(f'  truth  不可用: {raw}')
    else:
        tx, ty, tz, tr, tp, tyaw = t
        print(f'  truth  x={tx: .4f} y={ty: .4f} z={tz: .3f} '
              f'pitch={math.degrees(tp): .1f} yaw={math.degrees(tyaw): .1f} deg')
    if o is None:
        print('  odom   未收到')
        return
    p = o.pose.pose.position
    oy = math.degrees(yaw_of(o.pose.pose.orientation))
    print(f'  odom   x={p.x: .4f} y={p.y: .4f} yaw={oy: .1f} deg')
    if t is not None:
        print(f'  delta  dx={p.x - t[0]: .4f} dy={p.y - t[1]: .4f} '
              f'dyaw={oy - math.degrees(t[5]): .1f} deg')


main()
