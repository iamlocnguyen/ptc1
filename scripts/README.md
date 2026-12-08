# ⚙️ Thư Mục Scripts & Dữ Liệu Hệ Thống PTC1

Thư mục `scripts/` được tổ chức theo nhóm chuyên môn và dùng [`_paths.py`](_paths.py) làm nguồn đường dẫn duy nhất. Khuyến nghị chạy qua module từ thư mục gốc repo:

```powershell
.\evn\venv\Scripts\python.exe -m scripts.<nhom>.<ten_script>
```

## Danh Mục Phân Khu Chuyên Môn

| Nhóm | Vai trò | Tệp tin tiêu biểu |
|---|---|---|
| [`env/`](env/) | Kích hoạt, tự động cài đặt, đồng bộ đường dẫn, điều khiển DB & kiểm chứng môi trường hợp nhất `evn\` | `env.cmd`, `env.ps1`, `pg_ctl.cmd`, `setup_evn.ps1`, `relocate_evn.ps1`, `setup_android_emu.ps1`, `run_android_emu.cmd`, `verify_env.ps1` |
| [`data/weather/`](data/weather/) | Bộ dữ liệu mẫu thời tiết cho `WeatherService` | `weather_4000_mau_so_2000_2025.json`, `weather_4000_mau_so_flat_hourly.json` |
| [`data/sql/`](data/sql/) | Bản sao lưu và script SQL nạp dữ liệu | `database_dump.sql`, `context_rules_and_dish_tags.sql` |
| [`seed/`](seed/) | Nạp, làm giàu dữ liệu ẩm thực & đồng bộ ảnh | `enrich_food_data.py`, `generate_context_rules_and_50_menus.py`, `generate_dish_cloud_images.py`, `sync_restaurant_photos.py` |
| [`diagrams/`](diagrams/) | Kết xuất sơ đồ ERD, Class Diagram, Sequence, Activity sang `docs/diagrams/` | `render_erd.py`, `render_class_diagram.py`, `render_diagrams.py` |
| [`ml/`](ml/) | Huấn luyện mô hình Random Forest phân loại 15 nhãn thời tiết | `train_weather_model.py` |
| [`media/`](media/) | Quay 7 phân cảnh Mobile thật (`ptc1_demo`) & dựng Video Demo 3D | `capture_demo_clips.py`, `build_showcase_video.py` |
| [`reports/`](reports/) | Xuất bảng Excel kiểm thử và tài liệu đề cương Word/Markdown | `export_manual_test_cases_excel.py`, `export_test_cases_excel.py`, `generate_de_cuong_docs.py` |
| [`qa/`](qa/) | Benchmark API gợi ý ngữ cảnh & audit UI Flutter Web bằng Playwright | `benchmark_recommendations.py`, `audit_flutter_playwright.py` |
