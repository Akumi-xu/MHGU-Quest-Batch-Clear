"""Build the standalone GU quest-counter Forge plugin."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE
SUPPORT = HERE / "support"
sys.path.insert(0, str(SUPPORT))
from nro import convert

def build():
    output = HERE / "build"
    output.mkdir(parents=True, exist_ok=True)
    compiler = os.environ.get("ARM_CC") or shutil.which("arm-none-eabi-gcc")
    if not compiler:
        raise SystemExit("Set ARM_CC or add arm-none-eabi-gcc to PATH")
    shared = SUPPORT / "src"
    elf = output / "quest_batch_clear.elf"
    subprocess.run([str(compiler), "-std=c11", "-mcpu=cortex-a57", "-marm", "-mfpu=neon",
                    "-mfloat-abi=softfp", "-O2", "-fPIC", "-ffreestanding", "-fno-builtin",
                    "-fno-stack-protector", "-fno-unwind-tables", "-fno-asynchronous-unwind-tables",
                    "-fvisibility=hidden", "-nostdlib", "-shared", "-Wall", "-Wextra", "-Werror",
                    str(HERE / "counter.c"), str(shared / "nro_start.S"),
                    "-Wl,-T," + str(shared / "nro.ld"), "-Wl,--hash-style=both",
                    "-Wl,--version-script=" + str(shared / "exports.map"), "-Wl,--build-id=none",
                    "-Wl,-z,noexecstack", "-Wl,-init,init,-fini,fini", "-o", str(elf)], check=True)
    image = bytearray(convert(elf.read_bytes()))
    image[64:96] = b"GU.QuestBatchClear.1.1".ljust(32, b"\0")
    path = output / "romfs/nativeNX/plugins/quest_batch_clear.nro"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(image)
    subprocess.run([sys.executable, str(SUPPORT / "check_relocations.py"), str(path)], check=True)

if __name__ == "__main__":
    build()

