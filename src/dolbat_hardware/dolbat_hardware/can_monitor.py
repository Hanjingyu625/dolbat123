"""Display Classical CAN frames without assuming a motor-specific wire format."""
import argparse
import socket
import struct


FRAME = struct.Struct('=IB3x8s')


def describe(raw):
    can_id, size, data = FRAME.unpack(raw)
    extended = bool(can_id & socket.CAN_EFF_FLAG)
    mask = socket.CAN_EFF_MASK if extended else socket.CAN_SFF_MASK
    value = f'{can_id & mask:08X}' if extended else f'{can_id & mask:03X}'
    payload = 'RTR' if can_id & socket.CAN_RTR_FLAG else data[:size].hex(' ').upper()
    return f'{value} [{size}] {payload}'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('interface', help='An already configured SocketCAN device, e.g. can0')
    args = parser.parse_args()
    try:
        with socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW) as bus:
            bus.bind((args.interface,))
            while True:
                print(describe(bus.recv(FRAME.size)), flush=True)
    except OSError as exc:
        parser.exit(1, f'{args.interface}: {exc}\n')
    except KeyboardInterrupt:
        pass
