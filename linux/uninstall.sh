#!/bin/sh
# SPDX-License-Identifier: CC0-1.0
set -eu
PATH=/usr/sbin:/usr/bin:/sbin:/bin
if [ "$(id -u)" -ne 0 ]; then
    exec sudo "$0" "$@"
fi
exec 9>/run/64u-manager-install.lock
flock 9
app=/opt/64U-Manager
name=64u-manager
if [ ! -f "$app/linux/64u-manager.init" ]; then
    echo "No installation was found in $app." >&2
    exit 1
fi
if [ -d /run/systemd/system ] && [ -f "/etc/systemd/system/$name.service" ]; then
    systemctl stop "$name.service"
    systemctl disable "$name.service"
    rm -f "/etc/systemd/system/$name.service"
    systemctl daemon-reload
elif [ -x "/etc/init.d/$name" ]; then
    "/etc/init.d/$name" stop 9>&-
    update-rc.d -f "$name" remove
    rm -f "/etc/init.d/$name"
fi
rm -rf -- "$app"
echo '64U Manager was removed. Connection settings remain in /var/lib/64u-manager.'
