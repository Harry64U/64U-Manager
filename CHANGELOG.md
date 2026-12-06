# Changelog

## 1.0.4

- Added recursive filename search with file-type filtering, result paths, cancellation, and Open Containing Folder.
- Added dual-pane Copy and Move with independently browsable destinations, drag and drop, and transfer progress.
- Added Printer Manager with native printer settings, PNG preview, download, deletion, and direct multi-page PDF export.
- Added Joystick Input modes and a shortcut to the connected C64U’s native web server.
- Shared the zoomable image preview between File Manager and Printer Manager.
- Refined the shared theme, toolbar, settings layout, and notifications.

## 1.0.3

- Added independently configurable ROM Set 1 and ROM Set 2 for the KERNAL and virtual 1541, 1571, and 1581 drives. Refresh the list after registering custom ROMs through the native C64U menu.
- Added confirmed ROM activation with automatic reboot, active-set verification, mounted-disk protection, and rollback reporting. The activation paths keep settings session-only.
- Redesigned Settings with separate Connection, REU, and ROM groups, a clickable REU ON/OFF status control, and consistent controls and typography. The verified ROM set is marked directly on its panel.

- Refined sidebar navigation, drive header alignment, and Reset and Reboot confirmation dialogs.

## 1.0.2

- Extended the disk directory viewer into a Disk Image Editor for standard D64, D71, and D81 images, with direct image-to-image copying and verified writes. DNP support adds subfolder navigation and creation, allocation-map free-block reporting, and file transfers between DNP and floppy images.

- Added duplicate filename resolution, free-block reporting, and staged verification for Disk Editor uploads and clipboard transfers.
- Added native Reset C64 and Reboot C64 controls, optional virtual floppy ejection on reboot, and automatic ejection when mounting another image.
- Added installed background services for Linux and Windows x64, with automatic boot startup and the default browser address http://localhost:64000/. The Windows installer opens the browser and closes automatically on success.

### Existing feature now documented

- **Integrated PDF viewer on Linux and Windows.** Use **View** in File Manager to read game manuals, instruction booklets, maps, and reference documents inside 64U Manager. PDF viewing was already available before V1.0.2 and is now listed in the feature overview and user guide.

## 1.0.1

- Added a separate portable Windows x64 download with first-run portable Python setup, silent startup, and a Stop launcher. Connection settings travel with the extracted folder. The Linux downloads remain available.

- Anchored the sidebar to the viewport and gave the main panels independent scrolling. The connection indicator and Reboot C64 stay aligned across all four pages.
- Matched all six sidebar boxes in size, spacing, and border thickness. The connection label now uses the same font weight as inactive navigation buttons.
- Updated Reboot C64 to use Logo Red and a neutral default border in the sidebar and confirmation dialog. The sidebar border stays steady while Drives loads or refreshes.
- Clarified the C64U network service settings and refreshed the README screenshots.

## 1.0.0

Initial public release.

- Linux desktop launcher with the 64U Manager icon, automatic local server startup, and default browser handoff.
- Persistent C64U address and configurable localhost port, with reconnection and occupied-port handling.
- Graphical File Manager with SD and USB browsing, verified file transfers, text editing, date sorting, disk directory browsing, and supported program and media launch.
- Blank D64, D71, and D81 creation with configurable image names, disk labels, and IDs.
- ZIP downloads for one or more folders, with cancellation that stops preparation and cleans up the incomplete archive.
- Compact File Manager properties with consistent modification dates and disk labels, IDs, and allocation counts for supported images.
- Favorite Folders, automatic last-folder restoration, and a ten-item Recent Files history stored locally in the browser.
- Coordinated page accents, rounded controls and notifications, and an About page with release version, CC0 dedication, and independent-project statement.
- Eight-position IEC Drives page for emulated drive management and native SoftIEC status.
- Confirmed **Reboot C64** from the sidebar, with a brief notification and automatic drive-status refresh.
- Virtual Hard Drive file access for directory-backed and DNP partitions, with native USR binary storage and blank DNP creation.
- One Settings page with separate Connection and RAM Expansion Unit (REU) panels. REU status, enablement, and memory size use stock REST.
