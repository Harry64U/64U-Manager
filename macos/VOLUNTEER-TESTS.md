# Mac testing and feedback • 64U Manager 1.1.2

**Linux · Windows · macOS (Experimental)**

Both Intel and Apple silicon require physical verification. Use one report per Mac and browser combination. A successful installation alone does not verify hardware support.

## Send a useful report

1. Read [the installation instructions](README.md). If permitted, double-click **Diagnostic.command** in the macos folder after installing Python. The report is optional. If blocked, stop and use the form below manually.
2. Open the new **64UM-Report-…txt** in the same folder. It records the kit, time, macOS version, processor mode, installer Python and selected tool availability. It does not inspect active devices, connect to a server, collect logs or verify the installed runtime. Each run creates a separate file.
3. Add test IDs, what worked and anything unexpected. Remove names, paths, addresses, credentials, serial numbers, private server names and identifying screenshots. Never attach configuration backups, recovery files, network captures or raw logs.
4. To share feedback, use [Send Mac feedback to the Manager community](https://www.reddit.com/r/64UManager/submit?title=64U%20Manager%201.1.2%20Mac%20feedback) or [visit the community](https://www.reddit.com/r/64UManager/). Posting is public and may require an account. Only paste details you would publish. Nothing is uploaded automatically.

| Field | Your entry |
|---|---|
| Version, processor and macOS | 1.1.2 · Intel or Apple silicon · macOS version |
| Browser, Python and C64U firmware | Versions where available |
| Test ID and outcome | Passed, failed, blocked or untested |
| Steps and expected outcome | Include the last successful step |
| What happened | Exact redacted warning, unexpected behavior or successful result |
| Recovery | Confirmed, blocked or not applicable |

## Test safely

Start offline without a C64U. Use only synthetic media and disposable copies. Do not run an installer that macOS blocks. Never disable Gatekeeper, the firewall or certificate checks. Do not grant Full Disk Access. For device tests use only your own authorized equipment on a trusted network. Save current work first. Skip any step that would interrupt a job, change a live configuration, operate physical drives or write flash. Stop on a communication failure. Preserve recovery protections and report the last visible message.

## Desktop and installation

- [ ] A1 Check About This Mac against the reported architecture. Record a translated process separately. Do not count it as native Intel testing.
- [ ] A2 Verify the checksum. Cancel folder selection and confirm no launcher appears. Install to a writable folder as an ordinary user. Note any permission prompt.
- [ ] A3 Launch from Finder. Confirm one browser session can connect. Reopen the launcher and confirm the same service answers without restarting active work.
- [ ] A4 Check window resizing, keyboard focus and file dialogs in Firefox and Safari at 100% and 120% where available. Record actual zoom. Check Help search, a setting link, offline manual and PDF download.
- [ ] A5 Close the tab and reopen. Log out only when idle. Confirm settings persist after manually launching again. Check the existing-launcher refusal. Follow the removal instructions using only the test installation.

## Local files and media

- [ ] B1 Use a temporary folder. Select and cancel a file, then a destination. Check spaces, accented characters, long names and read-only folders. Verify a canceled replacement leaves the original unchanged.
- [ ] B2 Create blank D64, D71 and D81 files. Import and extract a synthetic PRG. Compare input and extracted checksums. Try a duplicate name and damaged copy.
- [ ] B3 Convert an authorized supported ROM to CRT and back. Compare bytes. Check unsupported sizes. Extract a known tape program and verify file contents.
- [ ] B4 Round-trip a synthetic TAP through WAV and, with FLAC installed, through FLAC. Compare decoded program data and report timing differences separately. Check channel and polarity controls. No cassette recording.
- [ ] B5 Open a sample BASIC listing without sending it to a C64. Save a copy. Check Print Manager preview and report printing without sending output to a printer.

## Network and hardware

- [ ] C1 Check offline startup and a declined network prompt. If access is authorized, test discovery and manual address entry. Compare product, firmware and read-only system information against the C64U.
- [ ] C2 List known C64U USB folders and download a disposable sample. Compare checksums. Test a Mac-mounted USB volume separately through the file chooser. Never unplug media during access.
- [ ] C3 Use a controlled test server with disposable files. Check FTP anonymous listing, FTPS certificate checks, SFTP host identity and reconnect. Reject mismatched identities. Test cancellation and integrity using new filenames only.
- [ ] C4 Verify Ask when connecting, optional encrypted vault lock and unlock, and missing dependencies. Never use private passwords on plain FTP.
- [ ] C5 With an idle authorized C64U, observe remote video and listen at low volume. Check stereo audio, delay, stop and reconnect. Keep inputs off while observing. No microphone permission is expected.
- [ ] C6 Check browser recognition of a Mac USB gamepad and keyboard navigation. Do not send input to a running program. Distinguish Mac peripherals from devices on the C64U.
- [ ] C7 Review settings, drive reservations, unavailable-device explanations and existing SID reference graphs without applying changes. Do not initiate hardware diagnostics, reset devices or clear lockouts.
- [ ] C8 Once idle, check sleep and wake, browser reconnection and unexpected network errors. Report incomplete restoration immediately. Do not induce a failure during an operation.

A blocked test is useful evidence. Leave destructive media operations, physical cartridge and controller tests, active diagnostic recovery and flash persistence for separately authorized hardware sessions.
