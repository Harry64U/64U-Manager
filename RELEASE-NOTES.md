# 64U Manager v1.1.2

*Management Suite for the Commodore 64 Ultimate.*

**Linux · Windows · macOS (Experimental)**

Windows 10 Home 22H2 x64 passed installation, upgrade from v1.1.1, reboot and application startup in a virtual machine. **Windows 11 has not been independently tested.**

Linux and Windows remain officially supported. Physical testing on Intel and Apple Silicon Macs is pending. The experimental Mac kit is source-only. It uses free python.org Python and builds a launcher locally. No paid membership or subscription is required. The launcher has no verified publisher identity or Apple notarization. Stop if macOS blocks it.

[Mac installation](macos/README.md) · [Testing and feedback](macos/VOLUNTEER-TESTS.md) · [Source distribution and limitations](macos/SIGNING.md)

This is the first GPL-2.0-or-later release. Earlier CC0 permissions remain in effect.

## Drive and media management

- Assign devices to numbered slots while keeping offline physical reservations. Conflicts require explicit resolution.
- Browse FTP and FTPS locations. On Windows, setup and upgrades download and verify SFTP and encrypted vault packages before switching services. Local audio selection uses the browser file chooser. Setup distinguishes completion, cancellation and failure. The installer is unsigned. See the [Windows installation instructions](INSTALL.md) before approving the Unknown publisher prompt. See [platform limitations](KNOWN-LIMITATIONS.md).
- Create and edit D64, D71 and D81 images, convert supported ROM and CRT files and extract supported T64 and TAP programs. Decoding a program does not prove that it will run from disk.
- Explore Quick Settings and Menu Explorer. Run individual SID checks or one filter diagnostic cycle. Background execution lets that cycle finish while you use another page. Timed and continuous modes have been removed.
- Read the illustrated manual independently in your browser or as a PDF.

## Physical floppy drives

Physical floppy testing is deferred for the 1541, 1571 and 1581. The controls remain available. No final hardware pass is claimed for detection, directory reads, loading or running PRGs, formatting, disk imaging, image writing, two-drive copying, single-drive disk swaps, buffer retries, sector verification or recovery after interruption.

An earlier 1541 directory request stalled. The drive needed a power cycle and the C64U needed a reset. The cause remains unresolved. Simulations cannot establish reliable physical transfers. Avoid irreplaceable media. Writing, copying and formatting can erase the destination. Check the drive number and disk before confirming. If a transfer stalls, stop. Keep the error details and use Manager’s recovery checks. If verification fails, leave access blocked. Never erase recovery files or force another operation.

## Installation and upgrade

Read [installation and upgrade instructions](INSTALL.md). Keep a backup of existing settings. Linux installation, upgrade and rollback were tested in an isolated SysV environment. Windows Setup is unsigned. Keep security protections enabled. Physical cartridge capture and Datasette transfers also require separate verification.

## Experimental macOS Support

64U Manager now includes experimental support for Intel and
Apple Silicon Macs. We welcome feedback from the Mac community
to help us improve compatibility.

Please report successful installations, working features,
problems, and any unexpected behavior. Include your macOS
version and processor type when submitting feedback.

Your feedback will help us establish full macOS support.
Thank you for helping improve 64U Manager.
