# Read the local archive

The app reads one finished SQL snapshot, `runtime/serving.sqlite`. Only the pipeline can replace that file. The API never opens the collection databases or runs Java, cloud jobs or model code. Nothing in this service uploads data.

## Start and stop

Launch **Start GSP.command** and open [The Fourth Judge](http://127.0.0.1:8442/). This browser view needs no login or certificate. For only the dashboard, run `.venv/bin/python -m api.server --dashboard-only`. For only the HTTPS service, run the following from the repository root.

```sh
.venv/bin/python -m api.server
```

Use **Ctrl+C** to stop. The HTTPS service at `https://127.0.0.1:8443/` uses the certificate and private key in the runtime directory. Use the pinned PowerShell or Python client for scripts. Never paste a key or access token into a chat, URL or tracked file.

The local dashboard is available on both ports. Anyone on this Mac can read its GET views under `/archive/` for the decisions list, rounds, judge totals, statistical cards, rankings, roster, archived photos, divisional form, yearly standings and API reference. [Arcade details](../docs/ARCADE.md) describe the additional local views. Port 8442 serves these and the page assets over loopback HTTP. It never reads the token or TLS key. Only port 8443 serves the full `/api/v1` and `/openapi.json` routes with bearer authentication. No CDN or remote browser scripts are used.

## PowerShell 7 examples

The script needs the native curl executable. It restricts the destination to local HTTPS, reads the certificate from disk and passes the authorization header on standard input. It returns PowerShell objects.

```powershell
$rows = ./api/Get-Judge.ps1 -Path '/api/v1/fights?limit=5'
$rows.items | Format-Table date, first_name, second_name, method
$id = $rows.items[0].fight_id
$card = ./api/Get-Judge.ps1 -Path "/api/v1/fights/$id/statistical-scorecard"
$card.items | Format-Table round_no, side, score
$card.verdict
$official = ./api/Get-Judge.ps1 -Path "/api/v1/fights/$id/scorecards"
$official.items | Format-Table judge, round_no, first, second
$ranking = ./api/Get-Judge.ps1 -Path '/api/v1/rankings?division=Welterweight&limit=10'
$ranking.items | Format-Table rank, name, bouts, rating
$schema = ./api/Get-Judge.ps1 -Path '/openapi.json'
$schema.paths.PSObject.Properties.Name
```

From another shell run `pwsh -File api/Get-Judge.ps1 -Path '/api/v1/fights?limit=3'`. Use URL-encoded values, such as `Light%20Heavyweight`.

## Interface

All data routes below are relative to `/api/v1`. Every one requires a GET request and an `Authorization: Bearer <local token>` header. A page contains `total`, `offset`, `next_offset` and `items`. Submit `next_offset` as `offset` until it is null. Default page size is 25, maximum 100. Results use the current release. Check the `X-Release-ID` header across pages. If it changes, start again with the new release.

| Route | Filters | What it returns |
|---|---|---|
| `/fighters` | search, offset, limit | Alphabetical names, nicknames and IDs |
| `/fighters/{fighter_id}` | — | Recorded profile and measurements |
| `/fighters/{fighter_id}/fights` | offset, limit | Linked career results including finishes, newest first |
| `/fighters/{fighter_id}/statistics` | division | Published performance and bout count, measured seconds, significant strikes per minute and accuracy as a fraction, takedowns, knockdowns and control seconds per 15 minutes |
| `/fights` | search, event_id, fighter_id, division, offset, limit | Decisions only. Search matches event or either name |
| `/fights/{fight_id}` | — | Decision, event, division, referee and both official results |
| `/fights/{fight_id}/rounds` | round | Both sides, elapsed seconds and recorded statistics. Unknown measurements are null |
| `/fights/{fight_id}/judges` | — | Recorded totals, available judge rounds and evidence status. Disputed judge assignments can leave only agreed unnamed totals |
| `/fights/{fight_id}/scorecards` | — | Judge, round, first and second points, and source |
| `/fights/{fight_id}/statistical-scorecard` | — | Independent scores out of 100, round tally and verdict. No parameters or contribution breakdown |
| `/rankings` | division, include_provisional, offset, limit | Ranked fighters. Set include_provisional=true to include unranked records |
| `/fighters/{fighter_id}/elo` | division, offset, limit | Current rating and daily opening and closing ratings by fight. Same-day bouts share the daily change |
| `/divisions/{division}/statistics` | — | Measured sample count, mean and quartiles by metric for complete five-minute fighter-rounds |

Side 1 is `first_id` and side 2 is `second_id`. Statistical `winner_side=0` means even. An unavailable card returns HTTP 200, `status=unavailable` and an empty array. Unrecorded cards are never reconstructed. Direct fight routes reject finishes with HTTP 404. A career can include a finish even when that fight has no judge card. Only linked results can appear in a career. Division defaults to ALL for careers and ratings. Each division has its own rating pool.

## Operational limits

Both services bind 127.0.0.1 only. They reject unexpected hosts and origins and all non-GET requests. Each process allows 240 data requests per rolling minute. Any local user can save the dashboard data. Keep both ports local. Keep the API token, certificate private key and engine source out of public repositories. Rotate credentials by replacing the token securely and restarting the HTTPS process.

| Status | Meaning |
|---|---|
| 401 | Missing or incorrect bearer token |
| 403 | Host, origin or HTTPS policy failed |
| 404 | Unknown ID, missing career or rating, unavailable division, finish requested via decision route |
| 405 | Method other than GET |
| 422 | Invalid bounds or query type |
| 429 | Slow down and retry after a minute |
| 503 | Missing or unreadable serving snapshot |

The connection uses SQLite immutable read-only mode plus query-only mode. A publisher must replace complete database files atomically. Never modify the active file in place or leave uncheckpointed changes in a WAL file. Tests use isolated fixture data and run with `.venv/bin/python -m unittest api.test_api -v`.
