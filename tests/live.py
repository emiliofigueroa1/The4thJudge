"""Smoke-test all protected GET operations through a verified TLS connection on loopback."""

from pathlib import Path
import sys, subprocess, ssl, time
import httpx


def main():
    server = subprocess.Popen([sys.executable, "-m", "api.server", "--port", "18443"])
    try:
        with httpx.Client(
            base_url="https://127.0.0.1:18443",
            verify=ssl.create_default_context(cafile="runtime/tls.crt"),
            trust_env=False,
        ) as c:
            for _ in range(50):
                if server.poll() is not None:
                    raise RuntimeError("Could not start server")
                try:
                    if c.get("/").status_code == 200:
                        break
                except httpx.ConnectError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("TLS server failed")
            assert c.get("/openapi.json").status_code == 401
            trilogy = c.get("/archive/fights/e262f5e588b149a6/judges").raise_for_status().json()
            assert (
                trilogy["evidence"]["status"] == "sheet_reviewed" and len(trilogy["rounds"]) == 15
            )
            assert [(x["first_total"], x["second_total"]) for x in trilogy["items"]] == [
                (48, 47)
            ] * 3
            c.headers["Authorization"] = "Bearer " + Path("runtime/token").read_text().strip()
            spec = c.get("/openapi.json").raise_for_status().json()
            assert len(spec["paths"]) == 13
            for endpoint, methods in spec["paths"].items():
                assert set(methods) == {"get"}
                uri = endpoint.format(
                    fighter_id="d661ce4da776fc20",
                    fight_id="5c3c4bcc6c746ca0",
                    division="Bantamweight",
                )
                r = c.get(uri)
                assert r.status_code == 200 and len(r.headers["X-Release-ID"]) == 64, (
                    endpoint,
                    r.status_code,
                )
                assert all(
                    x not in r.text
                    for x in ('"weights"', '"breakdown"', '"calibration"', '"parameters"')
                )
                print("GET", endpoint, r.status_code)
            assert c.get("/api/v1/fights/cf5e8f98159c3971").status_code == 404
            for verb in ("POST", "PUT", "PATCH", "DELETE"):
                assert c.request(verb, "/api/v1/fights").status_code == 405
            print("Verified TLS, access control, GET-only methods and decision filtering.")
    finally:
        if server.poll() is None:
            server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    main()
