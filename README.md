# ChristOS

ChristOS is a lightweight Debian 13 live desktop for Scripture, study, and everyday use. The desktop takes cues from early-2000s PCs and pairs them with a navy, brass, and parchment palette, original Christian wallpapers, and an American heritage influence.

**Public alpha.** Boot the x86-64 image in a VM or from USB. Choose the live session for a preview, or choose **Install ChristOS** to save files and settings on disk. Physical hardware compatibility remains under test.

- [Project site](https://thediamondsaint.github.io/ChristOS/)
- [Published alpha releases](https://github.com/thediamondsaint/ChristOS/releases)
- [Artwork and image prompts](docs/art/PROMPTS.md)

## Run in Hyper-V

Run the script from an elevated PowerShell on a Hyper-V host. It verifies the installer ISO and starts a Generation 2 VM with two virtual CPUs, 2 GiB RAM, and a fixed 5 GiB VHDX. The Linux guest uses Hyper-V’s storage, network, keyboard, and display drivers.

```powershell
.\scripts\New-ChristOSHyperV.ps1 -Start
```

Open **ChristOS Installable** in Hyper-V Manager. Select **Install ChristOS** in the boot menu. Create a root administrator password and a separate account for daily use. For this VM's dedicated empty VHDX, choose guided partitioning on the entire virtual disk.

After the installer finishes, turn off the VM and start it from the installed disk:

```powershell
.\scripts\New-ChristOSHyperV.ps1 -BootDisk -Start
```

## Included

- IceWM, PCManFM, XTerm, NetworkManager, and PipeWire.
- A shortcut to the official [Scripture Margins](https://scripturemargins.com/) Bible study app.
- A separate offline reader for the 66-book World English Bible Protestant Edition with book and chapter navigation and local resume.
- A verse of the day on the desktop, drawn from the bundled Bible and available offline.
- Approved-domain web access. Scripture Margins and Debian’s update servers are the initial approved hosts. The local proxy rejects other hosts, the firewall blocks direct connections, and Firefox locks its proxy settings and extension installation.
- Two original wallpapers. Open **Wallpapers** from the IceWM menu and choose a file in `/usr/local/share/christos/wallpapers`.

## Web settings

Open **Web settings** from the desktop menu for the current policy. Administrators can edit the exact host patterns in `/etc/christos/allowed-domains.conf` and restart Tinyproxy with `systemctl restart tinyproxy`. Approval applies to an entire host. Images and services served from separate domains need their own approval.

## Build the live image

From a Debian 13 amd64 environment, install the build tools and run the build. The script uses a fresh work directory under `.work/` and writes release files to `output/`.

```sh
sudo apt-get update
sudo apt-get install ca-certificates live-build debootstrap python3 wget
sudo bash build/build-iso.sh
cd output && sha256sum -c SHA256SUMS
```

GitHub Actions checks the proxy and firewall, tests live BIOS and UEFI boots, and installs and boots the system on a 5 GiB UEFI virtual disk. Alpha tags trigger prereleases after these checks pass. The `docs/` directory supplies the GitHub Pages site.

Package versions follow Debian's `trixie` and security repositories. Each build includes the installed package manifest.
