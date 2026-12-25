from base64 import b64decode
from gzip import decompress
from pathlib import Path

payload = b64decode(Path("scripts/apply_ui_refresh.py.gz.b64").read_text(encoding="ascii"))
exec(compile(decompress(payload), "scripts/apply_ui_refresh_payload.py", "exec"), {"__name__": "__main__"})

patch = Path("scripts/patch_formal_model_integration.py").read_text(encoding="utf-8")
exec(compile(patch, "scripts/patch_formal_model_integration.py", "exec"), {"__name__": "__main__"})
patch = Path("scripts/patch_first_prize_primary.py").read_text(encoding="utf-8")
exec(compile(patch, "scripts/patch_first_prize_primary.py", "exec"), {"__name__": "__main__"})

# Updated endpoint patch adds an end-to-end second-prize-only governance regression.

# Update integrated top-only expectations for first-prize primary scoring.

# Correct the integrated test's first-prize and top-two paired-win expectations.
patch = Path("scripts/patch_integrated_first_prize_test.py").read_text(encoding="utf-8")
exec(compile(patch, "scripts/patch_integrated_first_prize_test.py", "exec"), {"__name__": "__main__"})
# V1.1.0 device regression: wait for Room-backed builder readiness before tapping the generator.
# CI device cleanup is bounded; never wait indefinitely for an emulator process to exit.
# API35 camera validation is isolated from the two-lottery generation/save regression.
patch = Path("scripts/patch_memory_restore_test.py").read_text(encoding="utf-8")
exec(compile(patch, "scripts/patch_memory_restore_test.py", "exec"), {"__name__": "__main__"})

# DLT 2026 transition is issue 26014 (draw date 2026-02-02), not sales-open date.
patch = Path("scripts/patch_dlt_rule_effective_boundary.py").read_text(encoding="utf-8")
exec(compile(patch, "scripts/patch_dlt_rule_effective_boundary.py", "exec"), {"__name__": "__main__"})
patch = Path("scripts/patch_selection_camera_test_split.py").read_text(encoding="utf-8")
exec(compile(patch, "scripts/patch_selection_camera_test_split.py", "exec"), {"__name__": "__main__"})
patch = Path("scripts/patch_device_ui_test_recreation.py").read_text(encoding="utf-8")
exec(compile(patch, "scripts/patch_device_ui_test_recreation.py", "exec"), {"__name__": "__main__"})
patch = Path("scripts/patch_paired_first_prize_ci.py").read_text(encoding="utf-8")
exec(compile(patch, "scripts/patch_paired_first_prize_ci.py", "exec"), {"__name__": "__main__"})
