# 64U Manager V1.1.0

<p align="center">
  <img src="Development/icons/64u-manager-logo-black.png" alt="64U Manager" width="420">
</p>

64U Manager is an independent browser-based application for Linux and Windows that manages a Commodore 64 Ultimate. It runs a local Python server and opens its interface in your browser. It uses the device’s native REST and FTP services. Setup takes place on the PC and requires no C64U software installation or firmware changes.

[Download 64U Manager](https://github.com/Harry64U/64U-Manager/releases/latest) · [Documentation](#documentation) · [Reddit Community](https://www.reddit.com/r/64UManager/)

<p align="center">
  <img src="screenshots/64U-Manager-v1.1.0-Silver-Blue-Showcase.gif" alt="Animated showcase of 64U Manager v1.1.0" width="100%">
</p>

## Features

- **BASIC Workshop** for Commodore BASIC V2. Edit, tokenize and reopen PRGs, insert PETSCII, and send programs to the C64.
- **Per-program configuration** in File Manager for supported launch settings. Existing CFG comments and manager metadata are preserved.

- **ROM Set 1 and ROM Set 2** in Settings save independent KERNAL, BASIC, Character, 1541, 1571 and 1581 choices. Select a factory ROM or a compatible registered ROM. Use **Refresh** after registration. Activation uses the native reboot workflow, and ROM changes are session-only.
- **Integrated Disk Editor** for D64, D71, D81, and DNP. Select multiple files and copy them directly between images. Rename, delete, upload, and download files, resolve duplicate filenames, and see remaining free blocks. Browse and create DNP subdirectories. Mounted images are protected and writes are verified before commit.
- **Integrated PDF viewer on Linux and Windows** for reading game manuals, instruction booklets, maps, and reference documents directly in File Manager. Open a PDF with **View** to read it in the app.
- **File Manager** for SD, USB, Temp, and Virtual Hard Drive storage, with file transfers, search, sorting, text editing, and file properties. Download individual files or create a ZIP from one or more folders. Cancel a download while it is being prepared.
- **Folder shortcuts and history** with Favorites, automatic last-folder restoration, and a list of the ten most recently opened, launched, mounted, or played files.
- **Disk and program actions** for creating blank D64, D71, D81 and DNP images, browsing disk directories, inspecting disk allocation, mounting images, running programs and cartridges, and playing SID files.
- **Drives** for mounting and ejecting disk images, choosing supported drive types and IEC addresses, and controlling the emulated floppy drives.
- **Machine controls** include Reset C64 and Reboot C64 with optional virtual floppy ejection. Mounting another image automatically ejects the current disk from the selected virtual floppy drive.
- **Virtual Hard Drive** for mapping folders and DNP images to separately numbered partitions, applying changes, and saving the partition table through the C64U firmware.
- **Dashboard** for Profiles, joystick input, video mode, Turbo Boost and remote control shortcuts.
- **Settings** for device configuration, REU, ROM sets, networking and connection preferences.
- **Help** includes the complete offline 64U Manager User Manual.
- **Background installation** for Linux (SysVinit or systemd) and Windows x64 (Setup.exe). The service starts at boot and the installer opens the browser after setup. Bookmark http://localhost:64000/ for daily use.

## Screenshots

Captured in Firefox at 120% zoom with demonstration data. The sample print job is an original fixture.

| | |
|---|---|
| [Dashboard](screenshots/dashboard.png) | [File Manager](screenshots/file-manager.png) |
| [Drives](screenshots/drives.png) | [Settings](screenshots/settings.png) |
| [Print Manager](screenshots/print-manager.png) | [BASIC Workshop](screenshots/basic-workshop.png) |
| [Help](screenshots/help.png) | [About](screenshots/about.png) |

## System requirements

- **Linux** with Python 3.10 or later and a desktop browser. Qualified on Linux with Firefox.
- **Windows x64** with a default desktop browser and a fixed NTFS installation drive. Windows Setup targets Windows 10 and 11 x64 and downloads Python directly from Python.org during first installation.
- A Commodore 64 Ultimate reachable from the PC. On the C64U, open **Menu → Network Services & Timezone** and set **Web Remote Control Service** and **FTP File Service** to **Enabled**. Web Remote Control Service provides the REST API used by 64U Manager. Device features were qualified with stock firmware 1.2.1.
- An available local port. The default address is http://localhost:64000/. Installation requires administrator access to register the service. No additional Python packages are required.

## Public domain dedication

The project owner dedicates the original project-owned 64U Manager source code, artwork, and documentation to the public domain under [CC0 1.0 Universal](LICENSE). Eligible source files carry the SPDX identifier `CC0-1.0`. Third-party material remains subject to its own terms, and trademark rights remain with their respective owners. See [Attribution](ATTRIBUTION.md) for details.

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

For source builds, [VERSION](VERSION) sets the application and package version. Build a Linux installation archive with `python3 linux/build-package.py --output dist`, or follow the [Windows installer build instructions](windows/BUILD-SERVICE.md). Both builds generate SHA-256 checksums.

The package builders use [release-files.json](release-files.json) to enumerate the public payload. Review new files and their provenance before adding entries. Record SHA-256 for approved artwork and other approved assets. Keep device data, research, ROM images and private libraries outside the package trees. A passing build validates the manifest and bytes and does not establish distribution rights.
