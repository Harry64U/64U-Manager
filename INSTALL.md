# Install 64U Manager

## Linux

Extract the application into a folder you want to keep. Open a terminal in the extracted folder containing this guide and run:

```sh
python3 Development/launch.py --install
```

Open **64U Manager** from your Linux application menu. You can also launch it directly from the extracted folder:

```sh
python3 Development/launch.py
```

The launcher starts the server in the background and opens your default browser. Later launches reuse the running server. Closing the browser or terminal leaves the server running. If you move the application folder, run the install command again to update the desktop entry.

## Updating an existing Linux installation

Stop the older 64U Manager Python server before launching a newly extracted version. Closing the browser leaves that server running, and the launcher reuses a running instance on the configured port. If the new application is in a different folder, run the install command from that folder to update the desktop entry.

## Portable Windows x64

Use the `64U-Manager-V1.0.1-Windows-x64.zip` download. The runtime is downloaded separately during setup.

1. Extract the Windows x64 ZIP to a writable local folder or USB stick. Keep the executables, `Development` and `windows` together.
2. Double-click **64U Manager.exe**. On first use, select **OK** to download portable Python from Python.org. Setup verifies the download, displays the upstream terms and extracts the runtime into the application folder after you select **I Accept**. The browser opens automatically. Later launches start silently without Internet access. The launcher is unsigned, so Windows may show a SmartScreen warning.
3. Follow **First connection** below. Connection settings are saved beside the launcher in `Data/connection.json`.
4. To stop the backend, double-click **Stop 64U Manager.exe**. Wait for the stopped confirmation and dismiss it before removing a USB stick. Closing the browser leaves the backend running. If Stop reports an operation is still finishing, leave the stick connected and retry after it completes.

First-time setup requires Internet access, Windows PowerShell 5.1 and a writable application folder. It installs nothing system-wide and requires no administrator privileges. See the [portable Windows notes](windows/WINDOWS-PORTABLE.md) if setup is blocked or incomplete. Favorites, Recent Files and the last folder are stored in the browser profile for the local address and port. They stay with that profile when you move the USB stick.

## C64U network services

On the C64U, open **Menu → Network Services & Timezone** and set both options to **Enabled**.

- **Web Remote Control Service**
- **FTP File Service**

Web Remote Control Service provides the REST API used by 64U Manager. FTP File Service provides access to files on the C64U.

## First connection

1. Make sure the C64U is powered on, reachable from the PC, and configured as described under [C64U network services](#c64u-network-services).
2. In 64U Manager, open **Settings**. In **Connection Settings**, enter the C64U’s IPv4 address.
3. Leave **Local Server Port** at **8765** unless another application is using it. Choose **Connect**.
4. Once the indicator reads **C64U Connected**, open **File Manager** and choose a storage volume.

The local browser address is [http://127.0.0.1:8765/](http://127.0.0.1:8765/) with the default port. The address entered in **C64U IP Address** is the hardware address. The local server port is for the browser connection on the PC.

## Reconnect or change the local port

Open **Settings** and choose **Connect** in the **Connection Settings** panel to reconnect with the saved settings. To change ports, enter an available port from 1024 through 65535. A successful change opens the new localhost address in the browser. If the port is occupied, 64U Manager reports the conflict and keeps the working settings.

The launcher reuses the saved C64U address and local port. Linux saves them per user, and portable Windows saves them in the application folder. See the [user guide](USER-GUIDE.md#connection-settings) for the settings location.
