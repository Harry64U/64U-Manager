# Bundled asset sources

Rebuild the joystick, paddle and keyboard samplers with the xa 6502 assembler from the repository root.

```sh
xa -o /tmp/joystick-sampler.bin source/joystick-sampler.s
cmp /tmp/joystick-sampler.bin Development/joystick-sampler.bin
xa -o /tmp/paddle-sampler.bin source/paddle-sampler.s
cmp /tmp/paddle-sampler.bin Development/paddle-sampler.bin
xa -o /tmp/keyboard-sampler.bin source/keyboard-sampler.s
cmp /tmp/keyboard-sampler.bin Development/keyboard-sampler.bin
```

Each sampler is raw code for $9020. Manager supplies the 32-byte mailbox at $9000. The manifest pins their binary checksums. The native regression tests use xa, py65 and sim65.

For the separate experimental RESTORE observer, see [its source and simulation instructions](restore-nmi/README.md).

Rebuild the Virtual Hard Drive utility with cc65 (the approved binary was built with Debian cc65 2.19-2), Make and patch:

```sh
python3 source/virtual-drive-companion/build.py --source source/companion-source --output /tmp/virtual-drive-companion.prg
cmp /tmp/virtual-drive-companion.prg Development/virtual-drive-companion.prg
```

Build the Workshop font from Damian Vila’s [BESCII Mono 2.0 WOFF2](https://github.com/damianvila/font-bescii/blob/a230fe2d3e4e0dd61c999b5b4bb8cf79dd9edc54/fonts/v2.0/Bescii-Mono.woff2). The upstream SHA-256 is `a5d39401a937b810fc63c003a661c8d250a02181ac5c9981e9a319f54c7dc4f8`. The generator uses fontTools with WOFF2 support and retains the upstream outlines for nonrectangular symbols.

```sh
python3 source/build-petscii-glyphs.py /path/to/upstream/Bescii-Mono.woff2 Development/fonts/Bescii-Mono.woff2
```

See [Attribution](../ATTRIBUTION.md) and the [bundled font license](../Development/fonts/BESCII-LICENCE.txt).

The project generator also draws basic geometric lines and blocks from explicit rectangle positions and creates character aliases. It takes the upstream font as its only asset input. PETSCII byte assignments are kept separately from glyph shapes. The prior ROM-matching bitmap definitions are excluded.

### Mouse sampler

Build the two control port mappings and two input protocols from the repository root with xa.

```sh
xa -DPORT1 -o Development/mouse-1351-1.bin source/mouse-sampler.s
xa -o Development/mouse-1351-2.bin source/mouse-sampler.s
xa -DDIGITAL -DPORT1 -o Development/mouse-joystick-1.bin source/mouse-sampler.s
xa -DDIGITAL -o Development/mouse-joystick-2.bin source/mouse-sampler.s
```

### Ultimate Audio test sampler

Rebuild the 224-byte routine with xa. The host fills the 19 parameter bytes after the jump with six pan/divider steps and a bounded volume. The code starts at $9020. The first 32 bytes of the page hold the session, watchdog and 16-byte exchange buffer.

```sh
xa -o /tmp/audio-sampler.bin source/audio-sampler.s
cmp /tmp/audio-sampler.bin Development/audio-sampler.bin
```

### SID diagnostics

Rebuild the leased SID voice and filter routine with xa. The host supplies the validated base address, a 25-byte initial register image and eight pairs of register writes. The routine silences all three voices on exit and restores the zero-page pointer.

```sh
xa -o /tmp/sid-diagnostic.bin source/sid-diagnostic.s
cmp /tmp/sid-diagnostic.bin Development/sid-diagnostic.bin
```

#### Physical SID measurements and oscillator synchronization

For his original Ultimate 64 board, Gideon clarified that SID Player Autoconfig is specific to native SID file playback. Ordinary programs and games use their configured SID addresses and mixer settings. He also confirmed that DMA loading and the native player synchronize SID oscillators, removing inter-SID oscillator phase differences at synchronization. C64U-specific behavior remains unverified.

The Manager path is `SidTest` → `NativeTest.run` → `put_page`. It posts a 256-byte page to `/v1/machine:writemem?address=9000`, verifies it and queues `SYS36896` plus Return at $0277 via the keyboard count at $00C6. The C64 CPU runs the routine at $9020. An optional confirmed reboot uses `machine:reboot`. Neither the PRG runner nor the SID player runs. The [Ultimate REST API](https://1541u-documentation.readthedocs.io/en/latest/api/api_calls.html) describes DMA memory access. That alone does not establish whether these raw transfers invoke the program loader’s oscillator synchronization. Watchdog renewals also write memory during capture. A firmware trace or confirmation specific to raw transfers is needed before assigning synchronization behaviour to them. The sampler clears registers, without issuing an oscillator synchronization sequence.

The capture is single-source. Manager sets the selected mixer bus to −12 dB, turns the other input levels off and verifies them. It measures AC RMS on the louder stereo channel, without adding the channels. Relative oscillator phase between SIDs would matter if several signals entered the same capture. Synchronization would not equate the analogue filter responses, and its presence or absence cannot diagnose a weak physical filter. Shared decoders can still receive the same writes. Neither player autoconfiguration option is changed.

For a future opt-in address comparison, first save the full readback. Require the physical target at $D400, leave it there, unmap other bases and disable mirroring only after confirmation. Verify all fields before each batch. Keep the mixer procedure identical. Compare only matched filter points, noise floors, bypass stability and confidence, then restore and verify the snapshot on every exit. Report any field that could not be restored. This experimental remapping is not implemented. The current reports distinguish original and observed mappings from temporary address changes.

#### Characterization batches

The host extends the verified stage timer from 26 to 46 groups of 256 raster lines in a private copy of the sampler. The lease stays at 90 groups. Stage 1 measures silence, 2 and 8 measure bypass, and 3–7 measure up to five points with a sustained gate. Unused points repeat the last setting and are omitted. Discard 9,600 frames after stage confirmation and require eight 1,536-frame windows. Gain is 20 log10 of the filtered median RMS divided by the arithmetic mean of the two bypass medians. Confidence flags are descriptive and have no effect on diagnostic scores.

Build the private sampler for comparison with `xa -DCHARACTERIZE -o /tmp/sid-characterize.bin source/sid-diagnostic.s`. The host substitutes only the timer constant, countdown address and parameters. $900E is the countdown, $900F the host sequence, and $900B remains the stop flag. The original eight-stage build stays unchanged. A missing PUT acknowledgement requires fresh ownership and matching receipt with a live lease or verified stage-eight completion. An unverified write is never replayed.

For advanced measurements, retain early windows separately. After native cleanup, select a single channel from both bypass captures. Project the programmed frequency with Hann weighting, and average 4096-point Hann power spectra at nominal 47960 samples/s. The spectrum field stores arrays of band center in Hz, floor, initial bypass, filtered and final bypass in dBFS, then gain in dB. Missing estimates are null. The comparison is relative to this device and batch only. No physical assessment takes a virtual curve as input.

The independent listening sampler uses separate builds for the 18-note and three-burst passes to fit the same scratch page. See the [listening sequence](../USER-GUIDE.md#sid-listening-sequence-and-sources) for register data and timing. Reference image SHA-256 values for the inspected 8 KiB revisions are `68db5c243633130b56fff641363a9bff6d4f22db0f68a2133b09042d4ff9c978` (586220) and `28f90e35f1613c110a1d41730eed24690066bb88cb0c7675f0e54a3a5551a4d3` (781220).

```sh
xa -o /tmp/sid-listen.bin source/sid-listen.s
xa -DBURSTS -o /tmp/sid-bursts.bin source/sid-listen.s
cmp /tmp/sid-listen.bin Development/sid-listen.bin
cmp /tmp/sid-bursts.bin Development/sid-bursts.bin
```

### Display Tests

Frame 0 is the two-row Standard C64 Colors bitmap. The resident engine at $8000 stores two original palette snapshots, checks each temporary palette and verifies restoration through UCI GET_PALETTE. Each frame contains one border color, 1,000 screen bytes and 8,000 high-resolution bitmap bytes. Scrolling grids share the PAL or NTSC geometry of the fixed frames. The host loads a frame schedule and reversible masks at $8600–$868F. The engine advances one cell per 62 PAL or 56 NTSC frames using VIC fine scrolling and updates only the hidden bitmap. It reverses pending changes before releasing either bank. Verified frames alternate between VIC banks 0 and 1. At raster line 13 the CPU switches the bank, bitmap mode, background and border before acknowledging the frame. The host waits for the acknowledgment and verifies the bank before recycling the old buffer. The watchdog restores the original text display independently on expiry.

```sh
python3 -B source/build-display-patterns.py /tmp/display-patterns.bin
xa -o /tmp/display-test.bin source/display-test.s
xa -o /tmp/display-palette.bin source/display-palette.s
cmp /tmp/display-palette.bin Development/display-palette.bin
cmp /tmp/display-patterns.bin Development/display-patterns.bin
cmp /tmp/display-test.bin Development/display-test.bin
```

The physical floppy reader uses stock KERNAL IEC calls and a 1 KiB transfer window. From the repository root, assemble with `xa -o Development/physical-iec.bin source/physical-iec.s`. Reserve $C000–$C7FF and both stopped CIA2 timers at standard BASIC. Timer A divides the clock by 50,000 and timer B counts those pulses in one-shot mode. Neither timer should be used by another program. A completed transfer must pass the file table, vector, timer, prompt, scratch and bus checks. An interrupted transfer additionally requires independent ATN and drive channel evidence. Only the offline simulator currently provides this evidence.

A transfer creates iec-recovery.lock next to connection.json before staging. It remains on any unresolved outcome. Never clear it based on the prompt alone. The diagnostic line records the result, current phase, original fault phase, error, CLOSE completion, CIA2 port and local file count. State 5 means cleanup failed. Phases 1–9 are setup, OPEN, input selection, read, buffer wait, UNTALK, UNLISTEN, CLOSE and verification. Do not run against hardware without explicit approval.

For the sector variant run `xa -DSECTOR -o Development/physical-sector.bin source/physical-iec.s`. It includes `source/physical-sector.inc`. The direct channel uses secondary 2 with a 256-byte buffer at $C700 and a command at $C6E0. Sector counts are little-endian. The host validates each acknowledgement and reads DOS status through the CPU helper. Standard U1 and U2 access does not rewrite track headers. No format or reset command is part of a transfer.

The static cartridge reader in `Development/media_tools.py` generates one short SYS routine per 1 KiB window. It compares mapped bytes against RAM with ROMs banked out, restores the CPU port, and returns to BASIC before host retrieval. The py65 test exercises this routine without cartridge hardware.
