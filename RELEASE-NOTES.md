# 64U Manager V1.0.3

## ROM Set 1 and ROM Set 2

Save two independent ROM sets in **Settings**. Each set includes a KERNAL and separate 1541, 1571, and 1581 selections that apply to both virtual floppy drives. Choose **Built-in Standard** for the built-in KERNAL, or choose a compatible ROM registered on your C64U. Custom ROMs, including JiffyDOS and KERNAL color variants, must already be available through the native C64U menu. Use **Refresh ROM List** after registering a ROM.

Choose **Use This ROM Set** and confirm. 64U Manager applies the selected ROMs, automatically reboots the C64, and verifies the result. A green **Active ROM Set** indicator marks the verified set. Saving selections alone leaves the running machine unchanged. Activation requires both virtual floppy drives to be empty. Changes apply to the current session and are never saved to the C64U’s Flash configuration. The release contains no ROM images.

## Redesigned Settings

Settings now separates connection and REU controls from the two ROM panels. The REU status control displays **ON** or **OFF** and remains clickable. Memory Size and Refresh stay alongside it. ROM activation includes a confirmation, a progress dialog, and recovery reporting if verification fails. Sidebar navigation and the Reset and Reboot confirmation dialogs also have updated styling.

## File Manager, Disk Editor, and PDF viewer

Edit D64, D71, D81, and DNP images directly in File Manager. Copy files between images, manage DNP subfolders, resolve duplicate filenames, and check free blocks. The editor protects mounted images and verifies staged writes before committing them.

Read game manuals, instructions, maps, and reference documents in the integrated PDF viewer on Linux and Windows. Open a PDF with **View** in File Manager.

See [installation and upgrade instructions](INSTALL.md), the [User Guide](USER-GUIDE.md), and [known limitations](KNOWN-LIMITATIONS.md). Original project-owned material is dedicated under [CC0 1.0 Universal](LICENSE). 64U Manager is independent of Commodore and is not affiliated with or endorsed by Commodore.
