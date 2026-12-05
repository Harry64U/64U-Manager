# Build the Windows x64 ZIP

The Windows executables use [launcher.c](launcher.c) and start the shared application through the Windows host in `Development/windows_portable.py`. Project-owned source is dedicated under [CC0 1.0 Universal](../LICENSE).

On Linux, use Python 3.10 or later, Zig 0.15.2. [Zig downloads](https://ziglang.org/download/) · [CPython downloads](https://www.python.org/downloads/release/python-31317/)

From the extracted source directory run:

```sh
python3 windows/build.py --zig /path/to/zig --output /path/to/output
```

The builder checks the console-free x64 executable headers, rejects bundled runtime binaries, and verifies the packaged files against its staging tree. The Windows setup script validates the official Python download separately. It produces the portable ZIP and a SHA-256 checksum. See the [bundled notices](THIRD-PARTY-NOTICES.md).
