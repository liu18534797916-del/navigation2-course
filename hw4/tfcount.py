#!/usr/bin/env python3
"""Считает, какие TF публикуются на /scout/tf и с какой частотой."""
import sys
import time
from collections import Counter

import rclpy
from rclpy.node import Node
from tf2_msgs.msg import TFMessage

SEC = float(sys.argv[1]) if len(sys.argv) > 1 else 6.0
cnt = Counter()

rclpy.init()
n = Node('tf_counter')
n.create_subscription(TFMessage, '/scout/tf', lambda m: [cnt.update([(t.header.frame_id, t.child_frame_id)]) for t in m.transforms], 100)
end = time.monotonic() + SEC          # стенное время: sim-время здесь уже большое
while rclpy.ok() and time.monotonic() < end:
    rclpy.spin_once(n, timeout_sec=0.2)
print(f'за {SEC:.0f} c получено пар: {sum(cnt.values())}')
for (p, c), k in cnt.most_common():
    print(f'  {p:16s} -> {c:16s} : {k:5d}  ({k / SEC:5.1f} Гц)')
