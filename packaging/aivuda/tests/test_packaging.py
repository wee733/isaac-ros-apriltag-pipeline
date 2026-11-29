from pathlib import Path
import subprocess

import pytest

APP = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('invalid_elf', [False, True])
def test_missing_or_foreign_artifact_fails_before_creating_archive(tmp_path, invalid_elf):
    prefix = tmp_path / 'prefix'
    library_dir = prefix / 'lib'
    library_dir.mkdir(parents=True)
    if invalid_elf:
        # A wrong target must be rejected even when the filename is right.
        (library_dir / 'libtag_scale_filter.so').write_bytes(b'not an ELF image')
    output = tmp_path / 'dist'
    result = subprocess.run([APP / 'pack.sh', prefix, prefix, tmp_path, output],
                            capture_output=True, text=True)
    assert result.returncode != 0 and 'AArch64 ELF' in result.stderr
    assert not output.exists()


@pytest.mark.parametrize(('binary_namespace', 'index_namespace', 'error'), [
    ('tag_scale_filter', 'tag_scale_filter', None),
    ('old_filter', 'tag_scale_filter', 'does not export'),
    ('tag_scale_filter', 'old_filter', 'registration'),
])
def test_component_index_and_factory_must_agree(tmp_path, binary_namespace, index_namespace, error):
    # Symbol inspection is portable. Exercise it on a host DSO built for each plugin identity.
    library = tmp_path / 'lib/libtag_scale_filter.so'
    library.parent.mkdir()
    source = f"""
namespace {binary_namespace} {{ class TagScaleFilterNode {{}}; }}
namespace rclcpp_components {{
template<class Node> struct NodeFactoryTemplate {{ void create_node_instance(int); }};
template<class Node> void NodeFactoryTemplate<Node>::create_node_instance(int) {{}}
template struct NodeFactoryTemplate<{binary_namespace}::TagScaleFilterNode>;
}}
"""
    subprocess.run(['c++', '-x', 'c++', '-shared', '-fPIC', '-', '-o', library],
                   input=source, text=True, check=True)
    index = tmp_path / 'share/ament_index/resource_index/rclcpp_components/tag_scale_filter'
    index.parent.mkdir(parents=True)
    index.write_text(f'{index_namespace}::TagScaleFilterNode;lib/libtag_scale_filter.so\n')
    result = subprocess.run([APP / 'verify_component.sh', tmp_path], capture_output=True, text=True)
    if error is None:
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0 and error in result.stderr
