from typing import Generator
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import sessionmaker, Session

from server.app.main import app
from server.app.core.config import settings
from server.app.db.base import Base
from server.app.db.session import get_db
from server.app.services.admin_service import AdminService
from server.app.services.meal_type_service import MealTypeService
from server.app.services.weather_service import WeatherService
from server.app.services.category_service import CategoryService
from server.app.services.season_service import SeasonService
from server.app.models.weather import Weather

test_engine = create_engine(
    settings.TEST_DATABASE_URL,
    poolclass=NullPool,
)

TestingSessionLocal = sessionmaker(
    bind=test_engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def _seed_lightweight_test_weathers(session: Session) -> None:
    """Seed 8 mẫu thời tiết gọn nhẹ cho 4 mùa trên DB test (ID bắt đầu từ 990001 để không đụng PK 1..96000 khi seed full)."""
    if session.query(Weather).count() > 0:
        return
    samples = [
        (990001, "SPRING_PATTERN_0001_H12", "SPRING_PATTERN_0001", 12, "Mùa Xuân mát mẻ", 22.0, 75.0, 0.0, 0, "SUNNY", "sunny.svg", 1, "spring", 1000112),
        (990002, "SPRING_PATTERN_0002_H18", "SPRING_PATTERN_0002", 18, "Mùa Xuân mưa nhẹ", 20.0, 88.0, 2.5, 61, "RAINY", "rainy.svg", 1, "spring", 1000218),
        (990003, "SUMMER_PATTERN_0001_H12", "SUMMER_PATTERN_0001", 12, "Mùa Hè nắng nóng", 35.0, 62.0, 0.0, 0, "SUNNY", "sunny.svg", 2, "summer", 2000112),
        (990004, "SUMMER_PATTERN_0002_H18", "SUMMER_PATTERN_0002", 18, "Mùa Hè mưa rào", 28.0, 85.0, 6.0, 63, "RAINY", "rainy.svg", 2, "summer", 2000218),
        (990005, "AUTUMN_PATTERN_0001_H12", "AUTUMN_PATTERN_0001", 12, "Mùa Thu dịu mát", 26.0, 65.0, 0.0, 0, "SUNNY", "sunny.svg", 3, "autumn", 3000112),
        (990006, "AUTUMN_PATTERN_0002_H18", "AUTUMN_PATTERN_0002", 18, "Mùa Thu mát mẻ", 24.0, 70.0, 0.0, 1, "CLOUDY", "cloudy.svg", 3, "autumn", 3000218),
        (990007, "WINTER_PATTERN_0001_H12", "WINTER_PATTERN_0001", 12, "Mùa Đông se lạnh", 15.0, 72.0, 0.0, 2, "CLOUDY", "cloudy.svg", 4, "winter", 4000112),
        (990008, "WINTER_PATTERN_0002_H14", "WINTER_PATTERN_0002", 14, "Mùa Đông nắng ấm", 26.0, 58.0, 0.0, 0, "SUNNY", "sunny.svg", 4, "winter", 4000214),
    ]
    for wid, code, pcode, hr, name, temp, hum, precip, wcode, cond, icon, sid, season, sort_order in samples:
        session.add(
            Weather(
                id=wid,
                code=code,
                pattern_code=pcode,
                hour=hr,
                name=name,
                temperature=temp,
                humidity=hum,
                precipitation=precip,
                weather_code=wcode,
                condition=cond,
                icon=icon,
                season_id=sid,
                sort_order=sort_order,
                is_active=True,
            )
        )
    session.flush()
    session.execute(
        text("SELECT setval(pg_get_serial_sequence('weather', 'id'), COALESCE((SELECT MAX(id) FROM weather), 1), true);")
    )


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    """Khởi tạo toàn bộ bảng trên PostgreSQL test database và seed admin, meal_types, weathers mặc định."""
    settings.AUTO_SEED_INITIAL_DATA = False
    settings.WEATHER_USE_OPEN_METEO = False
    with test_engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis;"))
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    with TestingSessionLocal() as session:
        AdminService.seed_default_admin(session)
        MealTypeService.seed_default_meal_types(session)
        WeatherService.seed_weather_labels(session)
        CategoryService.seed_default_categories(session)
        SeasonService.seed_default_seasons(session)
        if getattr(settings, "AUTO_SEED_WEATHER_TEST", False):
            WeatherService.seed_weather_patterns(session)
        else:
            _seed_lightweight_test_weathers(session)
        session.commit()
    yield
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


@pytest.fixture(scope="function")
def db_session() -> Generator[Session, None, None]:
    """Cung cấp session với Savepoint Transaction để tự động rollback sạch sẽ sau mỗi test case."""
    connection = test_engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture(scope="function")
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Cung cấp TestClient với get_db dependency được override bằng PostgreSQL test session."""
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
