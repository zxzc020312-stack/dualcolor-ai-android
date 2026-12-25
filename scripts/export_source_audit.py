from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib

project = Path("dual_source/DUAL_AI_V1.0_Android")
if not (project / "app/build.gradle.kts").is_file():
    raise SystemExit("DUAL V1.0 project not found")

gradle_text = (project / "app/build.gradle.kts").read_text(encoding="utf-8")
manifest_text = (project / "app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
required_icon = project / "app/src/main/res/drawable/ic_dual_logo.xml"
if 'versionName = "1.1.2"' not in gradle_text or "versionCode = 13" not in gradle_text:
    raise SystemExit("V1.1.2 package metadata verification failed")
if "minSdk = 23" not in gradle_text:
    raise SystemExit("Minimum Android 6.0 compatibility verification failed")
if '@drawable/ic_dual_logo' in manifest_text and not required_icon.is_file():
    raise SystemExit("Launcher icon referenced by AndroidManifest.xml is missing")

output = Path("dual_source/dual-ai-source-audit.zip")
output.parent.mkdir(parents=True, exist_ok=True)
roots = [
    project / "app/src/main/java",
    project / "app/src/test/java",
    project / "app/src/androidTest/java",
    project / "app/src/main/res/xml",
    project / "app/src/main/res/drawable",
    project / "app/src/main/res/values",
]
explicit = [
    project / "app/src/main/AndroidManifest.xml",
    project / "app/build.gradle.kts",
    Path("scripts/patch_android_sources.py"),
    Path("scripts/patch_missing_v1_features.py"),
    Path("scripts/patch_lottery_source_reliability.py"),
    Path("scripts/patch_zone_strategy.py"),
    Path("scripts/patch_shape_metrics.py"),
    Path("scripts/patch_android_test_compat.py"),
    Path("scripts/patch_android17_camera_fallback.py"),
    Path("scripts/patch_historical_backtest_and_api15_camera.py"),
    Path("scripts/patch_historical_feed_parser_resilience.py"),
    Path("scripts/inspect_v1_features.py"),
]
files = set()
for root in roots:
    if root.exists():
        files.update(p for p in root.rglob("*") if p.is_file() and p.suffix in {".kt", ".xml"})
files.update(p for p in explicit if p.is_file())

with ZipFile(output, "w", ZIP_DEFLATED, compresslevel=9) as archive:
    for path in sorted(files):
        archive.write(path, path.as_posix())

digest = hashlib.sha256(output.read_bytes()).hexdigest()
print("SOURCE_AUDIT files=" + str(len(files)) + " bytes=" + str(output.stat().st_size) + " sha256=" + digest)
