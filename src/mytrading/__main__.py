from __future__ import annotations

# 注意：mytrading.cli 是子包（cli/），主入口在 cli_main 模块
from mytrading.cli_main import main


if __name__ == "__main__":
    raise SystemExit(main())

