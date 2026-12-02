# Local financial event delivery

PostgreSQL commits the financial change, group sequence and outbox row together. Kafka carries only typed event metadata to the reconciliation consumer. The API's financial readiness depends on PostgreSQL. A broker outage delays delivery while authorized financial writes continue to append events.

## Start and observe

Run from the workspace root:

```powershell
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml config --quiet
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml up -d --build
```

The overlay starts a single Kafka KRaft broker with a named volume, initializes topics, and starts the relay and consumer after migration. The container listener is kafka:29092. The host listener binds to loopback on port 19092 by default. Set KAFKA_HOST_PORT when that port is already occupied. The default topic has three partitions. Keep its partition count fixed to preserve group key routing.

The API Prometheus endpoint exposes pending events, oldest unpublished age, retrying events, consumer sequence lag, sequence gaps and durable dead-letter counts when the overlay enables collection. Worker warnings report failure classes without payloads. Request correlation IDs link the outbox envelope to HTTP logging and tracing.

## Delivery and recovery

The relay publishes each group's unpublished head first. PostgreSQL claim tokens fence acknowledgments after a lease expires. A retry may publish an event again after an ambiguous broker acknowledgment. Consumers record event IDs and sequence in PostgreSQL with their effect before committing offsets. A stale duplicate is harmless. An event ahead of a missing sequence retries with backoff, then goes to the dead-letter topic. The missing sequence still prevents application of later events for the same group. Other groups can continue.

Malformed deliveries and unsupported versions dead-letter immediately. The dead-letter message references the source topic, partition and offset, with a stable source key and a restricted reason code. If publishing fails, the consumer leaves the source offset pending. A crash after publishing and before recording dead-letter state can duplicate the dead-letter message. Operators can correlate duplicates by source key. Kafka source retention bounds inspection of malformed messages.

For a recognized stream gap, restore the worker or schema first. Stop the relay and consumer, replay the affected group with the original event IDs, then resume both services:

```powershell
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml stop kafka-relay kafka-consumer
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml run --rm --no-deps kafka-relay python -m app.financial_event_worker replay --group-id GROUP_ID
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml start kafka-relay kafka-consumer
```

For broker replacement, create the topics and use the retained outbox to replay each affected group before resuming workers. PostgreSQL inbox state makes already applied events safe to replay. Keep outbox rows available for the required replay horizon. The current local implementation retains them indefinitely. Single-node Kafka has no replication redundancy. Delivery is at least once across database and broker.

## Verification

Set TEST_KAFKA_BOOTSTRAP_SERVERS to the local Kafka listener for real broker tests. Integration tests use unique topics and consumer groups. They do not share the runtime financial topic.
