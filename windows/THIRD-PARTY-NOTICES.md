# Windows edition notices

64U Manager 1.1.2 uses [GPL-2.0-or-later](../LICENSE). Earlier [CC0 grants](../Development/licenses/CC0-1.0.txt) remain valid.

The launchers use Windows system DLLs and MinGW-w64 startup code. Included notices cover [MinGW-w64](licenses/MinGW-w64-COPYING.txt), its [public-domain runtime disclaimer](licenses/MinGW-w64-DISCLAIMER.PD) and the [Zig toolchain](licenses/Zig-LICENSE.txt). Windows PowerShell and .NET are supplied by Windows.

Setup on installation and upgrade downloads the official CPython 3.13.17 Windows x64 embeddable package directly from Python.org. The Setup executable contains no Python or Microsoft runtime binaries. Setup displays the downloaded license, including the Windows binary conditions, and requires acceptance before extraction. The license remains in `runtime/LICENSE.txt`. Setup changes only `python313._pth` to add the vendor and adjacent application source directories. The downloaded third-party components remain subject to their own terms. [Official CPython download](https://www.python.org/downloads/release/python-31317/) · [CPython Windows binary conditions](https://github.com/python/cpython/blob/v3.13.17/PC/crtlicense.txt)

The Windows service installer embeds the NSIS installer engine and the System and nsExec plug-ins (x86 Unicode, zlib compression). The [NSIS distribution copyright and license notices](licenses/NSIS-COPYRIGHT.txt) accompany the installer. [NSIS license overview](https://nsis.sourceforge.io/License)

## Installation-time Python packages

Setup obtains these separately from PyPI. [Pinned artifacts](dependencies.json) list exact filenames, URLs, sizes, SHA-256 digests and upstream notice paths. [License copies](licenses/python/) are verified during extraction. The installer does not contain these wheels. Keep extracted package metadata and notices intact.

| Package | Terms |
|---|---|
| Paramiko 5.1.0 | LGPL-2.1-or-later |
| cryptography 51.0.1 | BSD-3-Clause or Apache-2.0 for the library |
| bcrypt 5.1.0 | Apache-2.0 |
| PyNaCl 1.6.2 | Apache-2.0 with ISC terms for libsodium |
| cffi 2.1.1 | MIT-0 |
| pycparser 3.12 | BSD-3-Clause |
| Invoke 3.0.3 | BSD-2-Clause |

Original Manager code remains GPL-2.0-or-later. Use the GPLv3 option for combinations with Apache-2.0 components. Third-party terms continue to apply independently. Do not redistribute an installed runtime as a portable release. That would require separate review of bundled native and vendored components.
