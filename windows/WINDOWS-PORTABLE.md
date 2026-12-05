# 64U Manager 1.0.1 for portable Windows x64

See [Portable Windows x64](../INSTALL.md#portable-windows-x64) for startup, connection setup and shutdown. The download targets Windows 10 and 11 x64. Owner testing on x64 Windows confirmed automatic first-time setup, silent startup, USB use and clean shutdown.

Setup uses Windows PowerShell 5.1 with its script execution setting scoped to the setup process. It does not change user or machine policy. Where organizational policy blocks setup, use a permitted Windows system. Keep the extracted application folder writable and preserve the `runtime` folder when moving the app. If that folder is incomplete, move it aside before retrying. Cancel at either prompt to leave the runtime uninstalled.

See the [build instructions](BUILD.md) and [third-party notices](THIRD-PARTY-NOTICES.md).
