"""Builds LAME 3.100, which writes MP3 (the FFmpeg the app carries has no MP3 encoder), for the Android app: the tarball
setup/install_tools.py pins for the desktop, unmodified, compiled with the NDK as its own program and put into the APK as
jniLibs/arm64-v8a/liblame.so (Android runs programs only from the app's native library folder), with its licence text for
the notices.

  python3 setup/android_lame.py --ndk "$NDK_HOME" --jnilibs android/staged/jniLibs --texts android/staged/lame
"""
import argparse
import os
import platform
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True

import android_wheels  # noqa: E402
import install_tools  # noqa: E402

LAME = install_tools.TOOLS["lame"]
PAGES = "-Wl,-z,max-page-size=16384"


def host() -> str:
    cpu = "aarch64" if platform.machine() in ("arm64", "aarch64") else platform.machine()
    return f"{cpu}-apple-darwin" if sys.platform == "darwin" else f"{cpu}-pc-linux-gnu"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ndk", required=True, type=Path)
    parser.add_argument("--jnilibs", required=True, type=Path)
    parser.add_argument("--texts", required=True, type=Path)
    args = parser.parse_args()
    if not shutil.which("make"):
        raise SystemExit("make is not on PATH; LAME is built with it")
    tools = android_wheels.toolchain(args.ndk.resolve())
    env = dict(os.environ, CC=str(tools / f"{android_wheels.TRIPLE}{android_wheels.API}-clang"), AR=str(tools / "llvm-ar"),
               RANLIB=str(tools / "llvm-ranlib"), STRIP=str(tools / "llvm-strip"), LDFLAGS=PAGES)
    with tempfile.TemporaryDirectory(prefix="formencoder-android-lame-") as temp:
        src = install_tools.fetch_tarball("lame", LAME, Path(temp))
        install_tools.refresh_config_scripts(src)
        install_tools.run(["./configure", "--quiet", f"--build={host()}", f"--host={android_wheels.TRIPLE}", "--disable-shared", "--enable-static",
                           "--disable-gtktest", "--disable-decoder"], cwd=src, env=env)
        install_tools.run(["make", "-s", f"-j{os.cpu_count() or 2}"], cwd=src, env=env)
        out = args.jnilibs / android_wheels.ABI / "liblame.so"
        out.parent.mkdir(parents=True, exist_ok=True)
        install_tools.run([env["STRIP"], "-o", str(out.resolve()), str(src / "frontend" / "lame")])
        out.chmod(0o755)
        args.texts.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / LAME["licence_file"], args.texts / "COPYING")
    print(f"LAME {LAME['tag']} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
