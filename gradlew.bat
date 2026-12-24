@echo off
where gradle >nul 2>nul
if errorlevel 1 (
  echo Gradle 8.9 is not installed. Install Gradle 8.9 or use the V8.2 Colab build notebook.
  exit /b 1
)
gradle %*
