# SPDX-License-Identifier: CC0-1.0
"""Generate the small BASIC launcher for each supported hardware IEC address."""
from struct import pack

IEC_ADDRESSES = range(8, 12)


def boot_program(device):
    if device not in IEC_ADDRESSES:
        raise ValueError("Unsupported IEC address")

    # Print the direct-mode command on the first row of a clean screen.
    line = b'\x99\xc7(147);"LOAD";\xc7(34);"*";\xc7(34);",' + str(device).encode() + b',1"'
    # HOME selects that row; RETURN submits LOAD. BASIC consumes RUN after LOAD.
    keys = (19, 13, 82, 85, 78, 13)
    for address, byte in enumerate(keys, start=631):
        line += b':\x97' + str(address).encode() + b',' + str(byte).encode()
    # Reset the BASIC program pointer so a failed LOAD cannot rerun this helper.
    line += b':\x97198,6:\xa2'
    address = 0x0801
    return pack('<HHH', address, address + len(line) + 5, 10) + line + b'\0\0\0'
