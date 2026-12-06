# Known limitations

These limits reflect the stock Commodore 64 Ultimate firmware used for qualification, version 1.2.1.

## Storage and file types

- 64U Manager uses anonymous FTP through **FTP File Service** and the native REST API through **Web Remote Control Service**. See [C64U network services](INSTALL.md#c64u-network-services) for setup. Factory Flash is read-only in 64U Manager. Available storage volumes depend on what the device exposes.
- FTP modification times follow the device clock. Missing or invalid times appear blank.
- Stock REST and FTP do not expose reliable total, used, or free space for the storage volumes and directory-backed SoftIEC mappings checked. The File Manager can display individual file sizes. Disk Editor free blocks describe allocation inside the image. For DNP images, the count applies to the entire image, including when browsing a subdirectory.
- Inside a DNP, stock FTP reports individual file sizes in allocated blocks. Commodore filename stems are limited to 16 characters. Native writes use PRG, SEQ, or USR files. A transfer of another file type into a DNP stores the original bytes as USR when the complete filename fits. Its displayed name can change case, and the native `.usr` suffix remains when copied out.
- The text viewer edits UTF-8 files with or without a byte-order mark, and UTF-16 files with a byte-order mark. CFG files are editable as plain text. Applying native configuration files is a factory-menu operation.
- Blank D64, D71, and D81 images can be created on writable host storage. The stock formatter sets the disk label and 64U Manager sets the requested disk ID before publishing the image. Blank floppy image creation is unavailable in read-only locations and inside DNP images.
- Disk properties use the image’s allocation map and omit counts that cannot be read reliably, including allocation counts for extended-track D64 variants.
- The Disk Editor supports standard writable D64, D71, D81, and DNP images. Extended D64 and images with sector error tables remain viewable. Editing supports closed PRG, SEQ, and USR files. Locked files cannot be modified, and mapped DNP or mounted floppy images must be released before editing. Mounting additionally supports G64 and G71 on compatible emulated drives. Explicit launch actions can reset the C64 program.

## Drives and SoftIEC

- Stock REST reports the emulated floppy drives and Software IEC. Physical external IEC devices are configured on the devices themselves and do not appear as detected drives in 64U Manager. Unreported positions appear **Unassigned**.
- Stock drive status omits the write-protection mode of mounted floppy images. 64U Manager can display the selected mode for mounts it knows about. Otherwise it displays **Access Not Reported**.
- SoftIEC status reports partition numbers and paths. 64U Manager uses those fields as labels because custom partition names are unavailable through the status endpoint.
- Stock REST cannot add or remove SoftIEC partition mappings. Use the native factory menu to manage mappings and save them as defaults. **Create DNP** creates a file and leaves partition mappings unchanged.

## ROM sets

- The C64U exposes the built-in KERNAL and compatible files registered in internal Flash. Register custom ROMs using the native menu. 64U Manager does not install ROM files or write settings to Flash.
- Activation requires empty virtual floppy drives and restarts the C64. A physical power cycle returns to the device's saved configuration.
- The app checks the visible KERNAL bytes and firmware-reported drive ROM names. Stock REST cannot detect a temporary drive ROM loaded outside the app.

## REU and platform

- Stock REST exposes REU enablement and configured memory size. Loading and saving plain REU images and managing GeoRAM mode remain factory-menu operations. 64U Manager applies REU settings for the current device session.
- The Windows service installer targets Windows 10 and 11 x64. The owner previously verified the V1.0.2 Windows service installer on physical hardware. V1.0.4 Windows installation and Linux startup after a physical reboot still require owner qualification.

## Keyboard focus styling

In V1.0.4, keyboard-focused buttons can show an accent outline outside the existing border. The next development version should use a single accent border and retain a clearly visible keyboard focus indicator.
