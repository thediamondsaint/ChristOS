"""Confirm that the live image reaches the desktop using BIOS and UEFI."""

import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time


def command(connection, name, arguments=None):
    request = {"execute": name}
    if arguments:
        request["arguments"] = arguments
    connection.write(json.dumps(request).encode() + b"\n")
    connection.flush()
    while True:
        reply = json.loads(connection.readline())
        if "error" in reply:
            raise RuntimeError(reply["error"])
        if "return" in reply:
            return reply["return"]


def boot(image, capture, firmware):
    with TemporaryDirectory(prefix="christos-boot-") as temporary:
        scratch = Path(temporary)
        monitor = scratch / "qmp"
        args = [
            "qemu-system-x86_64", "-m", "2048", "-smp", "2", "-vga", "std",
            "-display", "none", "-boot", "d", "-cdrom", str(image),
            "-nic", "none", "-qmp", f"unix:{monitor},server=on,wait=off",
        ]
        if firmware == "uefi":
            storage = scratch / "vars.fd"
            shutil.copyfile("/usr/share/OVMF/OVMF_VARS_4M.fd", storage)
            args.extend([
                "-machine", "q35",
                "-drive", "if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd",
                "-drive", f"if=pflash,format=raw,file={storage}",
            ])
        with subprocess.Popen(args) as machine:
            try:
                deadline = time.monotonic() + 240
                with socket.socket(socket.AF_UNIX) as client:
                    client.settimeout(10)
                    while not monitor.exists() and machine.poll() is None:
                        if time.monotonic() > deadline:
                            raise RuntimeError("QEMU did not start")
                        time.sleep(0.25)
                    client.connect(str(monitor))
                    with client.makefile("rwb") as connection:
                        connection.readline()
                        command(connection, "qmp_capabilities")
                        while time.monotonic() < deadline:
                            command(connection, "screendump", {"filename": str(capture)})
                            result = subprocess.run(
                                ["tesseract", str(capture), "stdout", "--psm", "11"],
                                text=True, capture_output=True,
                            ).stdout.casefold()
                            if "scripture" in result and "margins" in result:
                                print(f"{firmware}: ChristOS desktop reached", flush=True)
                                return
                            time.sleep(5)
                raise RuntimeError(f"{firmware}: desktop did not appear in {capture}")
            finally:
                if machine.poll() is None:
                    machine.terminate()


if __name__ == "__main__":
    image_file, output_dir = (Path(path).resolve() for path in sys.argv[1:])
    for boot_firmware in ("bios", "uefi"):
        boot(image_file, output_dir / f"boot-{boot_firmware}.ppm", boot_firmware)
