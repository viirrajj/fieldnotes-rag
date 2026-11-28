# Service reliability notes

## Request timeouts

Set explicit timeouts on outbound requests so a slow dependency does not hold a worker indefinitely. Retries should be limited to temporary failures and should use exponential backoff with jitter. Retrying a non-idempotent operation can duplicate work, so the request semantics matter.

## Health and readiness

A liveness check should answer whether the process is running. A readiness check should answer whether it can serve traffic, including whether required dependencies are available. Keep checks lightweight and avoid making each health request depend on a slow third-party API.

## Useful telemetry

Record request duration, error class, dependency name, and trace identifier. Avoid logging credentials, session tokens, or full user payloads. Latency percentiles and error rates are more useful for alerting than a single average.

## Graceful degradation

When an optional service is unavailable, return a clear failure or a bounded fallback. Surface the source of the fallback to the caller so degraded behavior is visible and diagnosable.
