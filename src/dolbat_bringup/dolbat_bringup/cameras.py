"""Build separate camera namespaces without relying on USB enumeration order."""
from pathlib import Path


def camera_configs(config):
    devices = set()
    nodes = []
    for name in ('d455', 'd435i', 'left', 'right'):
        settings = config[name]
        depth = name in ('d455', 'd435i')
        identifier = settings['serial' if depth else 'device']
        if identifier == '':
            continue
        if not isinstance(identifier, str) or not identifier.strip():
            raise ValueError(f'{name}: use a quoted device identifier')
        if depth:
            if not identifier.isascii() or not identifier.isdigit():
                raise ValueError(f'{name}: expected a numeric serial string')
            key = identifier
            params = {
                'serial_no': '_' + identifier,
                'camera_name': name,
                'enable_color': True,
                'enable_depth': True,
                'enable_gyro': settings['imu'],
                'enable_accel': settings['imu'],
            }
            node = dict(package='realsense2_camera', executable='realsense2_camera_node',
                        namespace='cameras', name=name)
        else:
            if not identifier.startswith('/dev/'):
                raise ValueError(f'{name}: expected a /dev/ path')
            key = str(Path(identifier).resolve())
            params = {
                'video_device': identifier,
                'camera_name': name,
                'frame_id': name + '_optical_frame',
                'framerate': float(settings['fps']),
                'image_width': int(settings['width']),
                'image_height': int(settings['height']),
                'pixel_format': settings['pixel_format'],
                'io_method': 'mmap',
            }
            node = dict(package='usb_cam', executable='usb_cam_node_exe',
                        namespace='cameras/' + name, name='usb_cam')
        if key in devices:
            raise ValueError(f'{name}: duplicate camera identifier')
        devices.add(key)
        nodes.append(dict(**node, parameters=[params], output='screen'))
    return nodes
