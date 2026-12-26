#!/usr/bin/env python3
"""Compare command IDs sent by the paired ArkTS shell with the native OHOS port."""
import argparse
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def commands(text):
    body = re.search(r'enum (?:class )?CommandType\s*\{([^}]*)\}', text)[1]
    enum = [part.strip() for part in body.split(',') if part.strip()]
    # Both sides assign implicit successive integer values starting at zero.
    assert all(re.fullmatch(r'k\w+', name) for name in enum), enum
    assert len(set(enum)) == len(enum), enum
    return enum


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--shell', type=Path, default=ROOT.parent / 'chromium-2in1-hap')
    args = parser.parse_args()
    ark = args.shell / 'web_engine/src/main/ets/common/Constants.ets'
    patch = ROOT / 'patches/0006-ohos-native-adapter.patch'
    header = patch.read_text(errors='surrogateescape').split(
        'diff --git a/ohos/adapter/browser/browser_adapter.h ', 1)[1].split('\ndiff --git ', 1)[0]
    native = commands(re.sub(r'^\+', '', header, flags=re.MULTILINE))
    shell = commands(ark.read_text(encoding='utf-8'))
    assert native == shell, (native, shell)
    assert native[6:10] == ['kOpenURL', 'kAppExit', 'kScrollToTop', 'kOpenWebUrlInNewWindow']
    print(f'PASS: {len(native)} paired OHOS window commands')


if __name__ == '__main__':
    main()
