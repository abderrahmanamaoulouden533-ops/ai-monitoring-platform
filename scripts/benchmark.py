"""Measure response times of the running monitoring API."""
from __future__ import annotations

import argparse
import statistics
import time

import httpx


def _measure(client: httpx.Client, method: str, url: str, *, headers=None, repetitions: int = 10) -> dict:
    times: list[float] = []
    for _ in range(repetitions):
        start = time.perf_counter()
        response = client.request(method, url, headers=headers)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        response.raise_for_status()
        times.append(elapsed_ms)
    times.sort()
    return {
        "avg_ms": round(statistics.mean(times), 2),
        "p95_ms": round(times[max(0, int(len(times) * 0.95) - 1)], 2),
        "max_ms": round(max(times), 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Latency benchmark for the monitoring API.")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--username", default="admin")
    parser.add_argument("--password", default="admin-change-me")
    parser.add_argument("--repetitions", type=int, default=10)
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    with httpx.Client(timeout=5.0) as client:
        login = client.post(
            f"{base}/api/v1/auth/login",
            json={"username": args.username, "password": args.password},
        )
        login.raise_for_status()
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        targets = [
            ("GET", f"{base}/health", None),
            ("GET", f"{base}/api/v1/health/overall", headers),
            ("GET", f"{base}/api/v1/services", headers),
            ("GET", f"{base}/api/v1/alerts?status=open&limit=50", headers),
        ]

        for method, url, request_headers in targets:
            stats = _measure(
                client,
                method,
                url,
                headers=request_headers,
                repetitions=args.repetitions,
            )
            print(
                f"{method} {url} -> avg={stats['avg_ms']} ms, "
                f"p95={stats['p95_ms']} ms, max={stats['max_ms']} ms"
            )


if __name__ == "__main__":
    main()
