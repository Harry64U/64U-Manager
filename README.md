# 64U Manager 1.0.1

64U Manager is an independent desktop application for Linux and portable Windows that manages a Commodore 64 Ultimate. It runs a local Python server and opens its interface in your browser. It uses the device’s native REST and FTP services. Setup takes place on the PC and requires no C64U software installation or firmware changes.

## Features

- **File Manager** for SD, USB, Temp, and Virtual Hard Drive storage, with file transfers, search, sorting, text editing, and file properties. Download individual files or create a ZIP from one or more folders. Cancel a download while it is being prepared.
- **Folder shortcuts and history** with Favorites, automatic last-folder restoration, and a list of the ten most recently opened, launched, mounted, or played files.
- **Disk and program actions** for creating blank D64, D71, and D81 images, browsing disk directories, inspecting disk allocation, mounting images, running programs and cartridges, and playing SID files.
- **Drives** for mounting and ejecting disk images, choosing supported drive types and IEC addresses, and controlling the emulated floppy drives.
- **Reboot C64** in the sidebar, available from every page with confirmation. The app refreshes drive status after the native machine reboot.
- **Virtual Hard Drive** for browsing native SoftIEC mappings, working inside DNP images, and creating blank DNP images.
- **Settings** with separate Connection Settings and REU Settings panels for reconnecting, changing the local server port, and managing REU status, enablement, and memory size.
- **Linux desktop launcher and portable Windows launcher** with saved connection settings and a configurable localhost port. The **About** page shows the version, CC0 dedication, and independent-project statement.

## Screenshots

64U Manager V1.0.1 at 120% Firefox zoom, showing sample files and drive assignments.

### File Manager — folders and file types

![File Manager showing sample folders and files with their type, modification date, and size](screenshots/file-manager.png)

### Drives — virtual floppy drives and Virtual Hard Drive

![Drives page showing two mounted virtual floppy images, a Virtual Hard Drive partition, and unassigned IEC positions](screenshots/drives.png)

### Settings — connection and REU controls

![Settings page showing empty connection fields and the REU controls](screenshots/settings.png)

### About — version and public domain dedication

![About page showing version 1.0.1, the CC0 dedication, and the non-affiliation statement](screenshots/about.png)

## System requirements

- **Linux** with Python 3.10 or later and a desktop browser. Qualified on Linux with Firefox.
- **Windows x64** with a default desktop browser and a writable folder or USB stick. The portable edition targets Windows 10 and 11 and downloads portable Python directly from Python.org at first launch. Owner testing on x64 Windows confirmed automatic setup, silent startup, direct USB use and clean shutdown. The exact Windows version and build were unrecorded.
- A Commodore 64 Ultimate reachable from the PC. On the C64U, open **Menu → Network Services & Timezone** and set **Web Remote Control Service** and **FTP File Service** to **Enabled**. Web Remote Control Service provides the REST API used by 64U Manager. Device features were qualified with stock firmware 1.2.1.
- An available local port. The default is 8765. Installation requires no root access or additional Python packages.

## Public domain dedication

The project owner dedicates the original project-owned 64U Manager source code, artwork, and documentation to the public domain under [CC0 1.0 Universal](LICENSE). Eligible source files carry the SPDX identifier `CC0-1.0`. Third-party material remains subject to its own terms, and trademark rights remain with their respective owners. See [Attribution](ATTRIBUTION.md) for details.

## Documentation

- [Installation and first connection](INSTALL.md)
- [Portable Windows](windows/WINDOWS-PORTABLE.md)
- [User guide](USER-GUIDE.md)
- [Known limitations](KNOWN-LIMITATIONS.md)
- [Initial release features](CHANGELOG.md)
- [Artwork, dependencies, and trademarks](ATTRIBUTION.md)

64U Manager is independent of Commodore and is not affiliated with, endorsed by, or sponsored by Commodore. Commodore and Commodore 64 Ultimate are used to identify the supported hardware. Trademarks belong to their respective owners.
