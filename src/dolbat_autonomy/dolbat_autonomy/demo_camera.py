"""Publish a moving white stripe on a dedicated test topic, never on a camera topic."""
from math import sin
from time import monotonic

from cv_bridge import CvBridge
import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Image


def main():
    rclpy.init()
    node = Node('demo_camera')
    publisher = node.create_publisher(Image, 'auto/demo/image', 1)
    bridge = CvBridge()
    start = monotonic()

    def publish():
        image = np.zeros((90, 160, 3), np.uint8)
        x = 80 + round(48 * sin(monotonic() - start))
        image[:, x - 4:x + 4] = 255
        msg = bridge.cv2_to_imgmsg(image, 'bgr8')
        msg.header.stamp = node.get_clock().now().to_msg()
        publisher.publish(msg)

    node.create_timer(1 / 15, publish)
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
