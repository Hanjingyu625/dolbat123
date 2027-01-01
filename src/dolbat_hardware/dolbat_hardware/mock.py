"""Hardware-free command sink. No bus, motors, encoder feedback or physics."""
from math import isfinite
from time import monotonic

from dolbat_interfaces.msg import ArmJog, TrackCommand
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import JointState


class MockHardware(Node):
    def __init__(self):
        super().__init__('mock_hardware')
        self.timeout = self.declare_parameter('timeout_s', 0.25).value
        names = self.declare_parameter('arm_joints', ['joint_1']).value
        if len(set(names)) != len(names) or not names or not all(names):
            raise ValueError('arm_joints must be unique and nonempty')
        if not isfinite(self.timeout) or self.timeout <= 0:
            raise ValueError('Invalid timeout_s')
        zeros = [0.0] * len(names)
        self.state = JointState(name=names, position=zeros, velocity=zeros)
        self.base = TrackCommand()
        self.arm_until = self.base_until = 0.0
        self.previous = monotonic()
        self.base_out = self.create_publisher(TrackCommand, 'mock/tracks', 1)
        self.arm_out = self.create_publisher(JointState, 'mock/joint_states', 1)
        self.create_subscription(TrackCommand, 'tracks/command', self.on_tracks, 1)
        self.create_subscription(ArmJog, 'arm/jog', self.on_arm, 1)
        self.create_timer(0.02, self.tick)
        self.get_logger().info('MOCK only. CAN and DYNAMIXEL ports are closed.')

    def expiry(self, header):
        age = (self.get_clock().now() - Time.from_msg(header.stamp)).nanoseconds * 1e-9
        return monotonic() + self.timeout - age if 0 <= age < self.timeout else 0.0

    def on_tracks(self, msg):
        self.base_until = 0.0
        if all(map(isfinite, (msg.left_mps, msg.right_mps))):
            self.base = msg
            self.base_until = self.expiry(msg.header)

    def on_arm(self, msg):
        self.arm_until = 0.0
        valid_joints = msg.names == self.state.name and len(msg.velocities) == len(msg.names)
        if valid_joints and all(map(isfinite, msg.velocities)):
            self.state.velocity = msg.velocities
            self.arm_until = self.expiry(msg.header)

    def tick(self):
        now = monotonic()
        dt = min(now - self.previous, 0.02)
        self.previous = now
        if now >= self.base_until:
            self.base.left_mps = self.base.right_mps = 0.0
        if now >= self.arm_until:
            self.state.velocity = [0.0] * len(self.state.name)
        for i, speed in enumerate(self.state.velocity):
            self.state.position[i] += speed * dt
        self.state.header.stamp = self.base.header.stamp = self.get_clock().now().to_msg()
        self.base_out.publish(self.base)
        self.arm_out.publish(self.state)


def main():
    rclpy.init()
    try:
        rclpy.spin(MockHardware())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        rclpy.try_shutdown()
