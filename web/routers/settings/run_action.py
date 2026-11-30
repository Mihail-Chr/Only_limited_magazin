"""
settings/run_action.py — POST /settings/run_action.
Запускает CLI-скрипты.
"""
import os
import subprocess
import sys
import time
from pathlib import Path
from fastapi import APIRouter, Form
from fastapi.responses import JSONResponse

# --- ИМПОРТ И ЗАГРУЗКА .ENV (на самом верху) ---
try:
    from dotenv import load_dotenv
    # Загружаем .env из корня проекта
    env_path = Path("/var/www/only_limited/.env")
    if env_path.exists():
        load_dotenv(env_path)
    else:
        load_dotenv()  # Если на локальном компьютере
except ImportError:
    pass # Если dotenv не установлен, пропускаем (не роняем приложение)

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
        
        # Копируем текущие переменные окружения
        env = os.environ.copy()
        env["PYTHONPATH"] = str(project_root)
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"

        if action == "load_products":
            script = project_root / "src" / "scripts" / "fetch_products.py"
            if not script.exists():
                return JSONResponse({"ok": False, "error": f"Скрипт не найден: {script}"}, status_code=500)
            cmd = [python_exe, str(script), platform, store_code]
            
        elif action == "load_postings":
            script = project_root / "src" / "scripts" / "fetch_postings.py"
            if not script.exists():
                return JSONResponse({"ok": False, "error": f"Скрипт не найден: {script}"}, status_code=500)
                
            if not date_from:
                date_from = time.strftime("%Y-%m-%d", time.localtime(time.time() - 365 * 24 * 3600))
            if not date_to:
                date_to = time.strftime("%Y-%m-%d")
                
            cmd = [python_exe, str(script), platform, store_code, date_from, date_to]
        else:
            return JSONResponse({"ok": False, "error": f"Неизвестное действие: {action}"}, status_code=400)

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
        
        if result.returncode != 0:
            error_msg = result.stderr[-1000:] if result.stderr else "Неизвестная ошибка скрипта"
            if result.stdout:
                error_msg = result.stdout[-1000:] + "\n" + error_msg
            return JSONResponse({
                "ok": False, 
                "error": f"Скрипт завершился с ошибкой (код {result.returncode}).\n{error_msg}"
            }, status_code=500)

        return {
            "ok": True,
            "message": f"Действие '{action}' успешно выполнено",
            "stdout": result.stdout[-3000:] if result.stdout else "",
            "stderr": result.stderr[-3000:] if result.stderr else "",
        }
        
    except subprocess.TimeoutExpired:
        return JSONResponse({"ok": False, "error": "Таймаут выполнения (более 5 минут)"}, status_code=504)
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        return JSONResponse({"ok": False, "error": f"Ошибка сервера: {str(e)}\n{error_trace}"}, status_code=500)