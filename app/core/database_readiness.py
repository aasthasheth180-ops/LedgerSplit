from prometheus_client.core import GaugeMetricFamily
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from app.core.config import settings


class DatabaseReadinessCollector:

    def __init__(self):
        self.engine = create_engine(
            settings.DATABASE_URL,
            poolclass=NullPool,
            connect_args={
                "connect_timeout": 2,
                "options": "-c statement_timeout=1000",
            },
        )

    def collect(self):
        ready = 0

        try:
            with self.engine.connect() as connection:
                connection.execute(text("SELECT 1"))

            ready = 1

        except Exception:
            ready = 0

        yield GaugeMetricFamily(
            "ledgersplit_db_ready",
            "Database readiness: 1 available, 0 unavailable",
            value=ready,
        )