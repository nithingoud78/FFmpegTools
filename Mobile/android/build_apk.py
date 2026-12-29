"""Build custom native Android APK (Mobile/FileMorph.apk) using official SDK build-tools."""
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ANDROID_DIR = Path(__file__).resolve().parent
MOBILE_DIR = ANDROID_DIR.parent
WEB_DIR = MOBILE_DIR / "web"
OUT_APK = MOBILE_DIR.parent / "FileMorph.apk"

# Use downloaded SDK in scratch dir (or ANDROID_HOME if set)
DEFAULT_SDK = Path(r"C:\Users\knith\.gemini\antigravity\brain\142537bf-09cb-4750-9a56-1ac7c9975826\scratch\android-sdk")
SDK = Path(os.environ.get("ANDROID_HOME") or str(DEFAULT_SDK))

BT_DIR = SDK / "build-tools" / "android-14"
ANDROID_JAR = SDK / "platforms" / "android-34" / "android.jar"

AAPT2 = BT_DIR / "aapt2.exe"
D8 = BT_DIR / "d8.bat"
ZIPALIGN = BT_DIR / "zipalign.exe"
APKSIGNER = BT_DIR / "apksigner.bat"

JDK_BIN = Path(r"C:\Program Files\Microsoft\jdk-17.0.21.102-hotspot\bin")
JAVAC = JDK_BIN / "javac.exe"
KEYTOOL = JDK_BIN / "keytool.exe"


def run(cmd: list[str], cwd: Path | None = None):
    print(">", " ".join(str(c) for c in cmd[:6]), "...")
    res = subprocess.run([str(c) for c in cmd], cwd=str(cwd) if cwd else None, capture_output=True, text=True)
    if res.returncode != 0:
        print("STDOUT:", res.stdout)
        print("STDERR:", res.stderr)
        sys.exit(res.returncode)
    return res


def main():
    for tool in (AAPT2, D8, ZIPALIGN, APKSIGNER, ANDROID_JAR, JAVAC, KEYTOOL):
        if not tool.exists():
            sys.exit(f"Missing required tool: {tool}")

    work = ANDROID_DIR / "build"
    if work.exists():
        shutil.rmtree(work)
    (work / "gen").mkdir(parents=True)
    (work / "classes").mkdir(parents=True)
    (work / "dex").mkdir(parents=True)
    (work / "assets" / "www").mkdir(parents=True)

    # 1. Copy Mobile/web -> build/assets/www
    shutil.copytree(WEB_DIR, work / "assets" / "www", dirs_exist_ok=True)

    # 2. Compile resources with aapt2
    res_zip = work / "compiled_res.zip"
    run([AAPT2, "compile", "--dir", ANDROID_DIR / "res", "-o", res_zip])

    # 3. Link manifest, resources, and assets -> unsigned base APK + R.java
    unsigned_base = work / "base.apk"
    run([
        AAPT2, "link",
        "-o", unsigned_base,
        "-I", ANDROID_JAR,
        "--manifest", ANDROID_DIR / "AndroidManifest.xml",
        "--java", work / "gen",
        "-A", work / "assets",
        "--auto-add-overlay",
        res_zip,
    ])

    # 4. Compile Java sources (target Java 8 bytecode for universal Android compatibility)
    java_files = list((ANDROID_DIR / "src").rglob("*.java")) + list((work / "gen").rglob("*.java"))
    run([
        JAVAC,
        "--release", "8",
        "-encoding", "UTF-8",
        "-cp", ANDROID_JAR,
        "-d", work / "classes",
        *java_files,
    ])

    # 5. Convert classes -> classes.dex via d8
    class_files = [str(p) for p in (work / "classes").rglob("*.class")]
    run([
        "cmd", "/c", str(D8),
        "--lib", str(ANDROID_JAR),
        "--min-api", "21",
        "--output", str(work / "dex"),
        *class_files,
    ])

    # 6. Inject classes.dex into APK
    dex_file = work / "dex" / "classes.dex"
    with_dex = work / "with_dex.apk"
    shutil.copyfile(unsigned_base, with_dex)
    with zipfile.ZipFile(with_dex, "a", compression=zipfile.ZIP_DEFLATED) as z:
        z.write(dex_file, "classes.dex")

    # 7. Align with official zipalign (4-byte alignment)
    aligned = work / "aligned.apk"
    run([ZIPALIGN, "-f", "-p", "4", with_dex, aligned])

    # 8. Generate local signing keystore if needed (kept outside git)
    keystore = ANDROID_DIR / "filemorph_release.jks"
    if not keystore.exists():
        run([
            KEYTOOL, "-genkeypair", "-v",
            "-keystore", keystore,
            "-alias", "filemorph",
            "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
            "-storepass", "filemorph2026", "-keypass", "filemorph2026",
            "-dname", "CN=FileMorph, OU=FileMorph, O=FileMorph, L=Global, S=Global, C=US",
        ])

    # 9. Sign with official apksigner (V1 + V2 + V3!)
    run([
        "cmd", "/c", str(APKSIGNER), "sign",
        "--ks", str(keystore),
        "--ks-key-alias", "filemorph",
        "--ks-pass", "pass:filemorph2026",
        "--key-pass", "pass:filemorph2026",
        "--v1-signing-enabled", "true",
        "--v2-signing-enabled", "true",
        "--v3-signing-enabled", "true",
        "--out", str(OUT_APK),
        str(aligned),
    ])

    # 10. Verify signature & badging
    ver = run(["cmd", "/c", str(APKSIGNER), "verify", "--verbose", str(OUT_APK)])
    print(ver.stdout)
    bad = run([AAPT2, "dump", "badging", OUT_APK])
    for line in bad.stdout.splitlines():
        if any(k in line for k in ("package:", "minSdkVersion", "targetSdkVersion", "application:", "launchable-activity")):
            print(line)

    # Clean build temp files (keep keystore outside git so updates stay sign-compatible)
    shutil.rmtree(work, ignore_errors=True)
    # Also remove .idsig sidecar if created
    idsig = OUT_APK.with_suffix(".apk.idsig")
    if idsig.exists():
        idsig.unlink()
    mb = OUT_APK.stat().st_size / (1024 * 1024)
    print(f"SUCCESS: Built {OUT_APK} ({mb:.2f} MB)")


if __name__ == "__main__":
    main()
