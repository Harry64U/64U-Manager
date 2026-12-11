# SPDX-License-Identifier: CC0-1.0
"""Wrap raw C64 ROM dumps in CRT headers and CHIP packets."""
from dataclasses import dataclass
from struct import pack


@dataclass(frozen=True)
class Cartridge:
    label: str
    sizes: tuple
    hardware: int
    exrom: int
    game: int
    bank_size: int
    chip_type: int = 0


# Format and cartridge mappings: https://vice-emu.sourceforge.io/vice_17.html#SEC400
# All profiles use subtype zero. Action Replay MK VI uses the same hardware ID
# and four ROM banks as MK V. Retro Replay targets the normal eight-bank board.
CARTRIDGES = {
    'standard8': Cartridge('Standard 8 KB', (8192,), 0, 0, 1, 8192),
    'standard16': Cartridge('Standard 16 KB', (16384,), 0, 0, 0, 16384),
    'ultimax': Cartridge('Ultimax', (4096, 8192, 16384), 0, 1, 0, 8192),
    'action-replay-6': Cartridge('Action Replay MK VI', (32768,), 1, 0, 1, 8192),
    'retro-replay': Cartridge('Retro Replay', (32768, 65536), 36, 0, 1, 8192, 2),
    'final-cartridge-3': Cartridge('Final Cartridge III', (65536,), 3, 0, 0, 16384),
    'super-snapshot-5': Cartridge('Super Snapshot V5', (65536, 131072), 20, 1, 0, 16384),
    'atomic-power': Cartridge('Atomic Power', (32768,), 9, 0, 1, 8192),
}

SIGNATURE = b'C64 CARTRIDGE   '


def cartridge_profile(kind, size):
    if kind not in CARTRIDGES:
        raise ValueError('Choose a supported cartridge type.')
    profile = CARTRIDGES[kind]
    if size not in profile.sizes:
        raise ValueError(f'{profile.label} is incompatible with this ROM size.')
    return profile


def build_crt(data, kind):
    profile = cartridge_profile(kind, len(data))
    if data.startswith(SIGNATURE):
        raise ValueError('This file already has a CRT header. Select a raw BIN or ROM dump.')
    image = bytearray(pack('>16sIHHBBB5x32s', SIGNATURE, 64, 0x0100, profile.hardware,
                           profile.exrom, profile.game, 0, profile.label.encode('ascii')))
    for index, offset in enumerate(range(0, len(data), profile.bank_size)):
        chip = data[offset:offset + profile.bank_size]
        bank, address = index, 0x8000
        if kind == 'ultimax':
            bank = 0
            if len(data) <= 8192 or offset:
                address = 0x10000 - len(chip)
        image.extend(pack('>4sIHHHH', b'CHIP', 16 + len(chip), profile.chip_type, bank, address, len(chip)))
        image.extend(chip)
    return image
