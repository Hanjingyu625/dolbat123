from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import yaml


def start(context):
    config = Path(LaunchConfiguration('config').perform(context))
    with config.open() as stream:
        params = yaml.safe_load(stream)
    shared = {'timeout_s': params['timeout_s'], 'arm_joints': params['arm_joints']}
    remote = IfCondition(LaunchConfiguration('remote')).evaluate(context)
    if remote and IfCondition(LaunchConfiguration('joy')).evaluate(context):
        raise ValueError('Select only one gamepad source: remote or joy')
    nodes = []
    if remote:
        with Path(LaunchConfiguration('station_config').perform(context)).open() as stream:
            station = yaml.safe_load(stream)
        nodes.append(Node(package='dolbat_bringup', executable='station',
                          parameters=[station], output='screen'))
    return nodes + [
        Node(package='joy', executable='game_controller_node',
             condition=IfCondition(LaunchConfiguration('joy')),
             parameters=[params['controller']], output='screen'),
        Node(package='dolbat_control', executable='ds4',
             remappings=[('joy', 'station/joy')] if remote else [],
             parameters=[shared, params['ds4']], output='screen'),
        Node(package='dolbat_control', executable='tracks',
             parameters=[{'timeout_s': params['timeout_s']}, params['tracks']], output='screen'),
        Node(package='dolbat_hardware', executable='mock_hardware',
             parameters=[shared], output='screen'),
    ]


def generate_launch_description():
    share = Path(get_package_share_directory('dolbat_bringup'))
    return LaunchDescription([
        DeclareLaunchArgument('config', default_value=str(share / 'config/robot.yaml')),
        DeclareLaunchArgument('joy', default_value='false',
                              description='Start the SDL game controller driver'),
        DeclareLaunchArgument('remote', default_value='false',
                              description='Use the browser station and its gamepad'),
        DeclareLaunchArgument('station_config', default_value=str(share / 'config/station.yaml')),
        OpaqueFunction(function=start),
    ])
