"""Render one version's CHANGELOG.md bullets for GitHub and Sparkle."""
import argparse
from html import escape
from pathlib import Path
import re

CHANGELOG = Path(__file__).resolve().parents[1] / 'CHANGELOG.md'
NOTICE = 'Apple Silicon preview. Includes a Sparkle signature and checksums. This build is not notarized by Apple.'


def bullets(version, source=None):
    if not re.fullmatch(r'\d+\.\d+\.\d+', version):
        raise ValueError('Expected a numeric release version')
    if source is None:
        source = CHANGELOG.read_text(encoding='utf-8')
    sections = re.split(r'^##[ \t]+(.+?)\s*$', source, flags=re.MULTILINE)
    matches = [body for heading, body in zip(sections[1::2], sections[2::2])
               if heading.strip() == version]
    if len(matches) != 1:
        raise ValueError(f'Expected exactly one ## {version} section in CHANGELOG.md')
    entries = []
    for line in matches[0].splitlines():
        if not line.strip():
            continue
        if line.startswith('- ') and line[2:].strip():
            entries.append(line[2:].strip())
        elif line.startswith('  ') and entries:
            entries[-1] += ' ' + line.strip()
        else:
            raise ValueError(f'Use a bullet list for CHANGELOG.md version {version}')
    if not entries:
        raise ValueError(f'No changes listed for {version}')
    return entries


def github(version):
    lines = [f'## What’s new in {version}', '']
    lines.extend('- ' + item for item in bullets(version))
    return '\n'.join([*lines, '', NOTICE])


def sparkle(version):
    items = ''.join(f'<li>{escape(item)}</li>' for item in bullets(version))
    url = f'https://github.com/iarnvidr/jellyfin-mpv-shim-macos/releases/tag/v{version}'
    return (f'<h2>What’s new in {version}</h2><ul>{items}</ul>'
            f'<p><a href="{url}">View release on GitHub</a></p>')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('version')
    args = parser.parse_args()
    print(github(args.version.removeprefix('v')))
