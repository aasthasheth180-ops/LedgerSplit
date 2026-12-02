from prometheus_client.core import GaugeMetricFamily
from sqlalchemy.pool import QueuePool


class DatabasePoolCollector:

    def __init__(self, engine, max_overflow: int):
        self.engine = engine
        self.max_overflow = max_overflow

        if not isinstance(engine.pool, QueuePool):
            raise TypeError(
                "Database metrics require a QueuePool"
            )

        if max_overflow < 0:
            raise ValueError(
                "Database metrics require finite overflow capacity"
            )

    def collect(self):
        pool = self.engine.pool

        pool_size = pool.size()
        checked_out = pool.checkedout()
        checked_in = pool.checkedin()

        overflow = max(0, pool.overflow())

        max_capacity = pool_size + self.max_overflow

        utilization = (
            checked_out / max_capacity * 100
            if max_capacity > 0
            else 0.0
        )

        yield GaugeMetricFamily(
            "ledgersplit_db_pool_size",
            "Configured base database connection pool size",
            value=pool_size,
        )

        yield GaugeMetricFamily(
            "ledgersplit_db_pool_checked_out",
            "Database connections currently checked out",
            value=checked_out,
        )

        yield GaugeMetricFamily(
            "ledgersplit_db_pool_checked_in",
            "Idle database connections in the pool",
            value=checked_in,
        )

        yield GaugeMetricFamily(
            "ledgersplit_db_pool_overflow",
            "Database connections above base pool capacity",
            value=overflow,
        )

        yield GaugeMetricFamily(
            "ledgersplit_db_pool_max_capacity",
            "Maximum configured database connection capacity",
            value=max_capacity,
        )

        yield GaugeMetricFamily(
            "ledgersplit_db_pool_utilization_percent",
            "Percentage of database connection capacity in use",
            value=utilization,
        )