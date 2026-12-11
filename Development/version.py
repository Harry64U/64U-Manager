# SPDX-License-Identifier: CC0-1.0
"""Read the application version from the source or installed root."""
from pathlib import Path
import re


def read_version():
    value = (Path(__file__).resolve().parents[1] / 'VERSION').read_text(encoding='ascii').strip()
    if not re.fullmatch(r'(?:0|[1-9][0-9]{0,4})(?:\.(?:0|[1-9][0-9]{0,4})){2}', value) or any(
            int(part) > 65535 for part in value.split('.')):
        raise ValueError('VERSION must contain three decimal components between 0 and 65535.')
    return value


if __name__ == '__main__':
    print(read_version())
