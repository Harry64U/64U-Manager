# Attribution

## Licensing from v1.1.2

64U Manager v1.1.2 is the first release under the [GNU General Public License, version 2 or any later version](LICENSE) (GPL-2.0-or-later). You may use, modify and redistribute the program under those terms. It comes without warranty. See the [source distribution instructions](source/DISTRIBUTION.md).

Prior [CC0 1.0](Development/licenses/CC0-1.0.txt) dedications remain in force for material already dedicated, including earlier versions of modified files. Unchanged CC0 files retain their own notices. Third-party components, fonts, assets and trademarks retain their respective terms. See [attribution](ATTRIBUTION.md) and the [withdrawal record](WITHDRAWALS.md).

## Artwork and development

The v1.1.0 branding revision uses two approved 64U Manager logo files supplied by the project owner. The README uses the black-background original. The sidebar and About dialog use the transparent original cropped to its visible bounds. The shared stylesheet displays the sidebar and About logos at 90% brightness while preserving the source pixels and alpha channel. The 16px and 32px favicons use proportional crops of the approved transparent logo showing the silver 64U lettering and blue divider. The default `/favicon.ico` contains the same 16px and 32px PNG images byte for byte. The Linux desktop launcher and Windows application, installer and uninstaller icons use the same compact mark on transparent square canvases. The approved originals are `64UM_Logo.png` (SHA-256 `db021977fa7043ec2a37fd021291d23217f2fb537e33b1807144d3dddeb47749`) and `64UM_Logo_TB.png` (SHA-256 `f7dc30001a3640725ea2bee152a36c221598e5af879837caca808cf50342d56f`). The archived showcase GIF illustrates the original v1.1.0 release branding.

The File Manager, floppy drive, hard drive, and REU icons are 64U Manager artwork. E64 served as a visual reference in 64U Manager development.

- BASIC Workshop bundles Damian Vila’s [BESCII Mono 2.0](https://github.com/damianvila/font-bescii/tree/main/fonts/v2.0) under [CC0 1.0 Universal](https://github.com/damianvila/font-bescii/blob/main/LICENCE). The bundled copy marks the existing equal-width character advances as fixed pitch for consistent browser rendering and adds aliases and geometric block shapes for PETSCII input. Nonrectangular symbols use upstream BESCII outlines. The project generator is in `source/build-petscii-glyphs.py` in the source repository. The upstream font and its outlines are covered by the font author’s own dedication. Character encoding facts were checked against Commodore references. Commodore ROM glyph bitmaps are excluded.

The v1.1.0 screenshots use synthetic filenames, settings and device identifiers. The demonstration print page was drawn for these screenshots. The screenshots were captured from this version’s browser interface using its corrected BESCII font.

The v1.1.0 animated showcase was supplied by the project owner. It uses the approved v1.1.0 demonstration screens and project branding. The original GIF is published in the repository for the README and is excluded from the Linux and Windows installation packages.

## Dependencies and device interfaces

- The bundled Virtual Hard Drive utility is built from the original C64UE mailbox and screen code. It links the cc65 C64 runtime. The runtime retains its [cc65 copyright and license notices](Development/licenses/cc65-COPYRIGHT.txt).

- 64U Manager uses Python and its standard library for the local server. Linux uses the distribution Python runtime and Windows Setup downloads the official embeddable package after consent. [Python history and licensing](https://docs.python.org/3/license.html)
- The browser supplies the interface runtime, system fonts, and native image and PDF rendering. Firefox was used for qualification. [Mozilla licensing](https://www.mozilla.org/en-US/MPL/2.0/)
- The Windows Setup executable includes the service launcher and NSIS components. Setup and upgrades fetch the separately licensed Python runtime and pinned SFTP and vault dependencies after user approval. See [bundled runtime and toolchain notices](windows/THIRD-PARTY-NOTICES.md).
- 64U Manager communicates with the Commodore 64 Ultimate through native REST and FTP. The firmware implements those services on the device. [Ultimate REST documentation](https://1541u-documentation.readthedocs.io/en/latest/api/api_calls.html)

## Trademarks and affiliation

64U Manager is independent of Commodore and is not affiliated with, endorsed by, or sponsored by Commodore. Commodore and Commodore 64 Ultimate are used to identify supported hardware. Trademarks belong to their respective owners. The origin of the 64U Manager artwork is separate from any rights in Commodore marks.

## Additional 1.1.2 components

The illustrated manual embeds DejaVu Sans and Mono subsets. The [font notice](Development/licenses/DejaVu.txt) also appears in the manual. Remote Locations uses separately installed [Paramiko](https://www.paramiko.org/) for SFTP and [cryptography](https://cryptography.io/) for credential protection. Their upstream terms and those of dependent libraries remain in effect. Native build sources and verification instructions accompany the package in [source](source/DISTRIBUTION.md).

The project owner confirmed ownership of all five C64UE files in source/companion-source from v1.1.0 and authorized their use under GPL-2.0-or-later on 2026-12-26. Earlier CC0 permissions remain intact. The linked cc65 runtime retains its own terms.

The owner confirms ownership of the wired mouse artwork and authorizes its redistribution under GPL-2.0-or-later, including its appearance in screenshots and the illustrated manual. Prior CC0 grants are preserved in [the original text](Development/licenses/CC0-1.0.txt). On 26 December 2026 Manager replaced embedded ROM and Fast Reset sequences with fingerprints and read-only runtime verification. The firmware supplies the reset implementation.
