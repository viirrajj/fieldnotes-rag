# Python asyncio patterns

## Blocking work in async handlers

An `async def` handler only yields control when it awaits an operation that cooperates with the event loop. Calling blocking file, database, or network code directly can stall unrelated requests. Prefer an async library or move bounded blocking work to a worker thread.

## Cancellation and timeouts

Cancellation is part of normal asyncio control flow. Use `asyncio.timeout()` around operations with a known latency budget and allow cancellation to propagate after cleanup. Swallowing cancellation can keep work running after the caller has gone away.

## Concurrent tasks

Use `asyncio.TaskGroup` when related tasks should fail together. It waits for child tasks and cancels siblings when one fails. For independent best-effort work, collect exceptions deliberately and make partial results explicit.

## Connection pools

Create clients and pools at application startup and close them at shutdown. Reusing a pool avoids connection setup on every request and gives one place to configure limits and timeouts. Pool exhaustion often points to unclosed connections or concurrency that exceeds the configured limit.
