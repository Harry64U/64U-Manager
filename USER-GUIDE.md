# 64U Manager user guide

## File Manager

Choose a storage volume, then double-click folders to open them. Use **Up** or the breadcrumb path to go back. Search by filename, filter by type, or click a column header to sort. Click a file to select it, Ctrl-click to select additional files, or Shift-click to select a range.

Use **Actions** or right-click a selection for the commands available to it. You can create folders, upload files with the picker or drag and drop, download files, and copy, move, rename, duplicate, or delete items on writable storage. **Duplicate** creates a verified backup in the same folder and adds a number if the backup name already exists. **Refresh** rereads the current folder and checks available volumes.

### Download files or folders

Select one file and choose **Download to PC** to receive that file directly. Select one folder, multiple folders, or a combination of files and folders to receive one ZIP archive that preserves the folder structure. While **Preparing download** is visible, choose **Cancel** to stop the transfer and archive preparation. The application discards the incomplete archive and leaves the source files in place.

### Favorites and recent locations

- **Favorites** bookmarks folders on available storage volumes. Choose **Add Current Folder**, then select a bookmark to open it directly. **Manage Favorites** lets you rename, move, and remove bookmarks. Removing a bookmark leaves the folder intact.
- File Manager reopens the last folder it successfully opened. If the folder or storage volume is unavailable, it opens the normal default location.
- **Recent Files** lists up to ten successfully opened, launched, mounted, or played files, with the most recent first. Selecting an entry opens its folder and highlights the file. **Clear Recent Files** clears the list and leaves the files intact.

Favorites, the last folder, and recent files are stored in the browser profile for the local address and port you use to open 64U Manager. A different browser profile, hostname, or port has its own history. On Windows, those entries stay with the browser when you move the portable app to another computer.

### Create a blank floppy disk image

In a writable folder, choose **Create Blank Disk Image** from **Actions** or the right-click menu. Select **D64** for a 1541, **D71** for a 1571, or **D81** for a 1581. Enter a filename, a disk label of up to 16 characters, and a two-character disk ID using letters or digits. The selected format sets the filename extension. The new image appears in the current folder after formatting. Existing files are protected against replacement, and the action is unavailable in read-only locations and inside DNP partitions.

### View, edit, and run files

**Properties**, where offered, shows file information in a compact dialog. Modified dates use the same MM/DD/YYYY h:mm AM/PM format as the list. For D64, D71, and D81 images, Properties also shows the drive type, disk label and ID, and used, free, and total usable blocks where the allocation map can be read.

- Open TXT or CFG with **View (Edit)**. The viewer starts in read-only mode. On writable storage, choose **Edit** to make changes, **Save** to update the original, or **Save As** to create a file under a different name in the same folder. 64U Manager displays CFG contents as text.
- Open supported PDF and image files with **View**.
- Double-click a D64, D71, or D81 image, or choose **View Directory**, to browse its directory. Use **Load Read-Write** or **Load Read-Only** to mount a supported image.
- Choose **Load and Run** for a PRG or supported D64, D71, or D81 image. For disk images, 64U Manager prefers an empty compatible drive and asks before replacing an occupied one. The disk must contain a program that can be started by the usual Commodore wildcard load.
- Use **Launch Cartridge** for a CRT or **Play SID** for SID music. Explicit launch actions can restart the C64. Ordinary file operations and mounting alone leave the running program in place.

## Reboot the C64

Choose **Reboot C64** above the connection indicator and confirm. The native C64U reboot ends the running program, clears a temporarily launched CRT, and restores the configured cartridge, if any. With no configured cartridge, the C64 returns to BASIC. 64U Manager refreshes drive status afterward and leaves the PC server running. The C64U firmware manages mounted disks through the reboot and 64U Manager leaves saved settings and files intact.

## Drives

The Drives page shows IEC positions 8–15. **Virtual Floppy Drive A** and **Virtual Floppy Drive B** show their enabled state, current IEC address and drive model, and any mounted image. Use **Load** to pick an image and its access mode, or **Eject** to remove it. Eject the image before changing the drive model, address, or enabled state. Choose **Refresh Drives** to reread the hardware status.

## Virtual Hard Drive

In **Drives**, the Virtual Hard Drive panel shows the mappings reported by native SoftIEC. The read-only ON/OFF indicator reflects the firmware-reported SoftIEC state. Its partition dropdown displays the mapped paths and numbers. Use **Drive Number** to select an available address supported by the firmware. **Create DNP** formats a blank DNP file in the selected writable folder.

To work with files, select **Virtual Hard Drive** in the File Manager’s storage dropdown and open a partition. Double-click a DNP file within a mapped folder or select **Open DNP** to browse its contents. You can transfer supported files between DNP, SD, and USB. For example, copying `GAME.D64` into a DNP stores its original bytes as `GAME.D64.usr`. Use the native C64U menu to add, remove, or save partition mappings.

## Settings

The Settings page contains separate Connection Settings and REU Settings panels. The connection status indicator remains in the sidebar.

### REU Settings

Open **Settings** and use **REU Settings** to check the current state and configured memory size. 64U Manager reads these values from the C64U and leaves them as configured at startup. Use the switch to turn the REU on or off and **Memory Size** to choose a size advertised by the device. **Refresh** rereads both settings. Use the native C64U menu to load or save an REU image or manage GeoRAM mode.

### Connection Settings

On the C64U, open **Menu → Network Services & Timezone** and set **Web Remote Control Service** and **FTP File Service** to **Enabled**. Web Remote Control Service provides the REST API used by 64U Manager. See [C64U network services](INSTALL.md#c64u-network-services) for setup.

Open **Settings** and use **Connection Settings** to enter a different C64U IPv4 address, change the local server port, or reconnect. The default port is 8765. On Linux, 64U Manager stores both values in `$XDG_CONFIG_HOME/c64ue/connection.json`, normally `~/.config/c64ue/connection.json`. On portable Windows, it stores them in `Data/connection.json` beside the launcher. The server binds to localhost.

## About

Open **About** to see the application version, its CC0 1.0 Universal dedication, and its independent-project statement.
