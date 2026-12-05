# Bộ Script Môi Trường Hợp Nhất (`scripts/env/`)

Các tệp trong thư mục này kích hoạt và quản lý toàn bộ runtime đặt tại `evn/` (`python/`, `venv/`, `node/`, `flutter/`, `postgresql/`, `pgdata/`, `cache/`):

- `env.cmd` — Nạp biến môi trường cô lập cho Command Prompt (`.bat`) và xóa các biến toàn cục kế thừa.
- `env.ps1` — Phiên bản PowerShell tương đương `env.cmd`.
- `pg_ctl.cmd` — Bật/tắt/kiểm tra an toàn PostgreSQL 14 + PostGIS tại `evn\pgdata` trên `127.0.0.1:54314` (`start | stop | status`).
- `verify_env.ps1` — Kiểm tra toàn bộ runtime, gói Python, Node/npm, Flutter/Dart và truy vấn thử PostGIS (`ptc1_db`, `ptc1_test_db`).
