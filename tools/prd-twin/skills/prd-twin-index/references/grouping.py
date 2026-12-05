"""Group supplied eligible paths from one flat directory; no application-file reads.

Run with the locked toolkit Python. Stdin is JSON {"paths": [...]} (optionally
"directory" for root-level files), or {"path": "...", "groups": [...]} to match
an addition against existing helper/report groups without changing them.
Only normal Component fields belong in manifests; prefix/count are report data.
"""

import json
from pathlib import PurePosixPath
import re
import sys


STOP_WORDS = {'index', 'main', 'utils', 'util', 'helpers', 'common', 'types',
              'get', 'set', 'create', 'update', 'delete', 'list', 'handle', 'use'}


def _words(value):
    value = re.sub(r'([A-Z]+)([A-Z][a-z])', r'\1-\2', value)
    value = re.sub(r'([a-z0-9])([A-Z])', r'\1-\2', value)
    return tuple(word.lower() for word in re.split(r'[-_.]+', value) if word)


def filename_tokens(path):
    words = list(_words(PurePosixPath(path).stem))
    while words and words[-1] in ('test', 'spec'):
        words.pop()
    while words and words[0] in STOP_WORDS:
        words.pop(0)
    return tuple(words)


def _slug(value):
    slug = re.sub(r'[^a-z0-9]+', '-', '-'.join(_words(value))).strip('-')
    if not slug:
        raise ValueError('Supply a directory name or report the naming ambiguity.')
    return slug


def _sorted(paths):
    return sorted(paths, key=lambda path: path.encode('utf-8'))


def group_flat_modules(paths, directory=None):
    if any(not isinstance(path, str) or not path or path.startswith(('/', '~'))
           or '\\' in path or '..' in path.split('/') or re.match(r'^[A-Za-z]:', path) for path in paths):
        raise ValueError('Supply eligible repo-relative paths with forward slashes.')
    paths = _sorted(set(paths))
    if not paths:
        return {'groups': [], 'individuals': []}
    parents = {PurePosixPath(path).parent for path in paths}
    if len(parents) != 1:
        raise ValueError('Process one flat directory at a time.')
    if len(paths) <= 40:
        return {'groups': [], 'individuals': paths}
    directory = _slug(directory or next(iter(parents)).name)
    tokens = {path: filename_tokens(path) for path in paths}
    groups, individuals = [], []

    def split(members, depth):
        buckets = {}
        for path in members:
            if len(tokens[path]) < depth:
                individuals.append(path)
            else:
                buckets.setdefault(tokens[path][:depth], []).append(path)
        for prefix, members in sorted(buckets.items()):
            if len(members) < 3:
                individuals.extend(members)
            elif len(members) > 40:
                split(members, depth + 1)
            else:
                groups.append({'name': directory + '-' + _slug('-'.join(prefix)),
                               'prefix': list(prefix), 'count': len(members), 'paths': _sorted(members)})

    split(paths, 1)
    if len({group['name'] for group in groups}) != len(groups):
        raise ValueError('Group names collide; apply the naming rules before writing.')
    return {'groups': sorted(groups, key=lambda group: group['name']), 'individuals': _sorted(individuals)}


def matching_group(path, groups):
    tokens = filename_tokens(path)
    matches = [group for group in groups if group['prefix']
               and PurePosixPath(path).parent == PurePosixPath(group['paths'][0]).parent
               and tuple(group['prefix']) == tokens[:len(group['prefix'])]]
    if not matches:
        return None
    depth = max(len(group['prefix']) for group in matches)
    matches = [group for group in matches if len(group['prefix']) == depth]
    if len(matches) != 1:
        raise ValueError('Existing group prefixes are ambiguous; report before editing.')
    return matches[0]['name']


if __name__ == '__main__':
    payload = json.load(sys.stdin)
    if 'path' in payload:
        result = matching_group(payload['path'], payload['groups'])
    else:
        result = group_flat_modules(payload['paths'], payload.get('directory'))
    print(json.dumps(result, indent=2))
