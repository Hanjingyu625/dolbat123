"""Exercise the installed manager, simulated camera, mode selector and mock tracks."""
import os
import signal
import subprocess
from time import monotonic

from dolbat_interfaces.msg import TrackCommand
from rcl_interfaces.srv import SetParameters
import rclpy
from rclpy.parameter import Parameter
from std_msgs.msg import String
from std_srvs.srv import SetBool


def stop(process):
    if process.poll() is not None:
        return
    process.send_signal(signal.SIGINT)
    try:
        process.wait(timeout=6)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        raise


def test_autonomy(monkeypatch):
    monkeypatch.setenv('ROS_DOMAIN_ID', str(50 + os.getpid() % 45))
    monkeypatch.setenv('ROS_AUTOMATIC_DISCOVERY_RANGE', 'LOCALHOST')
    processes = []
    rclpy.init()
    node = rclpy.create_node('autonomy_test')
    state = {'status': None, 'tracks': None}

    def wait_for(condition, timeout=6):
        deadline = monotonic() + timeout
        while monotonic() < deadline:
            if condition():
                return
            assert all(proc.poll() is None for proc in processes)
            rclpy.spin_once(node, timeout_sec=0.05)
        raise AssertionError(f'Timed out, last state {state}')

    def mode(auto):
        future = selector.call_async(SetBool.Request(data=auto))
        wait_for(future.done)
        assert future.result().success

    def choose(name):
        param = Parameter('mission', value=name).to_parameter_msg()
        future = settings.call_async(SetParameters.Request(parameters=[param]))
        wait_for(future.done)
        return future.result().results[0].successful

    try:
        processes.append(subprocess.Popen(
            ['ros2', 'launch', 'dolbat_bringup', 'robot.launch.py', 'autonomy:=true'],
            start_new_session=True))
        node.create_subscription(String, 'auto/status', lambda m: state.update(status=m.data), 1)
        node.create_subscription(TrackCommand, 'mock/tracks',
                                 lambda m: state.update(tracks=(m.left_mps, m.right_mps)), 1)
        selector = node.create_client(SetBool, 'control/set_auto')
        settings = node.create_client(SetParameters, 'mission_manager/set_parameters')
        wait_for(lambda: state['status'] == 'idle:manual', timeout=12)
        assert selector.wait_for_service(timeout_sec=3)
        assert settings.wait_for_service(timeout_sec=3)
        assert not choose('unknown')
        mode(True)
        wait_for(lambda: state == {'status': 'idle:idle', 'tracks': (0.0, 0.0)})
        assert not choose('demo')
        mode(False)
        wait_for(lambda: state['status'] == 'idle:manual')
        assert choose('demo')
        wait_for(lambda: state['status'] == 'demo:manual')
        mode(True)
        wait_for(lambda: state['status'] == 'demo:waiting:demo')
        processes.append(subprocess.Popen(
            ['ros2', 'run', 'dolbat_autonomy', 'demo_camera'], start_new_session=True))

        def steering():
            left, right = state['tracks']
            turning = min(left, right) > 0 and abs(left - right) > 0.01
            return state['status'] == 'demo:running' and turning

        wait_for(steering)
        camera = processes[-1]
        os.killpg(camera.pid, signal.SIGINT)
        camera.wait(timeout=5)
        processes.pop()
        wait_for(lambda: state == {'status': 'demo:stale:demo', 'tracks': (0.0, 0.0)})
        mode(False)
        wait_for(lambda: state['status'] == 'demo:manual')
        assert choose('spring')
        mode(True)
        wait_for(lambda: state == {'status': 'spring:waiting:d455', 'tracks': (0.0, 0.0)})
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
        for process in reversed(processes):
            stop(process)
