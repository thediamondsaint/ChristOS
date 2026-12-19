"""Install to an isolated 5 GiB UEFI VM and test its installed desktop."""

from contextlib import contextmanager
import gzip
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

# Share the visual checks used for the live desktop.
import importlib.util

spec = importlib.util.spec_from_file_location("boot_test", Path(__file__).with_name("boot-test.py"))
boot_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boot_check)

GIB = 1024**3
OVMF = Path("/usr/share/OVMF")
USER = "christostest"


def run(*args, **options):
    return subprocess.run(args, check=True, **options)


@contextmanager
def vm(working, disk, firmware_state, serial, args):
    monitor = working / "monitor.sock"
    monitor.unlink(missing_ok=True)
    command = [
        "qemu-system-x86_64", "-machine", "q35", "-m", "2048", "-smp", "2",
        "-accel", "kvm", "-accel", "tcg", "-display", "none", "-vga", "std",
        "-drive", f"file={disk},if=virtio,format=qcow2",
        "-drive", f"if=pflash,format=raw,readonly=on,file={OVMF / 'OVMF_CODE_4M.fd'}",
        "-drive", f"if=pflash,format=raw,file={firmware_state}",
        "-nic", "user,model=virtio-net-pci",
        "-serial", f"file:{serial}",
        "-qmp", f"unix:{monitor},server=on,wait=off", *args,
    ]
    with subprocess.Popen(command) as machine:
        try:
            yield machine, monitor
        finally:
            if machine.poll() is None:
                machine.terminate()
                machine.wait(timeout=15)


def install(image, working, disk, firmware_state, output):
    kernel = working / "vmlinuz"
    initrd = working / "initrd.gz"
    run("xorriso", "-osirrox", "on", "-indev", str(image),
        "-extract", "/install/vmlinuz", str(kernel),
        "-extract", "/install/initrd.gz", str(initrd))

    password = secrets.token_hex(4)
    root_password = secrets.token_hex(8)
    preseed = working / "preseed.cfg"
    release_seed = Path(__file__).resolve().parents[1] / "live/includes.installer/preseed.cfg"
    preseed.write_text(release_seed.read_text() + f"""
d-i debian-installer/locale string en_US.UTF-8
d-i keyboard-configuration/xkb-keymap select us
d-i netcfg/choose_interface select auto
d-i netcfg/get_hostname string christos
d-i netcfg/get_domain string localdomain
d-i time/zone string Etc/UTC
d-i passwd/root-password password {root_password}
d-i passwd/root-password-again password {root_password}
d-i passwd/user-fullname string ChristOS Test
d-i passwd/username string {USER}
d-i passwd/user-password password {password}
d-i passwd/user-password-again password {password}
d-i partman-auto/disk string /dev/vda
d-i partman-auto/method string regular
d-i partman-auto/choose_recipe select atomic
d-i partman-partitioning/confirm_write_new_label boolean true
d-i partman/choose_partition select finish
d-i partman/confirm boolean true
d-i partman/confirm_nooverwrite boolean true
d-i grub-installer/only_debian boolean true
d-i grub-installer/bootdev string /dev/vda
d-i cdrom-detect/eject boolean false
d-i finish-install/reboot_in_progress note
d-i debian-installer/exit/poweroff boolean true
d-i preseed/late_command string cp /target/usr/local/share/christos/debian.list /target/etc/apt/sources.list; cp /target/usr/local/share/christos/network-interfaces /target/etc/network/interfaces; sed -i 's/^GRUB_CMDLINE_LINUX=""/GRUB_CMDLINE_LINUX="console=tty0 console=ttyS0,115200n8"/' /target/etc/default/grub; in-target update-grub; echo CHRISTOS_INSTALL_COMPLETE > /dev/ttyS0
""", encoding="utf-8")
    archive = run("cpio", "-o", "-H", "newc", cwd=working,
                  input=b"preseed.cfg\n", capture_output=True).stdout
    with initrd.open("ab") as target:
        target.write(gzip.compress(archive))

    serial = output / "installer-serial.log"
    with vm(working, disk, firmware_state, serial, [
        "-cdrom", str(image), "-kernel", str(kernel), "-initrd", str(initrd),
        "-append", "auto=true priority=critical console=ttyS0,115200n8 DEBIAN_FRONTEND=text TERM=dumb",
        "-no-reboot",
    ]) as (machine, _):
        offset = 0
        deadline = time.monotonic() + 840
        while machine.poll() is None:
            if time.monotonic() >= deadline:
                raise TimeoutError(f"The installer did not finish. See {serial}.")
            if serial.exists():
                with serial.open("rb") as log:
                    log.seek(offset)
                    latest = log.read().decode(errors="replace")
                    offset = log.tell()
                latest = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", latest)
                milestones = [
                    line.strip() for line in latest.splitlines()
                    if any(phrase in line for phrase in (
                        "Partition disks", "Select a disk", "Installing the base",
                        "live-installer", "Install the GRUB", "Finish the installation",
                        "CHRISTOS_INSTALL_COMPLETE",
                    ))
                ]
                for milestone in dict.fromkeys(milestones[-5:]):
                    print(milestone, flush=True)
            time.sleep(5)
    if "CHRISTOS_INSTALL_COMPLETE" not in serial.read_text(errors="replace"):
        raise RuntimeError(f"The installer did not complete. See {serial}.")
    print("Installed ChristOS to a 5 GiB virtual disk", flush=True)
    return password


def send_text(connection, value):
    for char in value:
        key = "ret" if char == "\n" else char
        boot_check.command(connection, "send-key", {"keys": [{"type": "qcode", "data": key}]})
        time.sleep(0.14)


def check_disk(working, disk, firmware_state, output, password):
    console_log = output / "installed-serial.log"
    capture = output / "boot-installed.ppm"
    with vm(working, disk, firmware_state, console_log, []) as (machine, monitor):
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline and machine.poll() is None:
            if console_log.exists() and re.search(r"christos login:", console_log.read_text(errors="replace")):
                break
            time.sleep(2)
        else:
            raise RuntimeError(f"The installed system did not reach login. See {console_log}.")

        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(10)
            client.connect(str(monitor))
            with client.makefile("rwb") as connection:
                connection.readline()
                boot_check.command(connection, "qmp_capabilities")
                send_text(connection, USER + "\n")
                time.sleep(1)
                send_text(connection, password + "\n")
                until = time.monotonic() + 120
                while time.monotonic() < until:
                    boot_check.command(connection, "screendump", {"filename": str(capture)})
                    shortcuts = boot_check.read_shortcuts(capture, working / "shortcuts.pgm")
                    if "scripture" in shortcuts and "margins" in shortcuts:
                        print("Installed UEFI system reached the ChristOS desktop", flush=True)
                        return
                    time.sleep(3)
    raise RuntimeError(f"The installed desktop did not appear. See {capture}.")


def check_install(image, output):
    with TemporaryDirectory(prefix="christos-install-") as path:
        working = Path(path)
        disk = working / "target.qcow2"
        firmware_state = working / "efi-vars.fd"
        firmware_state.write_bytes((OVMF / "OVMF_VARS_4M.fd").read_bytes())
        run("qemu-img", "create", "-f", "qcow2", str(disk), str(5 * GIB))
        password = install(image, working, disk, firmware_state, output)
        check_disk(working, disk, firmware_state, output, password)


if __name__ == "__main__":
    check_install(*(Path(arg).resolve() for arg in sys.argv[1:]))
