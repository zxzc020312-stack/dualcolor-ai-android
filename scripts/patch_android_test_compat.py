from pathlib import Path

project = Path("dual_source/DUAL_AI_V1.0_Android")
gradle = project / "app/build.gradle.kts"
content = gradle.read_text(encoding="utf-8")
old = 'androidTestImplementation("androidx.test.espresso:espresso-core:3.6.1")'
new = 'androidTestImplementation("androidx.test.espresso:espresso-core:3.7.0")'
if new not in content:
    if old not in content:
        raise SystemExit("Expected Espresso 3.6.1 dependency anchor not found")
    gradle.write_text(content.replace(old, new, 1), encoding="utf-8")
print("Android 17 instrumentation compatibility: explicitly pin Espresso 3.7.0.")
