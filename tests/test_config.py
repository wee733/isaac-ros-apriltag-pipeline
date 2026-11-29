import math

import pytest
import yaml

from conftest import ROOT


@pytest.fixture
def settings():
    return yaml.safe_load((ROOT / 'config/detector.yaml').read_text())['apriltag']


@pytest.mark.parametrize('key', ['tags', 'backend', 'tile_size', 'max_tags', 'tag_family',
                                 'default_size_m', 'filter_mode'])
def test_explicit_config_requires_all_detector_keys(load_module, settings, key):
    del settings[key]
    with pytest.raises(KeyError, match=key):
        load_module(ROOT / 'launch/tag_config.py').detector_config(settings)


@pytest.mark.parametrize('value', [math.nan, math.inf])
def test_nonfinite_rule_size_fails_at_startup(load_module, settings, value):
    settings['tags'][0]['size_m'] = value
    with pytest.raises(ValueError, match='size_m'):
        load_module(ROOT / 'launch/tag_config.py').detector_config(settings)
