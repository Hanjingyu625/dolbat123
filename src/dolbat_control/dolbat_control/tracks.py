from time import monotonic

from dolbat_interfaces.msg import TrackCommand
from geometry_msgs.msg import TwistStamped
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time

from .logic import mix, positive


class Tracks(Node):
    def __init__(self):
        super().__init__('tracks')
        self.width = positive(self.declare_parameter('track_separation_m', 0.50).value)
        self.limit = positive(self.declare_parameter('max_track_mps', 0.50).value)
        self.timeout = positive(self.declare_parameter('timeout_s', 0.25).value)
        self.deadline = 0.0
        self.output = self.create_publisher(TrackCommand, 'tracks/command', 1)
        self.create_subscription(TwistStamped, 'cmd_vel', self.receive, 1)
        self.create_timer(0.05, self.watchdog)

    def receive(self, msg):
        age = (self.get_clock().now() - Time.from_msg(msg.header.stamp)).nanoseconds * 1e-9
        if not 0 <= age < self.timeout:
            self.deadline = 0.0
            self.send(0.0, 0.0)
            return
        self.deadline = monotonic() + self.timeout - age
        self.send(*mix(msg.twist.linear.x, msg.twist.angular.z, self.width, self.limit))

    def watchdog(self):
        if monotonic() >= self.deadline:
            self.send(0.0, 0.0)

    def send(self, left, right):
        command = TrackCommand(left_mps=left, right_mps=right)
        command.header.frame_id = 'base_link'
        command.header.stamp = self.get_clock().now().to_msg()
        self.output.publish(command)


def main():
    rclpy.init()
    try:
        rclpy.spin(Tracks())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        rclpy.try_shutdown()
