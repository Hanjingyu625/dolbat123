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
    return [
        Node(package='joy', executable='game_controller_node',
             condition=IfCondition(LaunchConfiguration('joy')),
             parameters=[params['controller']], output='screen'),
        Node(package='dolbat_control', executable='ds4',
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
        OpaqueFunction(function=start),
    ])
