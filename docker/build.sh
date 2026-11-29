#!/usr/bin/env bash
# Run inside an Isaac ROS 5 development container.
set -eo pipefail
cd -- "$(dirname -- "$0")/.."
source /opt/ros/lyrical/setup.bash
colcon build --merge-install --base-paths packages launch --cmake-args -DCMAKE_BUILD_TYPE=Release
