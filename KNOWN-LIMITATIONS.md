# Known limitations

These limits reflect the stock Commodore 64 Ultimate firmware used for qualification, version 1.2.1.

## Power Settings

- **UserPort Power Enable** was qualified by writing Disabled and Enabled and verifying native API readback. The project owner waived a physical voltage measurement.
- **Power On After Power Loss** was tested on hardware in Off, On and Last State. Last State was tested from running and standby. The first power return followed the selected mode, but after startup the API reported the original Off value.
- **Wake On Wi-Fi** stayed in standby when Disabled and woke in response to a Wi-Fi magic packet when Enabled. After waking, the API reported the original Disabled value.
- **Apply** verifies the live values. The two standby settings can take effect even when the API later reports an older value after startup. Retention across further cycles is unverified. The native flash API writes a whole category, so Power Settings does not write the shared U64 Specific Settings category to flash.

## SID sockets

- Both sockets reported `None` on the qualification unit. Socket Enable, 1K Ohm Resistor and Capacitors accepted their alternate native values through the HTTP API and read back correctly on both sockets. All original settings were restored. No flash save was used.
- Detected SID is reported by firmware and shown as hardware status. The reference firmware maps socket enable to SID routing and regulator control, the resistor to a shunt bit, and the capacitor selection to a capacitor bit. With empty sockets, the tests could verify API behavior only. Electrical switching, installed-chip compatibility and audio output need physical SID hardware to qualify.

## SID addressing

- All four native address fields accepted `Unmapped` and `$D420` on firmware 1.2.1. The full native address lists are available in the editor. Every alternate Ext DualSID and UltiSID Range Split value and the Auto Address Mirroring toggle passed write and readback. Original settings, including Paddle Override, were verified after testing. Changes are session-only.
- The reference firmware uses separate address-mask tables for Ext DualSID and UltiSID splits. Both physical SID sockets were empty during testing.
- The per-program CFG editor qualifies UltiSID 1 and 2 addresses, range split, and auto mirroring. Ethernet audio capture confirmed separate left and right routing, silence at unmapped addresses, and the expected alias decoding for all seven split modes. Load Config and Load and Run both applied the session values and verified routing on firmware 1.2.1.
- CFG overrides accept Unmapped and the native SID register range from `$D400` through `$D7E0`. Cartridge I/O addresses in `$DE00–$DFFF` are excluded because they can overlap expansion hardware. Both CFG apply paths reject those values before writing settings or launching. Physical SID socket addressing stays out of the CFG editor pending tests with installed chips.

## Video settings

- HDMI Scan Resolution was tested at 720p on the physical C64U with a monitor confirming the incoming resolution. The original 1080p setting was restored. Other native timings depend on display support.
- Digital Video Mode was qualified at 1080p after correcting Linux audio routing. Auto and forced HDMI both had picture and audio. DVI kept the picture while HDMI audio stopped. Audio returned in forced HDMI, and picture and audio were confirmed after restoring Auto. Changes are session-only.
- Palette Definition reported only the default preset on the test unit. Analog Video Mode needs a separate analog display check. Adjust Color Clock reports a −100 to +100 ppm range, but the reference firmware leaves the live PLL adjustment call disabled. These settings remain hidden pending functional qualification.

## Native user interface

- Interface Type, Auto Save Config, Temp Auto Cleanup, and Temp Subfolders were qualified by live API write and readback. The original values were restored. The tests did not exit the native configuration menu, create or remove temporary files, or save to flash.
- 64U Manager applies this panel for the current session. The native firmware may save pending settings to flash when its setup menu is closed, according to Auto Save Config. Temporary-file cleanup and directory placement remain under firmware control. Actual deletion and flash writing were deliberately excluded from qualification.

## Network Settings

- Host Name and Unique ID changes were verified in the physical C64U's info response, including a custom ID and clearing it. DHCP hostname advertisement and client reconnection were not tested.
- Ultimate Ident answered a UDP discovery query. The Ultimate DMA and Telnet TCP listeners accepted connections. DMA transfers and Telnet menu interaction were not exercised.
- Ethernet and Wi-Fi report their own DHCP and static IPv4 values. Both remain read-only: firmware can readdress a linked interface immediately, and a safe reconnect and rollback workflow has not been qualified.
- FTP File Service and Web Remote Control Service remain read-only in this panel. Qualify these services with local access to the native menu so remote connectivity can be recovered.
- Log to Syslog Server is hidden. A temporary UDP destination was confirmed by native API readback, but the receiver got no C64U datagrams after a native FTP connection that the reference firmware logs. The reference firmware initializes Syslog forwarding at firmware startup. Applying network settings only restarts SNTP. Startup delivery still needs a separate test with a saved destination and a firmware reboot.
- The original network settings were restored and verified. 64U Manager applies this category for the current session without saving it to flash.

## Data Streams

- Stream destinations and Debug Stream Mode apply to the current session. Opening, refreshing, or saving the panel leaves streams stopped or running as before. Start streams separately using the native C64U menu or API.
- The C64U sends stream packets over wired Ethernet. On firmware 1.2.1, the development PC received VIC, Audio, and Debug packets at their configured UDP destinations. A unicast start initially returned a network resolution error over Wi-Fi. It succeeded after the PC contacted the device's wired address. All seven Debug Stream Mode selections produced trace packets, and a stop ended delivery.

## Modem Settings

| Settings | Qualification on firmware 1.2.1 |
| --- | --- |
| Modem Interface, Hardware Mode | The device reports a single choice for each, ACIA / SwiftLink and SwiftLink. Both selectors are hidden. |
| ACIA (6551) Mapping | A 6510 diagnostic exchanged distinct bytes in both directions over TCP at DE00, DF00 and DF80 with IRQ and NMI selected separately. The selected receive vector handled the byte and the other vector recorded zero ACIA interrupts. Off stopped command and control register readback at all three bases, and the TCP listener reported the terminal offline. |
| Listening Port | A TCP client connected to the temporary port and confirmed the listener returned to port 3000 after restoring the original values. |
| Do RING Sequence | An incoming call displayed RING and CONNECT on the C64 when enabled. With it disabled, the C64 received data without RING. |
| Drop Connection on DTR Low | Lowering DTR closed an active TCP connection when enabled. With it disabled, the same connection carried data after DTR was raised again. |
| RTS Handshake (Rx) | Deasserting RTS held incoming data until RTS was raised. Disabling the setting allowed data to arrive while RTS was deasserted. |
| CTS Behavior | Inactive CTS held the C64 transmit register and blocked delivery. Active CTS allowed a byte to reach the TCP client. |
| DCD Behavior, DSR Behavior | Both ACIA status bits were checked individually with Active when connected. Each was inactive before a call, active during it, and inactive after disconnect. |
| Modem Offline Text, Modem Connect Text, Modem Busy Text | TCP clients received the exact bytes of three disposable response files on an offline call, an accepted call, and a second concurrent call respectively. |
| Automatic Rx Pushback | In a 60-byte high-speed burst to the BASIC polling terminal, the disabled run displayed 0 bytes and the enabled run displayed 59. This verifies improved backpressure for a slow reader. |
| TCP_NODELAY | Median delivery time for the second C64 byte in a delayed-ACK test was 46.5 ms disabled and 30.1 ms enabled. The test measured application-level delivery. |
| Loop Delay | The median of ten C64-to-TCP transfers was 18.5 ms at the 10 ms setting and 143.7 ms at the 200 ms setting. The native value uses 10 ms units. |

The diagnostic follows the [original MOS 6551 register and interrupt behavior](https://www.princeton.edu/~mae412/HANDOUTS/Datasheets/6551_acia.pdf). Ultimate firmware routes the ACIA interrupt to the selected C64 vector. The REU decodes `$DF00–$DF1F` and Ultimate Audio decodes `$DF20–$DFFF`. With the REU and ACIA both mapped at `$DF00`, the diagnostic read `$45` from `$DF03` with the ACIA value `$05` and REU register value `$40`. With Ultimate Audio and ACIA both mapped at `$DF80`, it read `$15` from `$DF83` with ACIA value `$05` and sampler reply `$10`. These are hardware register collisions. Modem Save rejects the overlapping mappings while the corresponding expansion is enabled. Avoid enabling either expansion while its conflicting ACIA mapping is selected. With REU enabled, both interrupt modes worked at DE00 and DF80. With Ultimate Audio enabled, DE00/IRQ worked. The C64U froze later in the Ultimate Audio coexistence run. The remaining coexistence combinations were not verified, and the reason for the freeze is unknown. After a power cycle, all 16 original modem values, REU mode and size, Ultimate Audio state, empty BASIC memory and the original TCP listener were verified. No settings were saved to flash.

The native configuration write restarts the modem listener. The reference firmware closes and rebinds the listener without setting socket address reuse. A fresh port accepted calls immediately, while the recently used port still refused connections after reapply at 1, 3, 8, 15, 30, 60, and 90 seconds. The first port returned the offline reply after reapply at 120 seconds. The second still refused at 120 seconds and returned the reply after reapply at 126 seconds. The results are consistent with the reference lwIP two-minute TCP TIME_WAIT interval.

Before Save or Reapply, close the C64 terminal, end all calls, and wait at least 130 seconds after the last call. Save applies the qualified changes in one native request, checks readback and the TCP listener, and restores the previous configuration if verification fails. If the previous listener remains unavailable, wait, Refresh, and use Reapply. Changes apply to the current session. The original settings were verified after physical testing, temporary response files were removed, and no settings were written to flash.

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
- The Windows service installer targets Windows 10 and 11 x64. The owner previously verified the V1.0.2 Windows service installer on physical hardware. V1.0.3 Windows installation and Linux startup after a physical reboot still require owner qualification.
