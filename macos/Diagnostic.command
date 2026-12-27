#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
set -eu
cd "$(dirname "$0")"
if [ "$(uname -s)" != Darwin ] || [ "$(id -u)" = 0 ]; then
    echo "Run this diagnostic from Finder on your Mac as your normal user." >&2
    exit 1
fi
umask 077
for version in 3.13 3.14 3.15 3.12 3.11 3.10; do
    python="/Library/Frameworks/Python.framework/Versions/$version/bin/python3"
    if [ -x "$python" ]; then
        exec "$python" -I -B diagnostics.py
    fi
done
echo "Install the Python 3.13 universal2 package from python.org, run Install Certificates.command, then try again." >&2
exit 1
