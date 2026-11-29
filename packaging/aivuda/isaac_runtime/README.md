# App runtime

The App runner starts the pinned Isaac ROS 5.0 / ROS 2 Lyrical Jetson container with read-only App files, shared host networking, IPC, PIDs and GPU access. The camera and detector must use compatible CUDA buffer plugins in the same DDS domain. The watch_detector executable supervises the App owner and the foreground detector.

The archive includes the CUDA buffer backend source from the camera checkout, its ARM64 library and its ament entries. In a release archive see `cuda_buffer_backend/UPSTREAM.txt` for upstream provenance. The source repository's root README documents the three build inputs required by `packaging/aivuda/pack.sh`. To check the shipped plugin and resources from this directory, run `./check.sh --plugin-only`.
