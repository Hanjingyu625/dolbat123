"""Run one mission in auto mode. Only the existing controller owns /cmd_vel."""
from math import isfinite
from time import monotonic

from geometry_msgs.msg import TwistStamped
from rcl_interfaces.msg import ParameterDescriptor, SetParametersResult
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String

from .missions import MISSIONS
from .navigation.velocity import Velocity
from .perception.cameras import Cameras
from .perception.frames import check_frames


class MissionManager(Node):
    def __init__(self):
        super().__init__('mission_manager')

        def fixed(key, default):
            value = self.declare_parameter(
                key, default, ParameterDescriptor(read_only=True)).value
            if isinstance(value, float) and not (isfinite(value) and value > 0):
                raise ValueError(f'{key} must be positive and finite')
            return value

        self.mode_timeout = fixed('mode_timeout_s', 0.6)
        self.frame_timeout = fixed('frame_timeout_s', 0.25)
        self.skew = fixed('max_skew_s', 0.10)
        self.linear = fixed('max_linear_mps', 0.20)
        self.angular = fixed('max_angular_rps', 0.60)
        self.selected = self.declare_parameter('mission', 'idle').value
        if self.selected not in MISSIONS:
            raise ValueError(f'Unknown mission {self.selected}. Choose from {list(MISSIONS)}')
        keys = ('d455', 'd455_depth', 'd435i', 'd435i_depth', 'left', 'right')
        topics = {key: fixed('topics.' + key, '') for key in keys}
        topics['demo'] = 'auto/demo/image'
        self.cameras = Cameras(self, topics)
        self.mode = 'offline'
        self.last_mode = -float('inf')
        self.mission = None
        self.last_status = None
        self.command = self.create_publisher(TwistStamped, 'auto/cmd_vel', 1)
        self.status = self.create_publisher(String, 'auto/status', 1)
        self.create_subscription(String, 'control/mode', self.on_mode, 1)
        self.add_on_set_parameters_callback(self.validate)
        self.create_timer(1.0 / fixed('rate_hz', 20.0), self.tick)

    def validate(self, params):
        for param in params:
            if param.name != 'mission':
                continue
            if param.value not in MISSIONS:
                return SetParametersResult(successful=False, reason=f'Choose from {list(MISSIONS)}')
            if self.mode != 'manual' or monotonic() - self.last_mode >= self.mode_timeout:
                return SetParametersResult(successful=False, reason='Switch to manual first')
        return SetParametersResult(successful=True)

    def on_mode(self, msg):
        if msg.data != self.mode or monotonic() - self.last_mode >= self.mode_timeout:
            self.mission = None
            self.cameras.reset(())
        self.mode = msg.data
        self.last_mode = monotonic()

    def report(self, state):
        status = f'{self.selected}:{state}'
        if self.last_status != status:
            self.get_logger().info(status)
            self.last_status = status
        self.status.publish(String(data=status))

    def evaluate(self):
        if self.selected == 'idle':
            return 'idle', Velocity()
        inputs = MISSIONS[self.selected].inputs
        if inputs != self.cameras.required:
            for key in inputs:
                if not self.cameras.topics.get(key):
                    return f'missing_topic:{key}', Velocity()
            self.cameras.reset(inputs)
        error = self.frame_error(inputs)
        if error:
            self.mission = None
            return error, Velocity()
        if self.mission is None:
            self.mission = MISSIONS[self.selected]()
        motion = self.mission.step(self.cameras.frames)
        # Discard results of slow perception if the inputs expired during computation.
        error = self.frame_error(inputs)
        if error:
            self.mission = None
            return error, Velocity()
        if motion is None:
            return 'unimplemented', Velocity()
        return 'running', motion.limited(self.linear, self.angular)

    def frame_error(self, inputs):
        return check_frames(inputs, self.cameras.frames, self.get_clock().now().nanoseconds,
                            self.frame_timeout, self.skew)

    def tick(self):
        self.selected = self.get_parameter('mission').value
        if monotonic() - self.last_mode >= self.mode_timeout:
            if self.mode != 'offline':
                self.mode = 'offline'
                self.mission = None
                self.cameras.reset(())
            self.report('offline')
            return
        if self.mode != 'auto':
            self.report('manual')
            return
        started = self.get_clock().now()
        try:
            state, motion = self.evaluate()
        except Exception as exc:
            # A mission under development must not leave its last velocity active.
            self.get_logger().error(f'{self.selected}: {exc!r}', throttle_duration_sec=2)
            self.mission = None
            state, motion = 'error', Velocity()
        msg = TwistStamped()
        # Retain computation start time so the controller can drop late results.
        msg.header.stamp = started.to_msg()
        msg.header.frame_id = 'base_link'
        msg.twist.linear.x = motion.linear_mps
        msg.twist.angular.z = motion.angular_rps
        self.command.publish(msg)
        self.report(state)


def main():
    rclpy.init()
    node = MissionManager()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
