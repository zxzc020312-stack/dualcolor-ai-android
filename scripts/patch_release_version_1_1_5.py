from pathlib import Path

path = Path("dual_source/DUAL_AI_V1.0_Android/app/build.gradle.kts")
source = path.read_text(encoding="utf-8")
old = '        versionCode = 15\n        versionName = "1.1.4"'
new = '        versionCode = 16\n        versionName = "1.1.5"'
if new in source:
    print("APP_VERSION_ALREADY_1_1_5")
elif old in source:
    path.write_text(source.replace(old, new, 1), encoding="utf-8")
    print("APP_VERSION_BUMPED_TO_1_1_5")
else:
    raise SystemExit("unexpected app version; expected 1.1.4")
