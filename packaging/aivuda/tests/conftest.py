"""Host-side fixtures for running the launch scripts without Docker or ROS."""
import json
import os
from pathlib import Path
import subprocess
from shutil import copy2

import pytest


APP = Path(__file__).resolve().parents[1]
ROOT = APP.parents[1]


@pytest.fixture
def runner(load_module):
    return load_module(APP / 'isaac_runtime/run.py')


@pytest.fixture
def launch_app(tmp_path, monkeypatch):
    root = tmp_path / 'app'
    runtime = root / 'isaac_runtime'
    runtime.mkdir(parents=True)
    (root / 'scripts').mkdir()
    for path in [*sorted((APP / 'scripts').iterdir()), ROOT / 'launch/tag_config.py']:
        if path.is_file():
            copy2(path, root / 'scripts' / path.name)
    (root / 'config').symlink_to(APP / 'config', target_is_directory=True)
    (runtime / 'run.py').write_text('import json, sys\nprint(json.dumps(sys.argv[1:]))\n')
    monkeypatch.setenv('AIVUDA_APP_INSTALL_PATH', str(root))
    monkeypatch.setenv('AIVUDA_APP_RUNTIME_DATA_PATH', str(tmp_path / 'data'))

    def launch(config, settings):
        config.write_text(json.dumps({'apriltag': settings}))
        return subprocess.run([str(APP / 'start.sh')], text=True, capture_output=True,
                              env={**os.environ, 'AIVUDA_APP_CONFIG_PATH': str(config)})

    return launch
