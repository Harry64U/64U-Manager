# SPDX-License-Identifier: GPL-2.0-or-later
"""One local Ident datagram per search. Replies never initiate a connection."""
import json
import secrets
import socket
import threading
import time

from settings import device_address

FIELDS = ('product', 'hostname', 'firmware_version', 'fpga_version', 'core_version', 'unique_id')


def parse_reply(packet, token):
    if len(packet) > 4096:
        return None
    try:
        text = packet.decode('utf-8').rstrip('\x00\r\n')
        if text.lstrip().startswith('{'):
            obj = json.loads(text)
            if obj.get('your_string') != token:
                return None
        else:
            echo, hostname, product = text.split(',', 2)
            if echo != 'json' + token:
                return None
            obj = dict(hostname=hostname, product=product)
    except (ValueError, RecursionError):
        return None
    fields = {}
    for key in FIELDS:
        value = obj.get(key)
        if type(value) in (str, int) and str(value).isprintable() and len(str(value)) <= 128:
            fields[key] = str(value).strip()
    if not fields.get('product') and not fields.get('hostname'):
        return None
    if type(obj.get('password_protected')) is bool:
        fields['password_protected'] = obj['password_protected']
    return fields


def query(destination='255.255.255.255'):
    token = secrets.token_hex(8)
    found = {}
    broadcast = destination == '255.255.255.255'
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        if broadcast:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.sendto(('json' + token).encode('ascii'), (destination, 64))
        deadline = time.monotonic() + 2
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            sock.settimeout(remaining)
            try:
                packet, (address, port) = sock.recvfrom(4097)
            except socket.timeout:
                break
            if not broadcast and address != destination:
                continue
            reply = parse_reply(packet, token)
            if not reply:
                continue
            try:
                address = device_address(address)
            except ValueError:
                continue
            uid = reply.get('unique_id')
            key = ('id', uid.casefold()) if uid and set(uid.lower()) not in ({'0'}, {'f'}) else ('ip', address)
            device = found.setdefault(key, dict(reply, addresses=[]))
            if address not in device['addresses']:
                device['addresses'].append(address)
            if reply.get('password_protected'):
                device['password_protected'] = True
    return list(found.values())


_lock = threading.Lock()
_expires = 0
_results = []


def discover():
    global _expires, _results
    with _lock:
        if time.monotonic() >= _expires:
            try:
                _results = query()
            except OSError:
                _results = []
            _expires = time.monotonic() + 15
        return _results
