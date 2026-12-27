// SPDX-License-Identifier: GPL-2.0-or-later
// Generated from source/manual/lessons.txt
export const illustrations = {
  "getting-started": [
    {
      "section": "Start here",
      "title": "Connect the computer and C64U",
      "steps": [
        [
          1,
          "Open Manager on the computer that runs its local service. The installed address is normally localhost:64000."
        ],
        [
          2,
          "Connect both machines to the same network. Enable Web Remote Control Service and FTP File Service on the C64U under Network Services & Timezone."
        ],
        [
          3,
          "Use wired Ethernet on the C64U for live video and audio. A working browser connection alone does not guarantee a picture."
        ]
      ],
      "nodes": [
        "Computer / Manager",
        "Router / Local network",
        "C64U / Ethernet"
      ],
      "aside": "If Manager opens but shows a red connection button, check the C64U address next.",
      "warning": false
    },
    {
      "section": "Start here",
      "title": "Make the first connection",
      "steps": [
        [
          34,
          "In Settings, choose 64U Manager Settings. The button here says Connect or Disconnect according to the current state."
        ],
        [
          181,
          "Enter the address shown by your C64U. Use its network address, not the example in the picture."
        ],
        [
          222,
          "Keep Local Port unchanged unless you need a different browser address. Choose Connect and look for Connected to C64U in the sidebar."
        ]
      ],
      "crop": [
        649,
        1,
        528,
        296
      ],
      "image": "connect",
      "aside": "Use the green connection label to confirm that Manager can reach the machine. File transfer also needs FTP.",
      "warning": false
    },
    {
      "section": "Start here",
      "title": "Check a new setup",
      "steps": [
        [
          39,
          "Choose Guided Setup in Settings. Start with Connection and Overview."
        ],
        [
          110,
          "Work down the list. Skip a section if the equipment is absent. You can include it again later."
        ],
        [
          287,
          "Read the findings before making changes. Green means ready, yellow needs attention, red marks a problem and gray means unknown."
        ]
      ],
      "crop": [
        312,
        10,
        1202,
        390
      ],
      "image": "guided",
      "aside": "The assessment reads reported settings. It cannot prove that connected hardware works.",
      "warning": false
    }
  ],
  "drives": [
    {
      "section": "Drives",
      "title": "Connect a physical drive",
      "steps": [
        [
          1,
          "Switch off the C64U and the drive before changing cables. Use the C64U serial connector for a Commodore floppy drive."
        ],
        [
          2,
          "Connect the serial cable to the drive. The cable carries commands and data. The drive also needs its own power."
        ],
        [
          3,
          "Check the number set on the actual drive. In this example it is 10. Reserve Drive 10 in Manager even if the drive will sometimes be unplugged."
        ]
      ],
      "nodes": [
        "C64U / Serial port",
        "IEC / Serial cable",
        "1541 / Drive 10"
      ],
      "aside": "The number on the physical device must match its slot. Changing a label in Manager cannot renumber the hardware.",
      "warning": true
    },
    {
      "section": "Drives",
      "title": "Read a virtual drive panel",
      "steps": [
        [
          90,
          "Find the drive name and number together. Press ON or OFF to change power. The button responds immediately and reverts if the change fails."
        ],
        [
          146,
          "The black window shows the loaded disk or No Disk Inserted. A colored message opens an explanation."
        ],
        [
          198,
          "Use Drive Type to select Auto or a specific model. Use Eject for the mounted demonstration disk. Load appears when empty. Options opens the assignment and drive settings."
        ]
      ],
      "crop": [
        258,
        63,
        654,
        164
      ],
      "image": "drives",
      "aside": "Auto uses the full-width mechanism while empty. A mounted image can change the mechanism. Eject before changing the type.",
      "warning": false
    },
    {
      "section": "Drives",
      "title": "Assign a device to an empty slot",
      "steps": [
        [
          279,
          "Choose Options in an unassigned bay. Check the number in the title. This example uses Drive 15."
        ],
        [
          338,
          "Open Drive Assignment. Choose a virtual device or a physical model. Choose Unassigned only when you intend to release a reservation."
        ],
        [
          457,
          "Choose Save. If that number is occupied, resolve the conflict first. Cancel keeps the existing assignment."
        ]
      ],
      "crop": [
        576,
        247,
        448,
        243
      ],
      "image": "options",
      "aside": "Offline physical devices keep their panels and drive numbers. A virtual drive cannot take a reserved slot.",
      "warning": false
    },
    {
      "section": "Drives",
      "title": "Move a drive without losing its slot",
      "steps": [
        [
          325,
          "Start at the empty destination. Choose the assigned device marked for a move. Save any disk changes and eject a mounted virtual floppy first."
        ],
        [
          365,
          "Compare both numbers. Here Virtual Drive A would leave Drive 8 and appear in Drive 15."
        ],
        [
          414,
          "Choose Move only if both numbers are correct. After success the old bay should have a ventilated blank panel. Cancel leaves the drive where it is."
        ]
      ],
      "crop": [
        576,
        286,
        448,
        166
      ],
      "image": "move",
      "aside": "If a move fails, refresh Drives and check both slots before trying another change.",
      "warning": true
    },
    {
      "section": "Drives",
      "title": "Adjust a virtual floppy",
      "steps": [
        [
          150,
          "Open Options on the assigned drive. Check the title before making a change."
        ],
        [
          207,
          "Keep Drive Assignment unchanged to adjust this device. To move it, start in an empty bay instead."
        ],
        [
          334,
          "Change only the settings your software requires. Review any advice, then choose Save or Cancel."
        ]
      ],
      "crop": [
        541,
        116,
        744,
        385
      ],
      "image": "virtual",
      "aside": "Some changes apply only to this session. Check the message at the bottom of the panel.",
      "warning": false
    },
    {
      "section": "Drives",
      "title": "Use a virtual hard drive",
      "steps": [
        [
          428,
          "Check the drive number and power. An assigned physical hard drive has its own panel without a virtual power button."
        ],
        [
          476,
          "Choose Add Partition or Change. In File Manager select a folder or compatible DNP image and use the partition picker’s own confirmation button."
        ],
        [
          531,
          "Choose Save Partitions when the list is correct. Use Options for the assignment and diagnostics."
        ]
      ],
      "crop": [
        258,
        394,
        654,
        165
      ],
      "image": "drives",
      "aside": "Partition mapping uses Use This Folder or Use Selected DNP. Save Here belongs to Media Utilities.",
      "warning": false
    },
    {
      "section": "Drives",
      "title": "Identify a physical floppy",
      "steps": [
        [
          257,
          "Match the model and drive number to the real device. A physical panel has no software power switch."
        ],
        [
          312,
          "Read the status window. The last disk name may refer to a previous disk. Refresh the directory after changing disks."
        ],
        [
          364,
          "Choose Directory to browse. Format erases a disk. Options manages the reserved slot."
        ]
      ],
      "crop": [
        258,
        229,
        654,
        164
      ],
      "image": "drives",
      "aside": "Physical operations are awaiting verification. Do not proceed if recovery is required or the drive stays active.",
      "warning": true
    },
    {
      "section": "Drives",
      "title": "Browse a floppy without loading it",
      "steps": [
        [
          165,
          "Check the disk name and ID. Directory reads the listing without replacing your BASIC program."
        ],
        [
          264,
          "Select a PRG to enable program actions. The type distinguishes a program from a data file. Size is shown in disk blocks."
        ],
        [
          603,
          "Check free blocks at the bottom. Refresh reads the listing again. Load Program replaces the current program. Run Program also starts it."
        ]
      ],
      "crop": [
        421,
        96,
        758,
        545
      ],
      "image": "directory",
      "aside": "Save any BASIC work before loading or running. Close the directory to leave the program untouched.",
      "warning": true
    },
    {
      "section": "Drives",
      "title": "Format only a disk you can erase",
      "steps": [
        [
          216,
          "Check the number in the title. Remove any disk you want to keep from the target drive."
        ],
        [
          371,
          "Enter a name of up to 16 characters and a two-character ID using letters or digits."
        ],
        [
          473,
          "Review the erase confirmation. Choose Format only after checking the disk again. Leave it inserted and wait for verification."
        ]
      ],
      "crop": [
        576,
        182,
        448,
        372
      ],
      "image": "format",
      "aside": "Formatting destroys every file. Check the new name, ID, empty listing and free blocks before relying on the disk.",
      "warning": true
    },
    {
      "section": "Drives",
      "title": "Understand a drive warning",
      "steps": [
        [
          257,
          "Match the message to the drive number at the top of the panel."
        ],
        [
          312,
          "Select the colored message in the black window. Amber calls for attention. Red indicates an error. Plain disk names are not buttons."
        ],
        [
          364,
          "Disabled buttons mean the operation is unavailable. One communication fault can block several physical drives."
        ]
      ],
      "crop": [
        258,
        229,
        654,
        164
      ],
      "image": "locked",
      "aside": "Opening the message shows guidance without retrying a disk command.",
      "warning": false
    },
    {
      "section": "Drives",
      "title": "Respond to a communication failure",
      "steps": [
        [
          203,
          "Read the drive number and explanation. An earlier operation may have stopped before the equipment was ready again."
        ],
        [
          357,
          "Wait for drive activity to end. Check power and connections without unplugging anything while powered. Save the technical details for support."
        ],
        [
          501,
          "Close the message to return to Drives. Physical operations stay disabled until recovery is confirmed."
        ]
      ],
      "crop": [
        536,
        160,
        528,
        416
      ],
      "image": "error",
      "aside": "A READY prompt alone does not confirm recovery. Do not clear the lock, retry or format a disk to test it.",
      "warning": true
    }
  ],
  "file-manager": [
    {
      "section": "File Manager",
      "title": "Find files on the C64U",
      "steps": [
        [
          89,
          "Choose Internal USB, an external device or another available storage volume. Up moves to the parent folder."
        ],
        [
          135,
          "Follow the path bar to check where you are. Select a folder name in the path to go back to it."
        ],
        [
          218,
          "Double-click a folder to enter it. Use Favorites for frequently visited folders. Sort by a column heading to find a file."
        ]
      ],
      "crop": [
        257,
        62,
        856,
        324
      ],
      "image": "files",
      "aside": "New Folder creates a folder in the current location. A read-only location may prevent changes.",
      "warning": false
    },
    {
      "section": "File Manager",
      "title": "Load a BASIC program",
      "steps": [
        [
          131,
          "Select one PRG in the listing and open File. Load Program transfers it to the C64. Check the program before running it."
        ],
        [
          165,
          "Run Program loads and starts the program. Use this only with software you trust."
        ]
      ],
      "crop": [
        626,
        113,
        226,
        72
      ],
      "image": "program",
      "aside": "Save the program already on the C64 first. Closing the browser cannot restore it.",
      "warning": true
    },
    {
      "section": "File Manager",
      "title": "Manage files and folders",
      "steps": [
        [
          208,
          "Copy File keeps the original. Duplicate File creates a separate copy. Check the destination before confirming."
        ],
        [
          285,
          "Move File changes location. Rename File changes its name. Use File Properties to check the selected item."
        ],
        [
          386,
          "Download to PC keeps a local copy. Confirm it opens before deleting anything from C64U storage."
        ]
      ],
      "crop": [
        626,
        183,
        226,
        255
      ],
      "image": "program",
      "aside": "Delete File can permanently remove the selected file. Recheck the path and name in the confirmation.",
      "warning": true
    },
    {
      "section": "File Manager",
      "title": "Mount a disk image",
      "steps": [
        [
          131,
          "Select a disk image such as a D64 and open File. Load & Run Disk starts software from the image."
        ],
        [
          181,
          "Load Disk R/W permits saved changes. Load Disk R/O protects the original. Choose the intended virtual drive when prompted."
        ],
        [
          233,
          "Explore Disk opens the directory inside the image. Use this to inspect contents before loading a program."
        ]
      ],
      "crop": [
        626,
        113,
        226,
        137
      ],
      "image": "fileactions",
      "aside": "Look for the image name in the virtual drive window. Mounting an image does not write a physical floppy.",
      "warning": false
    },
    {
      "section": "File Manager",
      "title": "Choose a save folder",
      "steps": [
        [
          677,
          "Select a device in the storage dropdown and open the destination folder. This example shows Arcade on External USB0."
        ]
      ],
      "crop": [
        255,
        642,
        1312,
        75
      ],
      "image": "workflow-folder",
      "aside": "Read the full path on the left. Save Here selects it and returns to Media Utilities without starting the operation. Cancel keeps the old choice.",
      "warning": false
    },
    {
      "section": "File Manager",
      "title": "Save on the local PC",
      "steps": [
        [
          35,
          "Open Save to in Disk to Image. Save Path is blank until you choose a writable destination."
        ],
        [
          88,
          "Open the storage dropdown and select Local PC. Select Save Here in the footer to return to Media Utilities."
        ]
      ],
      "crop": [
        256,
        9,
        610,
        152
      ],
      "image": "workflow-pc",
      "aside": "Your browser chooses the download folder or asks where to save when you run the export. Manager never redirects an unavailable USB destination to the PC.",
      "warning": false
    },
    {
      "section": "File Manager",
      "title": "Open a source file",
      "steps": [
        [
          89,
          "Select Image File or CRT File in Media Utilities. Pick the device that holds the original. Folders remain available while file types are filtered."
        ],
        [
          576,
          "Select a matching file. Check its name and the path at the bottom. For Local PC, Open File launches your browser’s file chooser."
        ],
        [
          671,
          "Choose Open File to return to the utility. Review the selected name before starting. Cancel leaves your previous inputs unchanged."
        ]
      ],
      "crop": [
        256,
        57,
        1310,
        661
      ],
      "image": "workflow-write",
      "aside": "Selecting an image does not start writing a disk.",
      "warning": false
    },
    {
      "section": "File Manager",
      "title": "Add a remote location",
      "steps": [
        [
          111,
          "Choose File Manager → Remote Locations → Add. Give the server a recognizable name."
        ],
        [
          164,
          "Select the protocol the server owner specifies. Use FTPS or SFTP when available."
        ],
        [
          323,
          "Enter the address and port. Choose Anonymous for public FTP. For private servers choose Ask when connecting or Save in system password store."
        ],
        [
          482,
          "Enter the starting folder. Choose Test Connection, check the result, then Save."
        ]
      ],
      "crop": [
        485,
        20,
        630,
        696
      ],
      "image": "remote-edit",
      "aside": "The demonstration uses a temporary local FTP server. Plain FTP does not encrypt your password or files.",
      "warning": true
    },
    {
      "section": "File Manager",
      "title": "Connect to a saved location",
      "steps": [
        [
          349,
          "Select the saved connection. Choose Connect to open its starting folder in File Manager."
        ],
        [
          402,
          "Use Edit to change the connection or Remove to forget it. Neither changes files on the server."
        ],
        [
          500,
          "Choose Connect and enter your password if prompted. Use your operating system’s credential controls for saved passwords."
        ]
      ],
      "crop": [
        478,
        210,
        644,
        318
      ],
      "image": "remote-list"
    },
    {
      "section": "File Manager",
      "title": "Browse and transfer remote files",
      "steps": [
        [
          34,
          "Choose Remote Locations to add another server. Use the storage selector to switch between connected locations and C64U storage."
        ],
        [
          87,
          "Upload Files sends files from this PC. New Folder creates a folder at the current path."
        ],
        [
          266,
          "Select demo.prg and choose File → Download to PC for a local copy, or Copy File to choose another location."
        ]
      ],
      "crop": [
        252,
        4,
        1328,
        294
      ],
      "image": "remote-browse",
      "aside": "Double-click a folder to open it. Up stops at the starting folder. Refresh reconnects.",
      "warning": false
    },
    {
      "section": "File Manager",
      "title": "Verify a copy to Internal USB",
      "steps": [
        [
          96,
          "Select demo.prg in the source. In Destination choose Internal USB, then open the desired folder."
        ],
        [
          138,
          "Choose Copy to Destination. Review any overwrite request. Cancel can stop a transfer while it is running."
        ],
        [
          242,
          "Check that demo.prg appears on the right. Manager reads the written file back to verify it."
        ],
        [
          660,
          "Wait for Transfer complete. If interrupted, check both folders before trying again."
        ]
      ],
      "crop": [
        184,
        12,
        1232,
        714
      ],
      "image": "remote-done",
      "aside": "This example used a real test FTP server and simulated C64U storage. To upload to the server, reverse the source and destination.",
      "warning": false
    },
    {
      "section": "File Manager",
      "title": "Find Remote FTP Servers",
      "steps": [
        [
          226,
          "Open Settings, choose C64U Menu Explorer, then DISK FILE BROWSER."
        ],
        [
          356,
          "SD and USB2 are on the C64U. FTP is a menu shortcut. It cannot be selected as a storage device."
        ],
        [
          424,
          "Choose FTP Help for an explanation, or Use C64U Menu to highlight FTP on the C64U display."
        ]
      ],
      "crop": [
        435,
        209,
        960,
        261
      ],
      "image": "ftp-root",
      "aside": "Verified on Commodore firmware 1.2.1 build 31687dbd. Highlighting FTP does not open a server, send credentials or transfer files.",
      "warning": false
    },
    {
      "section": "File Manager",
      "title": "What the FTP shortcut does",
      "steps": [
        [
          280,
          "Read Remote FTP Servers. Choose Close to return to the same list."
        ],
        [
          367,
          "For a local backup, open File Manager, select a file on Internal USB and choose File → Download to PC."
        ]
      ],
      "crop": [
        547,
        220,
        504,
        304
      ],
      "image": "ftp-help",
      "aside": "Manage separate connections in File Manager → Remote Locations. These do not change native C64U accounts.",
      "warning": false
    }
  ],
  "disk-image-editor": [
    {
      "section": "Explore Disk",
      "title": "Inspect an image before using it",
      "steps": [
        [
          49,
          "Check the image filename in the header. The listing belongs to this file, not to the floppy in the physical drive."
        ],
        [
          107,
          "Read the disk name, ID and free blocks. Check that the image contains the software you expected."
        ],
        [
          215,
          "Use the filename, type and size columns to identify the program. Open the item menu to see the actions available for it."
        ]
      ],
      "crop": [
        268,
        10,
        1055,
        451
      ],
      "image": "explore",
      "aside": "Keep an original copy before editing. Saving an edited image can change the file on storage.",
      "warning": true
    }
  ],
  "media-utilities": [
    {
      "section": "Media Utilities",
      "title": "Select programs from a tape",
      "steps": [
        [
          294,
          "Open TAP to Disk Image. Choose New image or PRG, then TAP File. Open a TAP or T64 in File Manager. Read the loader and damage notes."
        ],
        [
          389,
          "Select All includes every recognized program. You can also tick individual entries."
        ],
        [
          453,
          "Check the name, size and load address. Choose Continue, then Save to. For Existing D64, open the disk next and save a copy."
        ]
      ],
      "crop": [
        572,
        192,
        456,
        352
      ],
      "image": "tape-selection",
      "aside": "These synthetic records passed their checks. A possible bootstrap starts another load and cannot be exported alone. Incomplete extraction means data may be missing. Keep your original recording.",
      "warning": false
    },
    {
      "section": "Media Utilities",
      "title": "Choose the smallest disk that fits",
      "steps": [
        [
          324,
          "This synthetic selection needs 1,422 blocks. D64 and D71 are unavailable because they have only 664 and 1,328 usable blocks."
        ],
        [
          411,
          "Automatic picks D81. Manager also checks directory space. Choose PRG instead to extract individual files."
        ],
        [
          452,
          "Enter the disk name, then choose a new filename and destination. Choose Convert to create the files. Multiple PRGs download together in a ZIP on Local PC."
        ]
      ],
      "crop": [
        572,
        188,
        456,
        360
      ],
      "image": "tape-capacity",
      "aside": "Manager checks all selected files before saving. A verified image may still contain a program that needs its original tape loader.",
      "warning": false
    },
    {
      "section": "Media Utilities",
      "title": "Work with a disk image",
      "steps": [
        [
          419,
          "Select an operation. Verify Image checks the directory, free blocks and file chains. Create Blank Image starts an empty D64, D71 or D81."
        ],
        [
          581,
          "For changes, choose Save to first. Click Continue, choose the source files and name the new copy."
        ]
      ],
      "crop": [
        917,
        355,
        647,
        248
      ],
      "image": "media",
      "aside": "Convert Image moves ordinary files to another format. It cannot preserve a custom loader that depends on specific sectors.",
      "warning": false
    },
    {
      "section": "Media Utilities",
      "title": "Wrap a ROM in a CRT file",
      "steps": [
        [
          164,
          "Identify the original cartridge board. Several boards can have the same ROM size."
        ],
        [
          296,
          "Click ROM File. Open a raw ROM or BIN. Choose Save to and select a folder. Use the matching cartridge type and memory mapping."
        ]
      ],
      "crop": [
        698,
        105,
        429,
        213
      ],
      "image": "expanded",
      "aside": "Manager reads the CRT back in memory and compares its ROM bytes with your file. It does not start the cartridge.",
      "warning": false
    },
    {
      "section": "Media Utilities",
      "title": "Preserve a Datasette recording",
      "steps": [
        [
          180,
          "Choose Save to and select a USB or SD folder. Click the filename under Save Path to rename the TAP."
        ],
        [
          331,
          "Choose Guide for the manual timer. Use the same folder and name on the C64U. Stop if the menu has no physical capture command."
        ],
        [
          300,
          "After recording, stop the deck and close the file on the C64U before choosing Finish Recording. Check TAP examines an existing file."
        ]
      ],
      "crop": [
        262,
        105,
        429,
        249
      ],
      "image": "wav",
      "aside": "Manager cannot start, monitor or stop recording. The timer measures time since your click. Keep the original cassette even if file checks pass.",
      "warning": true
    },
    {
      "section": "Media Utilities",
      "title": "TAP to Audio",
      "steps": [
        [
          423,
          "Automatic uses the tape header. Override it with PAL or NTSC if necessary. Choose 44.1, 48 or 96 kHz and Normal or Inverted polarity."
        ],
        [
          528,
          "Output Format defaults to WAV. Choose FLAC for lossless compression. Save Path changes to match the extension."
        ],
        [
          693,
          "Select TAP File. Choose Save to and select a Local PC folder and filename. Check the full path and select Convert."
        ]
      ],
      "crop": [
        698,
        361,
        429,
        355
      ],
      "image": "wav",
      "aside": "Both formats use identical 16-bit mono samples. Higher rates reduce timing rounding. FLAC requires Xiph FLAC. Physical playback remains unverified.",
      "warning": false
    },
    {
      "section": "Media Utilities",
      "title": "Audio to TAP",
      "steps": [
        [
          423,
          "Match the original timing. Leave polarity at Normal unless the recording is inverted."
        ],
        [
          458,
          "Mono averages stereo channels. If they cancel each other out, try Left or Right."
        ],
        [
          693,
          "Audio File opens a PCM WAV or FLAC recording on your computer. Check the full path. Use Save to in File Manager, then select Convert."
        ]
      ],
      "crop": [
        1135,
        361,
        429,
        355
      ],
      "image": "wav",
      "aside": "FLAC requires Xiph FLAC. Check the resulting file in Tape Image Utilities and keep the original recording.",
      "warning": false
    },
    {
      "section": "Media Utilities",
      "title": "Copy a disk using one drive",
      "steps": [
        [
          257,
          "Choose the same drive twice and select Copy Disk. Wait for the swap prompt. Remove the original and insert the destination."
        ],
        [
          440,
          "Check the drive number and confirm that you removed the original. Only the destination may be erased."
        ],
        [
          500,
          "Type the displayed phrase, then choose Copy Disk. Wait until every written sector has been read back and checked."
        ]
      ],
      "crop": [
        580,
        150,
        440,
        437
      ],
      "image": "swap-guide",
      "aside": "If writing fails, resolve any access warning before choosing Copy Disk again. Discard Buffer releases the temporary image.",
      "warning": true
    },
    {
      "section": "Media Utilities",
      "title": "Copy a disk using two drives",
      "steps": [
        [
          419,
          "Choose the drive containing the original under Source drive. The example reads Drive 10."
        ],
        [
          488,
          "Choose a different Destination. Here Drive 11 holds the disk that can be erased. Use compatible 1541 or 1541-II drives."
        ],
        [
          581,
          "Choose Copy Disk. Review the confirmation. Manager reads the original first, then prepares the destination and checks the written copy."
        ]
      ],
      "crop": [
        262,
        355,
        647,
        248
      ],
      "image": "media",
      "aside": "Copying erases the destination. Save your BASIC work, close open files and leave the C64 at READY before any physical disk operation.",
      "warning": true
    },
    {
      "section": "Media Utilities",
      "title": "Back up a floppy to a D64 file",
      "steps": [
        [
          168,
          "In Disk to Image, choose the physical drive with the original disk. A D64 is a file containing the disk’s sectors."
        ],
        [
          249,
          "Choose Save to, select a folder and choose Save Here. Click the filename in Save Path to change it."
        ],
        [
          324,
          "Choose Save Image. Wait for all 683 sectors to be read. Find the new file in the chosen location before putting the original away."
        ]
      ],
      "crop": [
        262,
        105,
        647,
        242
      ],
      "image": "media",
      "aside": "Reading the source does not erase it. If prompted to replace an existing file, check its name and folder. Choose a new filename to keep both.",
      "warning": false
    },
    {
      "section": "Media Utilities",
      "title": "Restore a D64 to a floppy",
      "steps": [
        [
          168,
          "Check the destination drive and insert a writable disk you can erase."
        ],
        [
          216,
          "Select Image File, then Open File. Check Source Path for the correct image. This example uses Coastal Run.d64."
        ],
        [
          324,
          "Choose Write Disk. Manager checks the disk and prepares it if needed, writes the image, then reads it back for comparison."
        ]
      ],
      "crop": [
        917,
        105,
        647,
        242
      ],
      "image": "inputs",
      "aside": "Use a standard 35-track image. An unusual disk or unreadable destination can stop preparation. Never use an original as the target.",
      "warning": true
    },
    {
      "section": "Media Utilities",
      "title": "Check the erase prompt",
      "steps": [
        [
          202,
          "Check the drive number in the title. For a single drive, remove the original before confirming erasure."
        ],
        [
          323,
          "Read the preparation notice. If formatting is required, Manager uses the source disk ID on the destination. No separate format switch is needed."
        ],
        [
          473,
          "Confirm erasure and type the exact phrase shown. ERASE 11 is only an example. Choose Cancel if the number is wrong."
        ]
      ],
      "crop": [
        575,
        169,
        450,
        398
      ],
      "image": "erase",
      "aside": "Never approve the prompt until you have identified the disk you can lose. Write protection, missing media or a recovery lock can block writing.",
      "warning": true
    },
    {
      "section": "Media Utilities",
      "title": "Follow a write in progress",
      "steps": [
        [
          419,
          "Check the selected drives. Preparing checks the destination. Formatting appears only when needed. Writing transfers the sectors."
        ],
        [
          540,
          "Verifying reads the data back. The simulated counter shows 342 of 683 sectors checked. A partial count is not a completed copy."
        ],
        [
          577,
          "Cancel requests a stop. If a format is already running, wait for it to finish. Do not swap disks while the operation is active."
        ]
      ],
      "crop": [
        262,
        355,
        647,
        248
      ],
      "image": "progress",
      "aside": "A cancelled or interrupted destination may be incomplete. Keep the original safe.",
      "warning": true
    },
    {
      "section": "Media Utilities",
      "title": "Recognize a verified copy",
      "steps": [
        [
          420,
          "Check the source and destination numbers before you label the new disk."
        ],
        [
          541,
          "Look for “Verified. The entire disk matches the source.” The example shows a successful simulated comparison."
        ],
        [
          578,
          "Return to Drives and check the destination name. If the directory could not be refreshed, treat that as a separate issue."
        ]
      ],
      "crop": [
        262,
        355,
        647,
        248
      ],
      "image": "verified",
      "aside": "An error or an unfinished bar is not proof of a good copy. Keep the original even after a successful comparison.",
      "warning": false
    },
    {
      "section": "Media Utilities",
      "title": "Identify a cartridge",
      "steps": [
        [
          168,
          "Leave Automatic (Recommended) selected for a standard 8 KB or 16 KB cartridge. Disable virtual cartridges and save your work."
        ],
        [
          216,
          "Choose Save to and select a folder. Click the .crt filename in Save Path to rename it."
        ],
        [
          296,
          "Choose Detect Size. Review the prompt and leave BASIC at READY. The check uses temporary computer memory and does not write to the cartridge."
        ]
      ],
      "crop": [
        262,
        105,
        429,
        213
      ],
      "image": "expanded",
      "aside": "Switch off before inserting or removing a cartridge. If detection is inconclusive, do not guess. Advanced sizes are for known static cartridges only.",
      "warning": true
    },
    {
      "section": "Media Utilities",
      "title": "Save a cartridge as a CRT",
      "steps": [
        [
          482,
          "Check the cartridge and size setting again. A game that takes over the machine and prevents BASIC from opening may be unsupported."
        ],
        [
          604,
          "Look for a detected size before continuing. This simulated example reports 8 KB. Checking the size has not saved a file."
        ],
        [
          658,
          "Select Dump Cartridge and review the prompt. Wait for two matching reads and a save confirmation. Compare with a known good copy when available."
        ]
      ],
      "crop": [
        259,
        394,
        653,
        292
      ],
      "image": "detected",
      "aside": "Detection cannot identify every temporary virtual cartridge or banked design. A size match alone does not establish cartridge identity.",
      "warning": false
    },
    {
      "section": "Media Utilities",
      "title": "Watch a cartridge read",
      "steps": [
        [
          194,
          "Confirm the intended file and location before proceeding. This example shows simulated capture progress."
        ],
        [
          267,
          "Wait for both reads to match. A partial bar cannot establish that the file is complete."
        ]
      ],
      "crop": [
        262,
        105,
        429,
        220
      ],
      "image": "cart-read",
      "aside": "Keep the machine connected until the operation finishes. Never remove a cartridge with the machine switched on.",
      "warning": false
    },
    {
      "section": "Media Utilities",
      "title": "Extract a ROM from a CRT",
      "steps": [
        [
          296,
          "Select CRT File. Open the cartridge image you want to convert. No physical cartridge is needed."
        ],
        [
          220,
          "Check the proposed .rom name. Use Save to for the output. Choose Local PC for both locations to work without C64U storage."
        ],
        [
          272,
          "Choose Convert. Manager checks the image layout before extracting the ROM data. Keep the original CRT."
        ]
      ],
      "crop": [
        1135,
        105,
        429,
        213
      ],
      "image": "expanded",
      "aside": "A CRT includes cartridge layout information. A raw ROM may need additional settings to work in another program.",
      "warning": false
    }
  ],
  "settings": [
    {
      "section": "C64U Menu Explorer",
      "title": "Navigate the firmware settings",
      "steps": [
        [
          90,
          "Open Settings and choose C64U Menu Explorer in Setup & Configuration. Return to Settings Page leaves Explorer."
        ],
        [
          151,
          "F2 opens Advanced Settings. The path follows your position. Select a parent name to go back."
        ],
        [
          326,
          "Choose a menu entry to see its options. Browsing here stays local until you request a device action."
        ]
      ],
      "crop": [
        260,
        62,
        1303,
        485
      ],
      "image": "index",
      "aside": "The entries available on your C64U can depend on the installed firmware and hardware.",
      "warning": false
    },
    {
      "section": "C64U Menu Explorer",
      "title": "Find an editable value",
      "steps": [
        [
          220,
          "Open Audio Setup and select Audio Mixer. The path confirms where you are."
        ],
        [
          294,
          "Read Current Value for the output you want. Start with a low listening volume."
        ],
        [
          354,
          "Choose Edit Setting to see the available choices. Cancel leaves the original setting alone."
        ]
      ],
      "crop": [
        260,
        62,
        1303,
        396
      ],
      "image": "search",
      "aside": "If you apply a change, refresh and check the result before deciding whether to keep it.",
      "warning": false
    },
    {
      "section": "C64U Menu Explorer",
      "title": "Compare Manager and C64U controls",
      "steps": [
        [
          89,
          "Open C64U Menu controls the machine’s display. Return to Previous Screen moves back in Manager."
        ],
        [
          255,
          "Choose Audio Mixer for the main output or Speaker Mixer for the built-in speaker."
        ],
        [
          401,
          "Choose SID Addressing to see which program addresses reach each sound chip. Record the original map first."
        ]
      ],
      "crop": [
        260,
        62,
        1303,
        415
      ],
      "image": "amber",
      "aside": "Use C64U Menu asks the machine to show the corresponding location. Edit Setting opens a Manager editor where supported.",
      "warning": false
    },
    {
      "section": "C64U Menu Explorer",
      "title": "Open a menu on the C64U",
      "steps": [
        [
          92,
          "Open Video Setup locally. Open C64U Menu asks the machine to display this page."
        ],
        [
          294,
          "Select Use C64U Menu beside the setting. Check the physical display before using the keyboard."
        ],
        [
          385,
          "Use Edit Setting only if you intend to adjust a value. Cancel discards an unapplied change."
        ]
      ],
      "crop": [
        260,
        62,
        1303,
        443
      ],
      "image": "video",
      "aside": "If the device cannot reach the exact entry, use the nearest verified menu and follow the displayed path. Keep a working display available.",
      "warning": false
    }
  ],
  "quick-controls": [
    {
      "section": "Quick Controls",
      "title": "Check the active controls",
      "steps": [
        [
          98,
          "Use Refresh in the appropriate panel to read the current setting. The top row groups joystick input, video mode and quick actions."
        ],
        [
          154,
          "Check which joystick mapping and display standard your software expects before making changes."
        ],
        [
          311,
          "Review the selected profile and Turbo Boost state. Return to normal speed if software depends on original timing."
        ]
      ],
      "crop": [
        258,
        60,
        1310,
        471
      ],
      "image": "settings",
      "aside": "Quick controls can change the running computer immediately. Save your work before switching modes.",
      "warning": true
    }
  ],
  "recommended-settings": [
    {
      "section": "Recommendations",
      "title": "Compare advice with the current setup",
      "steps": [
        [
          88,
          "Select the usage profile closest to your task. Review the comparison target."
        ],
        [
          181,
          "Choose a category on the left. Check the current and recommended values on the right."
        ],
        [
          306,
          "Review the reason for each change. Leave uncertain or hardware-dependent choices alone. Use Review selected before applying."
        ]
      ],
      "crop": [
        310,
        9,
        1205,
        420
      ],
      "image": "recommend",
      "aside": "Reading advice does not apply it. Keep a backup before changing several settings.",
      "warning": false
    }
  ],
  "backup-recovery": [
    {
      "section": "Backup and Recovery",
      "title": "Keep a recovery copy",
      "steps": [
        [
          39,
          "Choose Backup Current Configuration. Record the machine and date so you can recognize the backup."
        ],
        [
          100,
          "Select a saved backup. Export Backup to PC keeps a separate copy that can be imported later."
        ],
        [
          172,
          "Compare Configurations before restoring anything. Review the selected categories and confirm only the changes you want."
        ]
      ],
      "crop": [
        310,
        10,
        1205,
        306
      ],
      "image": "backups",
      "aside": "These backups cover configuration. Save programs, disk images and documents separately.",
      "warning": false
    }
  ],
  "profiles": [
    {
      "section": "Profiles",
      "title": "Choose a saved profile",
      "steps": [
        [
          132,
          "Open Manage Profiles. Restore Profile reads a saved setup. Save Profile records the current settings in the selected profile."
        ],
        [
          189,
          "Check the selected profile name and lock state first. Avoid overwriting a setup you need."
        ],
        [
          352,
          "Use the category buttons to review individual areas. Read the confirmation before restoring."
        ]
      ],
      "crop": [
        584,
        65,
        658,
        536
      ],
      "image": "profiles",
      "aside": "Profiles on the C64U and configuration backups on the computer serve different purposes. Keep an independent backup.",
      "warning": false
    }
  ],
  "basic-workshop": [
    {
      "section": "BASIC Workshop",
      "title": "Write a short BASIC program",
      "steps": [
        [
          99,
          "Use the center editor for numbered lines. The sample prints a greeting and the numbers 1 through 5."
        ],
        [
          207,
          "Check each line. Use a different filename with Save Program As before experimenting."
        ],
        [
          309,
          "Choose Send to C64 for a transfer or Send to C64 and Run to start the program as well. For unnumbered source use Auto-number & Run."
        ]
      ],
      "crop": [
        257,
        64,
        840,
        348
      ],
      "image": "code",
      "aside": "Sending a program replaces the one in C64 memory. Keep a saved copy first.",
      "warning": true
    },
    {
      "section": "BASIC Workshop",
      "title": "Save a listing and try a command",
      "steps": [
        [
          474,
          "Stop a running program before sending new commands. Wait for READY on the C64."
        ],
        [
          550,
          "Use Open Program to bring a saved listing into the editor. Save Program As lets you choose a new file."
        ],
        [
          669,
          "Enter PRINT 2+2 in Immediate command and press Enter. Look for 4. Use the up arrow to recall a previous command."
        ]
      ],
      "crop": [
        257,
        415,
        794,
        303
      ],
      "image": "code",
      "aside": "The immediate command is sent to the C64. For a longer listing, watch the C64 display.",
      "warning": false
    }
  ],
  "print-manager": [
    {
      "section": "Print Manager",
      "title": "Preview and export a print job",
      "steps": [
        [
          95,
          "Open Print Manager. Use Refresh in Print Jobs after your program finishes printing."
        ],
        [
          153,
          "Download keeps the original job. Save as PDF combines selected image pages in list order."
        ],
        [
          212,
          "Select a job to see its preview, then choose the action you want above the list. Check the saved document before deleting jobs."
        ]
      ],
      "crop": [
        258,
        63,
        649,
        335
      ],
      "image": "print",
      "aside": "Print Test runs on the C64U and clears the current C64 program. Save it first.",
      "warning": true
    },
    {
      "section": "Print Manager",
      "title": "Find missing print output",
      "steps": [
        [
          432,
          "Refresh Printer Settings. Check that the printer is on and the program uses the same device number."
        ],
        [
          553,
          "Choose the emulation and character set for your program. Use PNG when you want to combine image pages into a PDF."
        ],
        [
          657,
          "Check the output directory and filename prefix. Browse to a writable folder, save settings and refresh the job list."
        ]
      ],
      "crop": [
        258,
        393,
        649,
        332
      ],
      "image": "print",
      "aside": "If the list is empty, check the configured folder in File Manager before printing again.",
      "warning": false
    }
  ],
  "remote-control": [
    {
      "section": "Remote Control",
      "title": "Open the remote viewer",
      "steps": [
        [
          95,
          "Open Settings and find Quick Actions. Stop any active hardware sampler first."
        ],
        [
          151,
          "Choose C64U Remote Control to watch the display. Allow a new browser window if prompted."
        ],
        [
          196,
          "Choose C64U Remote Joystick instead when you only need input and can see the C64U’s own screen."
        ]
      ],
      "crop": [
        1130,
        63,
        435,
        332
      ],
      "image": "settings",
      "aside": "The C64U needs a wired network connection for its video stream. The computer running Manager can be on the same local network.",
      "warning": false
    },
    {
      "section": "Remote Control",
      "title": "Start and stop the picture",
      "steps": [
        [
          32,
          "Select Multicast for video with optional sound or Unicast for video only. Choose Start. Use Audio and Volume to adjust browser playback."
        ],
        [
          226,
          "The pattern is a simulated video feed from an original 6502 program. Check that the image changes before enabling input."
        ],
        [
          95,
          "Enable keyboard or joystick input deliberately. Release held controls before pressing Stop or closing the viewer."
        ]
      ],
      "crop": [
        404,
        0,
        1188,
        675
      ],
      "image": "remote",
      "aside": "Starting video takes over the native video stream and stops the Debug stream. If the picture is blank, check Ethernet and close competing viewers.",
      "warning": true
    }
  ],
  "remote-joystick": [
    {
      "section": "Remote Joystick",
      "title": "Send input from a PC controller",
      "steps": [
        [
          1,
          "Connect a gamepad to the computer running the browser. Press a button so the browser can identify it."
        ],
        [
          2,
          "In Settings choose C64U Remote Joystick. Keep the window active and the C64 display visible."
        ],
        [
          3,
          "Select the port expected by the program. Enable the controller and check one direction. Release the controls and disable input when finished."
        ]
      ],
      "nodes": [
        "Gamepad / USB",
        "Computer / Browser",
        "C64U / Port 1 or 2"
      ],
      "aside": "This sends input over the network. For physical joystick tests, stop remote input and use the C64U controller ports instead.",
      "warning": false
    },
    {
      "section": "Remote Joystick",
      "title": "Choose the remote joystick port",
      "steps": [
        [
          347,
          "Open Remote Joystick from Settings. This small window controls input only. Watch the game on the C64U display."
        ],
        [
          383,
          "Select the game’s port. USB Joystick OFF means the browser is not sending input. Enable it when ready and turn it off again before switching windows."
        ]
      ],
      "crop": [
        624,
        323,
        356,
        88
      ],
      "image": "padremote",
      "aside": "If nothing responds, check the game’s expected port and browser focus. Release the stick and buttons before changing ports.",
      "warning": false
    }
  ],
  "hardware-tests": [
    {
      "section": "Hardware Tests",
      "title": "Connect a controller for testing",
      "steps": [
        [
          1,
          "Save your work. For a nine-pin device, switch off before connecting it. Use one controller at a time to identify which input changes."
        ],
        [
          2,
          "Check Port 1 or Port 2. A USB mouse tested directly on the C64U uses Port 1. Stop remote input, release all controls and leave BASIC at READY."
        ],
        [
          3,
          "Open the matching tab. Keep interactive tests visible. SID filter sweeps can run in the background. Wait for recovery before starting another test."
        ]
      ],
      "nodes": [
        "Controller / One at a time",
        "C64U / Correct port",
        "Manager / Test panel"
      ],
      "aside": "The following illustrations are demonstrations. A preview, idle panel or simulated pass does not verify your hardware.",
      "warning": true
    },
    {
      "section": "Hardware Tests",
      "title": "Check the keyboard",
      "steps": [
        [
          136,
          "Check the tested and remaining totals. Start Test begins sampling after the preparation checks."
        ],
        [
          331,
          "Press and release one key at a time. Green means held. Blue means released after a press. An unchanged key has not been seen."
        ],
        [
          666,
          "Stop Test ends sampling. Reset Results clears the test record. RESTORE has a separate experimental test."
        ]
      ],
      "crop": [
        346,
        113,
        1139,
        606
      ],
      "image": "keyboard",
      "aside": "Try Shift with F1 to check F2. If extra keys appear, release everything and test one key at a time.",
      "warning": false
    },
    {
      "section": "Hardware Tests",
      "title": "Check mouse motion and buttons",
      "steps": [
        [
          136,
          "Choose USB on C64U or 9-pin / adapter. For a nine-pin mouse choose the port and mode that match the device."
        ],
        [
          352,
          "Start Test. Move in each direction, then click once. Check the pointer trail, button highlights and left and right counters."
        ],
        [
          568,
          "Center Pointer brings it back into view. Clear Trail removes old motion. Release the buttons before Stop Test."
        ]
      ],
      "crop": [
        308,
        111,
        1203,
        607
      ],
      "image": "mouse",
      "aside": "Gray N/A means that a second button is unavailable. A steady pointer with no fresh samples is not a valid motion test.",
      "warning": false
    },
    {
      "section": "Hardware Tests",
      "title": "Test both joystick ports",
      "steps": [
        [
          149,
          "Identify the port you connected. Choose Start Test with both sticks centered."
        ],
        [
          339,
          "Move through each direction and release. Check the matching stick in the picture. Outlined arrows record directions seen."
        ],
        [
          551,
          "Press Fire and release it. Both red buttons on one pictured stick represent the same fire input. Check the direction and fire readouts."
        ]
      ],
      "crop": [
        273,
        109,
        1286,
        608
      ],
      "image": "joystick",
      "aside": "If the other port responds, check the joystick mapping in Settings before assuming a fault. Release both sticks and stop the test.",
      "warning": false
    },
    {
      "section": "Hardware Tests",
      "title": "Read paddle travel",
      "steps": [
        [
          135,
          "Choose Paddle Tester. Each port supplies two axes. Match the physical knob to the dial that moves."
        ],
        [
          305,
          "Start Test and turn each knob slowly from end to end. Hold it still and watch for jumps. Try the fire button on each paddle."
        ],
        [
          528,
          "Compare minimum and maximum values. The scale runs from 0 to 255. Stop Test before moving a cable."
        ]
      ],
      "crop": [
        269,
        109,
        1284,
        610
      ],
      "image": "paddles",
      "aside": "Curve Analyzer compares response shapes. The displayed range alone cannot diagnose a worn control.",
      "warning": false
    },
    {
      "section": "Hardware Tests",
      "title": "Compare paddle curves",
      "steps": [
        [
          145,
          "Curve Analyzer is for a paired reference and test circuit. Select the port and channel arrangement that match your setup. Start Test supplies live readings."
        ],
        [
          190,
          "Use Set CCW and Set CW at the two ends of travel. Start records the sweep. Turn the knobs together slowly, then use Stop to finish recording."
        ],
        [
          342,
          "Compare the measured line with the diagonal. Save the plot or export readings. Stop Test ends the sampling session."
        ]
      ],
      "crop": [
        263,
        95,
        1302,
        544
      ],
      "image": "analyzer",
      "aside": "An empty graph is the starting view. For a regular controller check, use Paddle Tester instead. Fixture details are in the technical reference.",
      "warning": false
    },
    {
      "section": "Hardware Tests",
      "title": "Read the stereo meters",
      "steps": [
        [
          257,
          "Start with Live Monitor while the C64U is playing sound. The two needles represent left and right. A dash means no reading."
        ],
        [
          487,
          "Read the average level and held peak below each meter. Red PEAK means the needle reached the reference mark. Check the actual signal before diagnosing distortion."
        ],
        [
          570,
          "Meter Gain changes the display. A generated tone is a separate test. Lower speaker volume before starting one."
        ]
      ],
      "crop": [
        273,
        108,
        1282,
        610
      ],
      "image": "audio-output",
      "aside": "Generated tones use temporary memory. Save your work, review the prompt and wait for recovery after Stop Test.",
      "warning": true
    },
    {
      "section": "Hardware Tests",
      "title": "Check left and right audio",
      "steps": [
        [
          491,
          "Check both channel readings. An idle meter has no measurement. Save your work and lower the speaker volume before generating a tone."
        ],
        [
          570,
          "Select Alternating Stereo and choose a frequency. Set a low volume. Live Monitor is the choice for listening to existing audio without generating a test signal."
        ],
        [
          661,
          "Choose Start Test and review the prompt. Listen for the signal to switch sides. Use Stop Test and wait for cleanup."
        ]
      ],
      "crop": [
        485,
        461,
        902,
        258
      ],
      "image": "tones",
      "aside": "Signal generation temporarily uses computer memory. Read the technical requirements before using it.",
      "warning": true
    },
    {
      "section": "Hardware Tests",
      "title": "Choose a SID diagnostic",
      "steps": [
        [
          135,
          "Choose Detect SIDs and select the intended sound chip. Review the reboot option. Save your program before running any test."
        ],
        [
          310,
          "Each voice has a separate trace. Test one voice or use Test All Voices. Compare the trace with what you hear."
        ],
        [
          448,
          "Run Full Diagnostics checks all 45 items once. Keep the tab visible. Use Stop Test to cancel and wait for restoration."
        ]
      ],
      "crop": [
        263,
        109,
        1301,
        445
      ],
      "image": "sid",
      "aside": "Normal means the check passed. Abnormal means the measured behavior failed a check. Inconclusive means there is too little evidence. Review Results and Full Report before drawing conclusions.",
      "warning": false
    },
    {
      "section": "Hardware Tests",
      "title": "Read the sampled filter sweep",
      "steps": [
        [
          210,
          "The green low-pass curve rises as the filter admits the 440 Hz tone. Hollow points indicate uncertainty."
        ],
        [
          438,
          "Compare a matching known-good reference. The observed range is not a factory limit. A virtual trace alone cannot establish a physical fault."
        ]
      ],
      "crop": [
        265,
        147,
        1298,
        452
      ],
      "image": "filter",
      "aside": "Measured UltiSID 1, 8580 Lo, 440 Hz. This is a virtual chip, not a physical reference. Clear Graph beside View resets the display and removes the browser resume point. Your SID, method, stimulus and saved files stay unchanged.",
      "warning": false
    },
    {
      "section": "Hardware Tests",
      "title": "Return to a background filter sweep",
      "steps": [
        [
          382,
          "The green dot beside Hardware Tests marks a running sweep or full filter diagnostic. You can leave the page while this single run finishes. Keep Manager running, the PC awake and the C64U connected. Return to Hardware Tests to follow progress."
        ]
      ],
      "crop": [
        8,
        106,
        240,
        455
      ],
      "image": "running",
      "aside": "Stop Test requests cleanup. Wait for restoration. A network timeout can interrupt a measurement even while Manager shows Connected.",
      "warning": false
    },
    {
      "section": "Hardware Tests",
      "title": "Continue an interrupted sweep",
      "steps": [
        [
          694,
          "Wait for cleanup. If prompted, use Recover SID Diagnostics and wait for verified recovery. Choose Detect SIDs, select the original SID and open Filter Characterization."
        ],
        [
          663,
          "Choose Continue Test when enabled. Manager checks the saved test, keeps completed groups and adds new readings to the same CSV. An unfinished group is measured again."
        ]
      ],
      "crop": [
        270,
        595,
        1280,
        122
      ],
      "image": "finished",
      "aside": "If recovery cannot be verified, stop and keep the partial log and exact message. Older timed, continuous and all-code tests cannot be continued.",
      "warning": true
    },
    {
      "section": "Hardware Tests",
      "title": "Adjust the connected display",
      "steps": [
        [
          290,
          "Choose a pattern. The browser shows an approximate preview. Judge brightness, color and geometry on the actual connected display."
        ],
        [
          605,
          "Previous and Next switch patterns. Use the gray pattern for brightness and the grid for shape and borders."
        ],
        [
          667,
          "Save work and choose Start Test to display the pattern on the C64U. Make adjustments on the monitor. Choose Stop Test and wait for recovery."
        ]
      ],
      "crop": [
        564,
        108,
        691,
        610
      ],
      "image": "display-tests",
      "aside": "Preview alone leaves the C64U unchanged. Keep cartridges, remote input and other settings changes out of the test session.",
      "warning": false
    }
  ],
  "troubleshooting": [
    {
      "section": "Troubleshooting",
      "title": "Find where a connection stopped",
      "steps": [
        [
          1,
          "If the page will not open, check that Manager is running on the local PC and use its local port. Check the address before changing any device settings."
        ],
        [
          2,
          "If the page opens but the sidebar is red, check the C64U power, network and address. Confirm Web Remote Control Service is enabled. Green means Manager reached the machine."
        ],
        [
          3,
          "If connected but folders are missing, check FTP File Service and the selected device. Refresh the listing. If only the remote picture is missing, check wired Ethernet instead."
        ]
      ],
      "nodes": [
        "Browser / Local service",
        "Manager / C64U address",
        "Storage / Files and folders"
      ],
      "aside": "A physical drive communication lock is separate. Reconnecting the browser does not make a locked drive safe to use.",
      "warning": true
    }
  ]
};
