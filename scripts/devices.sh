#!/usr/bin/env bash
# Inventory only. No capture, motor commands or CAN link changes.
set -eu
shopt -s nullglob
printf '\n[ROS 2]\n'
if ! command -v ros2 >/dev/null; then
  printf 'Source your ROS 2 setup.bash first.\n' >&2
  exit 1
fi
printf '%s (%s)\n' "${ROS_DISTRO:-unknown}" "$(uname -m)"
for package in joy realsense2_camera usb_cam; do
  if ros2 pkg prefix "$package" >/dev/null 2>&1; then
    printf '  %s installed\n' "$package"
  else
    printf '  %s missing\n' "$package"
  fi
done
printf '\n[Gamepads]\n'
ros2 run joy joy_enumerate_devices || true
printf '\n[Video and serial paths]\n'
for device in /dev/v4l/by-{id,path}/* /dev/serial/by-{id,path}/*; do
  printf '  %s -> %s\n' "$device" "$(readlink -f "$device")"
done
printf '\n[RealSense]\n'
if command -v rs-enumerate-devices >/dev/null; then
  rs-enumerate-devices -s || true
else
  printf '  rs-enumerate-devices unavailable\n'
fi
printf '\n[CAN links]\n'
if command -v ip >/dev/null; then
  ip -details link show type can
  ip -details link show type vcan
fi
