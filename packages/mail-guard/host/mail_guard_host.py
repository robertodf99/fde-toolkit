#!/usr/bin/env python3
"""One native-messaging request per process; stdout is framing only."""

import json
import math
from pathlib import Path
import struct
import sys
import time

from agent import check_agent
from rules import review_rules

MAX_MESSAGE = 1024 * 1024


def read_message(stream):
    header = stream.read(4)
    if len(header) != 4:
        raise ValueError('Missing frame')
    length = struct.unpack('=I', header)[0]
    if not 0 < length <= MAX_MESSAGE:
        raise ValueError('Invalid size')
    body = stream.read(length)
    if len(body) != length:
        raise ValueError('Truncated frame')
    draft = json.loads(body)
    if not isinstance(draft, dict):
        raise ValueError('Invalid draft')
    for key in ('subject', 'text', 'html'):
        if not isinstance(draft.get(key, ''), str):
            raise ValueError('Invalid text')
    for key in ('to', 'cc', 'bcc'):
        people = draft.get(key, [])
        if not isinstance(people, list) or any(
                not isinstance(p, dict) or not isinstance(p.get('email'), str)
                or not isinstance(p.get('name', ''), str) for p in people):
            raise ValueError('Invalid recipients')
    if not isinstance(draft.get('attachments', []), list) or any(
            not isinstance(name, str) for name in draft.get('attachments', [])):
        raise ValueError('Invalid attachments')
    return draft


def load_config():
    path = Path.home() / '.config/mail-guard/config.json'
    config = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    if not isinstance(config, dict):
        raise ValueError('Invalid config')
    if type(config.get('agent', True)) is not bool:
        raise ValueError('Invalid agent setting')
    for key in ('claude', 'model'):
        if not isinstance(config.get(key, 'default'), str) or not config.get(key, 'default'):
            raise ValueError('Invalid CLI setting')
    timeout = config.get('timeout_seconds', 12)
    if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError('Invalid timeout')
    if not isinstance(config.get('rules', {}), dict):
        raise ValueError('Invalid rules')
    for rule in config.get('rules', {}).values():
        if not isinstance(rule, dict) or type(rule.get('enabled', True)) is not bool:
            raise ValueError('Invalid rule setting')
        phrases = rule.get('phrases', [])
        if not isinstance(phrases, list) or any(not isinstance(p, str) or not p.strip() for p in phrases):
            raise ValueError('Invalid phrases')
    return config


def main():
    start = time.monotonic()
    try:
        draft = read_message(sys.stdin.buffer)
        config = load_config()
        flags = review_rules(draft, config.get('rules'))
        result = check_agent(draft, [f['rule'] for f in flags], config)
        result['flags'] = flags + result['flags']
        result['ok'] = result['ok'] and not result['flags'] and result['agent'] == 'ok'
    except Exception:
        # Exceptions can include draft content. Never log exception strings.
        result = dict(ok=False, agent='error', flags=[dict(rule='helper-error',
                      message='The helper could not read the draft or configuration.', excerpt='')])
    metadata = dict(agent=result['agent'], rules=[f['rule'] for f in result['flags']],
                    elapsed_ms=round((time.monotonic() - start) * 1000))
    # Agent-provided rule strings are untrusted; log only known deterministic IDs.
    from rules import RULES
    metadata['rules'] = [r for r in metadata['rules'] if r in RULES]
    print(json.dumps(metadata), file=sys.stderr)
    body = json.dumps(result, ensure_ascii=False).encode('utf-8')
    sys.stdout.buffer.write(struct.pack('=I', len(body)) + body)
    sys.stdout.buffer.flush()


if __name__ == '__main__':
    main()
