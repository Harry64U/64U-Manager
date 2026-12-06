# 64U Manager user guide

## File Manager

Choose a storage volume, then double-click folders to open them. Use **Up** or the breadcrumb path to go back. Search by filename, filter by type, or click a column header to sort. Click a file to select it, Ctrl-click to select additional files, or Shift-click to select a range.

Use **Actions** or right-click a selection for the commands available to it. You can create folders, upload files with the picker or drag and drop, download files, and copy, move, rename, duplicate, or delete items on writable storage. **Duplicate** creates a verified backup in the same folder and adds a number if the backup name already exists. **Refresh** rereads the current folder and checks available volumes.

### Search the current folder and subfolders

Type a partial filename in **Search for Filename**. Matching ignores case and covers subfolders of the current directory. At a volume root, it covers the whole volume. Use **All File Types** to narrow the results. Use the **Path** column to distinguish matching names, or select **Open Containing Folder** from the result’s actions. **Cancel Search** stops the scan and shows matches already collected. The **×** clears the query and brings back the original file list.

### Copy and move between folders

Choose **Copy** or **Move** from the selected files’ actions. The source pane keeps the selection visible while you browse the destination independently. Use **Copy to Destination**, **Move to Destination**, or drag the selection to the destination pane or a folder. Review any conflicts before continuing. Both panes stay open while the progress area reports processed items and remain available for review after the transfer. Choose **Close** when finished.

### View images

Select a supported image and choose **View**. The toolbar offers **Zoom Out**, **Zoom In**, **Fit to Window**, **Fit to Width**, and **100%**. Type a percentage directly or scroll over the percentage field to adjust zoom by 10 points. Scroll inside the image area to inspect larger images.

### Read game manuals, maps, and other PDFs

On Linux and Windows, select a `.pdf` file in File Manager and choose **View** from **Actions** or the right-click menu. The document opens inside 64U Manager, so you can read game manuals, instruction booklets, maps, and reference documents alongside your C64 files without downloading a separate copy first. The integrated viewer uses your browser’s built-in PDF support.

### Download files or folders

Select one file and choose **Download to PC** to receive that file directly. Select one folder, multiple folders, or a combination of files and folders to receive one ZIP archive that preserves the folder structure. While **Preparing download** is visible, choose **Cancel** to stop the transfer and archive preparation. The application discards the incomplete archive and leaves the source files in place.

### Favorites and recent locations

- **Favorites** bookmarks folders on available storage volumes. Choose **Add Current Folder**, then select a bookmark to open it directly. **Manage Favorites** lets you rename, move, and remove bookmarks. Removing a bookmark leaves the folder intact.
- File Manager reopens the last folder it successfully opened. If the folder or storage volume is unavailable, it opens the normal default location.
- **Recent Files** lists up to ten successfully opened, launched, mounted, or played files, with the most recent first. Selecting an entry opens its folder and highlights the file. **Clear Recent Files** clears the list and leaves the files intact.

Favorites, the last folder, and recent files are stored in the browser profile for the local address and port you use to open 64U Manager. A different browser profile, hostname, or port has its own history. On Windows, those entries stay with the browser when you move the portable app to another computer.

### Create a blank floppy disk image

In a writable folder, choose **Create Blank Disk Image** from **Actions** or the right-click menu. Select **D64** for a 1541, **D71** for a 1571, or **D81** for a 1581. Enter a filename, a disk label of up to 16 characters, and a two-character disk ID using letters or digits. The selected format sets the filename extension. The new image appears in the current folder after formatting. Existing files are protected against replacement, and the action is unavailable in read-only locations and inside DNP partitions.

### Edit a disk image

Open a standard writable D64, D71, or D81 with **Disk Editor**, or double-click it. Read-only layouts use **View Directory**. The disk window shows the remaining free blocks. Click a file to select it, Ctrl-click to select several, or Shift-click to select a range. Right-click selected files for **Copy to Clipboard**, **Rename**, **Download to PC**, or **Delete**, depending on the selection. Right-click empty space for **Paste from Clipboard** when a file can be pasted, **Upload from PC** on writable images, or **Refresh Directory** to reload the listing. Confirm before deleting selected files.

To copy directly between images, select the source files and choose **Copy to Clipboard**. Close the source window, then right-click the destination image and choose **Paste into Disk Image**. You can also open the destination and right-click empty space and choose **Paste from Clipboard**. To copy from File Manager into an image, select files, choose **Copy**, then **Copy to Clipboard**. To copy files out, choose **Copy to Clipboard** in the disk window and use **Paste** in the destination File Manager folder. Clipboard transfers need no manual extraction or intermediate files on the PC. When a paste or upload finds an existing filename, choose **Replace**, **Skip**, or **Cancel**. For a batch, **Replace All** or **Skip All** applies to the current and remaining conflicts. Cancel leaves the image unchanged. An approved replacement counts the blocks released by the original file. The editor verifies the staged image before committing any changes.

Editing supports standard-size images and closed PRG, SEQ, and USR files. Mounted images must be ejected safely before editing. Extended D64 images and images with sector error tables remain viewable. Files whose Commodore names cannot be represented on the PC are exported as P00, S00, or U00 transfer files, which retain the original name and payload when imported again.

For a DNP virtual hard drive image, choose **Disk Editor** from its context menu. Double-click a directory inside the editor to open it, choose **Parent Folder** to return to its parent, or right-click empty space and choose **New Folder** to create a subdirectory. The current folder path appears above the directory. The free-block count is for the whole DNP image. Copy and paste files between DNP folders or between DNP, D64, D71, and D81 images. DNP images mapped to the Virtual Hard Drive are viewable in the editor. Remove the native mapping before editing the image.

### View, edit, and run files

**Properties**, where offered, shows file information in a compact dialog. Modified dates use the same MM/DD/YYYY h:mm AM/PM format as the list. For D64, D71, and D81 images, Properties also shows the drive type, disk label and ID, and used, free, and total usable blocks where the allocation map can be read.

- Open TXT or CFG with **View (Edit)**. The viewer starts in read-only mode. On writable storage, choose **Edit** to make changes, **Save** to update the original, or **Save As** to create a file under a different name in the same folder. 64U Manager displays CFG contents as text.
- Open supported image files with **View**.
- Double-click a D64, D71, or D81 image, or choose **Disk Editor** or **View Directory**, to browse its directory. Use **Load Read-Write** or **Load Read-Only** to mount a supported image.
- Choose **Load and Run** for a PRG or supported D64, D71, or D81 image. For disk images, 64U Manager prefers an empty compatible drive. If the selected drive is occupied, it ejects that image and waits for successful ejection before mounting, including when remounting the same image. The disk must contain a program that can be started by the usual Commodore wildcard load.
- Use **Launch Cartridge** for a CRT or **Play SID** for SID music. Explicit launch actions can restart the C64. Ordinary file operations and mounting alone leave the running program in place.

## Configure and switch ROM sets

In **Settings**, choose a C64 KERNAL and a 1541, 1571, and 1581 ROM in each of **ROM Set 1** and **ROM Set 2**. Select **Save ROM Set** in each panel to remember its choices locally. Saving does not change the C64U or reboot it.

Either set can use **Built-in Standard** as its KERNAL, or choose a KERNAL file exposed by the connected C64U, including an installed color variant. Select standard or alternate drive ROMs independently for each model. Each drive selection applies to both virtual floppy drives. The firmware shares one drive ROM file list across models, so choose custom drive ROMs only for their intended model. The app checks file size and excludes filenames that explicitly identify a different model.

Custom ROMs must first be loaded through the native C64U menu to register them in internal Flash. After registering a ROM, select **Refresh ROM List** to update both panels. The dropdowns list the built-in choices and compatible ROMs exposed by the firmware from its internal Flash ROMs directory.

The green **Active ROM Set** indicator in Settings identifies the verified set. The active indicator is read-only. Choose **Use This ROM Set** on the inactive panel. Both panels offer this action when neither saved set matches the verified state. Activation applies that panel's saved values. Eject all mounted virtual floppy disks and let any pending writes finish, then confirm **Activate & Reboot**. 64U Manager automatically restarts the C64 and keeps the progress dialog visible during verification. The app checks the visible KERNAL bytes, the configured ROM selections, and the ROM names reported by enabled drives. Stock REST cannot detect a temporary drive ROM loaded outside 64U Manager. Switching applies for the current C64U session and does not save to Flash.

## Reset or reboot the C64

Choose **Reset C64** in the sidebar and confirm to reset the running C64 while keeping the cartridge configuration and mounted disks. Choose **Reboot C64** for a full machine reboot. The confirmation offers **Eject Virtual Floppy Disks & Reboot C64**, **Reboot Only**, and **Cancel**. The eject option safely removes images from both virtual floppy drives before rebooting and stops if ejection fails. Reboot clears a temporarily launched CRT and restores the configured cartridge, if any. 64U Manager refreshes drive status afterward and leaves the PC service running.

## Drives

The Drives page shows IEC positions 8–15. **Virtual Floppy Drive A** and **Virtual Floppy Drive B** show their enabled state, current IEC address and drive model, and any mounted image. Use **Load** to pick an image and its access mode, or **Eject** to remove it. Eject the image before changing the drive model, address, or enabled state. Choose **Refresh Drives** to reread the hardware status.

## Virtual Hard Drive

In **Drives**, the Virtual Hard Drive panel shows the mappings reported by native SoftIEC. The read-only ON/OFF indicator reflects the firmware-reported SoftIEC state. Its partition dropdown displays the mapped paths and numbers. Use **Drive Number** to select an available address supported by the firmware. **Create DNP** formats a blank DNP file in the selected writable folder.

To work with files, select **Virtual Hard Drive** in the File Manager’s storage dropdown and open a partition. Double-click a DNP file within a mapped folder or select **Open DNP** to browse its contents. You can transfer supported files between DNP, SD, and USB. For example, copying `GAME.D64` into a DNP stores its original bytes as `GAME.D64.usr`. Use the native C64U menu to add, remove, or save partition mappings.

## Settings

Connection and RAM Expansion Unit (REU) appear above the ROM Set 1 and ROM Set 2 panels. The connection status indicator remains in the sidebar.

### RAM Expansion Unit (REU)

Open **Settings** and use **RAM Expansion Unit (REU)** to check the current state and configured memory size. 64U Manager reads these values from the C64U and leaves them as configured at startup. Select the **ON/OFF** status control to turn the REU on or off and **Memory Size** to choose a size advertised by the device. **Refresh** rereads both settings. Use the native C64U menu to load or save an REU image or manage GeoRAM mode.

### Connection

On the C64U, open **Menu → Network Services & Timezone** and set **Web Remote Control Service** and **FTP File Service** to **Enabled**. Web Remote Control Service provides the REST API used by 64U Manager. See [C64U network services](INSTALL.md#c64u-network-services) for setup.

Open **Settings** and use **Connection** to enter a different C64U IPv4 address, change the local server port, or reconnect. The default port is 64000 and the standard address is http://localhost:64000/. The installed service saves connection settings under `/var/lib/64u-manager/` on Linux and `%ProgramData%\64U-Manager\` on Windows. The server binds to localhost and continues running after you close the browser.

### Joystick Input

Under **Joystick Settings**, choose **Normal**, **Swap Joysticks**, **WASD Port 1**, or **WASD Port 2**. The active mode is green. When swapped mode is active, its button reads **Swapped**. Choose **Refresh** to read the current firmware setting again. These controls neither reboot the machine nor save settings to Flash.

Use **C64U Web Server** in the sidebar to open the connected unit’s native web interface in a new tab.

## Printer Manager

Use **Printer Settings** to choose the printer mode, device number, emulation, output format, and output path on the connected C64U. Use **Browse** for the destination directory and **Save** to change the filename prefix. Select one or more generated pages in **Print Jobs** to download or delete them.

### Print preview and PDF export

In Printer Manager, select a generated PNG and choose **Preview**. Use **Zoom Out**, **Zoom In**, **Fit to Window**, **Fit to Width**, or **100%**. Scroll the preview to inspect a page larger than the window.

Select one or more PNG pages and choose **Save as PDF** to download one PDF in list order. It uses the same browser download workflow as **Download**. In Firefox, enable **Always ask you where to save files** in the browser's download settings to choose the folder and filename or cancel in the save dialog. If Firefox saves PDFs without prompting, set **Portable Document Format (PDF)** to **Save File** in Firefox’s Applications list. You can also cancel while the PDF is being prepared.

## About

Open **About** to see the application version, its CC0 1.0 Universal dedication, and its independent-project statement.

## Screenshot index

All captures use the V1.0.4 interface and sample data.

### File Manager and viewers

- [File Manager](screenshots/file-manager.png)
- [Recursive filename search](screenshots/recursive-search.png)
- [Dual-pane Copy](screenshots/dual-pane-copy.png)
- [Dual-pane Move](screenshots/dual-pane-move.png)
- [New Folder](screenshots/new-folder.png)
- [Rename file](screenshots/rename.png)
- [Delete confirmation](screenshots/delete.png)
- [Favorites](screenshots/favorites.png)
- [Manage Favorites](screenshots/manage-favorites.png)
- [Recent Files](screenshots/recent-files.png)
- [Cancel a folder download](screenshots/download-cancellation.png)
- [Image Preview](screenshots/image-preview.png)
- [PDF viewer](screenshots/pdf-viewer.png)
- [Text editor](screenshots/text-viewer.png)

### Disk images and machine controls

- [Disk Editor](screenshots/disk-editor.png)
- [Disk Editor context menu](screenshots/disk-editor-menu.png)
- [DNP Disk Editor](screenshots/dnp-disk-editor.png)
- [Disk Editor filename conflict](screenshots/disk-filename-conflict.png)
- [Disk image properties](screenshots/disk-properties.png)
- [Create Blank Disk Image](screenshots/create-blank-disk.png)
- [Create Blank DNP](screenshots/create-dnp.png)
- [Load Disk Image](screenshots/load-disk-image.png)
- [Drives](screenshots/drives.png)
- [Reset C64 confirmation](screenshots/reset-confirmation.png)
- [Reboot C64 confirmation](screenshots/reboot-confirmation.png)

### Settings and Printer Manager

- [Settings](screenshots/settings.png)
- [ROM Selection and Joystick Input](screenshots/rom-selection-and-joystick.png)
- [ROM activation confirmation](screenshots/rom-activation.png)
- [ROM activation progress](screenshots/rom-activation-progress.png)
- [Printer Manager](screenshots/printer-manager.png)
- [Printer Output Directory](screenshots/printer-output-directory.png)
- [Print Preview](screenshots/print-preview.png)
- [Delete Print Jobs confirmation](screenshots/delete-print-jobs.png)
- [About](screenshots/about.png)
