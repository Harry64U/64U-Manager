# 64U Manager 1.1.2 • Mac desktop testing

Experimental source distribution for Intel and Apple Silicon Macs. Native Mac compatibility has not been verified. This is not a signed, notarized distribution. Never disable Gatekeeper, remove quarantine attributes or bypass a security warning. Only use reviewed source. Keep the existing Linux and Windows installations separate.

**Official platforms remain Linux and Windows.** This kit is a source-based experiment. A Mac builds the launcher locally. There is no prebuilt or Apple-notarized Mac binary. Read [the volunteer checklist](VOLUNTEER-TESTS.md) before connecting hardware.

## Before you begin

No paid Apple membership, signing service or subscription is needed. Use a Mac you already have permission to use. If asked to pay or override a security warning, stop and [report the blocked step](VOLUNTEER-TESTS.md). Successful installations and working features are equally useful. See [source distribution and limitations](SIGNING.md).

## Choose your Mac

Open Apple menu → About This Mac. Check the Chip or Processor field. Do not share your serial number.

| Mac | Installation choice | What to check |
|---|---|---|
| Intel processor | Standard python.org universal2 installer. Use the same Install.command below. | Diagnostic report should say Intel (native). Homebrew FLAC normally uses /usr/local. |
| Apple M-series chip | Standard python.org universal2 installer. Use the same Install.command in a native session. | Expect Apple silicon (native). A translated Intel process does not count. Homebrew FLAC normally uses /opt/homebrew. |

If the installer does not support your macOS version or the report cannot establish the host architecture, mark the test blocked. Do not force installation.

## Install and start

1. Use a normal desktop account. Install standard [Python 3.13 universal2 from python.org](https://www.python.org/downloads/macos/). Run **Install Certificates.command** in its Applications folder. The installer looks for the python.org framework, preferring 3.13. Use a native Terminal session on Apple silicon, without Rosetta.
2. Keep the source folder intact. Double-click **macos/Install.command**. If macOS blocks any step, stop. Record the exact warning with personal details removed. Do not use sudo.
3. Choose an existing folder in the Mac folder picker. Your personal Applications folder is suggested. Manager will not replace an existing launcher. Allow the optional Python dependencies if you need SFTP or the encrypted vault. This installs Paramiko and cryptography with binary dependencies in a private environment. Declining allows offline installation. No FTP passwords are needed to install.
4. Open **64U Manager.app** in the selected folder. The launcher starts the local server and opens your browser. Its default URL is `http://127.0.0.1:64000/`. The launcher exits after opening the browser. Opening it again reconnects to the existing instance. Closing a tab does not stop the server. There is no automatic login or boot service.
5. Keep the C64U and Mac on the same trusted network. Allow local network access when requested. Use device discovery or enter the C64U address manually. Never expose Manager's local port to the network.

## Working with files and audio

- The browser opens local files. Enable its option to ask where to save each download if you want to select a folder every time. C64U folders, including USB devices attached to the C64U, remain in File Manager.
- Audio to TAP opens an existing recording. TAP to Audio uses the Mac save dialog for the filename and folder. WAV needs no external converter. For FLAC install the Xiph command-line tool separately, for example with an existing Homebrew installation using `brew install flac`. The native paths checked are `/opt/homebrew/bin/flac` on Apple silicon, `/usr/local/bin/flac` on Intel and `/opt/local/bin/flac` on either. Reopen after a clean backend shutdown.
- Remote Control receives C64U audio and video over the network. Start audio with a user click. Manager does not record the Mac microphone or a USB cassette deck directly. Import an existing WAV or FLAC. USB gamepads use the browser's Gamepad API. Connect the device and press a button with the browser in front.
- For authenticated Remote Locations choose **Ask when connecting** or the optional encrypted vault. Mac Keychain storage is unavailable in this build. Prefer FTPS with certificate checks or SFTP with an independently verified host fingerprint. Plain FTP is unencrypted.

## Troubleshooting

- **Cannot open Manager.** Check the installer output, the selected Applications folder and `~/Library/Application Support/64U Manager/c64ue/server.log`. Leave the python.org framework installed. If the system blocks the app, stop and report the message. A local build signature does not establish developer identity.
- **Cannot find the C64U.** Check Privacy & Security → Local Network where available. Denied access can affect discovery and manual connections. Confirm the correct network, check guest isolation and verify that the wired and wireless interfaces have distinct addresses. A successful REST connection does not guarantee that incoming UDP audio and video can reach the Mac.
- **Cannot save.** Choose a writable local folder. Check Files and Folders permissions and available space. Do not grant Full Disk Access. Keep your original file until the output is verified.
- **TLS or dependency error.** Check the Mac clock and Python certificates. If a required wheel is unavailable use standard Python 3.13. Do not turn off certificate checks. Optional packages are downloaded separately. Their availability depends on your Python version and processor.
- **Update or remove.** Finish operations and verify recovery first. Log out and back in to stop the per-user backend. Move the old launcher aside before reinstalling. Each installation prints its own runtime folder under `~/Library/Application Support/64U Manager/Builds`. Remove only the matching retired build. Preserve the sibling `c64ue` directory containing settings, private credentials, logs and recovery data. Do not delete recovery checkpoints to work around a lockout.

## Acceptance record required for each architecture

Record Mac model, macOS build, native architecture, Python version, browser, C64U firmware and pass/fail evidence separately. A translated Intel process is not an Intel Mac test.

- [ ] Install, cancel, launch twice, confirm one server, reopen after logout and check settings persistence. Test network permission denied and subsequently granted.
- [ ] Exercise native file and folder selection, cancellation, protected folders, Unicode names, removable volumes and overwrite refusal. Compare input/output checksums for reversible disk and ROM conversions. Check WAV and FLAC pulse recovery.
- [ ] Test discovery, manual address, actual read-only C64U identification, listing a known C64U USB folder, diagnostic recovery storage, sleep/wake and disconnection. Do not initiate hardware changes or clear lockouts.
- [ ] Use controlled FTP, FTPS and SFTP fixtures. Check transfers, cancellation, invalid certificates and incorrect host keys. Confirm credentials stay out of logs.
- [ ] Check streaming audio and video with permission, stereo order, latency, stop and reconnect. Test Finder downloads, keyboard input and a USB gamepad in Firefox and Safari. Compare approved screenshots at both zoom levels.
- [ ] Review licenses, dependency versions and corresponding source. Verify the source kit contains no prebuilt Mac launcher and requires no paid services. Retain the experimental label and record hardware evidence separately.

Platform references include [Python on macOS](https://docs.python.org/3/using/mac.html), [Apple local network privacy](https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy) and [Apple notarization](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution).
