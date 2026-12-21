#!/usr/bin/env python3
"""Self-check: each validate_retrospective rule fires on a breaking fixture and stays quiet otherwise."""
import subprocess
import sys
import tempfile
from pathlib import Path

CHECKER = Path(__file__).with_name('validate_retrospective.py')
import validate_retrospective as vr

GOOD = '# Retrospective — 2026-01-01\n' + ''.join(f'## {h}\nfilled\n\n' for h in vr.REQUIRED)


def run(text):
    with tempfile.TemporaryDirectory() as d:
        report = Path(d) / 'retrospective.md'
        report.write_text(text, encoding='utf-8')
        return subprocess.run([sys.executable, str(CHECKER), str(report)], capture_output=True, text=True)


def demo():
    assert run(GOOD).returncode == 0, 'valid report must pass'
    assert run(GOOD * 2).returncode == 0, 'appended sessions must pass'
    assert 'Validated 2 session(s)' in run(GOOD * 2).stdout

    r = run('## Session outcome\nfilled\n')
    assert r.returncode == 1 and 'Missing retrospective session heading' in r.stdout

    for heading in vr.REQUIRED:
        missing = run(GOOD.replace(f'## {heading}\nfilled\n\n', ''))
        assert missing.returncode == 1 and heading in missing.stdout, f'missing {heading} undetected'
        empty = run(GOOD.replace(f'## {heading}\nfilled\n', f'## {heading}\n'))
        assert empty.returncode == 1 and heading in empty.stdout, f'empty {heading} undetected'

    bad_session = run(GOOD + '# Retrospective — 2026-01-02\n## Session outcome\nfilled\n')
    assert bad_session.returncode == 1 and 'Session 2' in bad_session.stdout

    print('OK: all rules fire on breaking fixtures and stay quiet on valid ones.')


if __name__ == '__main__':
    demo()
