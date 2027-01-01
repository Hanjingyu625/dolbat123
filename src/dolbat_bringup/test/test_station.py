"""Exercise JPEG delivery, browser controls and expiry without physical cameras."""
from http.client import HTTPConnection
import json
import os
from time import monotonic, sleep

import rclpy
from sensor_msgs.msg import Image, Joy

from dolbat_bringup.station import Station


def test_station(monkeypatch):
    monkeypatch.setenv('ROS_DOMAIN_ID', str(10 + os.getpid() % 35))
    monkeypatch.setenv('ROS_AUTOMATIC_DISCOVERY_RANGE', 'LOCALHOST')
    rclpy.init(args=['--ros-args', '-p', 'port:=0', '-p', 'd455:=/sample'])
    station = Station()
    port = station.server.server_port
    conn = HTTPConnection('127.0.0.1', port, timeout=2)
    try:
        image = station.create_publisher(Image, 'sample', 1)
        received = []
        station.create_subscription(Joy, 'station/joy', received.append, 1)
        msg = Image(width=24, height=12, step=72, encoding='rgb8', data=bytes(864))
        end = monotonic() + 5
        while not station.feeds.get('d455') and monotonic() < end:
            msg.header.stamp = station.get_clock().now().to_msg()
            image.publish(msg)
            rclpy.spin_once(station, timeout_sec=0.02)
        conn.request('GET', '/frame/d455')
        frame = conn.getresponse()
        assert frame.status == 200 and frame.read().startswith(b'\xff\xd8')
        data = dict(frame=frame.getheader('X-Frame'), buttons=[False] * 16,
                    axes=[0, -1, 0, 0])
        data['buttons'][4] = True
        headers = {'Content-Type': 'application/json', 'Origin': f'http://127.0.0.1:{port}'}

        def post():
            conn.request('POST', '/joy', json.dumps(data), headers)
            response = conn.getresponse()
            response.read()
            return response.status

        assert post() == 204
        end = monotonic() + 2
        while not received and monotonic() < end:
            rclpy.spin_once(station, timeout_sec=0.02)
        assert received[-1].axes[1] == 1.0 and received[-1].buttons[9] == 1
        sleep(0.55)
        assert post() == 409
        data['buttons'][8] = True
        assert post() == 204
        end = monotonic() + 2
        while len(received) < 2 and monotonic() < end:
            rclpy.spin_once(station, timeout_sec=0.02)
        assert not any(received[-1].axes) and received[-1].buttons[4] == 1
        assert sum(received[-1].buttons) == 1
        headers['Origin'] = 'http://example.invalid'
        assert post() == 403
    finally:
        conn.close()
        station.server.shutdown()
        station.server.server_close()
        station.destroy_node()
        rclpy.try_shutdown()
