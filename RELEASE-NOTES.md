# 64U Manager V1.0.2

## Integrated Disk Editor

Edit standard D64, D71, D81, and DNP images directly in File Manager. Select several Commodore files, copy them to the clipboard, and paste them into another supported image without manually extracting them. The editor also supports rename, delete, upload and download, and browsing and creating DNP subdirectories. It shows free blocks and asks how to handle duplicate filenames. Mounted floppy images and mapped DNP images are protected. The editor verifies staged writes before committing.

## Integrated PDF Viewer

Read game manuals, instruction booklets, maps, and reference documents directly in File Manager on Linux and Windows. Select **View** on a PDF. This feature was already available and is now prominently documented.

## Installation and machine controls

The background service starts automatically with Linux (SysVinit or systemd) and Windows. After installation, use http://localhost:64000/ in your browser. Windows x64 Setup opens the browser and closes on success. On first installation it downloads the pinned Python runtime from Python.org after approval and verifies its SHA-256 digest. Python and Microsoft runtime binaries are not bundled.

Use **Reset C64** to reset the machine while keeping mounted disks and the cartridge configuration. **Reboot C64** can also safely eject the virtual floppy disks first. When mounting another image, 64U Manager ejects the image in the selected virtual floppy drive before mounting the replacement.

See [installation instructions](INSTALL.md), the [User Guide](USER-GUIDE.md), and [known limitations](KNOWN-LIMITATIONS.md). Original project-owned material is dedicated under [CC0 1.0 Universal](LICENSE). 64U Manager is independent of Commodore and is not affiliated with or endorsed by Commodore.
