#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
set -eu
printf "%s\n" "64U Manager" "Management Suite for the Commodore 64 Ultimate." >&2
printf "%s\n" "64U Manager is distributed under GPL-2.0-or-later without warranty. See LICENSE and ATTRIBUTION.md." >&2
source=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
app=/opt/64U-Manager
state=/var/lib/64u-manager
name=64u-manager
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export C64U_MANAGER_SERVICE_STATE=$state

if [ "$(id -u)" -ne 0 ]; then
    command -v sudo >/dev/null || { echo "Run this installer as root, then open http://localhost:64000/." >&2; exit 1; }
    result=$(sudo "$source/linux/install.sh" --system)
    url=$(printf '%s\n' "$result" | tail -n 1)
    if ! xdg-open "$url" >/dev/null 2>&1; then printf 'Open %s in your browser.\n' "$url"; fi
    exit 0
fi

case "${1:-}" in ''|--system) ;; *) echo "Usage: $0" >&2; exit 2 ;; esac
exec 9>/run/64u-manager-install.lock
flock 9
# Remote Locations requires certificate roots, the encrypted vault and SSH.
dependencies_ready() {
    command -v xdg-open >/dev/null &&
    /usr/bin/python3 -B -c '
import hashlib, ssl, sys
import paramiko
from cryptography.fernet import Fernet
if sys.version_info < (3, 10) or not hasattr(hashlib, "scrypt"):
    sys.exit(1)
if not ssl.create_default_context().get_ca_certs():
    sys.exit(1)
' 2>/dev/null
}
if ! dependencies_ready && command -v apt-get >/dev/null; then
    apt-get install --no-install-recommends -y python3 xdg-utils ca-certificates python3-cryptography python3-paramiko >&2
fi
if ! dependencies_ready; then
    echo "Install Python 3.10 or newer with scrypt, xdg-utils, ca-certificates, python3-cryptography and python3-paramiko." >&2
    exit 1
fi
version=$(/usr/bin/python3 -B "$source/Development/version.py")
printf 'Installing 64U Manager %s\n' "$version" >&2
if [ -d /run/systemd/system ] && command -v systemctl >/dev/null; then
    manager=systemd
elif command -v update-rc.d >/dev/null && command -v start-stop-daemon >/dev/null; then
    manager=sysv
else
    echo 'A systemd or Debian/Devuan-style SysVinit system is required.' >&2
    exit 1
fi
service() {
    if [ "$manager" = systemd ]; then systemctl "$1" "$name.service"
    else "/etc/init.d/$name" "$1" 9>&-
    fi
}

if [ -e "$app" ] && [ ! -f "$app/linux/64u-manager.init" ]; then
    echo "$app already exists and was not installed by this installer." >&2; exit 1
fi
getent passwd manager64u >/dev/null || useradd --system --user-group --no-create-home --home-dir "$state" --shell /usr/sbin/nologin manager64u
install -d -m 0700 -o manager64u -g manager64u "$state"
staging=$(mktemp -d /opt/.64u-manager.XXXXXXXX)
previous=
registered=0
committed=0
cleanup() {
    result=$?
    trap - EXIT
    if [ "$committed" -eq 0 ]; then
        if [ "$registered" -eq 1 ]; then service stop || :; fi
        if [ -n "$previous" ]; then
            rm -rf -- "$app"
            mv -- "$previous" "$app"
            service start || :
        elif [ "$registered" -eq 1 ]; then
            if [ "$manager" = systemd ]; then
                systemctl disable "$name.service" || :
                rm -f "/etc/systemd/system/$name.service"
                systemctl daemon-reload || :
            else
                update-rc.d -f "$name" remove || :
                rm -f "/etc/init.d/$name"
            fi
            rm -rf -- "$app"
        fi
    elif [ -n "$previous" ]; then
        rm -rf -- "$previous"
    fi
    rm -rf -- "$staging"
    exit "$result"
}
trap cleanup EXIT
chmod 755 "$staging"
cp -R "$source/Development" "$source/linux" "$source/source" "$staging/"
install -m 0644 "$source/WITHDRAWALS.md" "$source/LICENSE" "$source/ATTRIBUTION.md" "$source/INSTALL.md" "$source/VERSION" "$staging/"
find "$staging/Development" -type d -name __pycache__ -prune -exec rm -rf -- '{}' +
chmod -R u=rwX,go=rX "$staging"
if [ -d "$app" ]; then
    service stop
    previous="$staging/previous"
    mv -- "$app" "$previous"
fi
/usr/bin/python3 -B "$staging/Development/service_tools.py" check
install -d -m 0755 "$app"
mv -- "$staging/Development" "$staging/linux" "$staging/source" "$staging/WITHDRAWALS.md" "$staging/LICENSE" "$staging/ATTRIBUTION.md" "$staging/INSTALL.md" "$staging/VERSION" "$app/"
registered=1
if [ "$manager" = systemd ]; then
    install -m 0644 "$app/linux/$name.service" "/etc/systemd/system/$name.service"
    systemctl daemon-reload
    systemctl enable "$name.service"
else
    install -m 0755 "$app/linux/$name.init" "/etc/init.d/$name"
    update-rc.d "$name" defaults
    update-rc.d "$name" enable
fi
service start
url=$(/usr/bin/python3 -B "$app/Development/service_tools.py" ready)
committed=1
if [ "${1:-}" = --system ]; then
    printf '%s\n' "$url"
else
    printf 'Installed. Open %s from your desktop session.\n' "$url"
fi
