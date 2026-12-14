#!/usr/bin/env python3
"""用 Gazebo 真值闭环驱动机器人走固定矩形，替代按时间开环的 route.py。

为什么必须闭环：skid-steer 在 Gazebo 里每次转向的实际幅度都会漂，实测
4 次 90 度转完后物理朝向偏了 50 度、位置偏了 2.8 m。开环时间控制会让
4 组对照实验走的根本不是同一条路，SLAM 的 scan matching 对不上，地图
直接撕裂成多层墙。

这里订阅 /scout/gt_pose（bridge.yaml 里把 gz 的 /world/default/pose/info
桥接成 tf2_msgs/TFMessage 的真值），做 go-to-goal 闭环，把每个航点的
位置误差压到 6 cm 以内，从而保证 5 组实验轨迹完全一致。

路线（起点 (1.5,1.0) 朝东，全程避开 world 内所有障碍）：
  (1.5,1.0) --东2.5--> (4.0,1.0) --北2.3--> (4.0,3.3)
            --西2.5--> (1.5,3.3) --南2.3--> (1.5,1.0)
最后一次左转把朝向从南扳回东，所以 4 次左转后位置和朝向同时回到
起点，scan 能与起始帧对上 —— do_loop_closing 能产生可见差异的前提。
最后还会原地微调到 FINAL_YAW，把残余朝向误差压到 2 度以内。

用法: route_ctl.py [vmax] [wmax]     默认 0.30 m/s, 0.45 rad/s
       ROUTE_LAPS=4 route_ctl.py      改圈数（默认 8）
退出码: 0 正常闭环；2 收不到真值；3 有航点/对齐超时
"""
import math
import os
import sys
import time

import rclpy
from geometry_msgs.msg import TwistStamped
from rclpy.node import Node
from tf2_msgs.msg import TFMessage

OUT = '/scout/diff_drive_controller/cmd_vel'
GT = '/scout/gt_pose'
MODEL = 'scout'

WAYPOINTS = [(4.0, 1.0), (4.0, 3.3), (1.5, 3.3), (1.5, 1.0)]

# 圈数。单圈 9.6 m 时 odom 只漂 13 cm / 4.4 度，slam_toolbox 即使不做
# 重访校正也能把图建干净，参数差异看不出来。跑多圈把漂移累计到
# 50 cm / 18 度这个量级，do_loop_closing 与非的差别才会真正显现。
# 实测：4 圈漂 19.6 度（不够），8 圈漂 39.9 度（超出 ±20 度粗搜索窗口）。
LAPS = int(os.environ.get('ROUTE_LAPS', '8'))
ROUTE = WAYPOINTS * LAPS

FINAL_YAW = 0.0      # 起点朝向（东），回到起点后对齐到它
FINAL_TOL = 0.035    # 2 deg，loop closure 的 scan 才能对上

POS_TOL = 0.06       # 到点判据 (m)
VMAX = 0.30
WMAX = 0.45
K_RHO = 1.4
K_ALPHA = 1.6
ALIGN_THRESH = 0.35  # 偏差大于该角度先原地转，避免边走边转的甩尾
PERIOD = 0.05
WP_TIMEOUT = 60.0    # 单航点 wall-clock 超时，防卡死
GT_WAIT = 15.0       # 等真值的上限


def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                      1.0 - 2.0 * (q.y ** 2 + q.z ** 2))


def norm(a):
    while a > math.pi:
        a -= 2.0 * math.pi
    while a < -math.pi:
        a += 2.0 * math.pi
    return a


def clamp(v, lim):
    return max(-lim, min(lim, v))


class RouteCtl(Node):
    def __init__(self, vmax, wmax):
        super().__init__('route_ctl')
        self.vmax = vmax
        self.wmax = wmax
        self.pose = None
        self.idx = 0
        self.t_wp = time.monotonic()
        self.t_start = time.monotonic()
        self.timeout_hit = False
        self.done = False

        self.create_subscription(TFMessage, GT, self.on_tf, 10)
        self.pub = self.create_publisher(TwistStamped, OUT, 10)
        self.create_timer(PERIOD, self.step)
        self.get_logger().info(
            f'航点 {len(ROUTE)} 个（{LAPS} 圈 × {len(WAYPOINTS)}），'
            f'vmax={vmax:.2f} wmax={wmax:.2f}，等真值 {GT}')

    def on_tf(self, msg):
        # ros_gz_bridge 的 Pose_V -> TFMessage 转换会丢掉 pose 的 name（frame_id
        # 和 child_frame_id 都是空串，因为 gz 的 pose/info 里没有 child_frame_id
        # 这个 header.data 项）。好在 world 里 11 个障碍全是 static，
        # dynamic_pose/info 里只有 scout 这一个 model，其后面紧跟的是它自己的
        # link（base_footprint / 4 个轮子，都是相对 model 的局部坐标）。
        # 所以 transforms[0] 就是 scout 在 world 里的位姿。
        if not msg.transforms:
            return
        tr = msg.transforms[0]
        t = tr.transform.translation
        if abs(t.z) > 1.0:      # 防御：不是 model 级别的高度就丢掉
            return
        self.pose = (t.x, t.y, yaw_of(tr.transform.rotation))

    def send(self, vx, wz):
        m = TwistStamped()
        m.header.stamp = self.get_clock().now().to_msg()
        m.twist.linear.x = float(vx)
        m.twist.angular.z = float(wz)
        self.pub.publish(m)

    def step(self):
        if self.done:
            self.send(0.0, 0.0)
            return
        now = time.monotonic()
        if self.pose is None:
            self.send(0.0, 0.0)
            if now - self.t_start > GT_WAIT:
                self.get_logger().error(f'{GT_WAIT:.0f}s 内没收到真值，退出')
                self.finish(2)
            return
        if now - self.t_wp > WP_TIMEOUT:
            where = f'航点 {self.idx}' if self.idx < len(ROUTE) else '最终对齐'
            self.get_logger().warn(f'{where} 超过 {WP_TIMEOUT:.0f}s，放弃')
            self.finish(3)
            return

        x, y, yaw = self.pose
        if self.idx >= len(ROUTE):
            self.align_final(x, y, yaw, now)
            return

        gx, gy = ROUTE[self.idx]
        dx, dy = gx - x, gy - y
        rho = math.hypot(dx, dy)
        if rho < POS_TOL:
            self.get_logger().info(
                f'到达航点 {self.idx}: ({gx:.2f},{gy:.2f}) 误差 {rho * 100:.1f} cm  '
                f'用时 {now - self.t_wp:.1f}s')
            self.advance(now)
            return

        alpha = norm(math.atan2(dy, dx) - yaw)
        if abs(alpha) > ALIGN_THRESH:
            self.send(0.0, clamp(1.8 * alpha, self.wmax))
        else:
            self.send(min(self.vmax, K_RHO * rho), clamp(K_ALPHA * alpha, self.wmax))

    def align_final(self, x, y, yaw, now):
        d = norm(FINAL_YAW - yaw)
        if abs(d) < FINAL_TOL:
            self.get_logger().info(
                f'闭环结束：真值 ({x:.3f},{y:.3f}) yaw={math.degrees(yaw):.1f}deg  '
                f'总用时 {now - self.t_start:.1f}s')
            self.finish(0)
            return
        self.send(0.0, clamp(1.8 * d, self.wmax))

    def advance(self, now):
        self.idx += 1
        self.t_wp = now
        if self.idx >= len(ROUTE):
            self.get_logger().info(
                f'{len(ROUTE)} 个航点（{LAPS} 圈）全部到达，对齐最终朝向 '
                f'{math.degrees(FINAL_YAW):.0f}deg')
        elif self.idx % len(WAYPOINTS) == 0:
            self.get_logger().info(f'第 {self.idx // len(WAYPOINTS)} 圈完成')

    def finish(self, code):
        self.done = True
        self.send(0.0, 0.0)
        raise SystemExit(code)


def main():
    rclpy.init()
    vmax = float(sys.argv[1]) if len(sys.argv) > 1 else VMAX
    wmax = float(sys.argv[2]) if len(sys.argv) > 2 else WMAX
    node = RouteCtl(vmax, wmax)
    code = 0
    try:
        rclpy.spin(node)
    except SystemExit as e:
        code = int(e.code or 0)
    except KeyboardInterrupt:
        pass
    finally:
        node.send(0.0, 0.0)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    sys.exit(code)


if __name__ == '__main__':
    main()
