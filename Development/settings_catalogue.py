# SPDX-License-Identifier: CC0-1.0
"""C64U firmware 1.2.1, API 0.1. Reference evidence never authorizes a write."""
FIRMWARE_VERSION = '1.2.1'
API_VERSION = '0.1'

LABELS = {('Printer Settings', 'Page top margin (default is 5)'): 5,
          ('Printer Settings', 'Page height (default is 60)'): 60}
GUIDE = {('Drive A Settings', 'Drive Bus ID'): (8, 171),
         ('Drive B Settings', 'Drive Bus ID'): (9, 171),
         ('Network Settings', 'FTP File Service'): ('Disabled', 180),
         ('Network Settings', 'Telnet Remote Menu Service'): ('Disabled', 181)}
STATUS = {('SID Sockets Configuration', f'SID Detected Socket {i}') for i in (1,2)} | {
    ('U64 Specific Settings', 'C64U Model'), ('Modem Settings', 'Hardware Mode'),
    ('Modem Settings', 'Modem Interface')}
EXCLUSIONS = {
    'SID Sockets Configuration': 'Electrical settings require separate chip identification and review.',
    'SID Addressing': 'Physical routing depends on the installed hardware.',
    'U64 Specific Settings': 'Board, bus, power or display specific. Verify separately on the device.',
    'C64 and Cartridge Settings': 'Expansion, cartridge or reboot dependencies. Preserve external images separately.',
    'SoftIEC Drive Settings': 'IEC mapping depends on attached devices and active assignments.',
    'Printer Settings': 'Destination depends on mounted storage. Check path and flash separately.',
    'Network Settings': 'Connection, service or sensitive setting. Keep a private recovery record.',
    'Ethernet Settings': 'Restoring the interface can disconnect Manager. Record locally.',
    'WiFi settings': 'Restoring the interface can disconnect Manager. Record locally.',
    'Data Streams': 'Receiver and network specific. Review destinations manually.',
    'Modem Settings': 'Listener, mapping and call state require separate review.',
    'User Interface Settings': 'Automatic saving or cleanup can affect unrelated state.'
}


def describe(category, key, profile_fields):
    pair = category, key
    evidence, reference = 'Unverified', ''
    if pair in STATUS:
        evidence = 'Not applicable'
    elif pair in LABELS:
        evidence, reference = 'Firmware label', LABELS[pair]
    elif pair in GUIDE:
        reference, page = GUIDE[pair]
        evidence = f'64C Ultimate guide p{page} only'
    eligible = key in profile_fields.get(category, ())
    if pair in STATUS:
        limit = 'Fixed or detected value. Cannot restore.'
    elif not eligible:
        limit = EXCLUSIONS.get(category, 'Outside the supported profile. Keep a separate record.')
    elif category == 'SID Addressing' and key != 'Paddle Override':
        limit = 'Routing changes require both physical sockets empty.'
    elif 'ROM' in key:
        limit = 'Selector only. Keep original registered ROM images and verify hashes.'
    elif key in ('RAM Expansion Unit', 'REU Size'):
        limit = 'Configuration only. Back up RAM contents separately.'
    elif category.startswith('Drive '):
        limit = 'Requires compatible drive and IEC settings. Media excluded.'
    else:
        limit = 'Conditional on target firmware choices, dependencies and readback. Session only.'
    return dict(category=category, setting=key, evidence=evidence, reference=reference,
                profile='Eligible' if eligible else 'Excluded', limitation=limit)
