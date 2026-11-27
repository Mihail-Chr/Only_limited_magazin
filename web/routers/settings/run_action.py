"""
settings/run_action.py — POST /settings/run_action.
Запускает CLI-скрипты:
  load_products  -> src/scripts/fetch_products.py <platform> <store_code>
  load_postings  -> src/scripts/fetch_postings.py <platform> <store_code> <from> <to>

FIX 2026-11-24 (кодировка):
Дочерний print с символом вне cp1251 (стрелка, галочка) ронял загрузку
ошибкой "'charmap' codec can't encode". Лечим системно:
  1) ребёнку ставим PYTHONIOENCODING=utf-8 и PYTHONUTF8=1;
  2) родитель читает вывод с encoding="utf-8", errors="replace".
"""
import os
import subprocess
import sys
import time
from pathlib import Path
from fastapi import APIRouter, Form

router = APIRouter()


@router.post("/run_action")
def run_action(
    platform: str = Form(...),
    store_code: str = Form(...),
    action: str = Form(...),
    date_from: str = Form(None),
    date_to: str = Form(None),
):
    try:
        project_root = Path(__file__).resolve().parent.parent.parent.parent
        python_exe = sys.executable
        env = os.environ.copy()
        env["PYTHONPATH"] = str(project_root)
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"

        if action == "load_products":
            script = project_root / "src" / "scripts" / "fetch_products.py"
            cmd = [python_exe, str(script), platform, store_code]
        elif action == "load_postings":
            # Если даты не переданы — используем дефолт (год назад - сегодня)
            if not date_from:
                date_from = time.strftime(
                    "%Y-%m-%d", time.localtime(time.time() - 365 * 24 * 3600)
                )
            if not date_to:
                date_to = time.strftime("%Y-%m-%d")
                
            script = project_root / "src" / "scripts" / "fetch_postings.py"
            cmd = [python_exe, str(script), platform, store_code, date_from, date_to]
        else:
            return {"ok": False, "error": f"Неизвестное действие: {action}"}

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(project_root),
            env=env,
            timeout=300,
        )
        return {
            "ok": True,
            "message": f"Действие '{action}' выполнено (код {result.returncode})",
            "stdout": result.stdout[-3000:] if result.stdout else "",
            "stderr": result.stderr[-3000:] if result.stderr else "",
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Таймаут выполнения (более 5 минут)"}
    except Exception as e:
        return {"ok": False, "error": str(e)}