# 64U Manager 1.0.4

64U Manager is an independent browser-based application for Linux and Windows that manages a Commodore 64 Ultimate. It runs a local Python server and opens its interface in your browser. It uses the device’s native REST and FTP services. Setup takes place on the PC and requires no C64U software installation or firmware changes.

## Features

- **Recursive filename search** looks through the current folder and its subfolders. Filter by file type, see the path of each match, and open the containing folder.
- **Dual-pane Copy and Move** keeps source and destination visible, with drag and drop and transfer progress.
- **Printer Manager** configures the native printer, previews PNG pages, and exports selected pages directly to a single PDF.
- **Joystick Input and C64U Web Server** provide native joystick mode selection and a shortcut to the connected machine’s web interface.
- **Image preview** shares zoom, fit modes, and scrolling between File Manager and Printer Manager.

- **ROM Set 1 and ROM Set 2** in Settings. Save a KERNAL and separate 1541, 1571, and 1581 choices for both virtual drives. Use the built-in KERNAL or a compatible ROM registered through the native C64U menu, then choose **Refresh ROM List**. **Use This ROM Set** applies the saved choices and automatically reboots the C64 after confirmation. The green **Active ROM Set** indicator identifies the verified set. Both sets are independently configurable. ROM changes are session-only.
- **Integrated Disk Editor** for D64, D71, D81, and DNP. Select multiple files and copy them directly between images. Rename, delete, upload, and download files, resolve duplicate filenames, and see remaining free blocks. Browse and create DNP subdirectories. Mounted images are protected and writes are verified before commit.
- **Integrated PDF viewer on Linux and Windows** for reading game manuals, instruction booklets, maps, and reference documents directly in File Manager. Open a PDF with **View** to read it in the app.
- **File Manager** for SD, USB, Temp, and Virtual Hard Drive storage, with file transfers, search, sorting, text editing, and file properties. Download individual files or create a ZIP from one or more folders. Cancel a download while it is being prepared.
- **Folder shortcuts and history** with Favorites, automatic last-folder restoration, and a list of the ten most recently opened, launched, mounted, or played files.
- **Disk and program actions** for creating blank D64, D71, and D81 images, browsing disk directories, inspecting disk allocation, mounting images, running programs and cartridges, and playing SID files.
- **Drives** for mounting and ejecting disk images, choosing supported drive types and IEC addresses, and controlling the emulated floppy drives.
- **Machine controls** include Reset C64 and Reboot C64 with optional virtual floppy ejection. Mounting another image automatically ejects the current disk from the selected virtual floppy drive.
- **Virtual Hard Drive** for browsing native SoftIEC mappings, working inside DNP images, and creating blank DNP images.
- **Redesigned Settings** with Connection and REU panels above the two ROM panels. The REU control shows a clickable ON/OFF state beside Memory Size, with Refresh in the header.
- **Background installation** for Linux (SysVinit or systemd) and Windows x64 (Setup.exe). The service starts at boot and the installer opens the browser after setup. Bookmark http://localhost:64000/ for daily use.

## Screenshots

Captured at 120% Firefox zoom with sample data. The [User Guide screenshot index](USER-GUIDE.md#screenshot-index) also covers the dialogs and viewers.

### File Manager

![File Manager](screenshots/file-manager.png)

### Recursive filename search

![Recursive filename search](screenshots/recursive-search.png)

### Dual-pane Copy

![Dual-pane Copy](screenshots/dual-pane-copy.png)

### Dual-pane Move

![Dual-pane Move](screenshots/dual-pane-move.png)

### Disk Editor

![Disk Editor](screenshots/disk-editor.png)

### Drives

![Drives](screenshots/drives.png)

### Settings

![Settings](screenshots/settings.png)

### ROM Selection and Joystick Input

![ROM Selection and Joystick Input](screenshots/rom-selection-and-joystick.png)

### Printer Manager

![Printer Manager](screenshots/printer-manager.png)

### Image Preview

![Image Preview](screenshots/image-preview.png)

### Print Preview

![Print Preview](screenshots/print-preview.png)

### About

![About](screenshots/about.png)

## System requirements

- **Linux** with Python 3.10 or later and a desktop browser. Qualified on Linux with Firefox.
- **Windows x64** with a default desktop browser and a fixed NTFS installation drive. Windows Setup targets Windows 10 and 11 x64 and downloads Python directly from Python.org during first installation.
- A Commodore 64 Ultimate reachable from the PC. On the C64U, open **Menu → Network Services & Timezone** and set **Web Remote Control Service** and **FTP File Service** to **Enabled**. Web Remote Control Service provides the REST API used by 64U Manager. Device features were qualified with stock firmware 1.2.1.
- An available local port. The default address is http://localhost:64000/. Installation requires administrator access to register the service. No additional Python packages are required.

## Public domain dedication

The project owner dedicates the original project-owned 64U Manager source code, artwork, and documentation to the public domain under [CC0 1.0 Universal](LICENSE). Eligible source files carry the SPDX identifier `CC0-1.0`. Third-party material remains subject to its own terms, and trademark rights remain with their respective owners. See [Attribution](ATTRIBUTION.md) for details.

## Documentation

- [Installation and first connection](INSTALL.md)
- [Windows installer build instructions](windows/BUILD-SERVICE.md)
- [User guide](USER-GUIDE.md)
- [Known limitations](KNOWN-LIMITATIONS.md)
- [V1.0.4 release notes](RELEASE-NOTES.md) and [Changelog](CHANGELOG.md)
- [Artwork, dependencies, and trademarks](ATTRIBUTION.md)

64U Manager is independent of Commodore and is not affiliated with, endorsed by, or sponsored by Commodore. Commodore and Commodore 64 Ultimate are used to identify the supported hardware. Trademarks belong to their respective owners.
