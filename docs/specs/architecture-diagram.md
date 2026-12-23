# Sơ đồ Kiến trúc Hệ thống (System Architecture Diagram) - PTC1

Tài liệu mô tả kiến trúc tổng thể, phân tầng thành phần và luồng tích hợp giữa ứng dụng khách, máy chủ API, cơ sở dữ liệu không gian và các dịch vụ bên thứ ba của hệ thống **PTC1**.

---

## Sơ đồ Kiến trúc Tổng thể

![Sơ đồ Kiến trúc Hệ thống PTC1](../diagrams/architecture-diagram.png)

> 💡 *Xem bản vector sắc nét tại [architecture-diagram.svg](../diagrams/architecture-diagram.svg)*

<details>
<summary><b>Xem mã nguồn Mermaid</b></summary>

```mermaid
flowchart TB
    subgraph Clients["1. TẦNG GIAO DIỆN NGƯỜI DÙNG (CLIENT LAYER)"]
        direction LR
        Mobile["📱 Mobile Consumer App<br/>(Flutter / Material 3)<br/>Khám phá, CARS, Bản đồ, Hồ sơ BMI"]
        Web["💻 Web Admin Console<br/>(Vue 3.5 + Vite + TypeScript)<br/>Quán ăn, Thực đơn, CARS Config, Báo cáo"]
    end

    subgraph Backend["2. TẦNG XỬ LÝ NGHIỆP VỤ (FASTAPI BACKEND - PORT 8001)"]
        direction TB
        API["🚪 REST API Controllers<br/>(/api/v1/* — Pydantic v2 Validation)"]
        subgraph Services["⚙️ Service Layer & AI / CARS Engine"]
            direction LR
            CoreSvc["Auth, Restaurant, Dish,<br/>Category, Review & Report Services"]
            CARS["🧠 CARS Recommendation Engine<br/>(Context Rules, AlgorithmConfig, Weather RF)"]
            SpatialSvc["📍 Map & HubPrecompute<br/>Services"]
        end
        API --> CoreSvc
        API --> CARS
        API --> SpatialSvc
    end

    subgraph Data["3. TẦNG LƯU TRỮ DỮ LIỆU (DATA LAYER)"]
        direction LR
        PG[("🗄️ PostgreSQL 14 + PostGIS 3.6.1<br/>25 Bảng chuẩn 3NF<br/>GiST Spatial Index & GIN Array Index")]
        ModelFile["🤖 ML Artifact<br/>(weather_label_rf.joblib)"]
        LocalFS["🖼️ Static Uploads<br/>(/uploads/restaurants, avatars)"]
    end

    subgraph External["4. DỊCH VỤ BÊN THỨ BA (EXTERNAL SERVICES)"]
        direction LR
        OSRM["🚶 OSRM Foot Routing<br/>(Tính tuyến đi bộ & Hub Matrix)"]
        OWM["🌤️ Open-Meteo / OpenWeatherMap API<br/>(Thời tiết thời gian thực)"]
        OSM["🗺️ OSM Nominatim<br/>(Geocoding & Tìm địa điểm)"]
        Cloud["☁️ Cloudinary CDN<br/>(Lưu trữ & Tối ưu ảnh món ăn)"]
    end

    Mobile <-->|"REST JSON / HTTPS"| API
    Web <-->|"REST JSON / HTTPS"| API

    CoreSvc <-->|"SQLAlchemy 2.0 / SQLModel"| PG
    CARS <-->|"Read Rules, Config, Opinions"| PG
    CARS -->|"Predict Weather Label"| ModelFile
    CoreSvc -->|"Save/Serve Media"| LocalFS
    CoreSvc -->|"Upload/CDN URL"| Cloud

    SpatialSvc <-->|"ST_DWithin / ST_Distance"| PG
    SpatialSvc <-->|"HTTP GET"| OSRM
    SpatialSvc <-->|"HTTP GET"| OSM
    CARS <-->|"HTTP GET"| OWM
```

</details>
