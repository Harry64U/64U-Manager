# 64U Manager v1.1.2 user guide

*Management Suite for the Commodore 64 Ultimate.*

**Linux · Windows · macOS (Experimental)**

Linux and Windows remain officially supported. Physical testing on Intel and Apple Silicon Macs is pending. The experimental Mac kit is source-only. It uses free python.org Python and builds a launcher locally. No paid membership or subscription is required. The launcher has no verified publisher identity or Apple notarization. Stop if macOS blocks it.

[Mac installation](macos/README.md) · [Testing and feedback](macos/VOLUNTEER-TESTS.md) · [Source distribution and limitations](macos/SIGNING.md)

[Download the illustrated v1.1.2 manual](Development/manual/64U-Manager-1.1.2-Illustrated-User-Manual.pdf) or open Help for searchable workflows and full-size pictures. The examples use simulated devices and measurements.

Open **Help → Getting the Most Out of Your C64U** for illustrated projects. Try the **Multi-SID Configuration Guide** to match sound chips to a tune. In **Recommended Settings**, click an underlined name for a separate Help tab or use the arrow to expand a row in place. Search Manual finds settings by name. The PDF includes the same topics under **Detailed reference**.

File Manager opens at startup. The sidebar lists Drives, File Manager, Media Utilities, Settings, Print Manager, Hardware Tests, BASIC Workshop and Help.

In **Help**, use **Search Manual** to find sections containing all your search words. Try `G71 temporary`. Clear the search to restore your previous selection. Choose a contents link to open a section, or use **Expand All** and **Collapse All** for the visible sections.

## Storage profiles and drive numbers

Open Recommended Settings in Drives and start with General Compatibility. Choose Virtual Drive A, Virtual Drive B, Virtual Hard Drive or a configured physical drive. An assigned physical drive keeps its number when off. Its connection is unverified until detected. Disabled means switched off, UCI Only does not provide ordinary drive access, and unassigned means there is no Manager slot. Check conflicts in Drives before proceeding. Match the emulated drive type to the disk. Check the program instructions before changing a cartridge or KERNAL. DMA Load Mimics ID tells programs which drive to use for follow-up loads. It affects other programs too. Select only the changes you want, review and confirm Apply. This does not enable devices or reassign numbers.

## Media Utilities and diagnostics in v1.1.2

Open **Media Utilities** from the sidebar. Use Help on a utility for instructions. Copy Disk and Write Disk open a confirmation dialog before any disk changes. Select **Cannot Access Drive, Click for Info** to check power, cables and the drive number. **Try Again** checks access without repeating a disk operation. After an interruption, operations remain disabled until Manager can verify safety.

Physical floppy testing is deferred for the 1541, 1571 and 1581. The controls remain available. No final hardware pass is claimed for detection, directory reads, loading or running PRGs, formatting, disk imaging, image writing, two-drive copying, single-drive disk swaps, buffer retries, sector verification or recovery after interruption.

An earlier 1541 directory request stalled. The drive needed a power cycle and the C64U needed a reset. The cause remains unresolved. Simulations cannot establish reliable physical transfers. Avoid irreplaceable media. Writing, copying and formatting can erase the destination. Check the drive number and disk before confirming. If a transfer stalls, stop. Keep the error details and use Manager’s recovery checks. If verification fails, leave access blocked. Never erase recovery files or force another operation.

- **Media Utilities** — Save Path stays blank until you choose a destination. Use Save to for a list of writable locations for this operation. TAP to Audio uses the native Local PC save dialog. Select a device from the storage dropdown and open a folder. Check the path at the bottom and choose Save Here. This selects the destination without starting the operation. For a source, select a file and choose Open File. Choose Local PC in the same dropdown for browser downloads or local files. Cancel leaves your inputs unchanged. Manager stops if the destination is unavailable. Your browser controls local folders and downloads. Cartridge to ROM File converts supported CRT files to raw ROM.
- Source Path shows the file you open. Save Path shows the output file. Click an editable filename to change the proposed name before saving. Check the storage location, folders and filename before continuing. For browser downloads on Local PC, the browser may hide local folders or rename downloads. Check the final location in your browser’s downloads.
- **Single-drive copying** — Choose the same drive for both fields. Save your work and leave BASIC at READY before selecting Copy Disk. Manager compares two complete reads. It keeps a verified image in C64U Temp when available, otherwise in Manager memory. No USB drive is needed. Keep Manager running and the C64U connected. At the prompt remove the original, insert a writable destination and confirm erasure. Cancel keeps the buffer. After a failed write resolve any access warning and choose Copy Disk to retry, or select Discard Buffer. A restart or clearing Temp can lose the copy.
- **TAP to Audio** — Choose TAP File and select WAV or FLAC. Save to opens the Local PC save dialog. Review the full path and select Convert. Changing format updates the extension and requires a new confirmation. FLAC uses Xiph FLAC.
- **Audio to TAP** — Audio File opens a native Local PC file chooser. Check the full path. Use Save to in File Manager to choose a destination before converting. Select Convert.
- **Tape to TAP** — Choose a new .tap filename and use Save to for a C64U USB or SD folder. Start Guide checks for a name conflict. The recorded 1.2.1 Action Menu had no physical capture command. Only continue if your C64U provides one. Use the same folder and name on the C64U. Never overwrite an existing file. Press PLAY when prompted. Start Timer measures elapsed time from your click. Stop the Datasette and end capture on the C64U before choosing Finish Recording. Cancel closes the guide only. Check TAP validates an existing C64 TAP v0 or v1 up to 8 MiB. A valid pulse stream does not prove the recording is complete. Keep the original cassette. Choose TAP to Disk Image to look for supported programs.
- **TAP to Disk Image** — Choose New image or PRG, then Choose TAP File. Open a T64 (up to 1 MiB) or C64 TAP v0/v1 (up to 8 MiB). Select recognized programs. Automatic chooses the smallest D64, D71 or D81 with enough data blocks and directory slots. Use Existing D64 to add programs to a copy. Multiple PC PRGs download in a ZIP.
- **Tape recovery** — A possible bootstrap is a loading program that may need later tape data. Manager blocks exporting one alone. Checked data means the record passed its checks, without guaranteeing a working application. If extraction is incomplete, keep the original and review warnings before recovering any files. Standard C64, Turbo Tape 250 and early Pavloda are supported. Super Pavloda T1/T2 and common Cyberload F4 variants are experimental. Ocean/Imagine F2/F3 is detection only. Unrecognized formats may be missed.
- **Disk Image Utilities** — Choose an operation and Continue. Verify Image checks standard directory links, file chains and allocation. Create Blank Image uses disk ID 01. For Import PRG choose a disk, a program and a name. Extract PRG, Rename Entry and Delete Entry use the selected disk directory. Convert Image copies ordinary PRG, SEQ and USR files into the destination format. Custom layouts, REL files and software relying on sector positions are outside this conversion.
- **ROM to CRT** — Open a raw ROM or BIN. Choose the correct board and mapping from the matching sizes. Manager checks the header and compares extracted bytes to the original ROM without activating it.
- For these file tools enter an output filename and choose a destination folder. **Save Here** writes the checked output or prepares a browser download if you choose Local PC. Verification covers the generated bytes before saving.
- Use standard D64 images for 1541 or 1541-II, D64 or D71 for 1571 and D81 for 1581. Check the assigned model and disk sides. Save your work and leave BASIC at READY with no open files.
- Disk to Image File reads the source without erasing it. Copy Disk to Disk and Image File to Disk erase the destination. Confirm the drive and type the displayed phrase, such as ERASE 11. Only the 1541 family supports automatic preparation here. For other models use a formatted disk with the same ID. If the disk cannot be identified, use a readable formatted disk. Manager compares every written sector with the source. Cancellation can leave an incomplete disk. Do not retry after lockout.
- Dump Cartridge defaults to Automatic. Disable virtual cartridges and leave BASIC at READY. Check the detected size before dumping. The check temporarily uses C64 memory without changing the cartridge. Use the advanced size override only for a known standard 8 KB or 16 KB cartridge. Banked cartridges and those that replace BASIC are unsupported.
- Settings → C64U Menu Explorer opens the main menu. Click a row or use the arrow keys and Return. From any page, press or click F1 for Action Menu, F2 for Advanced Settings, F4 for System Information or F6 for CommoServe File Search. F3 and F5 page through lists. F7 opens Help where available. Use Back or Esc to return to the previous selection. F8 goes back or exits as shown. Refresh reads current values. Choose Use C64U Menu beside a setting to highlight it on the device. Choose Edit Setting to open its controls. Closing an editor returns to the same row. For ROMs, Manager highlights the matching selector in the active set, or both sets if it cannot confirm which set is active. Drive A and B share one selection per model. Save remembers choices locally. Use This ROM Set is a separate action. A dimmed button means that action is unavailable. A dash means no value was reported. Keep the C64U connected by Ethernet, close the remote viewer and leave the keyboard alone while Manager checks the display. Opening a setting does not change its value or save anything to flash. Action groups and the search form open without running commands or sending a search. If Manager cannot confirm the screen, check the C64U for a prompt and return to the main menu when ready.
- In Disk File Browser, choose a local storage device such as SD, Flash, Temp or USB2. Open a folder or select a file to see its details. Use File Manager for Virtual Hard Drive partitions and file operations.
- **Remote FTP Servers** appears as FTP at the top level on the verified C64U build. Use C64U Menu highlights the entry without connecting. FTP File Service is a separate network setting that lets Manager read local C64U storage.
- Close C64U Menu returns to the C64 screen and leaves Explorer open. Manager declines the recognized flash save question. If it cannot safely leave a screen, check the C64U display before continuing. Close by itself dismisses only Explorer.
- Choose F1 and a group to see its commands. Use C64U Menu highlights the command without running it. Run in Manager keeps this menu open. For example, Turn Off changes to Turn On once the drive confirms it is off. Back to Settings returns to quick controls, profiles and backups. To move a virtual drive, choose Edit Setting beside Drive Bus ID or Soft Drive Bus ID. Choose an available number, select Review Move and check both numbers before choosing Move. Cancel leaves the assignment unchanged. Amber buttons operate the C64U menu. Gray means the action is unavailable in the current situation. Refresh reads the latest drive and printer status.
- For a blank disk, turn on the virtual drive and eject any mounted disk first. Choose Insert Blank, select a writable folder, enter a filename, disk label and two-character ID, then choose Create and Load. Manager creates a D64, D71 or D81 for the current model. If loading fails, check for the new file in File Manager before creating another. Reset in a drive group targets only that virtual drive.
- Set Partition here opens the folder picker. Save Partitions keeps the mapping for the next startup. Save C64 Memory downloads a 64 KB file to the local PC. Start Stream sends data to the address you confirm. Return to the same command and choose Stop Stream when finished.
- In Menu Explorer, choose Apply to try your edits on the C64U. Cancel discards edits made since the last Apply. It does not undo an applied change. To undo one, select the previous value and choose Apply again. Quick switches take effect immediately. Local ROM Set choices are saved separately on the local PC. Save to Flash permanently stores all pending changes on the C64U, including changes made outside Manager. Review them first. Manager cannot check the resulting drive numbers before a whole-system configuration reset, so those resets are unavailable here.
- When you change System Mode, HDMI resolution, scan lines or Digital Video Mode, check your C64U monitor. Choose Keep Changes within 15 seconds to keep the picture for this session. Choose Revert Changes or wait to restore the previous setting. Manager can restore it with the browser closed if the computer stays awake, the server stays running and the C64U remains connected. The remote picture cannot confirm the signal at your monitor.
- **Hardware Tests → SID Diagnostics → Run Full Diagnostics** runs 45 checks once. Keep the tab visible. Allow several minutes and wait for recovery before starting another test.

## File Manager

### Remote FTP locations in File Manager

A remote location is a folder on another computer. File Manager keeps it separate from storage attached to the C64U and files on your PC. You can use a remote location even when the C64U is offline.

### Protect your connections

Open File Manager → Remote Locations. Choose Add to save server details on this PC. For a public FTP server, set Sign in to Anonymous. For a private server, Ask when connecting prompts for a password after you choose Connect. A password entered in the editor in this mode is only used by Test Connection. Choose Lock to forget session passwords. Closing a browser tab leaves the Manager service running.

On an experimental Mac use Ask when connecting or the optional encrypted vault. To remember a password on Linux or Windows, choose Save in system password store under Sign in. Manager uses Windows Credential Manager or the Linux desktop Secret Service when available. If the store is locked or missing, choose Ask when connecting. For a separate encrypted list, choose Create Vault and set a passphrase of at least 12 characters. Use Unlock for an existing vault and Lock to return to the regular list. Manager cannot recover a lost vault passphrase.

### Add and test a server

Choose Add. For example, give the connection the name Demo library. Enter the address supplied by the owner, such as files.example.org, without a URL prefix. Enter the port and, for a private server, your username. Enter a password to test the connection. Set Starting folder to /games if that folder exists or / for the server root. The pictures use a temporary test server. Substitute your own details. Choose Test Connection. A successful test means the folder was readable. It does not check permission to write. Choose Save, select the connection and choose Connect.

![Add and test a server — demonstration](Development/manual/remote-edit.png)

### Choose a protocol

Use FTPS for explicit TLS, usually on port 21. Manager checks the server certificate and protects both login and file data. Implicit FTPS is unsupported. SFTP uses SSH, usually on port 22. Get the SHA256: host key fingerprint from the owner through a trusted channel. Manager checks it before password sign-in. SSH key login is unavailable. Plain FTP, usually on port 21, exposes passwords and files. Use it only on a trusted network. Manager never switches to plain FTP after a security error.

### Browse, edit or remove

Choose Remote Locations → Connect. Connected locations appear in the storage list. Double-click a folder. Up stops at the starting folder. Choose Remote Locations → Edit to change the connection. When using saved credentials, leave the password blank to keep it. Re-enter it if you change the server, port, sign-in identity or protocol. Remove deletes only the saved connection after confirmation.

![Browse, edit or remove — demonstration](Development/manual/remote-list.png)

### Copy demo.prg between locations

To copy from a server to the C64U, select demo.prg and choose File → Copy File. In Destination select Internal USB, open the target folder and choose Copy to Destination. Review any replacement request. Wait for Transfer complete and check the right pane. Reverse the source and destination to send a C64U file to a server. Another connected remote location can also be the destination.

![Copy demo.prg between locations — demonstration](Development/manual/remote-done.png)

### Transfer to or from this PC

Select a file and choose File → Download to PC. A folder or several items download as a ZIP. To send files back, open the destination folder and choose Upload Files or drag files into the listing. Choose individual files for cross-location copies. Uploading whole folders and moving files between servers are unavailable.

![Transfer to or from this PC — demonstration](Development/manual/remote-browse.png)

### Manage remote files

Use New Folder or clear the selection and choose File → New File to create an empty file. Select an item and choose Rename or Delete. Deleting a folder removes its contents. Check the displayed location before confirming. To mount or run a remote file, first copy it to C64U storage.

### Progress and recovery

Manager reconnects for each operation. Uploads use temporary files and read-back checks. Allow room for a temporary copy and time for verification. Cancel stops further transfer work at a safe point. A final replacement may finish. Completed files remain. After a timeout, choose Refresh and inspect both folders before retrying. Do not delete temporary or backup files until you have identified the correct copy.

### Connection problems

Check the address, port and protocol. For a sign-in failure, check the username in Edit. Choose Connect to enter the password again or update the saved password in Edit. For an empty or inaccessible folder, check the starting path and permissions. FTP and FTPS use passive connections. Manager reads MLSD listings and can fall back to Unix or Windows LIST. Links and unreadable entries are skipped. Open the original folder to browse a link target. Unknown extensions appear as File. Ask the owner about certificate or fingerprint changes. Do not switch off security checks.

### The separate native FTP shortcut

In Settings → C64U Menu Explorer → DISK FILE BROWSER, Use C64U Menu highlights FTP on the verified C64U build. It does not sign in or synchronize saved connections. FTP Help explains the shortcut. Manager uses a separate anonymous, unencrypted FTP connection to the C64U’s own FTP File Service. Keep it on a trusted network. If local files are missing, check the C64U address and FTP File Service.

![The separate native FTP shortcut — demonstration](Development/manual/ftp-root.png)

### C64U storage

On startup, reconnect, Reset C64 or Reboot C64, File Manager opens the root of Internal USB (USB2). After a reboot it allows up to 12 seconds for USB initialization. If Internal USB is unavailable, it tries Internal SD, then another available volume. Normal refreshes keep your selected volume and folder while the volume remains available.

Choose a storage volume, then double-click folders to open them. Use **Up** or the breadcrumb path to go back. Search by filename, filter by type, or click a column header to sort. Click a file to select it, Ctrl-click to select additional files, or Shift-click to select a range.

Use **File** or right-click a selection for the commands available to it. You can create folders, upload files with the picker or drag and drop, download files, and copy, move, rename, duplicate, or delete items on writable storage. **Duplicate File** creates a verified backup in the same folder and adds a number if the backup name already exists. **Refresh** rereads the current folder and checks available volumes.

Commands follow the selection. For example, choose **Copy File**, **Copy Folder**, **Copy Files**, **Copy Folders** or **Copy Files and Folders**. **Move File** and **Delete File** follow the same pattern. Select a single item for **Rename File** or **Rename Folder**. **Duplicate Files** makes a backup of each selected file. Check the selection before confirming deletion.

Blue buttons highlight **Explore Disk**, **Load Program**, **Run Program**, **Load & Run Disk**, **Launch Cartridge**, **Convert & Run Cartridge**, **Play SID**, **Play MUS**, **Play MOD** and the program commands inside disk images. Thin lines separate related groups. On smaller screens, scroll the menu to reach additional commands.

With the file list focused, use Up and Down to move between rows, Space to select a row and Enter to open a folder. Outside a search, Ctrl+A selects all entries. Ctrl+V pastes copied disk files when the destination allows it.

### Read game manuals, maps, and other PDFs

On Linux and Windows, select a `.pdf` file in File Manager and choose **View** from **File** or the right-click menu. The document opens inside 64U Manager, so you can read game manuals, instruction booklets, maps, and reference documents alongside your C64 files without downloading a separate copy first. The integrated viewer uses your browser’s built-in PDF support.

### Download files or folders

Select one file and choose **Download to PC** to receive that file directly. Select one folder, multiple folders, or a combination of files and folders to receive one ZIP archive that preserves the folder structure. While **Preparing download** is visible, choose **Cancel** to stop the transfer and archive preparation. The application discards the incomplete archive and leaves the source files in place.

### Print preview and PDF export

In Print Manager, select a generated PNG to open its preview. Use **Zoom Out**, **Zoom In**, **Fit to Window**, **Fit to Width**, or **100%**. Scroll the preview to inspect a page larger than the window.

Select one or more PNG pages and choose **Save as PDF** to download one PDF in list order. It uses the same browser download workflow as **Download**. In Firefox, enable **Always ask you where to save files** in the browser's download settings to choose the folder and filename or cancel in the save dialog. If Firefox saves PDFs without prompting, set **Portable Document Format (PDF)** to **Save File** in Firefox’s Applications list. You can also cancel while the PDF is being prepared.

### Favorites and recent locations

- **Favorites** bookmarks folders on available storage volumes. Choose **Add Current Folder**, then select a bookmark to open it directly. **Manage Favorites** lets you rename, move, and remove bookmarks. Removing a bookmark leaves the folder intact.
- **Recent Files** lists up to ten successfully opened, launched, mounted, or played files, with the most recent first. Selecting an entry opens its folder and highlights the file. **Clear Recent Files** clears the list and leaves the files intact.

Favorites and recent files are stored in the browser profile for the local address and port you use to open 64U Manager. A different browser profile, hostname, or port has its own history. On Windows, those entries stay with the browser when you move the portable app to another computer.

### Create a blank floppy disk image

In a writable folder, choose **Create Blank Disk Image** from **File** or the right-click menu. Select **D64** for a 1541, **D71** for a 1571, or **D81** for a 1581. Enter a filename, a disk label of up to 16 characters, and a two-character disk ID using letters or digits. The selected format sets the filename extension. The new image appears in the current folder after formatting. Existing files are protected against replacement, and the action is unavailable in read-only locations and inside DNP partitions.

### Edit a disk image

Open a standard writable D64, D71, or D81 with **Explore Disk**, or double-click it. Read-only layouts use **View Directory**. The disk window shows the remaining free blocks. Click a file to select it, Ctrl-click to select several, or Shift-click to select a range. Right-click one file for **Copy to Clipboard**, **Rename File**, **Download to PC**, or **Delete File**, depending on permissions. With multiple files selected, use **Copy to Clipboard** or **Delete Files** when available. Right-click empty space for **Paste from Clipboard** when a file can be pasted, **Upload from PC** on writable images, or **Refresh Directory** to reload the listing. Confirm before deleting selected files.

To copy directly between images, select the source files and choose **Copy to Clipboard**. Close the source window, then right-click the destination image and choose **Paste into Disk Image**. You can also open the destination and right-click empty space and choose **Paste from Clipboard**. To copy from File Manager into an image, select files, choose **Copy File** or **Copy Files**, then **Copy to Clipboard**. To copy files out, choose **Copy to Clipboard** in the disk window and use **Paste from Clipboard** in the destination File Manager folder. Clipboard transfers need no manual extraction or intermediate files on the PC. When a paste or upload finds an existing filename, choose **Replace**, **Skip**, or **Cancel**. For a batch, **Replace All** or **Skip All** applies to the current and remaining conflicts. Cancel leaves the image unchanged. An approved replacement counts the blocks released by the original file. The editor verifies the staged image before committing any changes.

Editing supports standard-size images and closed PRG, SEQ, and USR files. Mounted images must be ejected safely before editing. Extended D64 images and images with sector error tables remain viewable. Files whose Commodore names cannot be represented on the PC are exported as P00, S00, or U00 transfer files, which retain the original name and payload when imported again.

For a DNP virtual hard drive image, choose **Explore Disk** from its context menu. Double-click a directory inside the editor to open it, choose **Parent Folder** to return to its parent, or right-click empty space and choose **New Folder** to create a subdirectory. The current folder path appears above the directory. The free-block count is for the whole DNP image. Copy and paste files between DNP folders or between DNP, D64, D71, and D81 images. DNP images mapped to the Virtual Hard Drive are viewable in the editor. Remove the native mapping before editing the image.

The **Blocks** column retains the Commodore directory count. **Bytes** counts the actual data in each validated chain, including the used portion of the last sector. A dash means no verified length is available, for example for a folder, an open file or a damaged chain.

**G64 and G71.** Double-click or choose **View Directory** for a read-only listing of standard Commodore DOS files, including G71 files spanning both sides. Select a PRG to see its memory range. Right-click for **Refresh Directory**. Use Copy to Clipboard or Download to PC for validated PRG, SEQ and USR files, including files spanning both G71 sides. Editing stays disabled. Damaged or ambiguous sector chains block extraction and program loading. The browser reads the stored image, which may differ from a mounted copy with temporary writes. A damaged file can be flagged even when other files remain readable. If the directory uses nonstandard tracks or MFM encoding, try conventional disk mounting or **Load & Run Disk** with the original image.

### Fast loading a selected PRG

Open a D64, D71, D81, G64, G71 or DNP in **Explore Disk** or **View Directory**. Save any work on the C64 first. Select one PRG and right-click it. These commands require a closed PRG with a valid block chain, block count and load address. They also work with read-only images.

Selecting one valid PRG displays its **Load Address**, inclusive **End Address** and **Program Size** above the directory. For example, a file of 8,193 bytes starting at $0801 has 8,191 bytes of program data ending at $27FF. The two-byte load address is part of the file and is excluded from the program size.

**File warnings.** Select a row marked ⚠ to see the problem below the directory. The browser checks embedded sector error codes where present, file chains and block counts. A cross-link means two files share a sector. The affected files cannot be copied, downloaded, edited or fast-loaded. Other valid programs remain available. A PRG without a usable load address or payload, or one extending beyond $FFFF, cannot be fast-loaded. These checks do not repair the image or validate custom disk loaders.

**Temporary writes.** A warning appears above the directory when a matching floppy mount uses temporary writes or its access mode is unknown. Browsing, extraction and DMA use the stored image. Changes in the mounted working copy may be missing. Keep the disk mounted if you need those changes. Ejecting may discard them. Use **Refresh Directory** after changing mounts.

All three commands use direct memory access (DMA) to transfer the selected PRG into C64 memory at the address stored in the file. You do not need to extract the program first.

- **Load Program** transfers the program to its original C64 memory address without starting it.
- **Run Program** transfers the program and starts it. Both direct commands leave the drives alone.
- **Run Program & Mount Disk** mounts a D64, D71, D81, G64 or G71 and starts the selected PRG directly. New G64/G71 mounts use the original image read-only, without conversion. Use it for programs that read additional files from disk. The image stays mounted. Choose Drive A or B by its drive number (8–11). A compatible existing mount is selected by default, followed by an empty compatible drive. Select another compatible drive if required by the program. Reusing the existing mount preserves its access mode and temporary writes. Cancel closes the chooser without changing either drive. Check both disk names and the drive number before replacing a disk. **Yes** (Y) continues. **No** (N, the default) or Escape cancels.

If the image changes, choose **Refresh Directory** and select the program again. Eject a mounted image before editing it, then refresh the directory. For software that requires its original boot sequence, use **Load & Run Disk** on the disk image in File Manager.

### Configuration files and backups

Select a supported title on writable storage and choose **Edit Config**. A standalone PRG has no Edit Config action. Select the CFG itself to edit it or choose **Load Config** before running the PRG.

Choose the settings you want to override. Leave other fields on **Use Current Setting** where offered. **Save Configuration** writes the file. **Load Config** applies it. A supported launch can also use a matching CFG.

The editor checks firmware choices and ranges, including Command Interface and SwiftLink. It preserves comments, formatting, line endings and unknown entries. For raw text, choose **View (Edit)**, then **Edit**. Use **Save As** to keep the original.

If **Apply only supported settings?** appears, check the section, parameter and line number. **Continue** skips unsupported entries without removing them from the file. Cancel if you need those settings. Invalid values for supported fields must be corrected first.

Back up REU data before changing memory settings. Apply connection changes separately and passwords alone. CFG passwords are plain text. Disconnection may prevent recovery. Fast Reset requires a separate file and a reboot.

Make a copy with **Duplicate File** before editing. **Download to PC** keeps an independent backup. For settings profiles use **Manage Profiles → Actions → Export Profile**.

### View, edit, and run files

**File Properties** and **Folder Properties**, where offered, show information about the selected item in a compact dialog. Modified dates use the same MM/DD/YYYY h:mm AM/PM format as the list. For D64, D71, and D81 images, **File Properties** also shows the drive type, disk label and ID, and used, free, and total usable blocks where the allocation map can be read.

- Open TXT or CFG with **View (Edit)**. The viewer starts in read-only mode. On writable storage, choose **Edit** to make changes, **Save** to update the original, or **Save As** to create a file under a different name in the same folder. This viewer displays CFG contents as text.
- Open supported image files with **View**.
- Double-click a D64, D71, D81, G64 or G71 image, or choose **Explore Disk** or **View Directory**, to browse its directory. For D64, G64, D71, G71, and D81, choose **Load Disk R/W** (read/write) to allow changes or **Load Disk R/O** (read-only) to protect the image. Select a compatible virtual floppy drive. Read-only storage offers read-only mounting. G64 and G71 are available for mounting and launching.
- For a standalone PRG or P00–P99 file, open **File** or right-click the file. Choose **Load Program** to load it into C64 memory without executing it, or **Run Program** to load and start it. Double-clicking offers **Run Program**. Save your work on the C64 before confirming.
- Choose **Load & Run Disk** for a supported floppy image. 64U Manager first looks for the same image already mounted on a compatible drive at Drive 8–11, then prefers an empty compatible drive. Running an existing mount keeps its access mode and temporary changes. If the selected drive contains a different image, confirm replacement with **Yes** (Y). **No** (N), Escape or closing the prompt cancels. After confirmation, the manager ejects the image and waits for successful ejection before mounting, and verifies the new mount before startup. The disk must contain a program that can be started by the usual Commodore wildcard load.
- When loading an image already mounted on the selected drive, **Keep current access** leaves it in place. Choosing a different mode or requesting a specific mode when access is unknown requires confirmation before remounting. Ejection discards temporary writes.
- If ejection fails, loading stops. If ejection succeeds but the next mount fails, check **Drives → Refresh** before retrying. Startup runs only after a verified mount. A startup error may leave the new image mounted.
- Use **File → Eject Disk** to eject from Drive A or Drive B without selecting a file. Verify the drive number and disk name before choosing **Eject**.
- **Audio files.** Select one file and use File or right-click to choose Play SID, Play MUS (Commodore SIDplayer music) or Play MOD (Amiga modules). Double-click also asks for confirmation. MUS uses the C64U SID player on compatible firmware. MOD requires the C64U sampler, stops the running program and overwrites REU memory. Save your work first. WAV, MP3 and FLAC have music icons and normal file operations only. File extensions are case-insensitive.
- Use **Launch Cartridge** for a CRT. Supported BIN and ROM files offer **Convert to CRT** and **Convert & Run Cartridge** on writable storage outside DNP partitions. Explicit launch actions can restart the C64. Ordinary file operations and mounting alone leave the running program in place.

Conversion checks that the transfer length matches the selected ROM size before creating the CRT. A length mismatch stops conversion. A CRT represents an emulated cartridge. Physical expansion-port compatibility awaits physical verification.

## BASIC Workshop

BASIC Workshop edits Commodore BASIC V2 source on the PC. Use **New Program** to start fresh, **Open Program** to load a supported program into the editor, and **Save Program** or **Save Program As** to store it. Save Program As lets you choose a new name or location.

Enter numbered lines, for example `10 PRINT "HELLO, C64"`. Use the Special Characters panel for PETSCII codes that are inconvenient to type.

Use **Screen** and **Font** to change the Workshop editor colors, and **Uppercase** to toggle character mode. Left Alt acts as Commodore in the editor. Left Alt+Shift switches character mode. In uppercase mode, try Shift+Letter or Left Alt+Letter for graphics.

Choose **Send to C64** to load the edited program or **Send to C64 and Run** to load and start it. Review the replacement warning and save any existing work on the real C64 first.

**Run** starts the BASIC program already resident on the C64. **Stop** sends RUN/STOP when no immediate queue is active. Neither control saves the Workshop source.

### Immediate Mode

Type `PRINT 2+2` in the **Immediate command** field below the editor and press **Enter** at an empty BASIC `READY.` prompt.

Leave the C64 at `READY.` with a blank input line. Type `PRINT "HELLO"` in the main editor. Press **Ctrl+Enter** or choose **Send Immediate** in Program Controls. The current line runs without changing your source. Highlight one or more commands and press **Enter** to run just the selected text in order. The editor keeps focus and the text stays highlighted. Enter, Ctrl+Enter and **Send Immediate** omit leading BASIC line numbers from the execution copy only. For example, select `20 POKE 53280,0` to send `POKE 53280,0`. Select multiple numbered lines to test them in source order without automatically running the whole program. Without a selection, Enter inserts a new line.

**Command history.** Press Up to recall a command. Edit it and press Enter to resend. Down moves forward to your unfinished input. This browser remembers the last 100 commands from the field and editor, skipping consecutive duplicates. **Clear History** removes them. Source editor arrow keys move the caret normally. Hover over the results for the full queue report.

Try these commands with a program already loaded.

```basic
LIST
PRINT 2+2
PRINT PEEK(53280)
PRINT PEEK(54297)
POKE 53280,0
LIST
```

The last two lines turn the border black and list the same program again. Workshop sends each line once through the C64 keyboard buffer and waits for BASIC to return to READY. It does not reset the machine or load a program. Commands such as POKE can still change memory. Use up to 79 plain keyboard characters per line. Letters are sent in uppercase. NEW, LOAD and CLR are blocked.

Workshop reads the screen for a short, single-line PRINT result following the command. It never repeats a read to calculate the answer. Check the C64 display for listings, wrapped output and results that cannot be matched to the command.

**Stop** during a queue cancels pending input. A detected BASIC error or timeout also stops the queue. Check the C64 before resending anything. A partial line may need clearing, and a command already submitted can keep running. Once the queue ends, **Stop** sends RUN/STOP.

### Run a complete unnumbered program

Enter the following in the editor and choose **Auto-number & Run**.

```basic
FOR I=1 TO 10
PRINT I
NEXT I
```

**Save any work on the C64 before confirming.** This resets the C64 and replaces the resident program. Workshop numbers a temporary copy in steps of ten, skips blank lines and leaves your source unchanged. Here, `PRINT I` becomes line 20. A branch such as `GOTO 40` would fail validation because this copy ends at line 30. Use only generated line numbers as targets. For source that already has line numbers, use **Send to C64 and Run**. Mixed numbering is rejected.

## Hardware Tests

Open **Hardware Tests** below **Print Manager**. The tabs are Keyboard, Mouse, Joystick, Paddles, Audio, SID and Display. The page opens on **Keyboard** without starting a test.

### Keyboard

The Keyboard tab reads the physical C64U keyboard through CIA 1. Your PC keyboard still operates the browser.

1. Save your work. Leave standard BASIC at a blank `READY.` prompt. Release SHIFT LOCK and all keys, leave joystick controls neutral and stop remote input. These inputs can share keyboard signals.
2. Choose **Start Test**. The sampler uses CIA 1 and free RAM at $9000–$90FF. Wait for **Connected · Live** before typing.
3. Press and release each key. A held key lights green and appears under **Pressed**. After release it turns blue and adds one to **Tested**. Repeated presses count once. Original colors indicate untested positions. Hold each key briefly so a sample can capture it.
4. Check Left Shift and Right Shift separately. Try Shift with a letter, Commodore with a letter, CTRL, RUN/STOP and the four function keys. **Reset Results** clears the history without resetting the C64.
5. Release all keys, including SHIFT LOCK, then choose **Stop Test**. Wait for BASIC to return to READY and for Manager to confirm RAM restoration. If recovery is unconfirmed, choose **Details** to see the full error. READY alone cannot confirm that scratch RAM was restored.

**Automatic SHIFT LOCK detection.** Start Test shares an existing Manager video session and leaves it running when you stop. Otherwise it starts a temporary background multicast stream and stops it when testing ends. Remote Control can stay closed. Close any external video or Debug stream before starting because the firmware can replace it. Video mode stays unchanged.

Wait for **SHIFT LOCK OFF** with both Shift keys released. Engage SHIFT LOCK and look for green. Release it and wait for blue. Then try ordinary Left Shift with the lock off. The two keys share a contact, so they cannot be tested simultaneously. The detector checks the arrow in the right border across fresh frames and compares it with the matrix. NTSC uses the measured position. PAL searches for the same pattern at different heights and still needs physical verification. If video is unavailable or the arrow is obscured, Manager reports that independent detection is unavailable. The normal keyboard scan continues automatically with the shared Left Shift contact.

**What the counts mean.** Coverage measures the 64 independent contacts in the 8 × 8 matrix. Without video, SHIFT LOCK appears through Left Shift. RESTORE is outside the matrix and can interrupt the sampler or invoke a firmware shortcut. Avoid pressing RESTORE during the matrix scan. Neither key is counted separately or marked defective. F2, F4, F6 and F8 are shifted functions of F1, F3, F5 and F7. Each cursor key also has two directions on a single contact.

**Test RESTORE (experimental).** Stop the normal keyboard scan first. Save your work and use standard BASIC at an empty READY prompt with no cartridge, RS-232 activity, other NMI users or remote input. Release all keys and controllers. Choose **Test RESTORE** and confirm. Wait for **Press RESTORE by itself once.** Tap it alone. Do not hold it or combine it with Commodore or RUN/STOP. Firmware shortcuts may still operate.

The observer temporarily redirects the stock NMI vector at `$0318–$0319` from `$FE47` to `$9047`. It uses the same free scratch page as the scanner and reads CIA 2 interrupt flags, which clears pending flags. The normal matrix and SHIFT LOCK tests are idle during this check. A green flash means one possible RESTORE interrupt during the prompt. Once recovery is verified, RESTORE stays blue until **Reset Results** or a new matrix scan. Blue records the prompted event. Other NMI sources can produce the same event. CIA 2 activity, early interrupts and multiple events are reported separately. No NMI result adds to coverage. A timeout does not establish a failed key.

The test ends after one event, **Stop Test**, or about 12 seconds. Wait for verification of BASIC, the original vector and the saved scratch page. If communication stops, the running C64 observer should restore its own vector and exit after roughly 2.6 seconds without refresh. A halted processor cannot run the watchdog. On a prolonged disconnect scratch bytes can remain. If recovery is unconfirmed, check **Details** and BASIC before any further use. Do not start a new test while the original vector is uncertain.

The **64** key is the **Commodore Key**.

**Simultaneous keys.** The display shows all detected contacts. Some combinations can produce extra contacts through matrix ghosting. When several rows share two or more active columns, the tester flags the ambiguous rectangle and excludes those ambiguous readings from new credit. Release the keys and retest them separately. An untested position alone does not establish a fault.

**Memory and recovery.** Like Paddles, the keyboard sampler uses `SYS36896` and temporarily occupies the checked free RAM page at `$9000–$90FF`. It takes over CIA 1 scanning while ordinary keyboard handling is paused. It leaves the BASIC program loaded and does not change configuration. Leaving the page requests a stop. If communication is lost, the local watchdog restores the port configuration and exits. If Manager cannot confirm recovery, sampler bytes may remain in free RAM. Wait for READY and check the machine before continuing.

### Mouse

Test one mouse at a time. Disconnect the other mouse and stop remote input. USB and physical controls can share signals. Manager reads the selected C64 port and cannot tell which device generated a signal. It never tracks your PC pointer or changes C64U settings.

USB on C64U — Connect a compatible USB HID mouse directly to the C64U. In the firmware F2 Joystick settings use Mouse Mode “Mouse” and normal joystick routing. Cursor-only mode sends keystrokes. Choose USB on C64U in the tester. Firmware supplies 1351 proportional input on port 1, so the port and mode are fixed.

9-pin / adapter — With the computer off, connect a 1351-compatible mouse or a PS/2-to-C64 adapter to control port 1 or 2. Disconnect USB mice. Use normal routing, select 9-pin / adapter and match the port and hardware mode. Select 1351 proportional for normal operation or Joystick for digital emulation. An original 1351 enters joystick mode when powered up with its right button held. Follow your adapter’s instructions for mode selection. Release the button before testing.

Save work and leave standard BASIC at READY with controls released. Choose Start Test and confirm. Wait for Connected · Live, move in both directions and click each button. Green means held and blue means previously pressed. Left and Right count presses, including taps sampled between display updates. Joystick mode has only one independent fire button, so Right shows N/A.

X and Y show accumulated movement, positive right and up. Joystick mode measures time moving in each direction in sampler ticks. The displayed rate counts updates received by Manager. Center Pointer repositions the pointer. Clear Trail removes its fading path. Reset Results clears counts, movement and history.

The sampler uses SYS36896, free RAM at $9000–$90FF and CIA 1. Avoid typing, RESTORE and reset. Release buttons and choose Stop Test. Wait for READY and confirmed RAM restoration. On connection loss the local watchdog restores CIA settings and exits while the CPU is running. Scratch bytes can remain if Manager cannot verify BASIC and restore the saved page.

### Joystick

1. Save your work. Leave standard BASIC at an empty `READY.` prompt. Release both sticks and all keys, including SHIFT LOCK, and stop remote input.
2. Choose **Start Test** and confirm temporary memory use. Wait for **Connected · Live**. Move one joystick at a time through all eight directions, pausing briefly at each diagonal. Check that the matching arrow lights and the other port stays neutral. Arrow outlines mark directions seen since starting or resetting. Try both sticks together as well.
3. Press Fire alone and while moving. Both FIRE buttons on the same stick light together. Check that the Fire readout returns to Released when you let go.
4. Release both sticks before **Stop Test**. The last sample stays on screen. Leaving the page, changing tabs or hiding the browser tab stops sampling. **Reset Results** clears the readings, direction markers and rate history without resetting the C64. If sampling is running, the next reading appears automatically.

The sampler reads the two CIA 1 ports back to back with keyboard scanning suspended. Port 1 displays `$DC01` and Port 2 displays `$DC00`. These are logical ports. Check **Settings → Joystick Input** if the physical ports appear reversed. Both sticks are sampled without suppressing simultaneous or conflicting inputs.

**Temporary use and recovery.** Manager verifies free RAM at `$9000–$90FF`, saves its contents and enters `SYS36896`. The sampler temporarily makes port A an input, leaving both data latches and port B unchanged. The BASIC program stays loaded. Normal interrupt handling and keyboard scanning pause. Avoid typing, RESTORE and reset. Stop or watchdog expiry restores the original direction register and interrupt state while the CPU is running. Manager verifies BASIC and the interrupt vectors and restores the saved page when communication allows. Lost contact can leave sampler bytes in scratch RAM. Check READY before retrying. A held or stuck switch can act as a key once normal scanning resumes.

The five low bits are active-low. For example, `$FF` means neutral with Fire released, and `$E6` means Up Right with Fire pressed. The upper bits can vary. **Conflicting** means opposite directions appeared together. Held keyboard keys can still bridge the two ports electrically. Keep keys released and remote input off. Compare against the physical controls before concluding that a joystick is faulty.

**Samples/s** measures fresh responses over the last second. Very short taps can fall between samples. After half a second without fresh data the tester clears live indicators and reports stale data. Brief read failures are retried within the two-second sample window. Persistent loss ends the test. Check the connection, wait for other operations to finish and choose **Start Test** again.

### Paddles

Use the **Paddles** tab to check two paddles on each port. Port 1 shows paddles 1 and 2. Port 2 shows paddles 3 and 4. Each pair is ordered X, then Y.

1. Save your work first. Use standard BASIC with a blank input line at `READY.`. Release all buttons and keys, and stop remote input. Choose **Start Test** and review the confirmation.
2. Turn each knob slowly through its travel. The pointer, bar and number show the latest raw 0–255 reading without averaging. Min and Max record the lowest and highest values received by Manager. **Reset Results** clears all four ranges without resetting the C64.
3. Hold a knob still to check for jitter. Move it slowly in both directions to look for sudden jumps, gaps or a section with no response. A reading fixed at 0 or 255 can reflect an endpoint or the connection. Compare the channels and check the existing Paddle Override and SID addressing settings before diagnosing a fault. Manager leaves those settings unchanged.
4. Press each button separately and check the corresponding **FIRE** light. Release the controls, choose **Stop Test** and wait for confirmation that BASIC is ready and the temporary RAM has been restored.

**Temporary memory use.** Manager checks the BASIC program and free space, saves the 256 bytes at `$9000–$90FF` and types `SYS36896` through the keyboard buffer. The temporary machine code switches CIA 1 between the two ports and waits 80 raster-line changes after each switch before reading POT X and POT Y. Keyboard scanning and normal interrupts pause while it runs. The BASIC program remains loaded. The SYS command affects the screen and normal BASIC working state. Avoid typing, resetting, using other machine controls or running this test with custom code in that memory.

**Sampling and recovery.** Samples/s counts complete sets delivered to Manager. Very brief changes between samples can be missed. Stale readings clear after half a second. Leaving the tab or hiding the browser requests a stop. If communication fails, the sampler has its own timeout to restore the port configuration and return to BASIC. Manager verifies the original program, READY prompt and sampler identity before restoring the saved bytes. If it cannot confirm recovery, temporary bytes may remain in free RAM. Wait for `READY.` and check the C64 before continuing. Do not manually run the sampler again.

#### Curve Analyzer

Use **Hardware Tests → Paddles → Curve Analyzer** to compare Atari CX30 conversion circuits at the same shaft positions. The horizontal axis shows rotation estimated from a separate linear reference. The vertical axis shows the circuit’s raw paddle reading (0–255).

**Why measure rotation independently?** A hand sweep changes speed, so elapsed time cannot tell you the shaft angle. Using the circuit’s own reading for both axes would produce a diagonal even if the circuit flattened out halfway through travel. With a coupled reference, the horizontal position keeps changing while a saturated circuit stays flat. That makes lost travel visible.

##### Build the test fixture

**Pot 1 — Reference potentiometer.** Choose a linear taper with mechanical travel matching Pot 2. Select its resistance by checking the actual C64U readings over the full rotation. Aim to cover the full usable range, close to 0–255, reaching the extremes only at the stops.

**Pot 2 — Device under test.** Fit the CX30 potentiometer and the experimental resistor network you want to evaluate. The pot numbers identify parts of this fixture, independent of Manager’s paddle numbering.

![Pot 1 and Pot 2 facing each other on a fixed base with an aligned shaft coupler](Development/icons/paddle-coupler.svg)

Secure both bodies, align the shafts on one axis and set both pots to mid-travel before tightening the shaft coupler. Turn the assembly gently through its range. Both shafts must turn together 1:1 without slipping, binding or forcing either stop. Choose one viewing end for the whole test. Clockwise (CW) appears counterclockwise (CCW) from the opposite end.

##### Wire one DE-9 controller port

Power off the C64U before connecting or changing the fixture. Use the numbered contacts on the plug. The solder side is mirrored relative to the mating face.

Hold the five-contact edge at the top. Look into the computer port for the male front view. For a loose female plug, look into the holes for the front view or at the wire terminals for the rear view. Confirm the moulded pin numbers before soldering. The rear drawings show typical loose connectors, not the C64U motherboard.

![Male front and female rear read 1 to 5 above 6 to 9. Female front and male rear read 5 to 1 above 9 to 6.](Development/icons/de9-views.svg)

| Pin | Function | Passive fixture |
|---|---|---|
| 1 | Up | Unused |
| 2 | Down | Unused |
| 3 | Left / paddle button | Unused |
| 4 | Right / paddle button | Unused |
| 5 | POT Y · analogue input | Reference wiper |
| 6 | Fire · also light pen on original port 1 | Unused |
| 7 | +5 V supply | One outer lug on each pot |
| 8 | Ground · common return | Unused |
| 9 | POT X · analogue input | Test wiper |

The table describes the classic controller interface. It does not establish light pen compatibility or the supply current limit on a particular C64U. Do not draw power for additional accessories from this fixture.

![Pin 7 supplies both variable resistors. The reference wiper goes to pin 5 and the CX30 wiper to pin 9. Pin 8 stays open.](Development/icons/paddle-wiring.svg)

The dot joins both branches to pin 7. The arrow marks the wiper, the moving contact. Use one outer lug and the wiper of each potentiometer. Insulate each unused lug separately. Do not join the two wipers or connect either unused lug to ground.

RV1 uses the classic 470 kΩ reference value as a starting point. Measure RV2 across its outer lugs with the part disconnected. Record its value before adding any conversion circuit. The diagram shows the bare CX30 control for comparison. A custom two-terminal network replaces the entire RV2 branch between pins 7 and 9. No fixed resistor value is prescribed.

With the cable unplugged, check for no continuity between pins 7 and 8. Measure from 7 to 5 and from 7 to 9 while turning the shaft. Each resistance should change smoothly. Stop if either connection stays shorted or open.

Technical sources · [Commodore 64 Programmer’s Reference Guide, Appendix I and SID data sheet](https://www.commodore.ca/wp-content/uploads/2018/11/c64-programmers_reference_guide-07-appendices.pdf#page=23) · [Commodore game port inputs](https://www.commodore.ca/wp-content/uploads/2018/11/c64-programmers_reference_guide-06-input_output_guide.pdf#page=9) · [D-sub contact layouts, SD 9](https://media.digikey.com/pdf/Data%20Sheets/Pei%20Genesis%20PDFs/D-Sub_Catalog.pdf#page=29) · [Female solder cup drawing](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/6155/CN-DSUB9SKT00.pdf) · [Atari CX30 schematic C010961, sheet 1](https://www.disciplinas.uvv.br/assets/docs/caderno_engenharia/dan_dramer_atari.pdf#page=34)

##### Select channels and calibrate

1. Power up and leave BASIC at READY. Open **Curve Analyzer** and select **Port 1** or **Port 2** to match the connector. For the wiring shown, select **X circuit · Y reference**. If the two signal wires are reversed, select **Y circuit · X reference**.
2. Choose **Start Test** and confirm the paddle test. Wait for live X and Y readings. The initial preview uses raw reference counts. Slowly sweep between stops and watch the reference channel. A small span wastes resolution. If it reaches a limit early and stays there, select a better-matched reference. Endpoint calibration cannot recover angles that produce the same reading.
3. Check the reference near quarter, half and three-quarter rotation against physical marks. Its readings should progress roughly in proportion to rotation. Endpoint calibration corrects offset and span, but cannot correct a nonlinear taper or coupler slip.
4. Hold the assembly at the CCW stop and select **Set CCW** (0%). Turn to the CW stop and select **Set CW** (100%). The readings must differ. A decreasing reference works too. Check that the graph now shows shaft rotation in percent. Recalibrate after changing ports, channel assignments, reference wiring or shaft alignment.

##### Capture and compare sweeps

1. At the CW stop, enter a label such as **CX30 · 100 kΩ parallel** to identify the configuration. Select **Counterclockwise**. Direction labels describe your intended motion and are set manually.
2. Select **Start** to record. Sweep slowly to the CCW stop, pausing near halfway. Select **Stop**, then **Save** to keep the trace on the graph. **Stop** ends just the capture. **Stop Test** ends hardware sampling.
3. Select **Clockwise** and repeat from the CCW stop back to the CW stop. Save each direction separately. **Clear Plot** clears the preview or unsaved sweep and resets its statistics. If recording, capture continues immediately. Calibration and saved overlays remain. **Remove** deletes one saved overlay.
4. Before changing resistors, choose **Stop Test**, wait for READY and power off the C64U. Keep Manager open. Change the network, power up, restart sampling and check calibration. Label and save the next pair of sweeps for comparison.
5. Compare circuit readings at the same rotation. The dashed diagonal represents an ideal rising linear response. Look for flat ends, jumps and vertical scatter while the shaft is still. Separation between directions may indicate hysteresis or play in the coupler. Check the reference for jitter before blaming the circuit.

**Read the statistics.** Min and Max are observed circuit counts. Range is Max minus Min. Mid is the nearest sample within one percentage point of 50% travel. Sensitivity is range divided by observed travel in percentage points. Compare full sweeps so the figures cover the same travel.

##### Export before reloading

1. Stop recording. **Save** retains an overlay only in the current page. Export before reloading or closing Manager.
2. Select **Export PNG** for the graph, labels and statistics. Select **Export CSV** for individual readings from saved traces and the stopped unsaved capture. The live preview is excluded.
3. Use the CSV trace number, label and direction to group sweeps. Each row includes the port, circuit channel, reference endpoints, elapsed milliseconds, raw X/Y pair, rotation percentage and circuit reading. The graph clips rotation to 0–100%. CSV retains excursions beyond the calibrated stops.

### Audio

Start with Live Monitor. Choose Start Test while the C64U is playing audio. This reads the multicast stereo mixer without generating sound or using BASIC memory. An active Manager Remote Control audio stream is shared. Otherwise Manager starts its own audio stream and stops it on exit. Close external audio streams first because the C64U can redirect them. If reception fails, check multicast access. A dash means no reading. Digital silence reads −∞ on RMS.

In Live Monitor, adjust Meter Gain from −24 to +24 dB in 1 dB steps. Use negative gain for loud recordings and positive gain for quiet recordings. Double-click the slider to return to the center at 0 dB. The browser remembers your setting. Meter Gain adjusts needle movement and PEAK lamp sensitivity. RMS, Peak Hold and C64U audio levels stay unchanged. At the default 0 dB gain, 0 VU corresponds to −18 dBFS. Generated tones always use this calibration and restore the separate Volume slider.

Peak Hold records the highest sample level on each channel. Stop Test preserves both maxima, even when you change the signal selection. Reset Results and starting any test, including Live Monitor, clear both readings to — dBFS until the next nonzero peak.

Each red PEAK lamp lights when its displayed needle reaches 0 VU and stays lit for 100 ms after the needle drops below that mark. The meters measure the mixer signal before the speakers. Listen separately to check physical outputs.

#### Generate test tones

For test tones, lower speaker volume first. Use an idle machine with no other sampler or REU users and no conflicting cartridge. In Settings, check that RAM Expansion Unit is ON and that Map Ultimate Audio is ON in Cartridge & Expansion. Manager never changes these settings or the mixer. Save work, release controls and leave standard BASIC at an empty READY prompt.

Choose Left Channel, Right Channel, Both Channels or Alternating Stereo. Set 100 Hz, 250 Hz, 440 Hz, 1 kHz, 5 kHz or 10 kHz. Frequency Sweep steps through all six frequencies on both channels. Volume controls the sampler voice before starting, from 1 to 16 of 63, initially 3. Choose Start Test and confirm. Tones play on the C64U for about six seconds. Stop Test ends them early.

To check routing, silence other sources and compare Left Channel with Right Channel at 440 Hz. Check which meter rises and which speaker sounds. The requested channel sets the sampler pan. The tester shows each sampler input’s volume and pan plus master volume alongside the measured levels. It checks for muted inputs and opposite hard pans before single-channel playback without changing settings. The actual Audio Mixer pans for Sampler L and Sampler R can blend or reverse the channels. A nonzero opposite channel alone does not establish a fault.

The test enters SYS36896 and uses free RAM at $9000–$90FF. It exchanges the first 16 REU bytes for a waveform. The voice at $DF20 has unreadable playback settings that will be replaced and left muted. The test consumes REU completion status. Avoid typing, RESTORE and reset. Wait for READY after stopping. The local watchdog mutes the voice and swaps the bytes back on timeout if the CPU is running. Manager verifies the returned waveform and BASIC before restoring scratch RAM. A prolonged disconnect can leave scratch bytes behind. If recovery is unconfirmed, check BASIC and the REU before continuing.

### SID

Choose Detect SIDs to read the current configuration. Select Virtual UltiSID 1 or Virtual UltiSID 2 without installing any physical chips. The display shows each UltiSID’s filter curve, address, volume and pan. Physical SID Socket 1 and 2 show the detected model when available. Both virtual UltiSIDs passed all 45 automated checks each during v1.1.1 testing, including verification of automatic retry recovery. Manual listening remains unconfirmed. Empty, disabled, unmapped and unavailable sources cannot be tested. No automatic substitution occurs.

Pass means the measured signal met the check. Suspect calls for review. Fail describes the test signal and cannot by itself establish a chip defect. A filter span below 5% compares the difference in linear RMS levels with the reference amplitude. Two very quiet readings can differ by 20 dB and still fall below that threshold. The separate Filter Characterization tool uses the selected chip’s own signal and noise floor. Experimental engineering methods are for deeper investigation. UltiSID control checks the measurement path and never sets the standard for a physical chip.

A configured range split can expose more addresses sharing the same mixer input. The split number identifies an address, not proof of an extra chip. The test supports aligned SID addresses from $D400 through $D7E0. Expansion I/O addresses are excluded to protect cartridge and REU registers. Shared addresses and mirrors can receive the same writes. Only the selected mixer input is measured.

On his original Ultimate 64 board, Gideon confirmed that SID Player Autoconfig applies only to native SID file playback. Programs and games use the configured addresses and mixer. DMA loading and the native player synchronize SID oscillators. C64U-specific behavior remains unverified. Manager writes the sampler into RAM and starts it through BASIC SYS. Whether those raw DMA writes also synchronize oscillators is unconfirmed. Manager keeps mixer isolation active and leaves both SID Player Autoconfig and Allow UltiSID Autoconfig unchanged. Shared addresses alone do not establish the cause of a weak filter response.

Save work, lower speaker volume and leave standard BASIC at an empty READY prompt. Release controls, stop other sound sources and avoid external streaming, cartridges, remote input, reset or RESTORE during a test. The test uses SYS36896 and free RAM at $9000–$90FF. It temporarily sets the selected Audio Mixer input to −12 dB and mutes the other inputs. It checks readback, preserves panning and master volume and never changes SID voltages. Use a moderate, audible master level.

#### Starting a SID test

Reboot Before SID Test is checked by default. Save your work before confirming Reboot & Start Test. Reboot Only discards unsaved C64 work and clears a temporary cartridge and restores the configured cartridge without ejecting virtual floppy disks. The requested test starts automatically once BASIC is ready.

One reboot covers subsequent tests, voices and retries until you leave the SID tab or hide the browser tab. Clear the checkbox to use the current BASIC session. Both paths check BASIC for up to eight seconds without changing its pointers.

If BASIC stays invalid after SID playback, save your work and use Reboot C64 → Reboot Only before detecting SIDs again. The tester checks memory, mixer settings and the configured cartridge separately on exit. The cartridge setting cannot identify a temporary player still running.

Choose Triangle, Sawtooth, Pulse, Noise, Frequency Sweep, Pulse Width Modulation, Attack, Decay, Sustain or Release. Test Voice plays a short sawtooth reference followed by the selected test and gate off. Choose Test Voice again to replay. Test All Voices repeats the chosen test on all three voices in order.

For the shared filter choose Low-Pass, Band-Pass, High-Pass, Resonance or Filter Sweep and select Test Filter. Voice 1 supplies the signal and displays the filter trace.

#### Filter sessions and automatic logging

In **Hardware Tests → SID → Filter Characterization**, select a detected physical or virtual SID. **Start Sweep** runs the selected method. **Run Full Diagnostics** runs the applicable methods once. The UltiSID control is a separate virtual-only measurement.

Filter sweeps and full filter diagnostics run on the Manager computer. A green dot appears on Hardware Tests. You can switch pages or close the browser. Leave the PC awake, the Manager service running and the C64U connected.

Reopen Manager and choose Hardware Tests to follow the running test. The graph and progress return automatically. If the browser loses contact, Manager keeps measuring and saving results. A problem talking to the C64U can interrupt the test and require recovery. Conflicting operations stay unavailable until cleanup finishes. Use Stop Test to end a run.

**Stop Test** requests cancellation and recovery. Manager checks communication and measurement progress separately. Only use **Continue Test** after recovery has been verified. Older timed or continuous runs and sweeps of every cutoff code cannot be continued.

The progress bars show overall and current method progress. Estimates use measured throughput. Confidence describes measurement quality, not chip health. Manager saves each batch to a timestamped CSV in sid-logs. Use Export CSV to save the current method for Resume and Save HTML for the graph. The automatic multi-method log is a measurement archive, not a Resume file.

#### Physical SID Filter Characterization

Before a physical test, review any custom socket settings. Choose Continue as configured to keep them, or Restore SID Defaults to apply and verify the recommended pair. Restoration happens immediately, even if you later cancel the test. The diagnostic itself never remaps SIDs or changes socket settings.

Select the detected physical socket, choose a frequency (440 Hz by default) and confirm Start Sweep. The unscored sweep samples representative cutoff values from 0 to 2047. Allow a few minutes. It is separate from the 45 checks. Wait for recovery and mixer restoration before starting again. If recovery is unconfirmed, check the Audio Mixer and socket settings. The sampler mutes the selected SID and cannot restore write-only voice registers.

In Cutoff sweep, voice 1 plays a sustained sawtooth. The plot shows cutoff code horizontally and gain relative to bypass in dB vertically. Each batch measures silence, bypass, up to five filter points and bypass again. LP, BP and HP mean low-pass, band-pass and high-pass. Manager refines the strongest resolved BP region and varies resonance there and nearby. Without a resolved peak it marks a fallback around code 1024. The final low-pass noise measurements include code 327 and use a matched bypass. They are separate from the historical listening bursts.

Hover over a point for its readings. Hollow points flag low confidence, including weak signals, clipping or unstable levels. Missing or interrupted captures have no plotted gain. White centers mark resolved resonance measurements. A response near the noise floor cannot establish filter health. Use View to switch frequency. Export CSV or Save HTML before leaving or starting another sweep. Both include the original mapping and indicate that no temporary address mapping was applied.

Stop Test ends the sweep and checks recovery. A confirmed native lease expiry permits one fresh attempt of the interrupted batch after successful sampler recovery. If recovery is unconfirmed, check BASIC, scratch memory and mixer settings before continuing. Completed batches remain available for partial export in the current tab.

Choose Adaptive physical to characterize one detected 6581 or 8580. It starts with that chip’s own triangle response and measures cutoff, resonance, frequency selectivity and repeated tones. A 6581 can change unevenly between adjacent codes. For an 8580, a reversed trend across distinct cutoff intervals warrants a closer look. Neither uses a virtual response as a target.

For a shorter check, choose Frequency sweep and set FC (cutoff code) from 0 to 2047. It runs 55–3520 Hz in both directions. Combined modes includes a notch (LP plus HP) and Null (voice routed through the filter with no output mode). Noise spectrum compares two sets of octave bands. Waveforms, Voice routing, Input levels and Repeatability vary one condition at a time. Sustain changes the input level without changing master volume.

Mode switching compares reversible LP+HP selection, direct LP from bypass or BP, a longer LP hold, mode-first writes and an unfiltered voice. Dry means the voice bypasses the filter with its outputs deselected. A change on the unfiltered voice suggests a shared output effect.

Mixer loading tests all nine combinations of voice sustain and SID volume 4, 8 and 15. Each combines seven output selections with silence, two same-mode bypass readings, a sustained filtered tone and a plain unfiltered control. Allow around ten minutes. Loading comparison uses the same procedure for LP at all nine pairs and the other six selections at sustain 15 and volume 8. Choose the same stimulus and cutoff for both runs. Changing sockets is a separate manual operation. SID volume here is the chip’s four-bit output control. The hardware mixer stays isolated during capture and is restored on exit.

View routed tone to compare the voice passing through the filter with that same voice bypassing it while the output selection stays fixed. View selection to compare the unfiltered voice with and without the outputs selected. Negative dB means quieter. Near-floor and weak references cannot support precise comparisons. The chip's DC bias cannot be measured directly from these recordings.

The Dry row compares plain bypass with same-mode bypass. Its tone gain has the opposite sign to selectionDb. In the CSV, harmonics lists H1 to H5 in dBFS for idle, first reference, observation and final reference. Window traces start with milliseconds and RMS dBFS. Reference windows then list H1 through H5. Observation windows list H1, H2, H3 and H5. A triangle already has odd harmonics, so compare with the matching reference before attributing harmonics to distortion.

Choose View to compare traces. Tone plots use the fundamental. Matched RMS includes harmonics. A blank gain means the measurement could not resolve a reliable ratio. CSV and HTML include the references, confidence, estimated settling time and spectrum. Settling starts at the first captured window after observing a stage change. It cannot time the register write itself.

Functional means the measured controls respond repeatably. Atypical but functional means selectivity is present with an unusual trend. Inconclusive includes partial data, unstable readings or too little evidence. Suspected malfunction flags a path for independent checks. Only an independent hardware investigation can establish Confirmed malfunction. These screens do not change the 45 scores or certify factory tolerance.

UltiSID control requires an already independently mapped virtual source and mirroring disabled. It checks the acquisition path only. It never supplies a physical pass threshold. Advanced methods and Resume always use the current BASIC session without reboot.

Continue Test is beside Stop Test. After an interrupted filter test, wait for recovery to finish. If the Manager service restarted, choose Detect SIDs and select the same chip. Open Filter Characterization and choose Continue Test. Manager checks the original machine and settings, restores the graph and progress, and adds readings to the same CSV. Each group of up to five readings needs a reference before and after it, so an unfinished group is measured again. Completed groups and earlier tests are skipped.

Keep the computer awake. A long run has no automatic time limit unless you select Timed. If recovery or the machine identity could not be confirmed, continuation is unavailable. Keep the original log. Starting another sweep replaces the current continuation point. Use File Actions → Resume for an older exported sweep.

Clear Graph beside View restores the empty grid and resets progress. It keeps your SID, method, stimulus and saved files. It removes the browser resume point, so export any unfinished sweep first. Wait for testing and recovery to finish before clearing. A new run starts fresh unless you choose Resume.

Click the log filename to see its full path. Open File Actions for Load CSV, Resume, Export CSV and Save HTML. After an interruption, save CSV and check recovery first. Use Load CSV, detect the same source, review its settings and choose Resume. The unfinished batch needs both bypass readings. Earlier completed batches are retained. A legacy export cannot establish machine identity. Confirm the same machine and mixer yourself. A resumed advanced run keeps its data but remains Inconclusive across sessions. Browser storage is best effort for up to 1,000 rows. Keep the original CSV.

#### Full diagnostics

Choose Run Full Diagnostics and confirm once for 45 checks on the selected SID. Allow several minutes. Keep the tab visible and avoid changing SID or mixer settings. Follow progress below the scopes.

Commodore listening procedure (checks 1–4). Listen for sawtooth, triangle and pulse in that order. In each pass, Voices 1, 2 and 3 take turns playing six notes each, rising in pitch range and volume (4, 8, 15). Then listen for three filtered noise bursts, one per voice. In Full Report, record whether you heard all three voices, levels and bursts. Save Report to PC includes these observations separately from the automatic scores.

This independent 586220 equivalent uses the original pitch words, so PAL and NTSC sound slightly different. Both service manuals describe the noise finale, but the archived 781220 Dead Test image ends after the notes. Timing is approximate. Safety checks add pauses between passes. A retry repeats the affected pass.

64U Manager measurements. Checks 5–39 retain ten tests on each voice and five shared filter tests using Voice 1. Checks 40–45 measure each oscillator at 55, 110, 220, 440, 880, 1760 and 3520 Hz and check volume steps 4, 8 and 15 at a fixed 440 Hz on each voice. Choose Octave Sweep or Volume Progression with Test Voice to repeat one. Weak or missing output warrants checking the audio path. All automated judgments, including those for the listening passes, are 64U Manager assessments.

If the baseline or measurement windows are too short, the tester retries the affected check up to twice with fresh audio. Suspect and Fail results are never retried automatically. Full Report lists retries and counts only the final result for each test. A flagged result does not stop the sequence if the next test is safe.

Stop Test requests cleanup. Loss of audio, changed routing or an unconfirmed recovery can interrupt the run. Wait for recovery before starting another test. An interrupted run keeps completed measurements and excludes unfinished checks from the totals.

#### Reports and results

The full report opens after cleanup. It shows the source, model or filter curve, address, start time, totals and measured frequency and RMS ranges across test stages. Choose Save Report to PC for a standalone HTML copy. Full Report reopens the latest run, even after individual checks or Detect SIDs. It is stored in this browser when local storage is available. Reset Results clears it. Confirming another full run replaces it.

The scopes show captured mixer samples scaled for visibility. Compare dBFS values for level. Pitch is estimated from periodic signals and may be unavailable for noise or silence.

Green Pass means the measured response met the test criteria. Amber Suspect calls for another check. Gray means Not Tested. Inconclusive means source isolation or reliable measurements could not be established. Red Fail requires sustained digital silence during an expected waveform after a clear reference. It applies only to that test. A silent reference on every voice calls for a routing and volume check first.

Compare the same test on each voice. Normal 6581, 8580 and UltiSID filter curves, envelopes and output levels differ. The checks compare response changes and relative levels rather than imposing one chip’s filter curve. Use Listening check to record what you hear separately from measured results. Results lists the tests by source and voice, including separate shared filter entries. Reset Results or a fresh discovery clears individual test history.

Stop Test or leaving the tab requests cancellation. Wait for READY and mixer recovery before switching tests. The native watchdog silences the test voices even after a lost connection while the CPU is running. Previous write-only SID voice settings cannot be reconstructed. The app checks BASIC and restores the scratch page and temporary mixer edits. A prolonged outage can prevent restoration. Reconnect and inspect Results and Audio Mixer before continuing. The only reboot is the one you confirm before testing.

### Display

Choose a pattern with Previous, Next or the list. The local preview uses the same bitmap as the C64U with approximate colors. It does not read the monitor. Save your work, leave standard BASIC at READY with all keys released and choose Start Test. Confirm once. Use the monitor connected to the C64U for adjustments. The pattern stays on screen while this tab remains active. Switch patterns manually or choose Stop Test.

Standard C64 Colors is the first and default pattern. It uses the active C64U palette without reprogramming it. The top row follows CTRL 1–8 (black, white, red, cyan, purple, green, blue and yellow). The bottom row follows C= 1–8 (orange, brown, light red, dark gray, medium gray, light green, light blue and light gray). Each block is 40 × 100 pixels. The border uses GR2 (medium gray), color 12 in the active palette.

18% Neutral Gray Card uses RGB 118, 118, 118 (#767676) for both the screen and border. Adjust color balance until the gray appears neutral, without any visible color tint. The card requires verified temporary palette programming.

Use Precision Crosshatch for straightness and Checkerboard for contrast. After 18% Neutral Gray Card, choose Scrolling Grid — Left to Right, Right to Left, Top to Bottom or Bottom to Top. Follow the moving lines to check for judder. All four directions use the same square spacing as Precision Crosshatch and travel one cell in 62 PAL frames or 56 NTSC frames. Adjust the connected display, using the local preview only to identify each pattern.

Start Test reads the active palette when the Command Interface is enabled and idle. Without a valid snapshot, the preview is approximate and calibration patterns cannot run. Pure Black, White, Red, Green and Blue, Neutral Grayscale and Brightness and Contrast use temporary hardware palettes. Grayscale runs from 0 to 255 in steps of 17. Use the dark and light rows of Brightness and Contrast to check clipping.

Verification checks palette bytes. HDMI range, scaling, scan lines and analog conversion can affect actual levels.

#### Display memory and recovery

The test needs standard VIC bank 0, sprites off and free RAM at $0C00–$0FE7, $2000–$3F3F, $4C00–$4FE7, $6000–$7F3F, $8000–$868F and $9000–$90FF. BASIC data must end before $0C00. Avoid cartridges, remote input, settings changes, RESTORE and reset. The two buffers switch during blanking. A uniform field can appear briefly while the firmware changes palettes.

Leaving the tab stops the test. Wait for READY and confirmed recovery. The native watchdog restores the original palette and VIC settings on loss of contact while the CPU and Command Interface remain responsive. An outage may prevent RAM cleanup. If palette restoration fails, the tester reports it and retains two copies of the 48 original RGB bytes at $8400 and $8500. Avoid starting another test until recovery is resolved.

## Print Manager

Print Manager manages the C64U’s emulated printer and shows jobs in the configured output directory. In **Printer Settings**, adjust printer emulation, character set, density, page height, margin, and output format where available. Use **Browse** to choose the output directory and **Save** beside Filename Prefix to change the base name for new jobs.

Print from a C64 program to the configured IEC printer device, or use **Print Test** in Print Jobs. Print Test runs on the C64U and clears the current C64 program memory after confirmation, so save your work first.

Use **Refresh** in Print Jobs if the completed output has not appeared. Select a job to open its preview.

Use **Zoom In**, **Zoom Out**, the percentage, **Fit to Window**, **Fit to Width** and **100%** for image previews. Close clears the preview and selection while leaving Print Manager open.

Use **Download** for the original job. Select image pages and choose **Save as PDF** to export them in list order. **Delete** removes selected output files after confirmation.

RAW output contains native printer bytes. The text preview is approximate, and image graphics or PDF export require supported image output. Printer Settings and Print Jobs have separate Refresh buttons.

## Hardware-aware Recommended Settings

**Start here** — Use Guided Setup to check the machine. Recommended Settings shows only settings for the current page and task. For the full catalogue, open Settings → Recommended Settings and choose All Settings under Usage profile. Use Manage Profiles for your saved SD configurations and Backup & Recovery for partial PC snapshots.

**Compare tasks** — Choose a Usage profile. Compare with appears when another relevant task shares settings. Both columns use the same readings. Only the active profile offers checkboxes. Switch profiles makes the other profile active and clears selections. Refresh also clears them. From Settings, clear selections to open Manage Profiles. Choose Actions → Create Profile to capture supported values on SD. On narrower screens the panel title and action buttons may use separate rows. Advice opens Recommended Settings for the current category.

**Check the changes** — Expand a setting for the reason and limits. Manual review means use the dedicated controls. Select all shown includes only selectable changes in the filtered list. Selected only includes choices hidden by filters. Review selected shows the final list. Cancel leaves settings unchanged.

**Return to previous settings** — Apply selected requires a verified partial snapshot and firmware readback. Changes are for this session. Review previous settings opens that snapshot against current values. Review all differences in each category, including later edits, before confirming a restore.

**If interrupted** — Stop editing if rollback is uncertain. In Backup & Recovery match the machine code, date and Before change snapshot ID. Compare before restoring. Credentials, protected hardware, paths and memory contents require separate recovery.

**SID safety** — Check addresses in SID Settings. Maximum Voices is experimental. Simultaneous playback remains unverified and software must support each address. Electrical defaults stay in the individual socket controls. Shared addresses can be intentional.

**Choosing for performance** — Use original timing first. Change one setting at a time and check loading, sound and controls with the intended program. A higher speed can disrupt timing. Keep custom values when they work.

**Reading the evidence** — Already correct means a match for this task. Keep current preserves your choice. Only two printer labels specify factory values. Four guide references concern the 64C. Missing readings do not prove equipment is absent.

| Usage profile | When to use it | Benefit and proposed settings | Compatibility check |
|---|---|---|---|
| Everyday compatibility | Run ordinary C64 software | Original timing helps older programs run predictably. Check logging and single-SID mirroring. | Keep intentional turbo or custom routing for software that requires it. |
| Classic joystick games | Play a joystick game | Restore standard port order and timing. Check for a forced paddle input. | Keep swapped ports or keyboard controls if your game needs them. |
| Load from Drive A | Load a multi-file disk | Check the drive number for follow-up loads and review what happens when you mount a disk. | Check physical device numbers first. Leave custom loaders and mounted disks alone. |
| SID music on main output | Listen through a monitor or amplifier | Check HDMI and unmute the primary SID at a reduced level when routing is clear. | Lower the amplifier first. Master volume affects other channels. Keep stereo panning for multi-SID music. |
| SID music on built-in speaker | Listen on the built-in speaker | Check speaker enable and the primary SID channel to hear local sound. | Review every speaker level first. Shared addresses need manual review. |
| Match virtual SID models | Match a virtual SID sound | Match combined waveforms to the mapped filter family for consistent emulation. | Keep deliberate sound mixes. Physical components stay separate. |
| Mouse applications | Use a mouse in an application | Use mouse input and constant pointer speed for precise movement. | Keep cursor emulation for keyboard-only programs. |
| Tape playback | Load a tape image | Match tape speed to known PAL or NTSC timing for more reliable loading. | Check the recording region first. Hybrid video modes need manual review. |
| Software requiring a 512 KB REU | Run a program requiring 512 KB of expansion RAM | Review REU mode and capacity to meet the program requirement. Larger sizes are kept. | Save expansion data first. Check cartridge conflicts and any GeoRAM requirement. |
| Manager on a trusted local network | Manage files on a trusted network | Review web and FTP access for settings and file transfers. | Keep unused services off. Changes can disconnect Manager. Never expose services publicly. |
| Standard printer page | Reset standard page margins and height | Review the two documented page values for consistent printing with an enabled printer. | Finish pending jobs and check custom paper sizes first. |
| Development and debugging | Work with long filenames | Keep both ends of filenames visible while preserving speed and logging choices. | Test acceleration separately with compatible software. Check the result at original speed too. |

## Backup and Recovery

Open **Settings → Backup & Recovery** or use the button in **Guided Setup**. The guide itself remains read-only. The backup panel is a separate workflow. Existing SD Profiles remain available.

### Create, export and import

1. Check the intended C64U in About. Choose **Backup Current Configuration**. The Manager backend saves a partial JSON recovery point on its PC. Check the timestamp, Manager version, product, model, firmware, API, machine fingerprint, reported SID identities, drive types and recorded count.
2. Choose **Export Backup to PC** for an independent copy. Keep it privately on separate storage. Files are unencrypted. The machine identifier is represented by a fingerprint. Backups with the same model can belong to different machines.
3. Choose **Import Backup from PC** to add a trusted UTF-8 JSON file up to 128 KiB. Manager checks the format, checksum, timestamp, hardware metadata, field names, types and allowed values. Files with duplicate keys, unknown fields or values in excluded fields are rejected. A checksum detects corruption but does not authenticate the author. Import does not apply anything.

### Coverage on the 1.2.1 reference catalogue

|Classification|Fields|Meaning|
|---|---:|---|
|Restorable|83|Eligible differences can be applied after machine, session and live firmware checks.|
|Conditional|25|Drive options require matching drive settings and unmounted media. SID routing requires empty reported sockets. Turbo tuning depends on the mode.|
|Read only|60|Recorded when reported. Review physical SID, power, hardware-specific, display, memory and bus changes separately.|
|Excluded|45|Network, Wi-Fi, Ethernet and stream settings, credentials, free text and file paths are omitted. No stored value.|
|Total|213|Up to 168 readings. All backups are partial.|

Missing or unsupported values show **Unavailable** and reduce the count. New firmware settings outside this catalogue are outside the backup. Keep separate copies of ROM images, cartridges, disks, active programs, REU contents, print jobs, browser preferences, local connection settings and physical device assignments. A reported identity is not proof of working hardware.

### Compare and restore

Select **Backup to review**. Use **Compare Configurations** against a second saved record for offline inspection or **Current machine** for live readback. The first value column is the comparison target. The second is the source backup. Choose a category to filter the inventory or select **Differences only**. Yellow highlights a different value. Only eligible rows can be restored.

**Restore Configuration** refreshes the live comparison without writing. Check the categories you want. The numbers show eligible changes. Filtering leaves category selections intact. Select **Restore Selected Categories** and check the machine code, date, categories and count. Cancel leaves the machine unchanged.

Restore is restricted to an identified C64 Ultimate on qualified firmware 1.2.1 and API 0.1 with the same fingerprint, product, model and reported socket identities. A missing identifier, changed board or incompatible firmware permits comparison only. Close the native menu and check that native Auto Save Config is No or Ask. Keep the machine idle. A stale comparison requires a fresh review.

### Automatic recovery points

The Manager PC stores records in **configuration-backups** beside **connection.json**. The service account may own that folder. Use Export for a browser download. Local files accumulate without automatic deletion. Keep free space available. Manual captures, pre-change and pre-restore snapshots share the same partial coverage.

Manager takes one recovery point before the first firmware configuration write in a supported Manager settings transaction, including profile restore and CFG application. Saving a backup, viewing settings, cancelling a preview and temporary hardware diagnostics do not themselves trigger a pre-change snapshot. Native-menu edits, other controllers, memory writes, file operations, mounted media and hardware switches are outside this mechanism. An excluded field cannot be recovered from a snapshot. A failed snapshot write blocks the configuration write.

Backup restoration saves and rereads its own recovery point before applying changes. It verifies selected settings through firmware readback without requesting flash storage, ejecting disks or rebooting. A successful session restore cannot establish cold-start persistence. Refresh other panels afterwards.

### If restoration is interrupted

1. Stop further changes. Read the result and note the recovery snapshot code. If the browser lost contact, reopen Backup & Recovery and find the most recent **Before restore** entry for that machine.
2. A verified rollback means the selected original values matched readback. When rollback is unverified, check the native menu and machine identity locally. A lost response can follow a successful write.
3. Compare the snapshot with the current machine. Review the remaining differences and dependencies individually. Correct protected settings through their dedicated controls only after checking the hardware. Never repeat a write blindly.

## Configuration safety and recovery

Review changes on the intended machine. Finish any conflicting hardware test or remote session first. Stop and cancellation remain available during a test. Another browser tab on the same backend cannot queue a competing machine change to run after the test. A second Manager backend, the native menu or another controller can still change the machine independently.

**SID Settings.** Routing proposals leave socket enable, capacitors and the 1K resistor alone. Use the individual socket controls or Restore SID Defaults for an identified chip. Save electrical changes separately and check the confirmation before applying. The diagnostic preflight offers a separate immediate session restore. Keep custom values by continuing without restore.

**Persistence.** Most Settings changes are for the session. Check the native Auto Save Config policy. Outside Explorer, eligible mixer and lighting changes save complete categories to flash after confirmation. Ordinary printer edits are live. Saving the printer output path outside Explorer persists all Printer Settings, even if the path is unchanged. Review earlier edits first. Apply Fast Reset separately because it reboots the machine.

**If a change fails**, read the recovery message before retrying. A verified reversal means current settings match the original readback. If recovery is uncertain, refresh, check the native menu and compare against your original values. The device may have accepted a request whose response was lost. Do not repeat flash, power, network or reboot actions blindly. Flash persistence still needs independent confirmation after a planned restart.

**Backup limits.** The 1.2.1 reference includes 132 profile-eligible fields and 81 exclusions. Profiles omit physical SID sockets and physical routing, network interfaces and credentials, modem, stream destinations, printer path, SoftIEC mapping, some expansion, power, bus and native cleanup options. Detected values and fixed fields cannot be restored. Check field hints in the profile editor. Changes to virtual SID routing require empty physical sockets. Keep registered ROM images, media, memory contents, partition maps and local preferences separately. Profile export does not preserve active work or guarantee recovery after a reboot.

## Profile actions

Open **Manage Profiles** in **Settings**. The **Actions** menu groups **Create Profile** and **Import Profile** together. Select a profile for **Rename Profile**, **Duplicate Profile**, **Export Profile** and **Delete Profile**. Unlock a profile before renaming or deleting it.

Profiles store selected C64U settings on the C64U’s internal SD card under `/SD/64U-Manager/Profiles/`. They exclude credentials, connection-critical settings, mounted media, and unsupported values. Profiles do not update the saved ROM Sets or write to C64U flash.

Locked profiles can be viewed, restored, duplicated, and exported. Unlock a profile before editing it or choosing **Rename Profile** or **Delete Profile**. **Duplicate Profile** makes a separate copy for experiments.

**Restore Profile** validates dependencies, applies changed values, and checks readback. It reports **Already Matches** when there is nothing to change. Review the confirmation if it calls for ejecting disks or rebooting. On a failure, the app attempts to roll back changes it already made.

Use **Actions → Export Profile** to save a JSON backup on the PC and **Import Profile** to bring it back. A profile can refer to registered custom ROMs. Importing the profile does not copy the ROM files.

## Configure and switch ROM sets

In **Settings → ROM Selection**, choose the KERNAL, BASIC, Character, 1541, 1571 and 1581 ROMs in each of **ROM Set 1** and **ROM Set 2**. Select **Save** in each panel to remember its choices locally. Saving does not change the C64U or reboot it.

Either set can use **Built-in Standard** as its KERNAL, or choose a KERNAL file exposed by the connected C64U, including an installed color variant. Select standard or alternate drive ROMs independently for each model. Each drive selection applies to both virtual floppy drives. The firmware shares one drive ROM file list across models, so choose custom drive ROMs only for their intended model. The app checks file size and excludes filenames that explicitly identify a different model.

Custom ROMs must first be loaded through the native C64U menu to register them in internal Flash. After registering a ROM, select **Refresh** to update both panels. The dropdowns list the built-in choices and compatible ROMs exposed by the firmware from its internal Flash ROMs directory.

The green **Active ROM Set** indicator in Settings identifies the verified set. The active indicator is read-only. Choose **Use This ROM Set** on the inactive panel. Both panels offer this action when neither saved set matches the verified state. Activation applies that panel's saved values. Eject all mounted virtual floppy disks and let any pending writes finish, then confirm **Activate & Reboot**. 64U Manager automatically restarts the C64 and keeps the progress dialog visible during verification. The app checks the visible KERNAL bytes, the configured ROM selections, and the ROM names reported by enabled drives. Stock REST cannot detect a temporary drive ROM loaded outside 64U Manager. Switching applies for the current C64U session and does not save to Flash.

## Reset or reboot the C64

Choose **Reset C64** in the sidebar and confirm to reset the running C64 while keeping the cartridge configuration and mounted disks. Choose **Reboot C64** for a full machine reboot. The confirmation offers **Eject Virtual Floppy Disks & Reboot C64**, **Reboot Only**, and **Cancel**. The eject option safely removes images from both virtual floppy drives before rebooting and stops if ejection fails. Reboot clears a temporarily launched CRT and restores the configured cartridge, if any. 64U Manager refreshes drive status afterward and leaves the PC service running.

## Drives

The Drives page shows drive positions 8–15. **Virtual Drive A** and **Virtual Drive B** show their enabled state, current drive number and drive model, and any mounted image. The drive number appears beside the drive name. The center button below the disk window shows **Load** for an empty drive and **Eject** for a mounted disk. It is disabled when the drive is off. **Options** is at the right end of the same row. Eject the image before changing the drive model, number, or enabled state. Choose **Refresh** to reread the hardware status. If a status read fails, Manager marks it unconfirmed and retries the read once. If the retry fails, refresh again before repeating a disk operation.

With **Auto** selected, D64/G64 uses 1541, D71/G71 uses 1571 and D81 uses 1581. A manual model stays selected until you change it. **Options** shows **Drive Assignment** above the existing settings. To move a device, open Options on the empty destination, choose the device showing its old number, save and confirm Move. Set the same number on physical hardware. Reserved numbers are unavailable. Choose Save to apply the changes or Cancel to discard them. The number badge on the panel is read-only.

### Physical devices

Choose **Options** in the Unassigned bay matching the device’s drive number (8–15). Choose **Drive Assignment** and **Save**. For **Other** or **Physical Hard Drive**, enter a **Drive Name** or leave it blank for the default badge.

Use **Options** again to change the name, or select **Unassigned** to release the address. Reservations are shared by browsers using this Manager service and survive restarts. A physical panel stays visible even when its drive is off, disconnected or absent. Only moving or removing the assignment releases its number. Set the physical address separately. A blank slot does not indicate power or media status.

If an external change puts a virtual drive at a reserved number, Drives shows both panels and a Drive Number Conflict warning. Eject any mounted image and select the virtual drive from an empty slot. A virtual drive always needs a number. If the C64U reports a different number after reconnecting, check the previous number in Options before moving it back. For example, leave the physical 1541 on 11 and move the virtual hard drive to 12 if available. Manager never moves either assignment automatically. When upgrading, open the browser profile that held your old labels to import them. If labels differ, review the physical drive’s Options and save your choice.

#### Read a physical floppy

Physical floppy operations are awaiting physical verification. Each black window shows progress, the disk name or a message for that drive. Click a raised amber warning or red error button to see the affected drive, recommended steps and disabled controls. Expand Technical Details for troubleshooting. Opening or closing the dialog sends no drive commands. Unable to Communicate with Drive means Manager cannot verify recovery. When the cause is known, the affected window names it. A timeout alone does not establish that a drive is absent. Drive Not Ready does not establish that the disk is missing. Directory and Format remain disabled on every affected floppy during lockout. Technical Details include the drive number and interrupted phase when the local recovery record provides them. Options remains available for reviewing assignments. Refreshing the display does not release the lock.

Use a Commodore 1541, 1541-II, 1571 or 1581 with a unique drive number. Check the cable, power and disk latch. Leave standard BASIC at READY with no open files. Save your work first and leave $C000–$C7FF free for temporary use.

Choose Directory to read the disk without loading the listing into BASIC. The black window shows the last disk name read. Check the name and ID in the dialog. Scroll to review filenames, types, sizes in blocks and free blocks. Choose Refresh after swapping disks. Close returns to Drives.

Select a closed PRG with a unique, literal filename. Load Program replaces the current program. Run Program also starts it. Use only trusted programs. Manager reads the directory again before transferring the selected file through IEC. A matching directory does not verify file contents.

#### Format a physical floppy

Formatting permanently erases the entire floppy. Check the drive number and insert only a writable disk you can erase. Choose Format and enter a disk name of 1–16 letters, digits, spaces, periods, underscores or hyphens. Use two letters or digits for the disk ID. Confirm erasure and choose Format again.

Keep the disk inserted and the drive powered until verification finishes. Manager reads the directory back and checks the disk name, ID, empty listing and free space. If verification fails, stop and preserve the diagnostic record. Never assume a failed confirmation means the disk was left intact.

During a read, Cancel replaces Directory. Choose Cancel to request a stop. A blocked call may take several seconds to reach its deadline. Allow cleanup to finish. Formatting cannot be cancelled once issued. If Manager cannot confirm recovery, stop disk operations. Check power and cables. Do not resume until recovery is confirmed. The lock persists across restarts when cleanup is incomplete or the drive’s state cannot be confirmed. Manager does not retry, reset the machine or change bus routing.

### Virtual Hard Drive

Use the ON/OFF button when the current firmware mode allows it. The button immediately shows the requested ON or OFF state and ignores repeated presses until confirmation. If confirmation fails, Manager restores the previous state and shows an error. Choose **Options**. Review the diagnostics below **Drive Assignment**. To move the drive, choose it from an empty slot’s Options. Choose Save to apply changes or Cancel to discard them.

Select **Add Partition** or pick an existing mapping and choose **Change**. In File Manager, choose **Use This Folder** or select a DNP image and choose **Use Selected DNP**. Review any reset prompt. **Remove** removes the mapping and leaves the files on storage.

Use **Save Partitions** to request persistence for the next startup. Check the result before relying on it. To browse a mapped partition, choose **Virtual Hard Drive** in File Manager.

Create a DNP with **File → Create Blank Disk Image → DNP** in a writable folder.

To work with files, select **Virtual Hard Drive** in the File Manager’s storage dropdown and open a partition. Double-click a DNP file within a mapped folder or select **Open DNP** to browse its contents. You can transfer supported files between DNP, SD, and USB. For example, copying `GAME.D64` into a DNP stores its original bytes as `GAME.D64.usr`.

## Settings

### Guided Setup and System Assessment

Choose **Guided Setup** in the Settings header. Its **Recommended Settings** button opens a separate review with its own confirmation. The guide reads information from the selected machine and lists suggested actions. It never applies a setting, saves to flash, mounts media, enables a socket, starts a stream or runs a hardware test. You can open it without a connection. If no address is configured, check **64U Manager Settings**.

|Step|What to look for|
|---|---|
|1 · Connection and firmware|Compare the reported model, address and firmware with About. The reference catalogue covers C64U firmware 1.2.1 and API 0.1. A different version deserves a manual check.|
|2 · Storage and volumes|Review the FTP root listing and SD profile location. A listed volume does not establish write access.|
|3 · Virtual and physical drives|Check the enabled drive and printer numbers. Physical reservations include offline devices. Compare them with actual switches before resolving overlaps.|
|4 · Video and display|Check the system mode and monitor settings. DVI can explain missing HDMI sound.|
|5 · Audio and SIDs|Review reported chip identities, capacitor and resistor values, addresses, virtual filter choices, mixer levels and mirroring. Shared addresses can be intentional. No simultaneous voice count or sound quality is certified.|
|6 · Input devices|Confirm joystick routing, mouse mode and paddle settings. Keyboard contacts and physical controllers remain unverified.|
|7 · Memory and expansion|Check REU size, preload and interface conflicts. Identify external hardware yourself before considering changes.|
|8 · Compatibility and performance|Review Turbo, loading, reset and native auto-save behavior. Keep timing-sensitive software in mind.|
|9 · Network and remote access|Review web, FTP and Telnet services and interface addressing. The guide does not request your password or test remote playback.|
|10 · System assessment|Review the most important finding per section. Select any section for individual findings and suggested corrective actions.|

**Reading the indicators.** Green **Ready** means the reported settings passed the checks shown. Yellow **Needs attention** marks a choice or potential conflict to review. Red **Confirmed problem** indicates conflicting reported settings, such as two enabled virtual drives assigned the same number. Gray **Unknown or unavailable** covers missing evidence, skipped sections and unchecked sections. A physical device can still be connected when the firmware cannot identify it.

**Detected** describes a reported device identity. **Configured** describes a reported setting. **Functionally verified** requires separate evidence that the device works. Guided Setup does not grant that status. A successful read or volume listing proves only that the particular read succeeded.

Use **Next**, **Back** or a section button. A first visit reads that section. **Skip** discards its findings and excludes it from summary refresh. Revisit it and choose **Include and check** to bring it back. **Refresh** repeats a section read. **Refresh included sections** on the final page reads all nine sections except skipped ones. If Manager is busy, wait for the current operation to end before refreshing.

**Exit**, Escape and **Finish** close the guide. In the same tab, the guide remembers your place and skips for the selected address while session storage is available. Results stay in page memory and can become outdated. After a reload or changes elsewhere, refresh the included sections to reassess. No readings are saved to a profile.

Choose **Settings** just below **Drives**. Joystick Input, Video Mode, Profiles, Turbo Boost and Quick Actions appear above the 16 configuration categories. Quick Actions includes Remote Control and Remote Joystick. Use **64U Manager Settings → Screen Colors** to customize Settings and Quick Controls separately. The connection status indicator remains in the sidebar.

### Quick controls

**Joystick Input.** Choose Normal, Swapped, WASD Port 1, or WASD Port 2. Swapped changes which logical port the physical jacks feed. WASD modes map keyboard controls to the selected port and are independent of browser USB joystick input.

**Video Mode.** Select from the reported PAL, NTSC, PAL-60, NTSC-50, and line variants. A connected display may briefly resynchronize. Use the mode your display and software support.

**Turbo Boost.** Select the desired MHz value from **Speed**. Changing speed while OFF remembers the choice without enabling Turbo. ON enables Manual Turbo at that speed. OFF returns the CPU to normal speed and retains the selection for the next use.

**Quick Actions.** Choose **C64U Remote Control** for video or **C64U Remote Joystick** for controller input alone. **Eject All Virtual Floppy Disks** removes both floppy images after confirmation. Temporary writes are lost on ejection.

### Categories

**Audio & Speaker Mixer.** Set Master Volume and individual source levels. Adjust pan in the Audio Mixer and use Speaker Enable and source volumes for the built-in speaker.

**Cartridge & Expansion, RAM Expansion Unit, ROM Selection.** Inspect the supported cartridge and expansion options, including Ultimate Audio mapping, set the REU state and size, and create or activate saved ROM Sets. Saving a set records its selections. Using a set applies its saved ROMs and can require a reboot. Register supported custom ROMs through the native menu first.

**SID Settings.** Configure SID sockets, UltiSID sound parameters, addressing and mirroring, and SID Player behavior. Respect address conflicts and qualification limits. A detected SID type is hardware status.

Restore SID Defaults works independently for each physical socket. Firmware detection selects 470 pF with the 1K resistor On for a 6581, or 22 nF with the resistor Off for an 8580. Custom shows a difference from the recommendation. You can keep your manual settings. Empty or unidentified sockets have no restore action available. Confirming restoration replaces only the two settings for that socket, including their pending edits. Manager checks firmware readback and leaves voltage, enable, addresses and other edits alone. Changes apply to the current session. If verification fails, refresh and check both values before retrying.

**Turbo Boost and Machine Tweaks.** Use the detailed Turbo Control, CPU Speed, Badline Timing, and SuperCPU Detect options. Machine Tweaks contains hardware behavior settings such as tape playback and DMA load behavior. Read the footer for reboot requirements before applying.

**Video Settings and Joystick & Controllers.** Configure the exposed HDMI and video options. Adjust joystick routing, paddle override, and supported mouse behavior. A display may briefly resynchronize when its output mode changes.

**LED Lighting and Power Settings.** Select lighting modes, patterns, intensity, and colors for the LED strip and keyboard where supported. Power LED outputs and power behavior have their own persistence rules.

**Network Settings.** Review identity, Ethernet and Wi-Fi status, service settings, and time synchronization. Protected network fields and services are read-only through the Manager to preserve connectivity.
1. If Manager loses contact while applying a network change, it tries to reconnect to the original address. It checks the device identity and restores only values from that change. Wait for the result before trying another edit.
2. If contact is still lost, check the address on the C64U display. In Manager’s Connection Settings, connect to that same C64U at its current address. Open Network Settings, choose Refresh, then choose Restore Network Settings if available. Check the restored values before saving anything.
3. If neither interface is reachable, use the C64U display to restore the original network connection and web service first. Manager cannot repair a disconnected link remotely. Keep your original address settings handy and leave credentials private.

**Modem Settings and Data Streams.** Configure the exposed SwiftLink modem options and stream destinations. Changing modem options can restart the listener. The Data Streams panel configures the destinations reported by the firmware. Use Remote Control to start and stop its live viewer streams.

**User Interface.** Configure supported native menu behavior, appearance, and temporary-file preferences. These settings describe the C64U’s own interface.

### RAM Expansion Unit (REU)

Open **Settings** and use **RAM Expansion Unit** to check the current state and configured memory size. 64U Manager reads these values from the C64U and leaves them as configured at startup. Select the **ON/OFF** status control to turn the REU on or off and **Memory Size** to choose a size advertised by the device. **Refresh** rereads both settings. Use the native C64U menu to load or save an REU image or manage GeoRAM mode.

### Connection

On the C64U, open **Menu → Network Services & Timezone** and set **Web Remote Control Service** and **FTP File Service** to **Enabled**. Web Remote Control Service provides the REST API used by 64U Manager. See [C64U network services](INSTALL.md#c64u-network-services) for setup.

Open **Settings → 64U Manager Settings → Connection** to enter a different C64U IPv4 address, change the local server port, or reconnect. The default port is 64000 and the standard address is http://localhost:64000/. The installed service saves connection settings under `/var/lib/64u-manager/` on Linux and `%ProgramData%\64U-Manager\` on Windows. The server binds to localhost and continues running after you close the browser.

## C64U Remote Control

Open **Settings → C64U Remote Control**. The viewer uses the native VIC video stream and supports PAL and NTSC. The C64U needs an operational wired Ethernet connection to send streams, even if management uses Wi-Fi.

Choose **Multicast** for video and optional stereo audio. **Unicast** is a video transport option. Choose **Start** to begin video. Starting VIC video takes over the native video stream and stops a running Debug stream.

Choose **Audio OFF** to turn audio on while using Multicast. Set listening level with **Volume**. This adjusts browser playback without changing the hardware mixer.

To type on the C64U, turn **Keyboard** on and click the live picture. Use the PC cursor and function keys, Left Alt for Commodore, Esc for RUN/STOP, Home for CLR/HOME, and Pause or Page Up for RESTORE. Clicking away releases captured keys.

For a USB controller connected to the PC, select a C64 **Port**, then turn **USB Joystick** on. Use the directions and primary Fire button.

Choose **Stop** or close the window to end streaming and release injected controls. Video, keyboard, and joystick output do not start automatically.

### Check the stream

If video works but audio is silent, check that Multicast and Audio ON are selected, the C64 is producing sound, the Volume slider is up, and the browser is using the intended audio device.

When the device connects but video does not start, check its wired Ethernet link. Stop any other viewer that changes the native stream destinations, then start Remote Control again.

For a SHIFT LOCK diagnostic, set the key on the C64U first. **Capture SHIFT LOCK OFF** and **Capture SHIFT LOCK ON** save a native-size PNG of the current frame. The buttons label the capture without changing the key state.

## C64U Remote Joystick

**Settings → C64U Remote Joystick** opens a small utility window for joystick input without starting video or audio. Keep the C64U’s own display visible for this mode.

Remote Joystick works over Wi-Fi. Remote Control video requires wired Ethernet on the C64U.

Plug a USB joystick or gamepad into the PC running the browser. Open the utility and choose **Port 1** or **Port 2** to match the program. Many games use Port 2.

Turn **USB Joystick** on and press a controller button if Firefox has not detected it yet. The status identifies the detected device.

Use the direction pad or primary stick for directions and diagonals. The primary button sends Fire. Turn the control off, unplug the controller, or close the window to release injected input.

The Port selector chooses a logical C64 port for this session. It does not change Joystick Swapper or save anything to the C64U. If the game ignores input, try the other logical port.

## Connection troubleshooting

Check power, the local network, and the C64U address. Verify that Web Remote Control Service and FTP File Service are enabled. Use Connect in 64U Manager Settings, then Refresh in File Manager. If only one volume is missing, check that the device recognizes it in its native menu. If the address changed after DHCP or you switched between Wi-Fi and wired Ethernet, read the current address for the active interface in the native menu and reconnect. Use the C64U address for its native web service and localhost with the configured port for Manager. Guest Wi-Fi or client isolation can block communication even when both devices can reach the Internet.

Use the configured local server port and check that the installed service is running. The browser must run on the same PC as the service. The C64U’s own address opens its native interface instead.

## About

**About** shows the application version, its GPL version 2 or later license, and its independent-project statement. **System Information** shows hardware, firmware and network details. Choose **Refresh** to read them again. **Open Native C64U Web Interface** opens the device interface.

## Appendix · SID listening sequence and sources

The [Commodore diagnostic archive](https://blog.worldofjani.com/?p=164) includes Diagnostic 586220 (manual 326070-01, p. 1-7) and [Dead Test 781220 (manual 314139-02, Sound Test)](https://markfixesstuff.com/wp-content/uploads/2026/11/Commodore-C64-Dead-Test-Diagnostic-Manual-314139-02-1988.pdf#page=10). The manuals describe a listening check. The register details below come from tracing the archived cartridge images, starting at $9593 and $E5BC respectively. No cartridge code is included.

Each waveform plays notes 1, 2, 3, 4, 3, 2 from each row in order. The [Commodore 64 Programmer’s Reference Guide, SID appendix](https://www.commodore.ca/manuals/c64_programmers_reference/c64-programmers_reference_guide-07-appendices.pdf#page=90) gives the relationship between pitch and clock. Multiply the frequency word by the SID clock in Hz and divide by 16,777,216.

| Voice | Volume | Frequency words (hex) | PAL Hz at 985248 Hz | NTSC Hz at 1022727 Hz |
|---|---|---|---|---|
| 1 | 4 | 1125 159A 19B1 224B | 257.7, 324.8, 386.2, 515.5 | 267.6, 337.1, 400.9, 535.2 |
| 2 | 8 | 224B 2B34 3361 4495 | 515.5, 649.5, 772.4, 1031.0 | 535.2, 674.2, 801.8, 1070.3 |
| 3 | 15 | 4495 5669 66C2 892B | 1031.0, 1299.1, 1544.8, 2062.1 | 1070.3, 1348.5, 1603.6, 2140.6 |

Both images play 54 notes. Sawtooth, triangle and half-width pulse use control bytes $25, $11 and $45, pulse width $800 for pulse, envelope $3E/$CA and mode/volume $14, $18 and $1F. CPU simulation measured 203,724 cycles per gate in 586220 and 135,831 in 781220, excluding VIC stalls and interrupts. The inspected 781220 returns at $E6B6. The 586220 finale uses noise control $81, frequency word $0900, envelope $3E/$C4 and filter/volume bytes $FF, $28, $AF, $1F. Its timing depends on CIA Timer A, with seven groups of four waits per burst and a further wait between bursts.

64U Manager avoids reprogramming CIA timers. It uses 13 groups of 256 raster lines per note (about 0.21 seconds), 112 groups per noise burst (about 1.8 seconds) and four groups for the gap. These are playback choices. Actual timing varies with the machine. Each of the four passes has independent watchdog and recovery checks.
