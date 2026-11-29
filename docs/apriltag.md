# Verifying the detector

Run the host suite with `python3 -m pytest -q tests` (Python 3, PyYAML, pytest and a C compiler). It covers malformed tag rules, nonfinite sizes and the native watcher.

## Test the built component

Inside the Lyrical container, use an isolated domain. The component test publishes known detections and TF and checks that positions scale by the measured edge, frames retain their timestamps and unknown IDs follow the configured policy.

```bash
source install/setup.bash
export ROS_DOMAIN_ID=163 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
TEST_TAG_COMPONENT=1 python3 -m pytest -q tests/test_filter_component.py
```

## Test the complete graph

Use the default rules for ID 0 (0.034 m) and ID 77 (0.289 m). With the same domain and overlay in both shells, start `./docker/run.sh width:=1280 height:=720` in one shell. In the other, run:

```bash
python3 tests/check_detector_graph.py
```

This fixture requires OpenCV with ArUco and NumPy. It publishes calibrated RGB frames containing both tags. It checks rectified camera metadata, detection and TF timestamps, and both depths against pinhole geometry. Stop the fixture before starting a physical camera in that domain.

For a real camera, inspect `ros2 component list`, `ros2 topic hz /tag_detections` and the recovered distance to a tag of known size. Revalidate after changing the lens, resolution, rotation or calibration. The original deployment recorded increased depth and tilt error for small, distant tags with the CUDA backend.
