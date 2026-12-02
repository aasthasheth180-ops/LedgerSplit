import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from redis import Redis

from app.core.rate_limit import FIXED_WINDOW_SCRIPT


@pytest.fixture
def redis_environment():
    test_url = os.getenv("TEST_REDIS_URL")

    if not test_url:
        pytest.skip("TEST_REDIS_URL is not configured")

    client = Redis.from_url(
        test_url,
        decode_responses=True,
    )

    prefix = f"ledgersplit:test:{uuid4().hex}"

    try:
        assert client.ping() is True

        yield test_url, client, prefix

    finally:
        try:
            keys = list(
                client.scan_iter(match=f"{prefix}:*")
            )

            if keys:
                client.delete(*keys)

        finally:
            client.close()


def execute_concurrent_requests(
    test_url,
    keys,
    limit,
    window_seconds=60,
):
    worker_count = min(len(keys), 20)

    barrier = Barrier(worker_count)

    def worker(index, key):
        client = Redis.from_url(
            test_url,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
        )

        try:
            # Synchronize the first batch of workers.
            if index < worker_count:
                barrier.wait(timeout=15)

            allowed, count, ttl = client.eval(
                FIXED_WINDOW_SCRIPT,
                1,
                key,
                limit,
                window_seconds * 1000,
            )

            return key, bool(allowed), count, ttl

        finally:
            client.close()

    with ThreadPoolExecutor(
        max_workers=worker_count
    ) as executor:

        futures = [
            executor.submit(worker, index, key)
            for index, key in enumerate(keys)
        ]

        return [
            future.result(timeout=30)
            for future in futures
        ]


# --------------------------------------------------
# Shared counter under concurrent requests
# --------------------------------------------------

@pytest.mark.parametrize(
    "total_requests, limit",
    [
        (20, 1),
        (50, 5),
        (100, 10),
        (100, 30),
        (100, 100),
    ],
)
def test_concurrent_requests_respect_limit(
    redis_environment,
    total_requests,
    limit,
):
    test_url, client, prefix = redis_environment

    key = f"{prefix}:shared-counter"

    results = execute_concurrent_requests(
        test_url,
        [key] * total_requests,
        limit,
    )

    allowed = sum(
        result[1] for result in results
    )

    blocked = total_requests - allowed

    assert allowed == limit
    assert blocked == total_requests - limit

    assert int(client.get(key)) == limit

    assert 0 < client.pttl(key) <= 60000


# --------------------------------------------------
# Counter consistency
# --------------------------------------------------

def test_concurrent_allowed_counts_are_unique(
    redis_environment,
):
    test_url, client, prefix = redis_environment

    key = f"{prefix}:unique-counts"

    results = execute_concurrent_requests(
        test_url,
        [key] * 100,
        20,
    )

    allowed_counts = sorted(
        count
        for _, allowed, count, _ in results
        if allowed
    )

    assert allowed_counts == list(range(1, 21))

    assert int(client.get(key)) == 20


def test_blocked_requests_do_not_increment_counter(
    redis_environment,
):
    test_url, client, prefix = redis_environment

    key = f"{prefix}:blocked-counter"

    results = execute_concurrent_requests(
        test_url,
        [key] * 100,
        5,
    )

    blocked_counts = [
        count
        for _, allowed, count, _ in results
        if not allowed
    ]

    assert len(blocked_counts) == 95

    assert all(
        count == 5 for count in blocked_counts
    )

    assert int(client.get(key)) == 5


# --------------------------------------------------
# Independent client counters
# --------------------------------------------------

def test_concurrent_clients_have_independent_limits(
    redis_environment,
):
    test_url, client, prefix = redis_environment

    key_a = f"{prefix}:client-a"
    key_b = f"{prefix}:client-b"

    results = execute_concurrent_requests(
        test_url,
        [key_a, key_b] * 50,
        10,
    )

    for key in (key_a, key_b):
        allowed = sum(
            result_allowed
            for result_key, result_allowed, _, _ in results
            if result_key == key
        )

        assert allowed == 10
        assert int(client.get(key)) == 10


# --------------------------------------------------
# Expiration consistency
# --------------------------------------------------

def test_concurrent_requests_preserve_expiration(
    redis_environment,
):
    test_url, client, prefix = redis_environment

    key = f"{prefix}:expiration"

    client.eval(
        FIXED_WINDOW_SCRIPT,
        1,
        key,
        5,
        60000,
    )

    initial_ttl = client.pttl(key)

    results = execute_concurrent_requests(
        test_url,
        [key] * 50,
        5,
    )

    final_ttl = client.pttl(key)

    assert sum(result[1] for result in results) == 4

    assert int(client.get(key)) == 5

    assert 0 < final_ttl <= initial_ttl


# --------------------------------------------------
# Repeated concurrent execution
# --------------------------------------------------

@pytest.mark.parametrize("round_number", range(5))
def test_repeated_concurrency_has_no_race_condition(
    redis_environment,
    round_number,
):
    test_url, client, prefix = redis_environment

    key = f"{prefix}:round:{round_number}"

    results = execute_concurrent_requests(
        test_url,
        [key] * 100,
        10,
    )

    assert sum(result[1] for result in results) == 10

    assert int(client.get(key)) == 10


def test_concurrent_normalized_account_attempts_are_atomic(
    redis_environment,
):
    test_url, client, prefix = redis_environment
    normalized_email = "concurrent.account@example.com"
    key = f"{prefix}:login-account:{normalized_email}"

    results = execute_concurrent_requests(
        test_url,
        [key] * 30,
        5,
    )

    assert sum(result[1] for result in results) == 5
    assert int(client.get(key)) == 5