#!/usr/bin/env python3
"""Size rectification from the live calibrated stream, then launch official Isaac ROS AprilTag."""

import json
import math
import os
from pathlib import Path
import sys
import subprocess

from tempfile import NamedTemporaryFile

from tag_config import bounded_integer, detector_config


def write_config(path, text):
    """Publish the complete UTF-8 configuration with one same-directory rename."""
    stream = NamedTemporaryFile(mode='w', dir=path.parent, encoding='utf-8', delete=False)
    tmp = Path(stream.name)
    try:
        with stream:
            stream.write(text + '\n')
        tmp.replace(path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def resolve_domain(value, cfg_path):
    import yaml

    value = bounded_integer('apriltag.ros_domain_id', value, -1, 232)
    if value != -1:
        return value

    # aivudaOS passes config/apps/<id>/<version>/<version>.yaml even to
    # systemd units that don't inherit the service's custom workspace env.
    if cfg_path.match('config/apps/*/*/*.yaml'):
        sys_path = cfg_path.parents[3] / 'sys.yaml'
    else:
        ws = os.environ.get('AIVUDAOS_WS_ROOT', '').strip()
        sys_path = (Path(ws).expanduser() if ws else Path.home() / 'aivudaOS_ws') / 'config/sys.yaml'
    try:
        settings = yaml.safe_load(sys_path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        settings = {}
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise SystemExit(f'Cannot read aivudaOS shared config {sys_path}: {exc}')
    if settings is None:  # Empty or comment-only sys.yaml has no shared settings.
        settings = {}
    if not isinstance(settings, dict) or not isinstance(settings.get('sys', {}), dict):
        raise SystemExit(f'Expected a mapping of shared settings in {sys_path}')
    shared = settings.get('sys', {})
    if 'ros2_default_domain_id' in shared:
        return bounded_integer('sys.ros2_default_domain_id', shared['ros2_default_domain_id'], 0, 232)

    # Older installations may only supply a ROS_DOMAIN_ID launch environment.
    env_domain = os.environ.get('ROS_DOMAIN_ID', '0')
    if env_domain.isascii() and env_domain.isdecimal():
        digits = env_domain.lstrip('0') or '0'
        if len(digits) <= 3 and int(digits) <= 232:
            return int(digits)
    raise SystemExit(f'ROS_DOMAIN_ID must be an integer in [0, 232]; got {env_domain!r}')


def calibrated_dimensions(info):
    if info.width <= 0 or info.height <= 0 or not info.header.frame_id:
        raise ValueError('CameraInfo has invalid dimensions or an empty optical frame')
    expected = {'plumb_bob': 5, 'equidistant': 4, 'rational_polynomial': 8}
    if expected.get(info.distortion_model) != len(info.d):
        raise ValueError('CameraInfo has an unsupported or uncalibrated distortion model')
    if not all(math.isfinite(x) for row in (info.k, info.d, info.r, info.p) for x in row):
        raise ValueError('CameraInfo contains non-finite coefficients')
    if min(info.k[0], info.k[4], info.p[0], info.p[5]) <= 0:
        raise ValueError('CameraInfo has no valid focal lengths for metric pose')
    return info.width, info.height


def start_ros(config_path):
    import rclpy
    from rclpy.executors import ExternalShutdownException
    from rclpy.node import Node
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import CameraInfo

    rclpy.init(args=[])
    node = Node('apriltag_camera_info_check')
    info = []
    width = height = None
    try:
        node.create_subscription(CameraInfo, '/camera/camera_info', info.append,
                                 qos_profile_sensor_data)
        node.get_logger().info('Waiting for calibrated /camera/camera_info')
        while rclpy.ok() and not info:
            rclpy.spin_once(node, timeout_sec=1.0)
        if not info:
            return
        width, height = calibrated_dimensions(info[0])
        node.get_logger().info(f'Rectifying {width}x{height} from {info[0].header.frame_id}')
    except (KeyboardInterrupt, ExternalShutdownException):
        return
    except RuntimeError:
        if rclpy.ok():
            raise
        return
    finally:
        node.destroy_node()
        rclpy.try_shutdown()

    launch_file = Path(__file__).with_name('detector.launch.py')
    # The short-lived loader uses the same descriptions as ros2 launch. exec leaves
    # the stock C++ container as the foreground workload after startup.
    from ament_index_python.packages import get_package_prefix
    executable = Path(get_package_prefix('rclcpp_components')) / 'lib/rclcpp_components/component_container'
    # Docker's init reaps the short-lived loader. It shares the detector group
    # so the owner watcher also terminates it if stopped during component loading.
    subprocess.run(['sh', '-c', '"$@" &', 'load-apriltag', sys.executable,
                    str(launch_file), str(width), str(height), str(config_path),
                    str(os.getpid())], check=True)
    os.execv(str(executable), [str(executable), '--executor-type', 'multi-threaded',
                               '--ros-args', '-r', '__node:=imx219_apriltag_container',
                               '--log-level', 'serialize_buffer_with_endpoint:=warn',
                               '--log-level', 'deserialize_buffer_with_endpoint:=warn'])


def main(config_arg, payload):
    config_path = Path(config_arg)
    write_config(config_path, payload)
    start_ros(config_path)


def host_launch(cfg_path, runner, root):
    import yaml

    defaults = yaml.safe_load((Path(root) / 'config/default_config.yaml').read_text())['apriltag']
    settings = yaml.safe_load(Path(cfg_path).read_text(encoding='utf-8'))['apriltag']
    settings = {**defaults, **settings}
    domain = resolve_domain(settings['ros_domain_id'], Path(cfg_path))
    payload = dict(detector_config(settings), ros_domain_id=domain)
    os.execv(sys.executable, [sys.executable, runner, 'apriltag', root, str(domain),
                              '/app/scripts/in_container.sh', '/data/app_config.json',
                              json.dumps(payload, ensure_ascii=False)])


if __name__ == '__main__':
    if sys.argv[1] == '--host':
        host_launch(*sys.argv[2:])
    else:
        main(*sys.argv[1:])
