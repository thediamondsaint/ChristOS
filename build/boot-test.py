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


def read_shortcuts(capture, crop):
    with capture.open("rb") as image:
        magic = image.readline().strip()
        width, height = map(int, image.readline().split())
        maximum = image.readline().strip()
        pixels = image.read()
    if (magic, maximum, len(pixels)) != (b"P6", b"255", width * height * 3):
        raise ValueError("Unsupported QEMU screenshot format")

    # PCManFM draws the shortcuts in the first column. Isolate their pale
    # labels from the darker, colored icons and wallpaper before OCR.
    column = min(120, width)
    rows = min(450, height)
    scale = 3
    bitmap = bytearray()
    for row in range(rows):
        line = bytearray()
        for offset in range(row * width * 3, (row * width + column) * 3, 3):
            red, green, blue = pixels[offset:offset + 3]
            white = min(red, green, blue) > 150 and max(red, green, blue) - min(red, green, blue) < 45
            line.extend(bytes([0 if white else 255]) * scale)
        bitmap.extend(line * scale)
    crop.write_bytes(f"P5\n{column * scale} {rows * scale}\n255\n".encode() + bitmap)
    result = subprocess.run(
        ["tesseract", str(crop), "stdout", "--psm", "11"],
        text=True, capture_output=True, check=True,
    )
    return result.stdout.casefold()


def boot(image, capture, firmware):
    with TemporaryDirectory(prefix="christos-boot-") as temporary:
        scratch = Path(temporary)
        monitor = scratch / "qmp"
        args = [
            "qemu-system-x86_64", "-m", "2048", "-smp", "2", "-vga", "std",
            "-accel", "kvm", "-accel", "tcg",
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
                        recognized = ""
                        while time.monotonic() < deadline:
                            command(connection, "screendump", {"filename": str(capture)})
                            recognized = read_shortcuts(capture, scratch / "shortcuts.pgm")
                            if "scripture" in recognized and "margins" in recognized:
                                print(f"{firmware}: ChristOS desktop reached", flush=True)
                                return
                            time.sleep(5)
                raise RuntimeError(
                    f"{firmware}: desktop shortcuts were not recognized in {capture}. "
                    f"OCR result: {recognized!r}"
                )
            finally:
                if machine.poll() is None:
                    machine.terminate()


if __name__ == "__main__":
    image_file, output_dir = (Path(path).resolve() for path in sys.argv[1:])
    for boot_firmware in ("bios", "uefi"):
        boot(image_file, output_dir / f"boot-{boot_firmware}.ppm", boot_firmware)
