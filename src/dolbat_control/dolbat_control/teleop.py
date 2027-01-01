from time import monotonic

from dolbat_interfaces.msg import ArmJog
from geometry_msgs.msg import TwistStamped
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import Joy

from .logic import Mapping, Pad, positive


class DS4(Node):
    def __init__(self):
        super().__init__('ds4')

        def param(key, default):
            return self.declare_parameter(key, default).value

        self.names = param('arm_joints', ['joint_1'])
        mapping = Mapping(**{k: param(k, v) for k, v in vars(Mapping()).items()})
        self.pad = Pad(mapping, len(self.names))
        self.linear = positive(param('linear_mps', 0.4))
        self.angular = positive(param('angular_rps', 1.0))
        self.jog = positive(param('arm_rps', 0.3))
        self.timeout = positive(param('timeout_s', 0.25))
        self.last = -float('inf')
        self.base = self.create_publisher(TwistStamped, 'cmd_vel', 1)
        self.arm = self.create_publisher(ArmJog, 'arm/jog', 1)
        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.create_subscription(Joy, 'joy', self.receive, qos)
        self.create_timer(0.05, self.watchdog)
        self.get_logger().info('Release L1/R1 with centered sticks to start')

    def receive(self, msg):
        now = monotonic()
        age = (self.get_clock().now() - Time.from_msg(msg.header.stamp)).nanoseconds * 1e-9
        if not 0 <= age < self.timeout:
            self.publish(*self.pad.reset())
            return
        if now - self.last > self.timeout:
            self.pad.reset()
        self.last = now - age
        previous = self.pad.selected
        self.publish(*self.pad.read(msg.axes, msg.buttons))
        if previous != self.pad.selected:
            self.get_logger().info(f'Selected {self.names[self.pad.selected]}')

    def watchdog(self):
        if monotonic() - self.last > self.timeout:
            self.publish(*self.pad.reset())

    def publish(self, speed, turn, jog):
        twist = TwistStamped()
        twist.header.stamp = self.get_clock().now().to_msg()
        twist.header.frame_id = 'base_link'
        twist.twist.linear.x = speed * self.linear
        twist.twist.angular.z = turn * self.angular
        self.base.publish(twist)
        self.arm.publish(ArmJog(header=twist.header, names=self.names,
                                velocities=[v * self.jog for v in jog]))


def main():
    rclpy.init()
    try:
        rclpy.spin(DS4())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        rclpy.try_shutdown()
