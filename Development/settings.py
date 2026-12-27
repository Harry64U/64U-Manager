# SPDX-License-Identifier: CC0-1.0
"""Per-user settings shared by the PC Edition server and launcher."""
from ipaddress import IPv4Address
import json
import sys
from os import environ, name as platform_name, replace
from pathlib import Path
from tempfile import NamedTemporaryFile


DEFAULT_PORT = 64000


def server_port(value):
    if type(value) is not int or not 1024 <= value <= 65535:
        raise ValueError('Enter a server port between 1024 and 65535.')
    return value


def user_directory(variable, fallback):
    if sys.platform == 'darwin' and variable in ('XDG_CONFIG_HOME','XDG_STATE_HOME'):
        return Path.home() / 'Library' / 'Application Support' / '64U Manager'
    configured = environ.get(variable)
    return Path(configured) if configured and Path(configured).is_absolute() else Path.home() / fallback


def service_state():
    directory = environ.get('C64U_MANAGER_SERVICE_STATE')
    return Path(directory) if directory and Path(directory).is_absolute() else None


def config_path():
    service = service_state()
    if service is not None:
        return service / 'connection.json'
    if platform_name == 'nt':
        return Path(__file__).resolve().parent.parent / 'Data' / 'connection.json'
    return user_directory('XDG_CONFIG_HOME', '.config') / 'c64ue' / 'connection.json'


def device_address(value):
    if not isinstance(value, str):
        raise ValueError('Enter a valid IPv4 address for the C64U.')
    try:
        address = IPv4Address(value.strip())
        if address.is_unspecified or address.is_multicast or int(address) == 0xffffffff:
            raise ValueError
        return str(address)
    except ValueError:
        raise ValueError('Enter a valid IPv4 address for the C64U.') from None


def read_settings(path):
    settings = read_json_settings(path)
    try:
        address = device_address(settings.get('address'))
    except ValueError:
        address = None
    try:
        port = server_port(settings.get('port', DEFAULT_PORT))
    except ValueError:
        port = DEFAULT_PORT
    return address, port


def read_json_settings(path):
    try:
        settings = json.loads(path.read_text(encoding='utf-8'))
    except (FileNotFoundError, ValueError, UnicodeError):
        return {}
    return settings if isinstance(settings, dict) else {}


def save_settings(path, address, port):
    save_json_settings(path, {'address': address, 'port': port})


def save_json_settings(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            json.dump(value, output)
            output.write('\n')
            output.close()
            replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
