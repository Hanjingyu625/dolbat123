"""Loopback station for a single operator over an SSH local port forward."""
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Lock, Thread
from time import monotonic
from uuid import uuid4

import cv2
from cv_bridge import CvBridge, CvBridgeError
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import Image, Joy
from std_msgs.msg import String


CAMERAS = ('d455', 'd435i', 'left', 'right')
MAX_AGE = 0.5
PAGE = Path(__file__).with_name('station.html').read_bytes()


class Feeds:
    """Keep one JPEG per camera and recent frame IDs for display acknowledgments."""

    def __init__(self):
        self.lock = Lock()
        self.latest = {}
        self.ids = deque(maxlen=128)
        self.mode = ('offline', 0.0)

    def put(self, camera, jpeg, captured):
        token = uuid4().hex
        with self.lock:
            self.latest[camera] = (token, jpeg, captured)
            self.ids.append((token, captured))
        return token

    def get(self, camera):
        with self.lock:
            frame = self.latest.get(camera)
            if frame and monotonic() - frame[2] < MAX_AGE:
                return frame

    def live(self, token):
        with self.lock:
            cutoff = monotonic() - MAX_AGE
            return any(key == token and stamp > cutoff for key, stamp in self.ids)


def gamepad(data):
    """Map W3C standard gamepad buttons and axis signs to the existing SDL layout."""
    axes, buttons = data['axes'], data['buttons']
    if not isinstance(axes, list) or len(axes) != 4:
        raise ValueError('Invalid axes')
    if not all(type(v) in (int, float) and -1 <= v <= 1 for v in axes):
        raise ValueError('Invalid axis')
    if not isinstance(buttons, list) or len(buttons) != 16 or not all(
            type(b) is bool for b in buttons):
        raise ValueError('Invalid buttons')
    mapped = [0] * 15
    for source, target in ((4, 9), (5, 10), (8, 4), (9, 6), (14, 13), (15, 14)):
        mapped[target] = int(buttons[source])
    return Joy(axes=[-float(x) if abs(x) > 0.1 else 0.0 for x in axes], buttons=mapped)


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *args):
        pass

    def reply(self, status, content=b'', mime='text/plain', token=None):
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Content-Length', str(len(content)))
        if token:
            self.send_header('X-Frame', token)
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        feeds = self.server.feeds
        if self.path == '/':
            return self.reply(200, PAGE, 'text/html; charset=utf-8')
        if self.path == '/mode':
            mode, stamp = feeds.mode
            return self.reply(200, (mode if monotonic() - stamp < 1 else 'offline').encode())
        if self.path.startswith('/frame/') and self.path[7:] in CAMERAS:
            frame = feeds.get(self.path[7:])
            if not frame:
                return self.reply(204)
            return self.reply(200, frame[1], 'image/jpeg', frame[0])
        self.reply(404)

    def do_POST(self):
        # Only the station page on the same loopback port may submit input.
        host = self.headers.get('Host', '')
        allowed = (
            self.path == '/joy',
            host == f'127.0.0.1:{self.server.server_port}',
            self.headers.get('Origin') == 'http://' + host,
            self.headers.get('Content-Type') == 'application/json',
        )
        if not all(allowed):
            self.close_connection = True
            return self.reply(403)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 2048:
                raise ValueError('Invalid length')
            data = json.loads(self.rfile.read(size))
            msg = gamepad(data)
            if msg.buttons[4]:
                # Keep manual takeover available even if all cameras fail.
                msg = Joy(axes=[0.0] * 4, buttons=[0] * 15)
                msg.buttons[4] = 1
            elif not self.server.feeds.live(data['frame']):
                return self.reply(409)
        except (ValueError, TypeError, KeyError):
            self.close_connection = True
            return self.reply(400)
        self.server.on_joy(msg)
        self.reply(204)


def serve(feeds, on_joy, port):
    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    server.feeds = feeds
    server.on_joy = on_joy
    Thread(target=server.serve_forever, daemon=True).start()
    return server


class Station(Node):
    def __init__(self):
        super().__init__('station')
        self.feeds = Feeds()
        self.bridge = CvBridge()
        self.width = self.declare_parameter('max_width', 800).value
        self.quality = self.declare_parameter('jpeg_quality', 75).value
        fps = self.declare_parameter('fps', 15).value
        if not (1 <= fps <= 60 and 1 <= self.quality <= 100 and self.width > 0):
            raise ValueError('Check station fps, jpeg_quality and max_width')
        self.period = 1 / fps
        self.last = dict.fromkeys(CAMERAS, 0.0)
        self.topics = {name: self.declare_parameter(name, '').value for name in CAMERAS}
        self.inputs = {}
        self.create_timer(0.5, self.match_cameras)
        self.create_subscription(String, 'control/mode', self.on_mode, 1)
        self.joy = self.create_publisher(Joy, 'station/joy', 1)
        port = self.declare_parameter('port', 8080).value
        self.server = serve(self.feeds, self.on_joy, port)
        self.get_logger().info(f'Station listening at http://127.0.0.1:{self.server.server_port}')

    def match_cameras(self):
        # Large raw frames may be fragmented. Use retransmission when the driver offers it.
        for name, topic in self.topics.items():
            if not topic:
                continue
            publishers = self.get_publishers_info_by_topic(topic)
            if not publishers:
                continue
            policy = ReliabilityPolicy.RELIABLE
            if any(p.qos_profile.reliability == ReliabilityPolicy.BEST_EFFORT for p in publishers):
                policy = ReliabilityPolicy.BEST_EFFORT
            if name in self.inputs:
                current, sub = self.inputs[name]
                if current == policy:
                    continue
                self.destroy_subscription(sub)
            qos = QoSProfile(depth=1, reliability=policy)
            sub = self.create_subscription(Image, topic, lambda m, n=name: self.encode(n, m), qos)
            self.inputs[name] = (policy, sub)

    def on_mode(self, msg):
        self.feeds.mode = (msg.data, monotonic())

    def on_joy(self, msg):
        msg.header.stamp = self.get_clock().now().to_msg()
        self.joy.publish(msg)

    def encode(self, name, msg):
        now = monotonic()
        if now - self.last[name] < self.period:
            return
        age = (self.get_clock().now() - Time.from_msg(msg.header.stamp)).nanoseconds * 1e-9
        if not 0 <= age < MAX_AGE:
            return
        self.last[name] = now
        try:
            frame = self.bridge.imgmsg_to_cv2(msg, 'bgr8')
            if msg.width > self.width:
                height = max(1, round(msg.height * self.width / msg.width))
                frame = cv2.resize(frame, (self.width, height), interpolation=cv2.INTER_AREA)
            ok, data = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
            if ok:
                self.feeds.put(name, data.tobytes(), now - age)
        except (CvBridgeError, cv2.error, ValueError) as exc:
            self.get_logger().warning(f'{name}: {exc}', throttle_duration_sec=5)


def main():
    rclpy.init()
    node = Station()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.server.shutdown()
        node.server.server_close()
        node.destroy_node()
        rclpy.try_shutdown()
