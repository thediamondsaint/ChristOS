# ChristOS

ChristOS is a lightweight Debian 13 live desktop for Scripture, study, and everyday use. The desktop takes cues from early-2000s PCs and pairs them with a navy, brass, and parchment palette, original Christian wallpapers, and an American heritage influence.

**Public alpha.** Boot the x86-64 live image in a VM or from USB. Changes made during the session reset on reboot. The alpha has no disk installer. Physical hardware compatibility remains under test.

- [Project site](https://thediamondsaint.github.io/ChristOS/)
- [Published alpha releases](https://github.com/thediamondsaint/ChristOS/releases)
- [Artwork and image prompts](docs/art/PROMPTS.md)

## Run in Hyper-V

Run the script from an elevated PowerShell on a Hyper-V host. It verifies the alpha ISO, creates a Generation 2 VM with 2 GiB RAM and a 5 GiB virtual disk, and boots the live session from the virtual DVD. The 5 GiB disk starts empty.

```powershell
.\scripts\New-ChristOSHyperV.ps1 -Start
```

Open **ChristOS Alpha** in Hyper-V Manager to connect to the console.

## Included

- IceWM, PCManFM, XTerm, NetworkManager, and PipeWire.
- A shortcut for the hosted [Margins](https://margins-bible-study.saint-belmont.workers.dev/) Bible study app. Visit Margins online first if you want it to prepare its own offline cache.
- A separate offline reader for the 66-book World English Bible Protestant Edition with book and chapter navigation and local resume.
- Firefox ESR with an editable starter website policy for selected adult and gambling domains. Try `http://christos-block-test.invalid/` to see the policy notice. The settings apply to Firefox ESR.
- Two original wallpapers. Open **Wallpapers** from the IceWM menu and choose a file in `/usr/local/share/christos/wallpapers`.

## Build the live image

From a Debian 13 amd64 environment, install the build tools and run the build. The script uses a fresh work directory under `.work/` and writes release files to `output/`.

```sh
sudo apt-get update
sudo apt-get install ca-certificates live-build debootstrap python3 wget
sudo bash build/build-iso.sh
cd output && sha256sum -c SHA256SUMS
```

GitHub Actions runs the same build in a Debian 13 container. It saves the ISO and checks whether the desktop appears in BIOS and UEFI virtual machines. Alpha tags trigger prereleases after the boot checks pass. The `docs/` directory supplies the GitHub Pages site.

Package versions follow Debian's `trixie` and security repositories. Each build includes the installed package manifest.
