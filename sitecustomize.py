from __future__ import annotations
import sys
import traceback
from pathlib import Path

if Path(sys.executable).stem.casefold() == "labscribe":
    try:
        from labscribe.desktop import main
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:
        root = Path(__file__).resolve().parent
        target = root / "userdata" / "logs" / "startup-error.log"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(traceback.format_exc(), encoding="utf-8")
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                0,
                "LabScribe 启动失败。详细信息已写入 userdata/logs/startup-error.log",
                "LabScribe",
                0x10,
            )
        except Exception:
            pass
        raise SystemExit(1)
