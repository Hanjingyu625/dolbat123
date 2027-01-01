from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch_ros.actions import Node
import pytest
import yaml

from dolbat_bringup.cameras import camera_configs


def test_cameras():
    share = Path(get_package_share_directory('dolbat_bringup'))
    config = yaml.safe_load((share / 'config/cameras.yaml').read_text())
    assert not camera_configs(config)
    config['d455']['serial'] = '00123'
    config['d435i']['serial'] = '00456'
    config['left']['device'] = '/dev/video123'
    config['right']['device'] = '/dev/video124'
    items = camera_configs(config)
    assert len({(item['namespace'], item['name']) for item in items}) == 4
    assert items[0]['parameters'][0]['serial_no'] == '_00123'
    for item in items:
        Node(**item)
    config['right']['device'] = '/dev/video123'
    with pytest.raises(ValueError):
        camera_configs(config)
    config['d435i']['serial'] = 123
    with pytest.raises(ValueError):
        camera_configs(config)
