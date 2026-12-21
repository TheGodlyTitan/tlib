#!/usr/bin/env python3
"""Validate required headings for every retrospective session section."""
import argparse
import re
from pathlib import Path

REQUIRED = ('Session outcome', 'Evidence and limitations', 'Carried-forward findings', 'What worked well', 'Execution metrics', 'Findings and root causes', 'Improvement backlog', 'Owner decisions')

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('report', type=Path)
    a = p.parse_args()
    content = a.report.read_text(encoding='utf-8')
    sections = re.split(r'^# Retrospective[^\n]*\n', content, flags=re.M)[1:]
    if not sections:
        print('Missing retrospective session heading')
        return 1
    errors = []
    for i, section in enumerate(sections, 1):
        for heading in REQUIRED:
            match = re.search(r'^## ' + re.escape(heading) + r'[ \t]*\n(.*?)(?=^## |\Z)', section, re.M | re.S)
            if not match or not match.group(1).strip():
                errors.append(f'Session {i}: missing or empty {heading}')
    print('\n'.join(errors) if errors else f'Validated {len(sections)} session(s); structure only.')
    return int(bool(errors))

if __name__ == '__main__':
    raise SystemExit(main())
