"""Run locally, from the folder containing authorized inputs."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rolelens_core.parser import load
from rolelens_core.review import review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('resume')
    parser.add_argument('job', nargs='?')
    parser.add_argument('--html', action='store_true', help='Print a private HTML report to stdout')
    args = parser.parse_args()
    try:
        result = review(load(args.resume), load(args.job, True) if args.job else None)
    except (OSError, ValueError):
        parser.error('Check relative paths, format, dependencies and size. Use reviewed text for scans.')
    if args.html:
        from rolelens_core.report import render
        sys.stdout.buffer.write(render(result).encode('ascii', 'xmlcharrefreplace'))
    else:
        print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
