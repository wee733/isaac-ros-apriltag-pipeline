"""Validate the detector settings shared by the launch and platform entry points."""


def bounded_integer(name, value, minimum, maximum):
    # JSON Schema integers include numbers such as 32.0, but not booleans.
    integral = type(value) is int or (type(value) is float and value.is_integer())
    if not integral or not minimum <= value <= maximum:
        raise ValueError(f'{name} must be an integer in [{minimum}, {maximum}]; got {value!r}')
    return int(value)


def tag_size(field, value):
    message = f'{field} must be a number in (0, 10]'
    if type(value) not in (int, float):
        raise ValueError(message)
    try:
        size = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(message) from exc
    if not 0 < size <= 10:
        raise ValueError(message)
    return size


def normalize_rules(tags, filter_mode, default_size_m):
    if filter_mode not in ('configured_only', 'all_detected'):
        raise ValueError('filter_mode must be configured_only or all_detected')
    if not isinstance(tags, list):
        raise ValueError('tags must be a list')
    if filter_mode == 'configured_only' and not tags:
        raise ValueError('configured_only mode requires at least one tag entry')
    default_size = tag_size('default_size_m', default_size_m)
    by_id = {}
    for index, entry in enumerate(tags):
        if not isinstance(entry, dict):
            raise ValueError('each tag entry must be an object')
        tid = bounded_integer('tag id', entry['id'], 0, 65535)
        if tid in by_id:
            raise ValueError(f'Duplicate tag id: {tid}')
        size = tag_size(f'tags[{index}].size_m', entry['size_m'])
        label = entry.get('label', '')
        if not isinstance(label, str) or len(label) > 64:
            raise ValueError('tag label must be a string of at most 64 characters')
        by_id[tid] = {'id': tid, 'size_m': size, 'label': label}
    return {'tags': list(by_id.values()), 'filter_mode': filter_mode, 'default_size_m': default_size}


def detector_config(ap):
    backend = ap['backend']
    if backend not in ('CUDA', 'CPU', 'PVA'):
        raise ValueError(f'Unsupported AprilTag backend: {backend}')

    family = ap['tag_family']
    if family not in ('tag36h11', 'tag16h5', 'tag25h9', 'tag36h10', 'circle21h7',
                      'circle49h12', 'custom48h12', 'standard41h12', 'standard52h13'):
        raise ValueError(f'Unsupported AprilTag family: {family}')
    if backend == 'CUDA' and family != 'tag36h11':
        raise ValueError('Isaac ROS CUDA backend only supports tag_family=tag36h11 (switch backend to CPU/PVA for other families)')

    tags = ap['tags']
    if not isinstance(tags, list) or len(tags) > 128:
        raise ValueError('apriltag.tags must be a list with at most 128 entries')
    rules = normalize_rules(tags, ap['filter_mode'], ap['default_size_m'])
    max_tags = bounded_integer('apriltag.max_tags', ap['max_tags'], 1, 256)
    tile_size = bounded_integer('apriltag.tile_size', ap['tile_size'], 2, 64)

    return {
        'backend': backend,
        'tag_family': family,
        'max_tags': max_tags,
        'tile_size': tile_size,
        **rules,
    }
