#!/usr/bin/env bash
# Run in the same Isaac ROS container as build.sh; forward standard launch arguments.
set -eo pipefail
cd -- "$(dirname -- "$0")/.."
source install/setup.bash
exec ros2 launch apriltag_pipeline detector.launch.py "$@"
