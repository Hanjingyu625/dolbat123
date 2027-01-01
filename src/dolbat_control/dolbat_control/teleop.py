"""Select one source before the drive and arm nodes. All callbacks run serially."""
from math import isfinite
from time import monotonic

from dolbat_interfaces.msg import ArmJog
from geometry_msgs.msg import TwistStamped
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import Joy
from std_msgs.msg import String
from std_srvs.srv import SetBool

from .logic import Mapping, Pad, positive


class Controller(Node):
    def __init__(self):
        super().__init__('controller')

        def param(key, default):
            return self.declare_parameter(key, default).value

        self.names = param('arm_joints', ['joint_1'])
        mapping = Mapping(**{k: param(k, v) for k, v in vars(Mapping()).items()})
        self.pad = Pad(mapping, len(self.names))
        self.linear = positive(param('linear_mps', 0.4))
        self.angular = positive(param('angular_rps', 1.0))
        self.jog = positive(param('arm_rps', 0.3))
        self.timeout = positive(param('timeout_s', 0.25))
        self.auto = False
        self.last_stamp = self.get_clock().now().nanoseconds
        self.last = -float('inf')
        self.can_select = False
        self.mode = self.create_publisher(String, 'control/mode', 1)
        self.create_service(SetBool, 'control/set_auto', self.set_auto)
        self.create_subscription(TwistStamped, 'auto/cmd_vel', self.autonomous, 1)
        self.create_timer(0.2, self.report)
        self.base = self.create_publisher(TwistStamped, 'cmd_vel', 1)
        self.arm = self.create_publisher(ArmJog, 'arm/jog', 1)
        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.create_subscription(Joy, 'joy', self.receive, qos)
        self.create_timer(0.05, self.watchdog)
        self.get_logger().info('Release L1/R1 with centered sticks to start')

    def report(self):
        self.mode.publish(String(data='auto' if self.auto else 'manual'))

    def select(self, auto):
        if self.auto == auto:
            return
        self.auto = auto
        self.last_stamp = self.get_clock().now().nanoseconds
        self.last = -float('inf')
        self.can_select = False
        self.publish(*self.pad.reset())
        self.report()

    def set_auto(self, request, response):
        self.select(request.data)
        response.success = True
        response.message = 'auto' if self.auto else 'manual'
        return response

    def accept(self, msg):
        stamp = Time.from_msg(msg.header.stamp).nanoseconds
        age = (self.get_clock().now().nanoseconds - stamp) * 1e-9
        if stamp <= self.last_stamp or not 0 <= age < self.timeout:
            return False
        now = monotonic()
        if now - self.last > self.timeout:
            self.pad.reset()
            self.can_select = False
        self.last_stamp = stamp
        self.last = now - age
        return True

    def autonomous(self, msg):
        if not self.auto or not self.accept(msg):
            return
        speed, turn = msg.twist.linear.x, msg.twist.angular.z
        if not (isfinite(speed) and isfinite(turn)):
            self.publish(*self.pad.reset())
            return
        # Clamp to the same limits as the two joystick axes.
        self.publish(max(-1.0, min(1.0, speed / self.linear)),
                     max(-1.0, min(1.0, turn / self.angular)), [0.0] * len(self.names))

    def receive(self, msg):
        # SHARE is allowed to cancel autonomy, never to refresh its watchdog.
        if len(msg.buttons) > 4 and msg.buttons[4]:
            stamp = Time.from_msg(msg.header.stamp).nanoseconds
            age = (self.get_clock().now().nanoseconds - stamp) * 1e-9
            if 0 <= age < self.timeout:
                self.select(False)
                self.can_select = False
                self.publish(*self.pad.reset())
            return
        if self.auto or not self.accept(msg):
            return
        previous = self.pad.selected
        ready = self.pad.mode == 'ready'
        command = self.pad.read(msg.axes, msg.buttons)
        if len(msg.buttons) > 6 and msg.buttons[6]:
            # OPTIONS must be a new press with neutral controls before and during it.
            if self.can_select and ready and self.pad.mode == 'ready':
                self.select(True)
            else:
                self.publish(*self.pad.reset())
            self.can_select = False
            return
        self.can_select = True
        self.publish(*command)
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
        rclpy.spin(Controller())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        rclpy.try_shutdown()
