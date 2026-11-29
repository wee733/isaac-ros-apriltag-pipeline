#!/usr/bin/env bash
set -euo pipefail

if (( $# < 3 || $# > 4 )); then
    echo "Usage: $0 FILTER_INSTALL_PREFIX CUDA_INSTALL_PREFIX CUDA_BACKEND_SOURCE [OUTPUT_DIR]" >&2
    echo 'Build the two merged colcon prefixes in the target Jetson environment first.' >&2
    exit 2
fi
adapter=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
repo=$(cd -- "$adapter/../.." && pwd)
filter=$(realpath -e -- "$1")
cuda=$(realpath -e -- "$2")
backend=$(realpath -e -- "$3")
out=$(realpath -m -- "${4:-$repo/dist}")
stage=$(mktemp -d)
tmp=
trap 'rm -rf -- "$stage"; if [[ -n "$tmp" ]]; then rm -f -- "$tmp"; fi' EXIT

stage_files() {
    local from=$1 into=$2 file
    shift 2
    for file in "$@"; do
        if [[ ! -f "$from/$file" ]]; then
            echo "Missing $from/$file; check the source checkout and merged target builds." >&2
            exit 1
        fi
        mkdir -p -- "$into/$(dirname -- "$file")"
        cp -Lp -- "$from/$file" "$into/$file"
    done
}

for elf in "$filter/lib/libtag_scale_filter.so" "$filter/lib/tag_scale_filter/watch_detector" \
           "$cuda/lib/libcuda_buffer_backend.so"; do
    if [[ ! -f "$elf" ]] || ! LC_ALL=C readelf -h -- "$elf" | grep -Eq 'Machine:[[:space:]]+AArch64$'; then
        echo "Expected an AArch64 ELF at $elf; rebuild in the target Jetson environment." >&2
        exit 1
    fi
done
"$adapter/verify_component.sh" "$filter"
if ! LC_ALL=C readelf -dW -- "$cuda/lib/libcuda_buffer_backend.so" | grep -F NODELETE >/dev/null; then
    echo 'Use the camera repository CUDA backend built with NODELETE.' >&2
    exit 1
fi
test -x "$filter/lib/tag_scale_filter/watch_detector" || { echo 'watch_detector requires executable permission' >&2; exit 1; }

stage_files "$adapter" "$stage" README.md manifest.yaml icon.png pre_install.sh start.sh \
    config/{default_config,config_schema}.yaml isaac_runtime/{README.md,check.sh,environment.sh,run.py} \
    licenses/imx219-Apache-2.0.txt scripts/{in_container.sh,start_detector.py}
stage_files "$repo/launch" "$stage/scripts" detector.launch.py tag_config.py
stage_files "$repo/packages/tag_scale_filter" "$stage/tag_scale_filter" \
    CMakeLists.txt package.xml src/{tag_scale_filter.cpp,watch_detector.c}
runtime="$stage/isaac_runtime"
stage_files "$backend" "$runtime/cuda_buffer_backend" CMakeLists.txt LICENSE UPSTREAM.txt cross-build.sh \
    cuda_buffer_plugin.xml package.xml include/cuda_buffer_backend/cuda_buffer_backend.hpp \
    src/cuda_buffer_backend_plugin.cpp test/test_cuda_buffer_backend.cpp
filter_files=(lib/libtag_scale_filter.so lib/tag_scale_filter/watch_detector
              share/ament_index/resource_index/{packages,rclcpp_components}/tag_scale_filter
              share/tag_scale_filter/package.xml)
cuda_files=(lib/libcuda_buffer_backend.so
            share/ament_index/resource_index/{packages,rosidl_buffer_backend__pluginlib__plugin}/cuda_buffer_backend
            share/cuda_buffer_backend/{package.xml,cuda_buffer_plugin.xml})
stage_files "$filter" "$runtime/prefix" "${filter_files[@]}"
stage_files "$cuda" "$runtime/prefix" "${cuda_files[@]}"
(
    cd "$stage"
    sha256sum tag_scale_filter/{CMakeLists.txt,package.xml,src/*} \
        "${filter_files[@]/#/isaac_runtime/prefix/}" > tag_scale_filter/SHA256SUMS
    cd isaac_runtime
    sha256sum "${cuda_files[@]/#/prefix/}" cuda_buffer_backend/{CMakeLists.txt,src/*.cpp,include/*/*.hpp} > SHA256SUMS
)
"$stage/pre_install.sh" --plugin-only
name=$(python3 - "$stage/manifest.yaml" <<'PY'
from pathlib import Path
import re
import sys

import yaml

manifest = yaml.safe_load(Path(sys.argv[1]).read_text())
fields = [str(manifest[key]) for key in ('app_id', 'version')]
if not all(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+-]*', field) for field in fields):
    raise SystemExit('Invalid app ID or version in manifest.yaml')
print('-'.join(fields) + '.tar.gz')
PY
)
mkdir -p -- "$out"
tmp=$(mktemp -- "$out/.package.XXXXXXXX")
(
    cd "$stage"
    find . -type f -printf '%P\0' | LC_ALL=C sort -z |
        tar --null --verbatim-files-from --no-recursion --mtime=@0 --owner=0 --group=0 \
            --numeric-owner --mode='u+rwX,go+rX,go-w' -cf - -T -
) | gzip -n > "$tmp"
chmod 644 "$tmp"
mv -- "$tmp" "$out/$name"
printf '%s\n' "$out/$name"
