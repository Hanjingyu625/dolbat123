"""Launch the installed stack in a separate ROS domain and drive it using synthetic Joy."""
import os
import signal
import subprocess
from time import monotonic, sleep

from dolbat_interfaces.msg import TrackCommand
from geometry_msgs.msg import TwistStamped
import rclpy
from std_srvs.srv import SetBool
from sensor_msgs.msg import JointState, Joy


def test_robot(monkeypatch):
    monkeypatch.setenv('ROS_DOMAIN_ID', str(50 + os.getpid() % 45))
    monkeypatch.setenv('ROS_AUTOMATIC_DISCOVERY_RANGE', 'LOCALHOST')
    proc = subprocess.Popen(['ros2', 'launch', 'dolbat_bringup', 'robot.launch.py'],
                            start_new_session=True)
    rclpy.init()
    node = rclpy.create_node('mock_driver_test')
    try:
        joy = node.create_publisher(Joy, 'joy', 1)
        auto = node.create_publisher(TwistStamped, 'auto/cmd_vel', 1)
        select = node.create_client(SetBool, 'control/set_auto')
        states = {}
        node.create_subscription(TrackCommand, 'mock/tracks',
                                 lambda msg: states.update(base=msg), 1)
        node.create_subscription(JointState, 'mock/joint_states',
                                 lambda msg: states.update(arm=msg), 1)

        def run_for(seconds, button=None, forward=0.0, stale=False, speed=None):
            end = monotonic() + seconds
            while monotonic() < end:
                assert proc.poll() is None
                if speed is not None:
                    twist = TwistStamped()
                    if not stale:
                        twist.header.stamp = node.get_clock().now().to_msg()
                    twist.twist.linear.x = speed
                    auto.publish(twist)
                if button is not None:
                    msg = Joy(axes=[0.0, forward, 0.0], buttons=[0] * 15)
                    if not stale:
                        msg.header.stamp = node.get_clock().now().to_msg()
                    if button:
                        msg.buttons[button] = 1
                    joy.publish(msg)
                rclpy.spin_once(node, timeout_sec=0.01)
                rclpy.spin_once(node, timeout_sec=0.01)
                sleep(0.01)

        end = monotonic() + 12
        while (len(states) != 2 or not joy.get_subscription_count()) and monotonic() < end:
            run_for(0.1)
        assert len(states) == 2 and joy.get_subscription_count()
        run_for(0.3, 0)
        run_for(0.4, 9, 1.0)
        assert states['base'].left_mps == states['base'].right_mps == 0.4
        assert not any(states['arm'].velocity)
        run_for(0.6)
        assert states['base'].left_mps == states['base'].right_mps == 0.0
        run_for(0.3, 9, 1.0)
        assert states['base'].left_mps == 0.0
        run_for(0.3, 0)
        run_for(0.3, 10, 1.0)
        assert states['arm'].position[0] > 0 and states['arm'].velocity[0] == 0.3
        assert states['base'].left_mps == 0.0
        run_for(0.2, 0)
        assert not any(states['arm'].velocity)
        run_for(0.3, 9, 1.0, stale=True)
        assert states['base'].left_mps == 0.0

        # Inactive inputs cannot drive, keep the watchdog alive or move the arm.
        run_for(0.3, 0, speed=0.2)
        assert states['base'].left_mps == 0
        run_for(0.2, 6)
        run_for(0.3, 10, 1.0, speed=0.2)
        assert states['base'].left_mps == 0.2 and not any(states['arm'].velocity)
        run_for(0.5, 9, 1.0)
        assert states['base'].left_mps == 0
        run_for(0.3, speed=0.3, stale=True)
        assert states['base'].left_mps == 0
        run_for(0.3, speed=0.3)
        assert states['base'].left_mps == 0.3
        run_for(0.2, 4, speed=0.3)
        run_for(0.3, 9, 1.0, speed=0.3)
        assert states['base'].left_mps == 0
        run_for(0.2, 0)
        run_for(0.3, 9, -1.0, speed=0.3)
        assert states['base'].left_mps == -0.4
        assert select.wait_for_service(timeout_sec=2)
        result = select.call_async(SetBool.Request(data=True))
        rclpy.spin_until_future_complete(node, result, timeout_sec=2)
        assert result.result().success
        run_for(0.15, 9, 1.0)
        assert states['base'].left_mps == 0
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
        if proc.poll() is None:
            proc.send_signal(signal.SIGINT)
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
                raise
