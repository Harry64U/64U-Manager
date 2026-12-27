# 64U Manager

*Management Suite for the Commodore 64 Ultimate.*

**Free and Open Source.**

**v1.1.2 · Linux · Windows · macOS (Experimental)**

[Download v1.1.2](https://github.com/Harry64U/64U-Manager/releases/tag/v1.1.2) · [Illustrated manual (PDF)](https://github.com/Harry64U/64U-Manager/releases/download/v1.1.2/64U-Manager-1.1.2-Illustrated-User-Manual.pdf) · [Installation](INSTALL.md) · [Feedback](https://www.reddit.com/r/64UManager/)

[![64U Manager 1.1.2 showcase with demonstration data and measured UltiSID response](showcase/64U-Manager-v1.1.2-Showcase.gif)](showcase/64U-Manager-v1.1.2-Showcase.gif)

The animation accompanies the project source. The illustrated manual inside each package also works offline. Demonstration files, simulated devices and a simulated remote display show how the controls respond. The filter plot replays recorded UltiSID measurements at accelerated speed.

Windows 10 Home 22H2 x64 passed installation, upgrade from v1.1.1, reboot and application startup in a virtual machine. **Windows 11 has not been independently tested.**

Linux and Windows remain officially supported. Physical testing on Intel and Apple Silicon Macs is pending. The experimental Mac kit is source-only. It uses free python.org Python and builds a launcher locally. No paid membership or subscription is required. The launcher has no verified publisher identity or Apple notarization. Stop if macOS blocks it.

[Mac installation](macos/README.md) · [Testing and feedback](macos/VOLUNTEER-TESTS.md) · [Source distribution and limitations](macos/SIGNING.md)

[Installation](INSTALL.md) · [Illustrated manual](Development/manual/64U-Manager-1.1.2-Illustrated-User-Manual.pdf) · [Release notes](RELEASE-NOTES.md) · [Known limitations](KNOWN-LIMITATIONS.md)

64U Manager is an independent desktop application with a browser interface that manages a Commodore 64 Ultimate. It runs a local Python server and opens its interface in your browser. It uses the device’s native REST and FTP services. Setup takes place on the PC and requires no C64U software installation or firmware changes.

> **Package withdrawal · 26 December 2026**
> The v1.1.0 and v1.1.1 release packages have been withdrawn from GitHub Releases. The original CC0 dedications remain in effect.

## What’s new in v1.1.2

- Organize physical and virtual drive assignments by drive number. Reserved physical slots remain protected offline.
- Browse remote archives, recover supported tape programs and work with D64, D71 and D81 images in Media Utilities.
- Use Quick Settings or C64U Menu Explorer. Apply supported changes temporarily before deciding whether to save to flash.
- Compare SID filter traces, save CSV measurements and explore illustrated tutorials from the Help system.

**Physical floppy testing deferred.** Even a directory read previously stalled on a 1541. See [untested operations and recovery precautions](KNOWN-LIMITATIONS.md#physical-floppy-drives) before connecting a drive. File-only image processing is a separate workflow.

## Features

- **BASIC Workshop** for Commodore BASIC V2. Edit, tokenize and reopen PRGs, insert PETSCII, and send programs to the C64.
- **Per-program configuration** in File Manager for supported launch settings. Existing CFG comments and manager metadata are preserved.

- **ROM Set 1 and ROM Set 2** in Settings save independent KERNAL, BASIC, Character, 1541, 1571 and 1581 choices. Select a factory ROM or a compatible registered ROM. Use **Refresh** after registration. Activation uses the native reboot workflow, and ROM changes are session-only.
- **Explore Disk** for D64, D71, D81, and DNP. Select multiple files and copy them directly between images. Rename, delete, upload, and download files, resolve duplicate filenames, and see remaining free blocks. Browse and create DNP subdirectories. Mounted images are protected and writes are verified before commit.
- **Integrated PDF viewer on Linux and Windows** for reading game manuals, instruction booklets, maps, and reference documents directly in File Manager. Open a PDF with **View** to read it in the app.
- **File Manager** for SD, USB, Temp, and Virtual Hard Drive storage, with file transfers, search, sorting, text editing, and file properties. Download individual files or create a ZIP from one or more folders. Cancel a download while it is being prepared.
- **Folder shortcuts and history** with Favorites and a list of the ten most recently opened, launched, mounted, or played files.
- **Disk and program actions** for creating blank D64, D71, D81 and DNP images, browsing disk directories, inspecting disk allocation, mounting images, running programs and cartridges, and playing SID files.
- **Drives** for mounting and ejecting disk images, choosing supported drive types and drive numbers, and controlling the emulated floppy drives.
- **Machine controls** include Reset C64 and Reboot C64 with optional virtual floppy ejection. Replacing a mounted disk requires confirmation. Running from an existing compatible mount preserves temporary writes.
- **Virtual Hard Drive** for mapping folders and DNP images to separately numbered partitions, applying changes, and saving the partition table through the C64U firmware.
- **File Manager** opens at startup. **Settings** follows Drives and combines quick controls, Profiles and remote shortcuts with 16 configuration categories. **About** includes System Information and Refresh.
- **Help** includes the complete offline 64U Manager User Manual.
- **Background installation** for Linux (SysVinit or systemd) and Windows x64 (Setup.exe). The service starts at boot and the installer opens the browser after setup. Bookmark http://localhost:64000/ for daily use.

## Screenshots

Select a capture to enlarge it. These are demonstration screens from the application.

| Drives | Remote archives | Media Utilities |
|---|---|---|
| [![Drives](Development/manual/drives.png)](Development/manual/drives.png) | [![Remote archive](Development/manual/remote-browse.png)](Development/manual/remote-browse.png) | [![Media Utilities](Development/manual/media.png)](Development/manual/media.png) |

| C64U Menu Explorer | Audio meters | Keyboard |
|---|---|---|
| [![Explorer](Development/manual/search.png)](Development/manual/search.png) | [![Audio](Development/manual/audio-output.png)](Development/manual/audio-output.png) | [![Keyboard](Development/manual/keyboard.png)](Development/manual/keyboard.png) |

## System requirements

- **Linux** with Python 3.10 or later and a desktop browser. Qualified on Linux with Firefox.
- **Windows x64** with a default desktop browser and a fixed NTFS installation drive. Windows Setup targets Windows 10 and 11 x64 and downloads Python directly from Python.org during installations and upgrades.
- A Commodore 64 Ultimate reachable from the PC. On the C64U, open **Menu → Network Services & Timezone** and set **Web Remote Control Service** and **FTP File Service** to **Enabled**. Web Remote Control Service provides the REST API used by 64U Manager. Device features were qualified with stock firmware 1.2.1.
- A free local port, normally 64000. Linux and Windows service installers require administrator access. See platform-specific dependencies in [Installation](INSTALL.md).
- The Mac kit requires a separate local source installation. Native hardware verification is pending.

## Experimental macOS Support

64U Manager now includes experimental support for Intel and
Apple Silicon Macs. We welcome feedback from the Mac community
to help us improve compatibility.

Please report successful installations, working features,
problems, and any unexpected behavior. Include your macOS
version and processor type when submitting feedback.

Your feedback will help us establish full macOS support.
Thank you for helping improve 64U Manager.

## Licensing from v1.1.2

64U Manager v1.1.2 is the first release under the [GNU General Public License, version 2 or any later version](LICENSE) (GPL-2.0-or-later). You may use, modify and redistribute the program under those terms. It comes without warranty. See the [source distribution instructions](source/DISTRIBUTION.md).

Prior [CC0 1.0](Development/licenses/CC0-1.0.txt) dedications remain in force for material already dedicated, including earlier versions of modified files. Unchanged CC0 files retain their own notices. Third-party components, fonts, assets and trademarks retain their respective terms. See [attribution](ATTRIBUTION.md) and the [withdrawal record](WITHDRAWALS.md).

## Community & Support

Join the official [64U Manager Reddit Community](https://www.reddit.com/r/64UManager/) for:

- Release announcements
- Technical support
- Bug reports
- Feature requests
- Tips and tutorials
- Hardware compatibility testing
- General discussion

Feedback and suggestions are always welcome.

## Documentation

- [Installation and first connection](INSTALL.md)
- [Windows installer build instructions](windows/BUILD-SERVICE.md)
- [User guide](USER-GUIDE.md)
- [Known limitations](KNOWN-LIMITATIONS.md)
- [Release notes](RELEASE-NOTES.md) and [Changelog](CHANGELOG.md)
- [Artwork, dependencies, and trademarks](ATTRIBUTION.md)

64U Manager is independent of Commodore and is not affiliated with, endorsed by, or sponsored by Commodore. Commodore and Commodore 64 Ultimate are used to identify the supported hardware. Trademarks belong to their respective owners.

For source builds, [VERSION](VERSION) sets the application and package version. From the full source tree, build a Linux installation archive with `python3 linux/build-package.py --output dist`, or follow the [Windows installer build instructions](windows/BUILD-SERVICE.md). Both builds generate SHA-256 checksums.

The package builders use [release-files.json](release-files.json) to enumerate the public payload. Review new files and their provenance before adding entries. Record SHA-256 for approved artwork and other approved assets. Keep device data, research, ROM images and private libraries outside the package trees. A passing build validates the manifest and bytes and does not establish distribution rights.
