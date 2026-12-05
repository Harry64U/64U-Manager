# Attribution

## Public domain dedication

The project owner applies [CC0 1.0 Universal](LICENSE) to the original project-owned source code, artwork, and documentation. This includes the project-created logo and favicon and the original interface icons to the extent the project owner holds copyright and related rights. Third-party material, external dependencies, and trademarks retain their applicable terms and rights. The acknowledgments below document origin and usage.

## Artwork and development

The 64U Manager logo was created for the project with ChatGPT. The browser and desktop logo use the approved artwork, cropped to its visible bounds. The favicon is a scaled version of the same artwork.

The File Manager, floppy drive, hard drive, and REU icons are 64U Manager artwork. E64 served as a visual reference in 64U Manager development.

## Dependencies and device interfaces

- 64U Manager uses Python and its standard library for the local server and desktop launcher. Python is a separately installed dependency. [Python history and licensing](https://docs.python.org/3/license.html)
- The browser supplies the interface runtime, system fonts, and native image and PDF rendering. Firefox was used for qualification. [Mozilla licensing](https://www.mozilla.org/en-US/MPL/2.0/)
- The portable Windows archive includes Windows launcher dependencies. First-time setup fetches the separately licensed Python runtime from Python.org. See [bundled runtime and toolchain notices](windows/THIRD-PARTY-NOTICES.md).
- The Linux launcher uses the Linux desktop entry format. [Desktop Entry Specification](https://specifications.freedesktop.org/desktop-entry/latest/)
- 64U Manager communicates with the Commodore 64 Ultimate through native REST and FTP. The firmware implements those services on the device. [Ultimate REST documentation](https://1541u-documentation.readthedocs.io/en/latest/api/api_calls.html)

## Trademarks and affiliation

64U Manager is independent of Commodore and is not affiliated with, endorsed by, or sponsored by Commodore. Commodore and Commodore 64 Ultimate are used to identify supported hardware. Trademarks belong to their respective owners. The origin of the 64U Manager artwork is separate from any rights in Commodore marks.
