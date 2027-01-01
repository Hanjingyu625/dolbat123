"""Subscribe only to images requested by the current mission."""
from functools import partial

from cv_bridge import CvBridge, CvBridgeError
from rclpy.qos import QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import Image

from .frames import Frame, depth_metres


class Cameras:
    def __init__(self, node, topics):
        self.node = node
        self.topics = topics
        self.bridge = CvBridge()
        self.frames = {}
        self.subscriptions = {}
        self.required = ()
        self.after_ns = 0
        node.create_timer(0.5, self.match)

    def reset(self, required):
        self.required = required
        self.frames.clear()
        self.after_ns = self.node.get_clock().now().nanoseconds
        for key in list(self.subscriptions):
            if key not in required:
                self.node.destroy_subscription(self.subscriptions.pop(key)[1])
        self.match()

    def match(self):
        for key in self.required:
            topic = self.topics[key]
            publishers = self.node.get_publishers_info_by_topic(topic)
            if not publishers:
                continue
            # Allow retransmission for large raw images when offered by the driver.
            policy = ReliabilityPolicy.RELIABLE
            if any(p.qos_profile.reliability == ReliabilityPolicy.BEST_EFFORT for p in publishers):
                policy = ReliabilityPolicy.BEST_EFFORT
            if key in self.subscriptions:
                previous, sub = self.subscriptions[key]
                if previous == policy:
                    continue
                self.node.destroy_subscription(sub)
                self.frames.pop(key, None)
            qos = QoSProfile(depth=1, reliability=policy)
            sub = self.node.create_subscription(Image, topic, partial(self.receive, key), qos)
            self.subscriptions[key] = (policy, sub)

    def receive(self, key, msg):
        stamp = Time.from_msg(msg.header.stamp).nanoseconds
        now = self.node.get_clock().now().nanoseconds
        if key not in self.required or not self.after_ns < stamp <= now:
            return
        if key in self.frames and stamp <= self.frames[key].stamp_ns:
            return
        try:
            if key.endswith('_depth'):
                pixels = depth_metres(self.bridge.imgmsg_to_cv2(msg), msg.encoding)
            else:
                pixels = self.bridge.imgmsg_to_cv2(msg, 'bgr8')
            pixels.setflags(write=False)
            self.frames[key] = Frame(stamp, pixels)
        except (CvBridgeError, ValueError, TypeError) as exc:
            self.frames.pop(key, None)
            self.node.get_logger().warning(f'{key}: {exc}', throttle_duration_sec=3)
