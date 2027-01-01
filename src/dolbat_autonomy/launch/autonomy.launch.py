"""Start the mission manager without changing the controller's driving mode."""
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    share = Path(get_package_share_directory('dolbat_autonomy'))
    return LaunchDescription([
        DeclareLaunchArgument('mission', default_value='idle'),
        DeclareLaunchArgument('autonomy_config', default_value=str(share / 'config/autonomy.yaml')),
        Node(package='dolbat_autonomy', executable='mission_manager', output='screen',
             parameters=[LaunchConfiguration('autonomy_config'),
                         {'mission': ParameterValue(LaunchConfiguration('mission'),
                                                    value_type=str)}]),
    ])
