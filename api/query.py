"""Local client with pinned TLS. No browser trust-store changes required."""

import sys, ssl, json
import httpx
from .server import RUNTIME


def get(path):
    if not path.startswith(("/api/v1/", "/openapi.json")) or ".." in path or "\\" in path:
        raise ValueError("Use an API path relative to this computer.")
    with httpx.Client(
        verify=ssl.create_default_context(cafile=str(RUNTIME / "tls.crt")),
        trust_env=False,
        follow_redirects=False,
    ) as client:
        return (
            client.get(
                "https://127.0.0.1:8443" + path,
                headers={"Authorization": "Bearer " + (RUNTIME / "token").read_text().strip()},
            )
            .raise_for_status()
            .json()
        )


if __name__ == "__main__":
    print(json.dumps(get(sys.argv[1] if len(sys.argv) > 1 else "/api/v1/fights?limit=3"), indent=2))
