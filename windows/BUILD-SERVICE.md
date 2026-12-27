# Build the Windows service installer

Use Python 3.10 or newer, Zig 0.15.2 and an NSIS compiler with its x86 Unicode plug-ins. Pass the absolute paths to the tools and a fresh output directory:

```sh
python3 windows/build-setup.py --zig /path/to/zig --makensis /path/to/makensis --output dist
```

The build reads the root `VERSION` file for the filename, Windows executable metadata, and installed version. The result is `64U-Manager-V<VERSION>-Windows-x64-Setup.exe` and a SHA-256 checksum. Its payload includes the Windows service source, setup scripts, shared application and [third-party notices](THIRD-PARTY-NOTICES.md). The installed Windows service runs the shared backend as LocalService and requests orderly shutdown using a private pipe. Setup obtains CPython from Python.org after user consent. The installer archive contains no Python or Microsoft runtime DLLs. Linux uses the distribution Python runtime and the same backend.

For each upgrade, stage a fresh runtime. Verify the [download manifest and notices](THIRD-PARTY-NOTICES.md) before rebuilding. Run the separate Windows verification kit against the exact installer on clean and upgrade machines.
