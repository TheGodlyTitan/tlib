#!/usr/bin/env python3
"""Collect read-only Git metadata; no file contents or transcript collection."""
import argparse
import datetime
import json
import subprocess
import sys
from pathlib import Path

RETRO_DIR = '.claude/memory/retrospectives'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', required=True, type=Path)
    p.add_argument('--output', type=Path, help='write JSON here instead of stdout; fails if it exists')
    p.add_argument('--base')
    a = p.parse_args()
    def git(*args):
        try:
            r = subprocess.run(['git', '-C', str(a.repo), *args], capture_output=True, text=True, timeout=30)
            return {'ok': r.returncode == 0, 'output': r.stdout.strip() if r.returncode == 0 else None, 'error': None if r.returncode == 0 else f'git exit {r.returncode}'}
        except (OSError, subprocess.TimeoutExpired) as e:
            return {'ok': False, 'output': None, 'error': type(e).__name__}
    branch = git('branch', '--show-current')
    slug = (branch['output'] or 'detached-head').replace('/', '-') or 'detached-head'
    data = {'captured_at': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'limitations': ['Repository snapshot, not session attribution.', 'No transcript, token or test metrics collected.', 'Paths may be sensitive; review before sharing.'], 'branch': branch, 'retrospective_path': f'{RETRO_DIR}/{slug}.md', 'head': git('rev-parse', 'HEAD'), 'status': git('status', '--porcelain=v1'), 'unstaged': git('diff', '--stat'), 'staged': git('diff', '--cached', '--stat')}
    if a.base:
        base = git('rev-parse', '--verify', '--end-of-options', a.base + '^{commit}')
        data['base'] = base
        if base['ok']:
            data['committed_since_base'] = git('diff', '--stat', base['output'], 'HEAD', '--')
    text = json.dumps(data, indent=2) + '\n'
    if a.output:
        with a.output.open('x', encoding='utf-8') as f:
            f.write(text)
    else:
        sys.stdout.write(text)
    return 0 if data['status']['ok'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
