# Changelog

## v1.1.2

- Filter Characterization supports a single sweep or a full diagnostic cycle, live progress and timestamped CSV logs.
- Media Utilities supports D64, D71 and D81 images, tape conversions and cartridge files. Physical floppy, cartridge and Datasette workflows still require hardware verification.
- SID diagnostics run one check or one full cycle. Sampled filter sweeps save measurements to CSV. C64U Menu Explorer lists firmware categories and links to available editors. Hardware-dependent changes await physical verification.
- SID tests use separate startup, capture, routing and recovery deadlines. The native watchdog still mutes the SID when contact is lost.
- Settings titles and action buttons wrap on narrow screens. Shared controls and recommendation tables have more space for text.
- Physical drive reservations persist on the Manager PC. Use Options on a numbered drive slot to change its assignment or settings.
- Physical floppy panels include Directory and Format. Load or run a selected PRG from a disk directory. Formatting requires confirmation and a directory check.
- The experimental physical reader uses separate IEC timeouts, scoped read cancellation and a persistent lock when recovery cannot be verified. Tested in emulation only.

## v1.1.1

- Guided Setup reviews your system without changing it. Recommendations and usage profiles preview changes. Backup and Recovery identifies excluded settings and checks restored values.
- SID Settings explains recommended mappings and physical defaults. Maximum Voices remains experimental.
- SID Diagnostics includes individual voices, physical and virtual sources, separate filter characterization, CSV and HTML reports, and improved watchdog and recovery reporting.
- A suspect filter reading calls for review. Analog variation and the measurement floor can affect results. See [Known limitations](KNOWN-LIMITATIONS.md) and the [User Guide](USER-GUIDE.md).

## v1.1.0

- Dashboard brings together Profiles, quick controls, Remote Control and Remote Joystick.
- Profiles use C64U internal SD storage. Restore validates dependencies and checks session settings through hardware readback.
- Remote Control supports native video, optional stereo audio, keyboard and USB joystick input. Remote Joystick sends joystick input without streaming.
- Virtual floppy loading provides continuous folder navigation and automatic drive-type selection.
- Print Manager includes a native Printer Test. Help includes the 14-topic offline User Manual.
- Both installers validate the reviewed release manifest and retain the required third-party notices.

Versions 1.0.0 through 1.0.7 were early development releases. The v1.0.8 development line became 1.1.0.

## Early development

## v1.0.7

- Settings brings joystick input, video mode and session-only Turbo Boost together above categorized device controls. Expanded panels cover audio and speaker mixing, SID, video, controller, lighting, network and modem settings. The panels identify settings that are read-only or saved to C64U flash.
- The per-program CFG editor groups overrides into 12 categories. Save Configuration updates the CFG file. Load Config and Load and Run apply selected overrides to the current session. Use Current Setting leaves the corresponding device value alone.
- ROM Sets and the CFG editor now include qualified BASIC and character ROM selections. Both ROM Sets also retain KERNAL and floppy-drive ROM choices. The application uses the native reboot workflow when a system ROM change requires it.
- Print Manager includes an integrated, zoomable preview alongside print jobs and printer settings. File Manager has a consolidated toolbar and a silent Clear Recent Files action. Drive dialogs use shared controls and show routine operations without progress or success popups.
- Screen accents can be set individually in Settings and are saved in the browser. About opens over the current page, and System Information appears in Settings. BASIC Workshop uses a solid PETSCII block cursor.

## 1.0.6

- Added BASIC Workshop with a 40 × 25 editor, BASIC V2 PRG tokenization, PETSCII character input and C64 program controls.
- Added folder and DNP partition management and native partition persistence for the Virtual Hard Drive.
- Added per-program CFG editing and reorganized Settings, Advanced Settings, and sidebar navigation.
- Refined File Manager listings, printer path handling and shared interface styling.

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
