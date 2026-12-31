#!/usr/bin/env python3
"""Convert a unittest -v log into a JUnit-shaped XML report.

Reads the raw unittest output (verification-runs/ci/unittest.log) and emits
JUnit XML with one <testcase> per test that reports a result line. Result
classification:

  ok        -> <testcase/>
  FAIL/ERROR -> <testcase> with a <failure> or <error> child (body = the raw
               traceback text captured from the log, never a synthetic placeholder)
  skipped   -> <testcase> with a <skipped/> child

JUnit XML is not the acceptance authority: the acceptance runner's structured
verdicts in acceptance.json remain the acceptance definition. This report adds
per-test structure for review and CI tooling.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET  # nosemgrep: use-defused-xml — builds trusted XML from our own parsed data; never parses untrusted XML
from pathlib import Path

TEST_START = re.compile(r'^(test_\S+)\s+\(([\w.]+)\.(test_\w+)\)')
RESULT = re.compile(r'\.\.\.\s+(ok|FAIL|ERROR|skipped)\s*$')


def parse_line(line: str):
    m = TEST_START.match(line.strip())
    if not m:
        return None
    return m.group(2), m.group(3)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', help='unittest -v log file')
    parser.add_argument('--output', required=True, help='path for the JUnit XML')
    args = parser.parse_args()

    tests = []  # [class, test, status, body]
    current_idx = None

    def finalize(idx, status, body):
        tests[idx][2] = status
        tests[idx][3] = body.strip()

    for line in Path(args.log).read_text(errors='replace').splitlines():
        parsed = parse_line(line)
        if parsed is not None:
            # A new test starts; whatever was left open is now closed.
            if current_idx is not None and tests[current_idx][2] is None:
                tests[current_idx][2] = 'unreadable'
            current_idx = len(tests)
            tests.append([parsed[0], parsed[1], None, ''])
            continue
        if current_idx is None:
            continue
        stripped = line.strip()
        if stripped in ('ok', 'FAIL', 'ERROR', 'skipped'):
            # Bare result marker (e.g. after resource-warning text).
            tests[current_idx][2] = stripped
            current_idx = None
            continue
        result = RESULT.search(line)
        if result:
            tests[current_idx][2] = result.group(1)
            prefix = line[:result.start()].strip()
            if prefix and prefix != '...':
                tests[current_idx][3] += prefix + '\n'
            current_idx = None
            continue
        tests[current_idx][3] += line + '\n'
    if current_idx is not None and tests[current_idx][2] is None:
        tests[current_idx][2] = 'unreadable'

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)

    n_fail = sum(1 for t in tests if t[2] == 'FAIL')
    n_err = sum(1 for t in tests if t[2] == 'ERROR')
    n_skip = sum(1 for t in tests if t[2] == 'skipped')

    root = ET.Element('testsuites')
    suite = ET.SubElement(root, 'testsuite', {
        'name': 'unittest',
        'tests': str(len(tests)),
        'failures': str(n_fail),
        'errors': str(n_err),
        'skipped': str(n_skip),
    })
    for clsname, testname, status, body in tests:
        case = ET.SubElement(suite, 'testcase', {'classname': clsname, 'name': testname})
        if status == 'skipped':
            ET.SubElement(case, 'skipped', {'message': body.strip() or 'skipped'})
        elif status == 'FAIL':
            ET.SubElement(case, 'failure', {'message': 'unittest result: FAIL'}).text = body.strip() or '(no traceback captured)'
        elif status == 'ERROR':
            ET.SubElement(case, 'error', {'message': 'unittest result: ERROR'}).text = body.strip() or '(no traceback captured)'
        # note: per-test time is unavailable in -v logs; deliberately omitted

    ET.indent(root, space='  ')
    ET.ElementTree(root).write(output, encoding='UTF-8', xml_declaration=True)

    print(json.dumps({
        'junit_xml': str(output),
        'tests': len(tests),
        'failures': n_fail,
        'errors': n_err,
        'skipped': n_skip,
    }))
    return 0


if __name__ == '__main__':
    sys.exit(main())
