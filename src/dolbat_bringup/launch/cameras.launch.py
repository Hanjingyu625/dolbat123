from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, LogInfo, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import yaml

from dolbat_bringup.cameras import camera_configs


def start(context):
    path = Path(LaunchConfiguration('config').perform(context))
    with path.open() as stream:
        configs = camera_configs(yaml.safe_load(stream))
    if not configs:
        return [LogInfo(msg='No cameras selected. Set serial/device in local/cameras.yaml.')]
    return [Node(**config) for config in configs]


def generate_launch_description():
    share = Path(get_package_share_directory('dolbat_bringup'))
    return LaunchDescription([
        DeclareLaunchArgument('config', default_value=str(share / 'config/cameras.yaml')),
        OpaqueFunction(function=start),
    ])
