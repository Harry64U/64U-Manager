// SPDX-License-Identifier: CC0-1.0
// Local user-manual content. Navigation, disclosure, and search live in help.js.
export const manualSections = [
  {
    id: 'getting-started',
    title: 'Getting Started',
    html: `
      <p>64U Manager runs a local service on your PC. The browser connects to that service, and the service communicates with your C64U over the local network. You can read this manual whenever the application is open, even if the C64U is offline.</p>
      <h3 class="ui-help-heading">Install 64U Manager</h3>
      <ol>
        <li><strong>Linux (Debian or Devuan).</strong> Extract the Linux package and run <code>./linux/install.sh</code> from the extracted directory. Approve administrator access when asked. The installer requires Python 3.10 or newer, installs the application under <code>/opt/64U-Manager/</code>, and configures automatic startup with systemd or SysVinit.</li>
        <li><strong>Windows 10 or 11 (x64).</strong> Run the Windows Setup package as an administrator. The default location is <code>C:&#92;Program Files&#92;64U Manager</code>. First-time setup needs Windows PowerShell and internet access to download the verified Python runtime. Setup installs an automatic Windows service.</li>
        <li>Open <code>http://localhost:64000/</code> for a default installation. If you changed the local port, use that port instead. The installed service continues running after the browser closes.</li>
      </ol>
      <p>For an upgrade, run the platform installer over the existing installation. Keep using the same browser profile and localhost address to retain browser preferences such as Favorites, Recent Files, and screen colors.</p>
      <h3 class="ui-help-heading">Connect the C64U</h3>
      <ol>
        <li>Put the PC and C64U on the same reachable local network. In the native C64U menu, enable <strong>Web Remote Control Service</strong> and <strong>FTP File Service</strong> under Network Settings.</li>
        <li>Open <strong>Settings → 64U Manager Settings</strong>. Enter the machine’s IPv4 address under <strong>C64U IP Address</strong>. Leave <strong>Local Port</strong> at the working value unless you need a different browser port. The local port is separate from the C64U address.</li>
        <li>Select <strong>Connect</strong>. When the sidebar reads <strong>C64U Connected</strong>, open File Manager and select <strong>Internal SD</strong> or another available volume. A successful local port change redirects the browser to the new address.</li>
      </ol>
      <h3 class="ui-help-heading">Compatibility</h3>
      <p>64U Manager requires a C64U with its native network services enabled. Use the official guide for the ports and cables on your model.</p>
      <p>Start compatibility troubleshooting with normal CPU speed, the expected PAL or NTSC mode, and the intended drive model. If a program still fails, check the active cartridge, ROM set and expansion mapping.</p>
      <p><strong>Ultimate source.</strong> Commodore International Corporation, <cite>Commodore 64C Ultimate User’s Guide</cite>, Version 1.2 (2026). The instructions here were cross-checked against the Manager implementation, Ultimate firmware reference source and documented hardware qualification. <a href="https://commodore.net/downloads/">Official Ultimate guide index</a></p>
    `
  },
  {
    id: 'dashboard',
    title: 'Dashboard',
    html: `
      <p>Dashboard collects the controls used most often. Each <strong>Refresh</strong> button rereads that card’s hardware state. Quick changes apply immediately to the current session. The active indication follows confirmed readback.</p>
      <ul>
        <li><strong>Joystick Input.</strong> Choose Normal, Swapped, WASD Port 1, or WASD Port 2. Swapped changes which logical port the physical jacks feed. WASD modes map keyboard controls to the selected port and are independent of browser USB joystick input.</li>
        <li><strong>Video Mode.</strong> Select from the reported PAL, NTSC, PAL-60, NTSC-50, and line variants. A connected display may briefly resynchronize. Use the mode your display and software support.</li>
        <li><strong>Turbo Boost.</strong> Select the desired MHz value from <strong>Speed</strong>. Changing speed while OFF remembers the choice without enabling Turbo. ON enables Manual Turbo at that speed. OFF returns the CPU to normal speed and retains the selection for the next use.</li>
        <li><strong>Profiles.</strong> Choose a saved profile, check its Locked or Unlocked status, and select <strong>Restore Profile</strong> to apply it. <strong>Manage Profiles</strong> opens the editor.</li>
        <li><strong>Quick Actions.</strong> Eject All Virtual Floppy Disks removes mounted floppy images after confirmation. C64U Remote Control opens the live video viewer. C64U Remote Joystick opens the compact joystick-only window.</li>
      </ul>
      <p><strong>Sidebar machine controls.</strong> Reset C64 resets the running machine. Reboot C64 offers Reboot Only or Eject Virtual Floppy Disks &amp; Reboot C64. Save unsaved C64 work before confirming either action.</p>
    `
  },
  {
    id: 'profiles',
    title: 'Profiles',
    html: `
      <p>Profiles store selected C64U settings on the C64U’s internal SD card under <code>/SD/64U-Manager/Profiles/</code>. They exclude credentials, connection-critical settings, mounted media, and unsupported values. Profiles do not update the saved ROM Sets or write to C64U flash.</p>
      <h3 class="ui-help-heading">Create a known-good profile</h3>
      <ol>
        <li>Configure the C64U and confirm that it works as expected.</li>
        <li>On Dashboard, select <strong>Manage Profiles → Actions → Create Profile</strong>. Give the profile a name. The app captures the current supported settings.</li>
        <li>Select the new profile and click its <strong>Unlocked</strong> pill in the editor to lock it. The Dashboard pill reports the status without changing it.</li>
      </ol>
      <h3 class="ui-help-heading">Edit, restore, and move profiles</h3>
      <ul>
        <li>Open any category in the editor to stage changes. <strong>Use Current Setting</strong> excludes that value from restoration. <strong>Save Profile</strong> stores the edits without applying them to the machine. <strong>Close</strong> warns if there are unsaved edits.</li>
        <li>Locked profiles can be viewed, restored, duplicated, and exported. Unlock a profile in the editor before editing, renaming, or deleting it. <strong>Duplicate</strong> makes a separate copy for experiments.</li>
        <li><strong>Restore Profile</strong> validates dependencies, applies changed values, and checks readback. It reports <strong>Already Matches</strong> when there is nothing to change. Review the confirmation if it calls for ejecting disks or rebooting. On a failure, the app attempts to roll back changes it already made.</li>
        <li>Use <strong>Actions → Export</strong> to save a JSON backup on the PC and <strong>Import Profile</strong> to bring it back. A profile can refer to registered custom ROMs. Importing the profile does not copy the ROM files.</li>
      </ul>
    `
  },
  {
    id: 'remote-control',
    title: 'C64U Remote Control',
    html: `
      <p>Open <strong>Dashboard → C64U Remote Control</strong>. The viewer uses the native VIC video stream and supports PAL and NTSC. The C64U needs an operational wired Ethernet connection to send streams, even if management uses Wi-Fi.</p>
      <ol>
        <li>Choose <strong>Multicast</strong> for video and optional stereo audio. <strong>Unicast</strong> is a video transport option. Choose <strong>Start</strong> to begin video. Starting VIC video takes over the native video stream and stops a running Debug stream.</li>
        <li>Choose <strong>Audio OFF</strong> to turn audio on while using Multicast. Set listening level with <strong>Volume</strong>. This adjusts browser playback without changing the hardware mixer.</li>
        <li>To type on the C64U, turn <strong>Keyboard</strong> on and click the live picture. Use the PC cursor and function keys, Left Alt for Commodore, Esc for RUN/STOP, and Pause or Page Up for RESTORE. Clicking away releases captured keys.</li>
        <li>For a USB controller connected to the PC, select a C64 <strong>Port</strong>, then turn <strong>USB Joystick</strong> on. Use the directions and primary Fire button.</li>
        <li>Choose <strong>Stop</strong> or close the window to end streaming and release injected controls. Video, keyboard, and joystick output do not start automatically.</li>
      </ol>
      <p>If video works but audio is silent, check that Multicast and Audio ON are selected, the C64 is producing sound, the Volume slider is up, and the browser is using the intended audio device.</p>
      <p>When the device connects but video does not start, check its wired Ethernet link. Stop any other viewer that changes the native stream destinations, then start Remote Control again.</p>
    `
  },
  {
    id: 'remote-joystick',
    title: 'C64U Remote Joystick',
    html: `
      <p><strong>Dashboard → C64U Remote Joystick</strong> opens a small utility window for joystick input without starting video or audio. Keep the C64U’s own display visible for this mode.</p>
      <ol>
        <li>Plug a USB joystick or gamepad into the PC running the browser. Open the utility and choose <strong>Port 1</strong> or <strong>Port 2</strong> to match the program. Many games use Port 2.</li>
        <li>Turn <strong>USB Joystick</strong> on and press a controller button if Firefox has not detected it yet. The status identifies the detected device.</li>
        <li>Use the direction pad or primary stick for directions and diagonals. The primary button sends Fire. Turn the control off, unplug the controller, or close the window to release injected input.</li>
      </ol>
      <p>The Port selector chooses a logical C64 port for this session. It does not change Joystick Swapper or save anything to the C64U. If the game ignores input, try the other logical port.</p>
    `
  },
  {
    id: 'file-manager',
    title: 'File Manager',
    html: `
      <p>Choose a storage volume, then double-click a folder to open it. Use <strong>Up</strong> or a blue parent link in <strong>Path:</strong> to go back. The white directory name is your current location. <strong>Refresh</strong> rereads the directory and available storage.</p>
      <ul>
        <li><strong>Browse and select.</strong> Click a column heading to sort. Click one file, Ctrl-click to add files, or Shift-click to select a range. Use <strong>Search for File</strong> and <strong>All Files</strong> to narrow the listing. A running search can be cancelled.</li>
        <li><strong>Manage files.</strong> Open <strong>Actions</strong> or right-click the listing. Use <strong>New Folder</strong>, <strong>Upload Files</strong> or drag and drop, and available commands such as Copy, Move, Duplicate, Rename, Delete, and Download to PC. Write commands depend on the storage and file type.</li>
        <li><strong>Copy or download.</strong> To copy a folder, select it, choose <strong>Copy</strong>, pick a destination in the transfer dialog, and confirm. A direct single-file download returns the file. Downloading folders or multiple entries packages them as a ZIP.</li>
        <li><strong>Find things again.</strong> Favorites bookmarks folders. Recent Files highlights previously used files in their folders. Clearing the recent list or removing a bookmark leaves storage contents intact. Browser preferences depend on the browser profile and localhost address.</li>
        <li><strong>Open and launch.</strong> Available actions include viewing documents and images, editing supported text files, browsing ZIP archives, playing SID music, launching CRT cartridges, and Load and Run for supported PRG or disk images. Launching can interrupt the C64. Confirm any reset, reboot, or eject prompt.</li>
      </ul>
      <h3 class="ui-help-heading">Use a per-program CFG</h3>
      <ol>
        <li>Select a supported program or CFG and choose <strong>Edit Config</strong>. Open a category, choose only the overrides the program needs, and leave optional fields on <strong>Use Current Setting</strong>.</li>
        <li>Choose <strong>Save Configuration</strong> to save the CFG file. To apply it, use <strong>Load Config</strong> or the supported <strong>Load and Run</strong> workflow.</li>
      </ol>
      <p>CFG files apply session settings for a program. They leave saved Profiles intact and do not write to hardware flash.</p>
      <h3 class="ui-help-heading">Storage and media formats</h3>
      <p>The native browser can use compatible FAT32 or exFAT USB storage. Use the volume names actually reported by File Manager. The internal SD card is also used for Manager’s Profiles. Native internal flash can hold firmware-managed resources such as registered ROMs. Use the supported registration workflow rather than treating that area as general-purpose storage.</p>
      <div class="ui-help-table"><table><caption>What the file represents</caption>
      <thead><tr><th scope="col">Format</th><th scope="col">Operation</th></tr></thead>
      <tbody>
      <tr><th scope="row">D64, D71, D81</th><td>Sector images for 1541, 1571 and 1581 drives. Mounting makes the image appear as media in a virtual floppy drive. Open a supported writable layout in Disk Image Editor to edit its contents.</td></tr>
      <tr><th scope="row">G64, G71</th><td>GCR track images for compatible virtual drives. Track formatting can matter to copy-protected software. Keep a copy of the original image.</td></tr>
      <tr><th scope="row">DNP</th><td>Native partition image. Manage a live mapping through Virtual Hard Drive. Release that mapping before editing the image.</td></tr>
      <tr><th scope="row">PRG, CRT, TAP</th><td>A PRG holds a program and load address. A CRT describes a cartridge and its ROM layout. A TAP records tape signal timing for native tape emulation. Native media support does not imply that every File Manager action is available for every format.</td></tr>
      </tbody></table></div>
    `
  },
  {
    id: 'disk-image-editor',
    title: 'Disk Image Editor',
    html: `
      <p>In File Manager, open <strong>Actions → Disk Editor</strong> for a supported writable image. <strong>View Directory</strong> is available for recognized layouts that cannot be edited. Before editing an image, eject it from any virtual floppy drive using it.</p>
      <ol>
        <li>To create a blank floppy image, open a writable folder and choose <strong>Create Blank Disk Image</strong>. Pick D64, D71, or D81, then enter the filename, disk label, and disk ID.</li>
        <li>Open the image, select an entry, and use the context menu for available actions. <strong>Refresh Directory</strong> updates the listing. The free block count shows remaining image capacity.</li>
        <li>To copy entries to another image, select them and choose <strong>Copy to Clipboard</strong>. Close the source, open the destination, and choose <strong>Paste from Clipboard</strong> in its directory. Review any filename conflicts.</li>
        <li>Use <strong>Upload from PC</strong> to add compatible files, <strong>Download to PC</strong> to extract an entry, or <strong>Rename</strong> and <strong>Delete</strong> on writable entries. Confirm deletion after checking the selection.</li>
      </ol>
      <p>Standard writable floppy layouts support closed PRG, SEQ, and USR entries. Nonstandard images or layouts with sector error data may be view-only. In an editable DNP, double-click folders, use <strong>Parent Folder</strong> to go up, and use <strong>New Folder</strong> to create subdirectories. Remove any Virtual Hard Drive mapping before editing the DNP itself.</p>
    `
  },
  {
    id: 'drives',
    title: 'Drives',
    html: `
      <p>The Drives page shows IEC device positions 8–15. Virtual Floppy Drives A and B display their number, drive type or Auto choice, current disk, and ON/OFF state. <strong>Refresh Drives</strong> rereads the hardware.</p>
      <ol>
        <li>Choose <strong>Load</strong> on the desired drive. Select the storage volume and disk access mode. Double-click folders to browse and use <strong>Up</strong> to return.</li>
        <li>Select a disk image and choose <strong>Load</strong>. Use read-only access when the disk should remain unchanged. If that image is mounted on another drive, use <strong>Load Read-Only</strong> when required or cancel. The other drive is not ejected by this prompt.</li>
        <li>Choose <strong>Eject</strong> to remove a disk. Eject it before changing the type, device number, or power state. <strong>Options</strong> opens the floppy drive’s supported configuration controls.</li>
      </ol>
      <ul>
        <li><strong>Drive Type.</strong> Auto matches D64/G64 to 1541, D71/G71 to 1571, and D81 to 1581. A manual type stays selected until you change it. Auto is a Manager preference, separate from the actual emulated model.</li>
        <li><strong>Virtual Hard Drive.</strong> The panel shows native SoftIEC state and its partition mappings. Use the available mapping controls to change which storage is presented, then <strong>Save Partitions</strong> to request native persistence. Mapping setup can require a confirmed C64 reset. <strong>Diagnostics</strong> opens IEC diagnostic options.</li>
      </ul>
      <p>Virtual A and B are built-in drive emulations. A physical drive or printer uses the machine’s IEC serial connector and has its own device address. Enable only one responder per address. Changing a virtual drive in Manager does not reconfigure a physical peripheral. Virtual Hard Drive presents a software IEC filesystem or configured partition mapping, with a different compatibility profile from a cycle-accurate virtual floppy.</p>
    `
  },
  {
    id: 'settings',
    title: 'Settings',
    html: `
      <p>Choose a category to open its panel. <strong>Refresh</strong> rereads the selected hardware values. <strong>Save</strong> or <strong>Apply</strong> commits the pending changes. The footer explains whether a panel applies settings for the current session or writes a supported category to flash. Read-only entries report hardware state.</p>
      <ul>
        <li><strong>64U Manager Settings.</strong> Connect sets the hardware address and the local browser port. Screen Colors supports separate choices, All Screens, and Restore Default Colors. These color choices affect the interface accent and are stored for the browser address you use.</li>
        <li><strong>Audio &amp; Speaker Mixer.</strong> Set Master Volume and individual source levels. Adjust pan in the Audio Mixer and use Speaker Enable and source volumes for the built-in speaker.</li>
        <li><strong>Cartridge &amp; Expansion, RAM Expansion Unit, ROM Selection.</strong> Inspect the supported cartridge and expansion options, including Ultimate Audio mapping, set the REU state and size, and create or activate saved ROM Sets. Saving a set records its selections. Using a set applies its saved ROMs and can require a reboot. Register supported custom ROMs through the native menu first.</li>
        <li><strong>SID Settings.</strong> Configure SID sockets, UltiSID sound parameters, addressing and mirroring, and SID Player behavior. Respect address conflicts and qualification limits. A detected SID type is hardware status.</li>
        <li><strong>Turbo Boost and Machine Tweaks.</strong> Use the detailed Turbo Control, CPU Speed, Badline Timing, and SuperCPU Detect options. Machine Tweaks contains hardware behavior settings such as tape playback and DMA load behavior. Read the footer for reboot requirements before applying.</li>
        <li><strong>Video Settings and Joystick &amp; Controllers.</strong> Configure the exposed HDMI and video options. Adjust joystick routing, paddle override, and supported mouse behavior. A display may briefly resynchronize when its output mode changes.</li>
        <li><strong>LED Lighting and Power Settings.</strong> Select lighting modes, patterns, intensity, and colors for the LED strip and keyboard where supported. Power LED outputs and power behavior have their own persistence rules.</li>
        <li><strong>Network Settings.</strong> Review identity, Ethernet and Wi-Fi status, service settings, and time synchronization. Protected network fields and services are read-only through the Manager to preserve connectivity.</li>
        <li><strong>Modem Settings and Data Streams.</strong> Configure the exposed SwiftLink modem options and stream destinations. Changing modem options can restart the listener. The Data Streams panel configures the destinations reported by the firmware. Use Remote Control to start and stop its live viewer streams.</li>
        <li><strong>User Interface.</strong> Configure supported native menu behavior, appearance, and temporary-file preferences. These settings describe the C64U’s own interface.</li>
      </ul>
      <p><strong>System Information</strong> reports hardware, firmware, and network details. Its Refresh button rereads those values. A firmware version or hardware model can affect which fields and choices are available.</p>
      <h3 class="ui-help-heading">ROMs, cartridges and address conflicts</h3>
      <p>A system ROM selection changes the KERNAL, BASIC or character image. Drive ROM choices apply to the selected virtual drive and model. The factory labels C64U-KERNAL.rom, C64U-BASIC.rom and C64U-CHARGEN.rom identify embedded firmware choices, while custom names correspond to registered files. System ROM activation may require a reboot. Saving a ROM Set records a set of selections. It does not start a cartridge or add files to the native ROM registry.</p>
      <p>Launching a CRT selects an emulated cartridge. A physical cartridge uses the expansion connector and remains a separate hardware device. Address clashes can also occur without a cartridge. In Manager hardware testing, ACIA at 57088 / $DF00 overlapped the REU, and ACIA at 57216 / $DF80 overlapped Ultimate Audio. Keep those combinations disabled and use a qualified non-overlapping mapping. A terminal must match the selected address and interrupt mode.</p>
      <h3 class="ui-help-heading">Modem Settings</h3>
      <p>Use the panel to view or change the supported SwiftLink settings. Match the terminal’s address and interrupt mode to ACIA Mapping. Use a separate terminal program on the C64U to connect to a host.</p>
      <p>If a modem settings change leaves the listener unavailable, end calls and close the terminal. Wait at least 130 seconds after the last call, then use Refresh and Reapply as needed. This recovery interval comes from actual Manager listener testing. It is unrelated to the HTTP or FTP connection. A Telnet BBS session is unencrypted. The native Telnet Remote Menu is a different service from the SwiftLink modem.</p>
    `
  },
  {
    id: 'print-manager',
    title: 'Print Manager',
    html: `
      <p>Print Manager manages the C64U’s emulated printer and shows jobs in the configured output directory. In <strong>Printer Settings</strong>, adjust printer emulation, character set, density, page height, margin, and output format where available. Use <strong>Browse</strong> to choose the output directory and <strong>Save</strong> beside Filename Prefix to change the base name for new jobs.</p>
      <ol>
        <li>Print from a C64 program to the configured IEC printer device, or use <strong>Print Test</strong> in Print Jobs. Print Test runs on the C64U and clears the current C64 program memory after confirmation, so save your work first.</li>
        <li>Use <strong>Refresh</strong> in Print Jobs if the completed output has not appeared. Select a job to open its preview.</li>
        <li>Use the zoom buttons, percentage, Fit to Window, Fit to Width, and 100% for image previews. Close clears the preview and selection while leaving Print Manager open.</li>
        <li>Use <strong>Download</strong> for the original job. Select image pages and choose <strong>Save as PDF</strong> to export them in list order. <strong>Delete</strong> removes selected output files after confirmation.</li>
      </ol>
      <p>RAW output contains native printer bytes. The text preview is approximate, and image graphics or PDF export require supported image output. Printer Settings and Print Jobs have separate Refresh buttons.</p>
      <div class="ui-help-table"><table><caption>Native printer output formats</caption>
      <thead><tr><th scope="col">Format</th><th scope="col">Result</th></tr></thead>
      <tbody>
      <tr><th scope="row">PNG B&amp;W · PNG COLOR</th><td>The C64U renders image pages using the selected printer emulation. Use PNG for image preview and PDF export. Color depends on commands sent by the program and the selected emulation.</td></tr>
      <tr><th scope="row">ASCII</th><td>Native text conversion into a .txt file. Use for text-oriented jobs rather than expecting graphical layout.</td></tr>
      <tr><th scope="row">RAW</th><td>Native printer byte stream, including control and graphics bytes. It is useful for analysis or replay with compatible software.</td></tr>
      </tbody></table></div>
      <p>Choose Print Test to check the configured printer. Manager previews pages rendered by the C64U and exports selected image pages as a PDF on the PC.</p>
    `
  },
  {
    id: 'basic-workshop',
    title: 'BASIC Workshop',
    html: `
      <p>BASIC Workshop edits Commodore BASIC V2 source on the PC. Use <strong>New Program</strong> to start fresh, <strong>Open Program</strong> to load a supported program into the editor, and <strong>Save Program</strong> or <strong>Save Program As</strong> to store it. Save As lets you choose a new name or location.</p>
      <ol>
        <li>Enter numbered lines, for example <code>10 PRINT "HELLO, C64"</code>. Use the Special Characters panel for PETSCII codes that are inconvenient to type.</li>
        <li>Use <strong>Screen</strong> and <strong>Font</strong> to change the Workshop editor colors, and <strong>Uppercase</strong> to toggle character mode. Left Alt acts as Commodore in the editor. See the inline Keyboard Reference for graphics and character-mode shortcuts.</li>
        <li>Choose <strong>Send to C64</strong> to load the edited program or <strong>Send to C64 and Run</strong> to load and start it. Review the replacement warning and save any existing work on the real C64 first.</li>
        <li><strong>Run</strong> starts the BASIC program already resident on the C64. <strong>Stop</strong> sends RUN/STOP. Neither control saves the Workshop source.</li>
      </ol>
      <p>The Workshop expects valid BASIC V2 when tokenizing source. Correct reported errors before saving or sending a program.</p>
    `
  },
  {
    id: 'about',
    title: 'About',
    html: `
      <p>Choose <strong>About</strong> in the sidebar for the version of the running application, its public-domain and license information, and <strong>Open Native C64U Web Interface</strong>. Close the dialog to return to the same workspace.</p>
    `
  },
  {
    id: 'troubleshooting',
    title: 'Troubleshooting',
    html: `
      <dl>
        <dt>The C64U is disconnected or storage is missing</dt>
        <dd>Check power, the local network, and the C64U address. Verify that Web Remote Control Service and FTP File Service are enabled. Use Connect in 64U Manager Settings, then Refresh in File Manager. If only one volume is missing, check that the device recognizes it in its native menu. If the address changed after DHCP or you switched between Wi-Fi and wired Ethernet, read the current address for the active interface in the native menu and reconnect. Use the C64U address for its native web service and localhost with the configured port for Manager. Guest Wi-Fi or client isolation can block communication even when both devices can reach the Internet.</dd>
        <dt>The browser cannot reach localhost</dt>
        <dd>Use the configured local server port and check that the installed service is running. The browser must run on the same PC as the service. The C64U’s own address opens its native interface instead.</dd>
        <dt>A Profile or CFG cannot be applied</dt>
        <dd>Read the error before retrying. Check that any custom ROMs are still registered, that required drive numbers are available, and that the C64U still exposes the saved choices. If a reboot or ejection is required, save active work before confirming. Profile restore may require turning off automatic native configuration saving to protect against flash writes.</dd>
        <dt>A disk image cannot be mounted or edited</dt>
        <dd>Check the format, access mode, and whether another drive has it mounted. Set Drive Type to Auto when you want the app to select the matching model. Use View Directory where editing is unavailable. For edits, eject the image and verify the storage is writable.</dd>
        <dt>Remote Control has no video, or keyboard or joystick input is missing</dt>
        <dd>Connect the C64U by wired Ethernet, try Multicast, and check the viewer status. Confirm Keyboard is ON and click the picture before typing. For USB input, click into the utility, enable USB Joystick, and press a controller button so the browser detects it. Check the logical port required by the game. Stop or close the viewer to clear held input before testing physical joystick ports.</dd>
        <dt>No print job appears</dt>
        <dd>Check the printer device selected by the C64 program and verify the output directory exists and is writable. Use the Print Jobs Refresh button after the job finishes. For a visual preview or PDF, choose an appropriate image output format before printing.</dd>
      </dl>
    `
  },
  {
    id: 'glossary',
    title: 'Glossary',
    html: `
      <dl>
        <dt>IEC and device number</dt><dd>The Commodore serial bus and the address used to reach a peripheral. Floppy drives commonly use 8 and 9. A printer commonly uses 4.</dd>
        <dt>1541, 1571, 1581</dt><dd>Commodore floppy drive models. Their standard image formats are D64, D71, and D81 respectively. G64 and G71 are GCR track image formats.</dd>
        <dt>DNP and SoftIEC</dt><dd>A DNP is a partition image. SoftIEC is the C64U software drive interface used to expose storage through IEC.</dd>
        <dt>PRG, SEQ, USR, CRT, SID, CFG</dt><dd>Program, sequential file, user file, cartridge image, SID music, and per-program configuration respectively.</dd>
        <dt>PETSCII</dt><dd>The Commodore character encoding used for text, graphics characters, and control codes.</dd>
        <dt>KERNAL and Character ROM</dt><dd>The KERNAL provides the C64’s built-in system routines. Character ROM provides glyphs. The C64 also has a separate BASIC ROM.</dd>
        <dt>REU</dt><dd>RAM Expansion Unit, an expansion that supplies additional memory to compatible C64 software.</dd>
        <dt>SID, UltiSID, and VIC</dt><dd>SID is the C64 sound chip. UltiSID is the C64U’s built-in SID emulation. VIC is the C64 video chip.</dd>
        <dt>Session and flash</dt><dd>Session settings apply to the running machine. Flash is nonvolatile storage that retains saved settings after power loss.</dd>
        <dt>Multicast and unicast</dt><dd>Multicast sends a stream to a network group. Unicast sends it to one destination. Remote Control audio uses Multicast.</dd>
      </dl>
    `
  }
];
