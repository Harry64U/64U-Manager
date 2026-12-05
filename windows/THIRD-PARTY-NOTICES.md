# Windows edition notices

Project-owned code, artwork and documentation are dedicated under [CC0 1.0 Universal](../LICENSE).

The launchers use Windows system DLLs and MinGW-w64 startup code. Included notices cover [MinGW-w64](licenses/MinGW-w64-COPYING.txt), its [public-domain runtime disclaimer](licenses/MinGW-w64-DISCLAIMER.PD) and the [Zig toolchain](licenses/Zig-LICENSE.txt). Windows PowerShell and .NET are supplied by Windows.

First-time setup downloads the official CPython 3.13.17 Windows x64 embeddable package directly from Python.org. The Setup executable contains no Python or Microsoft runtime binaries. Setup displays the downloaded license, including the Windows binary conditions, and requires acceptance before extraction. The license remains in `runtime/LICENSE.txt`. Setup changes only `python313._pth` to add the adjacent application source directory. The downloaded third-party components remain subject to their own terms. [Official CPython download](https://www.python.org/downloads/release/python-31317/) · [CPython Windows binary conditions](https://github.com/python/cpython/blob/v3.13.17/PC/crtlicense.txt)

The Windows service installer embeds the NSIS installer engine and its standard plug-ins. The [NSIS distribution copyright and license notices](licenses/NSIS-COPYRIGHT.txt) accompany the installer. [NSIS license overview](https://nsis.sourceforge.io/License)
