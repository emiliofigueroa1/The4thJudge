"""Produce an offline guide from actual GET responses, with no token echoed or saved."""

import json
from fastapi.testclient import TestClient
from .server import create_app, RUNTIME, HERE


def examples():
    docs = HERE.parent / "docs"
    token = (RUNTIME / "token").read_text().strip()
    lines = [
        "# GSP data API examples",
        "",
        "All 13 requests below were replayed against the local API with the stored historical snapshot. Results will change as evidence changes. For local use only.",
        "",
        "Run a path with the pinned client from the repository root.",
        "",
        "```sh",
        ".venv/bin/python -m api.query '/api/v1/fights?limit=1'",
        "```",
        "",
    ]
    with TestClient(
        create_app(),
        base_url="https://127.0.0.1:8443",
        headers={"Authorization": "Bearer " + token},
    ) as client:
        spec = client.get("/openapi.json").raise_for_status().json()
        schema = json.dumps(spec, indent=2)
        assert token not in schema and len(spec["paths"]) == 13
        (docs / "openapi.json").write_text(schema + "\n")
        for path, entry in spec["paths"].items():
            uri = path.format(
                fighter_id="d661ce4da776fc20", fight_id="5c3c4bcc6c746ca0", division="Bantamweight"
            )
            params = {p["name"] for p in entry["get"].get("parameters", [])}
            filters = []
            if "search" in params:
                filters.append("search=Yan")
            if "limit" in params:
                filters.append("limit=1")
            if "round" in params:
                filters.append("round=1")
            if uri.endswith("/rankings"):
                filters.append("division=Welterweight")
            if filters:
                uri += "?" + "&".join(filters)
            result = client.get(uri).raise_for_status()
            lines += [
                "## GET " + uri,
                "",
                entry["get"].get("description", ""),
                "",
                "```json",
                json.dumps(result.json(), indent=2, ensure_ascii=False),
                "```",
                "",
            ]
    doc = "\n".join(lines)
    assert token not in doc and '"weights"' not in doc
    (docs / "API-examples.md").write_text(doc)


if __name__ == "__main__":
    examples()
