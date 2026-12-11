# 64U Manager v1.1.0

Clean public baseline from the v1.0.8 development line. Versions 1.0.0 through 1.0.7 are retired early development releases.

- Dashboard provides quick controls, Profiles and shortcuts for Remote Control and Remote Joystick.
- Profiles use internal C64U SD storage. Restore applies selected session settings and verifies the result. Saved ROM Sets and per-program CFG files remain separate.
- Remote Control supports native video, optional stereo audio, keyboard input and optional USB joystick input. Remote Joystick supports USB input without streaming.
- Virtual floppy loading offers continuous folder navigation and Auto drive-type selection. Manual mode preserves the chosen drive model.
- Print Manager adds a native Printer Test. Help contains the offline 64U Manager User Manual.
- Workshop glyphs use the licensed BESCII font and project-authored geometric marks. Both package builders validate the reviewed payload and required third-party notices before creating an archive.

See [installation and upgrade instructions](INSTALL.md), [known limitations](KNOWN-LIMITATIONS.md), and [attribution](ATTRIBUTION.md).

## Silver-and-blue branding revision

The approved silver-and-blue artwork appears in the sidebar, About dialog, browser favicon, Linux launcher, Windows icons and repository README. The sidebar and About display the transparent artwork at 90% brightness. The screenshots and downloadable packages have been refreshed. The version remains 1.1.0, with no application functionality changes.

The Windows installer passed integrity and package-content checks. Native Windows installation and launch testing remain outstanding.

### Compact icons

The browser favicons and desktop and Windows installer icons now use the silver 64U lettering and blue divider on transparent square canvases. Firefox receives separate 16px and 32px browser icons. The full sidebar and About logos still display at 90% brightness.

### Firefox bookmark icon

The default `/favicon.ico` now contains the approved 16px and 32px icons. Favicon responses permit storage with revalidation so Firefox can save the same icon for bookmarks.
