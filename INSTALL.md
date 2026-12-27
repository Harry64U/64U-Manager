# Install 64U Manager v1.1.2

*Management Suite for the Commodore 64 Ultimate.*

**Linux · Windows · macOS (Experimental)**

Linux and Windows remain officially supported. Physical testing on Intel and Apple Silicon Macs is pending. The experimental Mac kit is source-only. It uses free python.org Python and builds a launcher locally. No paid membership or subscription is required. The launcher has no verified publisher identity or Apple notarization. Stop if macOS blocks it.

[Mac installation](macos/README.md) · [Testing and feedback](macos/VOLUNTEER-TESTS.md) · [Source distribution and limitations](macos/SIGNING.md)

Windows 10 x64 was tested in a virtual machine. Windows 11 has not been independently tested. GPL-2.0-or-later applies to the program. See [LICENSE](LICENSE) and [third-party notices](ATTRIBUTION.md). No warranty is provided.

On Linux and Windows, the installed service starts automatically at boot and stays running when you close the browser. Bookmark [http://localhost:64000/](http://localhost:64000/) after setup. The backend listens only on IPv4 loopback. If you change the local server port in Settings, update your bookmark accordingly.

## Before upgrading

Finish pending operations and verify recovery. Keep a private backup of settings and user files. Preserve the entire service state, including recovery records. Never copy a clean installation over those records. Use the installer for the same platform, then verify the version, connection settings, reservations and local files before any hardware operation. If the service fails, retain the logs and existing state. Do not run two versions against one configuration.

Windows setup downloads and checks SFTP and encrypted vault dependencies before switching services. Windows uses the browser’s file chooser for local recordings. For privacy it shows only the filename. If a Save dialog is unavailable, enable the browser option to ask where to save downloads. On Linux the native tape picker needs Zenity or Python Tk in an accessible graphical session. FLAC uses a separate Xiph executable. The experimental Mac kit uses Python from python.org and has no Keychain integration.

## Linux

From a desktop session on Debian or Devuan, extract **64U-Manager-V1.1.2-Linux.tar.gz** and run:

```sh
./linux/install.sh
```

The script requests administrator access to install into `/opt/64U-Manager/`, create a dedicated service account, and configure either systemd or SysVinit. The v1.1.2 installer checks for python3, xdg-utils, ca-certificates, python3-cryptography and python3-paramiko. It installs missing dependencies through APT when available. Python 3.10 or newer is required, and no pip packages are needed. When run from a regular desktop account with sudo available, the installer waits for the service and opens the default browser. If running directly as root or without a graphical session, open the URL printed by the installer from your desktop session.

To upgrade, run the installer again. It waits for existing work to finish and preserves `/var/lib/64u-manager/connection.json`. To uninstall, run `sudo /opt/64U-Manager/linux/uninstall.sh`. The uninstall script removes startup integration and application files and keeps the connection settings.

## Windows x64

**Unsigned installer.** Windows may show **Unknown publisher** because this installer is not digitally signed. Check the source and compare the SHA-256 hash against a trusted release record before running Setup. A matching hash alone cannot establish publisher identity. Stop if the source is uncertain, the hash differs or Windows blocks the installer. Leave Windows security protections enabled.

On Windows 10 or 11, run **64U-Manager-V1.1.2-Windows-x64-Setup.exe** and approve the normal administrator prompt. The default destination is `C:\Program Files\64U Manager`. For a different destination, choose an empty, administrator-managed directory on a fixed NTFS drive. Both installation and upgrades need Internet access to python.org and files.pythonhosted.org and Windows PowerShell. It downloads the pinned official Python runtime directly from Python.org, verifies it and asks you to accept its terms before installing it locally. Setup checks seven pinned packages and tests the encrypted vault in staging. If verification fails, keep the existing installation and check certificate trust and download access.

Setup registers **64U Manager** as an automatic Windows service with recovery. Once the service is responding, Setup opens the default browser and shows **Installation Complete**. Close the installer. **Installation Cancelled** means setup was stopped by choice. For **Installation Failed**, review the displayed reason before trying again. Windows restarts the service after boot without opening a browser. To upgrade or repair, run Setup in the same location. Use **Settings → Apps → Installed apps** or `Uninstall.exe` to remove the service and application. Upgrades and uninstall preserve `%ProgramData%\64U-Manager\connection.json`.

## Upgrade to v1.1.2

Run the new installer for your platform over the existing installation. The service retains the saved C64U address and local port. Keep the same browser profile and address to retain Favorites and Recent Files. Existing saved ROM Sets are retained. Keep the same browser profile to retain screen color preferences.

## Verify a download

Compare the downloaded file's SHA-256 digest with its matching `.sha256` file. On Linux, run `sha256sum -c "64U-Manager-V1.1.2-Linux.tar.gz.sha256"` from the download directory. On Windows, run `Get-FileHash ".\64U-Manager-V1.1.2-Windows-x64-Setup.exe" -Algorithm SHA256` in PowerShell.

## Switching from a launcher-based edition

Close the older backend normally after any active transfers finish. The installed edition uses a new machine-wide connection settings location. Enter the C64U address again on the first connection. Favorites and Recent Files stay in the browser profile for the address and port at which they were created. Browser history from a different origin, such as the older port 8765, stays with that origin.

## C64U network services

On the C64U, open **Menu → Network Services & Timezone** and set both options to **Enabled**.

- **Web Remote Control Service**
- **FTP File Service**

Web Remote Control Service provides the REST API used by 64U Manager. FTP File Service provides access to files on the C64U.

## First connection

1. Make sure the C64U is powered on, reachable from the PC, and configured as described under [C64U network services](#c64u-network-services).
2. In 64U Manager, open **Settings**. Choose **64U Manager Settings**, then under **Connection**, enter the C64U’s IPv4 address.
3. Leave **Local Port** at **64000** unless another application is using it. Choose **Connect**.
4. Once the indicator reads **Connected to C64U**, open **File Manager** and choose a storage volume.

The local browser address is [http://localhost:64000/](http://localhost:64000/) with the default port. The address entered in **C64U IP Address** is the hardware address. The local server port is for the browser connection on the PC.

## Reconnect or change the local port

Open **Settings** and choose **64U Manager Settings**, then **Connect** in the **Connection** subpanel to reconnect with the saved settings. To change ports, enter an available port from 1024 through 65535. A successful change opens the new localhost address in the browser. If the port is occupied, 64U Manager reports the conflict and keeps the working settings.

The installed service reuses the saved C64U address and local port across restarts. See the [user guide](USER-GUIDE.md#connection) for the settings location.
