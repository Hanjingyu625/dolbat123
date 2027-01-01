import socket
import struct

from dolbat_hardware.can_monitor import describe


def test_classical_can():
    assert describe(struct.pack('=IB3x8s', 0x123, 2, b'\x01\xfe')) == '123 [2] 01 FE'
    extended = socket.CAN_EFF_FLAG | 0x1ABCDEF
    assert describe(struct.pack('=IB3x8s', extended, 0, b'')) == '01ABCDEF [0] '
    rtr = socket.CAN_RTR_FLAG | 1
    assert describe(struct.pack('=IB3x8s', rtr, 2, b'')) == '001 [2] RTR'
