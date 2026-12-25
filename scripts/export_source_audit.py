from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib

project = Path("dual_source/DUAL_AI_V1.0_Android")
if not (project / "app/build.gradle.kts").is_file():
    raise SystemExit("DUAL V1.0 project not found")

output = Path("dual_source/dual-ai-source-audit.zip")
output.parent.mkdir(parents=True, exist_ok=True)
roots = [
    project / "app/src/main/java",
    project / "app/src/test/java",
    project / "app/src/androidTest/java",
    project / "app/src/main/res/xml",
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
    Path("scripts/apply_ui_refresh_runner.py"),
    Path("scripts/patch_formal_model_integration.py"),
    Path("scripts/patch_first_prize_primary.py"),
    Path("scripts/patch_integrated_first_prize_test.py"),
    Path("scripts/patch_memory_restore_test.py"),
    Path("scripts/patch_dlt_rule_effective_boundary.py"),
    Path("scripts/patch_selection_camera_test_split.py"),
    Path("scripts/patch_device_ui_test_recreation.py"),
    Path("scripts/patch_paired_first_prize_ci.py"),
    Path("scripts/export_source_audit.py"),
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
