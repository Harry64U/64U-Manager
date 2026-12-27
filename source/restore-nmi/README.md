# Experimental RESTORE observer

Run `python3 -B -m unittest discover -s tests -p test_restore_nmi.py` with
xa on PATH and py65 available to Python. These tests skip without both tools.
Build the raw observer with `xa -o Development/restore-nmi.bin source/restore-nmi/observer.s`.
The CPU tests compare the assembled bytes with the packaged image.
Only the separate **Test RESTORE** action launches the observer.

The [Ultimate controller header](https://github.com/GideonZ/1541ultimate/blob/a1aea7894b1deaae386da50e00eda70cfb00f93b/software/system/u64.h)
defines U64_RESTORE_REG at controller address $A0000402. The
[machine API](https://github.com/GideonZ/1541ultimate/blob/a1aea7894b1deaae386da50e00eda70cfb00f93b/software/api/route_machine.cc)
reads C64 memory through $FFFF. Truncating that address would read screen RAM.
No supported physical register query was identified. Public upstream code
does not establish compatibility with the exact C64U 1.2.1 firmware build.

The host checks idle BASIC and free RAM, backs up $9000–$90FF
and stages the observer at $9020. The observer verifies the ROM dispatch
and default $FE47 vector. Both targets end in $47 so a single store to
$0319 installs or removes the observer. The CPU test uses the KERNAL
dispatch stub and substitutes RTI for the original handler body.
An edge outside the installed interval still reaches the original handler.

Mailbox offsets from $9000

- 0–7 hold the random session ID.
- 8 holds state (1 active, 2 stopped, 3 watchdog, 4 refused, 5 conflict).
- 14 requests stop when nonzero. Refresh 13 to 255 to renew the lease.
  Each tick waits for 160 raster transitions with a separate stall bound.
- 9 and 10 count ambiguous and CIA2-asserted interrupts modulo 256.
- 11 and 12 hold the original vector.
- 15 flags exhaustion of 65,536 polls for a single raster transition. State 3
  with this flag clear indicates lease expiry. Neither indicates vector loss.
- 16 counts observer ticks modulo 256 independently of host renewals.
- 17–18 capture the vector immediately before the terminal state is published.
  19–20 capture the vector during cleanup before restoring the original high
  byte. A zero snapshot means that path was not reached.

The RESTORE log records the active vector readback, host refresh count,
elapsed time and slow requests. Exit records include the mailbox values.
A successful recovery requires a byte-for-byte scratch page readback, the
original vector, the original BASIC program and a verified READY prompt.
CPU timing tests model 63 or 65 cycles per raster line without bus contention.
They do not establish the timing or clock configuration of a physical C64U.

The observer consumes CIA2 interrupt flags by reading $DD0D and bypasses
normal NMI handling. It assumes no cartridge, other NMI users or competing
writers. Neither counter identifies a physical key. Firmware shortcuts
can occur independently of the CPU. No real-time, ROM side-effect or
firmware shortcut behavior is verified by the CPU model.

On lease expiry the CPU restores its own vector and returns. The scratch
page remains until the simulated host verifies return, vector, code and
BASIC contents and restores its backup. A changed vector prevents cleanup.
Normal stack pushes leave unused stack bytes changed. A stopped CPU cannot
execute the watchdog. The user must confirm stock BASIC and idle peripherals. Manager refuses a
nonstandard vector, an active KERNAL RS-232 flag or a visible CBM80 signature.
These checks cannot identify all expansion hardware. The host gives a single
prompt after a quiet interval and ends on the first observed event or after
12 seconds. Only a single non-CIA2 edge after the prompt flashes green.
This is a candidate, never a confirmed key result.
