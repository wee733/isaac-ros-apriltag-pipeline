# Isaac ROS AprilTag Pipeline

[![Isaac ROS](https://img.shields.io/badge/Isaac%20ROS-5.0-76B900?logo=nvidia&logoColor=white)](https://nvidia-isaac-ros.github.io/v/release-5.0/)
[![ROS 2](https://img.shields.io/badge/ROS%202-Lyrical-22314E?logo=ros&logoColor=white)](https://docs.ros.org/)
[![C++17](https://img.shields.io/badge/C%2B%2B-17-00599C?logo=cplusplus&logoColor=white)](https://isocpp.org/)
[![License](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)

GPU-accelerated **multi-size AprilTag detection and metric pose/TF pipeline** built on **NVIDIA Isaac ROS 5 (ROS 2 Lyrical)**. Extends `isaac_ros_apriltag` with a lightweight C++ `tag_scale_filter` component so tags of **different physical sizes** in the same frame output accurate metric 3D poses and TF transforms.

## Highlights

- **Per-ID Physical Tag Sizing**: Configure up to 128 distinct Tag ID → edge length (m) mappings in YAML—ideal for nested landing pads or multi-scale fiducial layouts.
- **Zero-Copy Composable Graph**: Runs `RectifyNode`, `AprilTagNode`, and `tag_scale_filter` inside a single multithreaded ROS 2 component container with intra-process transport.
- **Camera-Agnostic Input**: Works seamlessly with [isaac-ros-imx219-camera](https://github.com/wee733/isaac-ros-imx219-camera) via CUDA IPC, or any standard ROS 2 camera publishing `sensor_msgs/Image` + `CameraInfo`.
- **Exact Scale Normalization**: Computes poses against the largest configured base edge length and rescales each tag's translation by `size_m[id] / base_size`, preserving detector corners, orientation, covariance, and timestamps.

## Pipeline Architecture

```mermaid
flowchart LR
    Cam["Calibrated Camera<br/>/camera/image_raw + camera_info"] --> Rect["RectifyNode<br/>(isaac_ros_image_proc)"]
    Rect -->|"image_rect + camera_info_rect"| AT["AprilTagNode<br/>(CUDA / CPU / PVA)"]
    AT -->|"/apriltag/internal/*"| Filter["tag_scale_filter<br/>(Per-ID Edge Scaling)"]
    Filter --> Det["/tag_detections<br/>(AprilTagDetectionArray)"]
    Filter --> TF["/tf<br/>(&lt;family&gt;:&lt;id&gt;)"]
```

## Supported Platforms

| Platform | OS | Isaac ROS / ROS 2 |
| --- | --- | --- |
| Jetson Orin (`aarch64`) / Desktop GPU (`x86_64`) | Ubuntu 24.04 | Isaac ROS 5.0 · ROS 2 Lyrical |

> [!NOTE]
> For IMX219 CSI cameras on Jetson Orin, complete [jetson-imx219-bringup](https://github.com/wee733/jetson-imx219-bringup) and [isaac-ros-imx219-camera](https://github.com/wee733/isaac-ros-imx219-camera) first.

## Quick Start

### 1. Clone and enter the Isaac ROS 5.0 container

```bash
cd "${ISAAC_ROS_WS}/src"
git clone https://github.com/wee733/isaac-ros-apriltag-pipeline.git
isaac-ros activate
```

### 2. Install NVIDIA packages, build, and launch

```bash
cd /workspaces/isaac_ros-dev/src/isaac-ros-apriltag-pipeline
sudo apt-get update
sudo apt-get install -y \
  ros-lyrical-isaac-ros-apriltag \
  ros-lyrical-isaac-ros-image-proc \
  ros-lyrical-cuda-buffer-backend

source /opt/ros/lyrical/setup.bash
colcon build --merge-install --base-paths packages launch --cmake-args -DCMAKE_BUILD_TYPE=Release
source install/setup.bash

ros2 launch apriltag_pipeline detector.launch.py \
  width:=1280 height:=720 config_file:="$PWD/config/detector.yaml"
```

To subscribe to custom camera topics, pass `image_topic:=/front/image_raw camera_info_topic:=/front/camera_info`.

### 3. Inspect detections and TF

```bash
ros2 topic echo --once /tag_detections
ros2 run tf2_ros tf2_echo imx219_optical_frame tag36h11:77
```

## ROS 2 API

| Direction | Default Topic | Type | QoS & Notes |
| --- | --- | --- | --- |
| Input | `/camera/image_raw` | `sensor_msgs/msg/Image` | SensorData (BestEffort) · Distorted RGB8 image |
| Input | `/camera/camera_info` | `sensor_msgs/msg/CameraInfo` | SensorData · Matching intrinsics, distortion, optical frame & stamp |
| Output | `/tag_detections` | `isaac_ros_apriltag_interfaces/msg/AprilTagDetectionArray` | Reliable, depth 1 · Scaled metric poses (`m`), corners & orientation |
| Output | `/tf` | `tf2_msgs/msg/TFMessage` | Reliable, depth 100 · Parent: camera optical frame, child: `<family>:<id>` |

Camera optical axes follow `+X` right, `+Y` down, `+Z` forward.

### Configuration (`launch/config/detector.yaml`)

Measure the **outer black square edge** of each printed tag in metres:

| Setting | Default | Description |
| --- | --- | --- |
| `tags` | `0 → 0.034 m`, `77 → 0.289 m` | Up to 128 unique IDs (`0–65535`), each with `id`, `size_m ∈ (0, 10]`, optional `label` |
| `filter_mode` | `configured_only` | `configured_only` drops unlisted IDs; `all_detected` applies `default_size_m` to unlisted tags |
| `default_size_m` | `0.289` | Fallback physical edge length in metres |
| `backend` / `tag_family` | `CUDA` / `tag36h11` | `CUDA` supports `tag36h11`; `CPU` and `PVA` support additional families |
| `max_tags` / `tile_size` | `64` / `32` | Max detections per frame (`1–256`) and adaptive threshold window (`2–64` px) |

## Testing

```bash
python3 -m pytest -q tests
```

For ROS component tests, synthetic two-size validation, and live-camera checks, see [docs/apriltag.md](docs/apriltag.md).

## Related Projects

1. **Host Bringup**: [jetson-imx219-bringup](https://github.com/wee733/jetson-imx219-bringup)
2. **Isaac ROS 5 Camera Driver**: [isaac-ros-imx219-camera](https://github.com/wee733/isaac-ros-imx219-camera)
3. **Isaac ROS 5 AprilTag Pipeline** *(this repo)*: `isaac-ros-apriltag-pipeline`

## License

Distributed under the [Apache License 2.0](LICENSE).
