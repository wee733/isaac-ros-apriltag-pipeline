#!/usr/bin/env bash
# Verify the factory compiled into the shared library and its ROS component registration.
set -euo pipefail
prefix=${1:?Usage: verify_component.sh COLCON_INSTALL_PREFIX}
plugin='tag_scale_filter::TagScaleFilterNode'
resource="$prefix/share/ament_index/resource_index/rclcpp_components/tag_scale_filter"
library="$prefix/lib/libtag_scale_filter.so"
if [[ ! -f "$resource" || $(cat -- "$resource") != "$plugin;lib/libtag_scale_filter.so" ]]; then
    echo "Expected $plugin registration in $resource; rebuild tag_scale_filter from this branch." >&2
    exit 1
fi
if ! LC_ALL=C nm -D --defined-only --demangle -- "$library" |
     grep -F "rclcpp_components::NodeFactoryTemplate<$plugin>::create_node_instance(" >/dev/null; then
    echo "$library does not export the $plugin factory; rebuild the ARM64 filter, including its ament index." >&2
    exit 1
fi
