# GSP data API examples

All 13 requests below were replayed against the local API with the stored historical snapshot. Results will change as evidence changes. For local use only.

Run a path with the pinned client from the repository root.

```sh
.venv/bin/python -m api.query '/api/v1/fights?limit=1'
```

## GET /api/v1/fighters?search=Yan&limit=1

Search recorded names and nicknames. Returns IDs and names in alphabetical order.

```json
{
  "total": 56,
  "offset": 0,
  "next_offset": 1,
  "items": [
    {
      "fighter_id": "0a95c474e61a6c44",
      "name": "Adam Yandiev",
      "nickname": "Boroda"
    }
  ]
}
```

## GET /api/v1/fighters/d661ce4da776fc20

Recorded profile. Height, reach and birth date use source formatting.

```json
{
  "fighter_id": "d661ce4da776fc20",
  "name": "Petr Yan",
  "nickname": "No Mercy",
  "dob": "Feb 11, 1993",
  "height": "5' 7\"",
  "reach": "67\"",
  "stance": "Switch"
}
```

## GET /api/v1/fighters/d661ce4da776fc20/fights?limit=1

All linked results, including finishes, newest first. Both fighter IDs and results included.

```json
{
  "total": 17,
  "offset": 0,
  "next_offset": 1,
  "items": [
    {
      "fight_id": "e262f5e588b149a6",
      "event_id": "cc18abc046b382c9",
      "event": "UFC 333: Volkanovski vs. Evloev",
      "date": "2026-10-24",
      "division": "Bantamweight",
      "method": "Decision - Unanimous",
      "end_round": 5,
      "end_time": "5:00",
      "referee": "Jason Herzog",
      "first_id": "d661ce4da776fc20",
      "first_name": "Petr Yan",
      "first_result": "W",
      "second_id": "c03520b5c88ed6b4",
      "second_name": "Merab Dvalishvili",
      "second_result": "L"
    }
  ]
}
```

## GET /api/v1/fighters/d661ce4da776fc20/statistics

Latest career summary. Accuracy is a fraction. Control is seconds per 15 minutes.

```json
{
  "fighter_id": "d661ce4da776fc20",
  "division": "ALL",
  "bouts": 17,
  "seconds": 18424,
  "performance": 38.4396950184977,
  "significant_landed_per_minute": 5.158488927485888,
  "significant_accuracy": 0.55,
  "takedowns_per_15": 1.5631784628745116,
  "knockdowns_per_15": 0.4884932696482848,
  "control_per_15": 125.15197568389058
}
```

## GET /api/v1/fights?search=Yan&limit=1

Decisions only. Search either name, an event or an exact fight ID. Meeting counts include earlier finishes.

```json
{
  "total": 190,
  "offset": 0,
  "next_offset": 1,
  "items": [
    {
      "fight_id": "85c24307662b6ee2",
      "event_id": "fa2fca260beeb9c0",
      "event": "UFC 335: Oliveira vs. Lopes",
      "date": "2026-12-12",
      "division": "Featherweight",
      "method": "Decision - Split",
      "end_round": 3,
      "end_time": "5:00",
      "referee": "Herb Dean",
      "first_id": "2e45d08b3f2f02c8",
      "first_name": "Malcolm Wellmaker",
      "first_result": "L",
      "second_id": "450bcab0968562c4",
      "second_name": "John Yannis",
      "second_result": "W",
      "meeting": 1,
      "meetings": 1
    }
  ]
}
```

## GET /api/v1/fights/5c3c4bcc6c746ca0

Official decision metadata. first_id and second_id map to sides 1 and 2.

```json
{
  "fight_id": "5c3c4bcc6c746ca0",
  "event_id": "885e7f70dcac0007",
  "event": "UFC 280: Oliveira vs. Makhachev",
  "date": "2022-10-22",
  "division": "Bantamweight",
  "method": "Decision - Split",
  "end_round": 3,
  "end_time": "5:00",
  "referee": "Jason Herzog",
  "first_id": "d661ce4da776fc20",
  "first_name": "Petr Yan",
  "first_result": "L",
  "second_id": "b50a426a33da0012",
  "second_name": "Sean O'Malley",
  "second_result": "W",
  "meeting": 1,
  "meetings": 1
}
```

## GET /api/v1/fights/5c3c4bcc6c746ca0/rounds?round=1

Raw records for both sides, optionally one round. Time in seconds. Unknown values are null.

```json
{
  "fight_id": "5c3c4bcc6c746ca0",
  "fighter_order": [
    "d661ce4da776fc20",
    "b50a426a33da0012"
  ],
  "status": "available",
  "items": [
    {
      "side": 1,
      "fighter_id": "d661ce4da776fc20",
      "round_no": 1,
      "seconds": 300,
      "knockdowns": 0,
      "submission_attempts": 0,
      "reversals": 0,
      "control_seconds": 70,
      "significant_landed": 19,
      "significant_attempted": 31,
      "total_landed": 28,
      "total_attempted": 41,
      "takedowns_landed": 1,
      "takedowns_attempted": 3,
      "head_landed": 5,
      "head_attempted": 15,
      "body_landed": 3,
      "body_attempted": 5,
      "leg_landed": 11,
      "leg_attempted": 11,
      "distance_landed": 17,
      "distance_attempted": 29,
      "clinch_landed": 2,
      "clinch_attempted": 2,
      "ground_landed": 0,
      "ground_attempted": 0
    },
    {
      "side": 2,
      "fighter_id": "b50a426a33da0012",
      "round_no": 1,
      "seconds": 300,
      "knockdowns": 0,
      "submission_attempts": 0,
      "reversals": 0,
      "control_seconds": 2,
      "significant_landed": 23,
      "significant_attempted": 55,
      "total_landed": 23,
      "total_attempted": 55,
      "takedowns_landed": 0,
      "takedowns_attempted": 1,
      "head_landed": 13,
      "head_attempted": 37,
      "body_landed": 3,
      "body_attempted": 9,
      "leg_landed": 7,
      "leg_attempted": 9,
      "distance_landed": 23,
      "distance_attempted": 55,
      "clinch_landed": 0,
      "clinch_attempted": 0,
      "ground_landed": 0,
      "ground_attempted": 0
    }
  ]
}
```

## GET /api/v1/fights/5c3c4bcc6c746ca0/judges

Judge totals and source checks in fighter_order. Rounds are empty for totals-only evidence. Conflicting panels are held for review.

```json
{
  "fight_id": "5c3c4bcc6c746ca0",
  "fighter_order": [
    "d661ce4da776fc20",
    "b50a426a33da0012"
  ],
  "evidence": {
    "issues": [],
    "links": {
      "article": "https://www.ufc.com/news/official-scorecards-ufc-280-oliveira-vs-makhachev"
    },
    "sources": [
      "MMA Decisions",
      "UFC.com",
      "UFCStats"
    ],
    "status": "compared"
  },
  "rounds": [
    {
      "judge": "Ben Cartlidge",
      "round_no": 1,
      "first": 9,
      "second": 10
    },
    {
      "judge": "Ben Cartlidge",
      "round_no": 2,
      "first": 10,
      "second": 9
    },
    {
      "judge": "Ben Cartlidge",
      "round_no": 3,
      "first": 9,
      "second": 10
    },
    {
      "judge": "David Lethaby",
      "round_no": 1,
      "first": 9,
      "second": 10
    },
    {
      "judge": "David Lethaby",
      "round_no": 2,
      "first": 10,
      "second": 9
    },
    {
      "judge": "David Lethaby",
      "round_no": 3,
      "first": 9,
      "second": 10
    },
    {
      "judge": "Vito Paolillo",
      "round_no": 1,
      "first": 10,
      "second": 9
    },
    {
      "judge": "Vito Paolillo",
      "round_no": 2,
      "first": 10,
      "second": 9
    },
    {
      "judge": "Vito Paolillo",
      "round_no": 3,
      "first": 9,
      "second": 10
    }
  ],
  "status": "available",
  "items": [
    {
      "judge": "Ben Cartlidge",
      "first_total": 28,
      "second_total": 29
    },
    {
      "judge": "David Lethaby",
      "first_total": 28,
      "second_total": 29
    },
    {
      "judge": "Vito Paolillo",
      "first_total": 29,
      "second_total": 28
    }
  ]
}
```

## GET /api/v1/fights/5c3c4bcc6c746ca0/scorecards

Per-judge recorded points by round, with source. Missing rounds are never inferred.

```json
{
  "fight_id": "5c3c4bcc6c746ca0",
  "fighter_order": [
    "d661ce4da776fc20",
    "b50a426a33da0012"
  ],
  "status": "available",
  "items": [
    {
      "judge": "Ben Cartlidge",
      "round_no": 1,
      "first": 9,
      "second": 10,
      "source": "mmadecisions"
    },
    {
      "judge": "Ben Cartlidge",
      "round_no": 2,
      "first": 10,
      "second": 9,
      "source": "mmadecisions"
    },
    {
      "judge": "Ben Cartlidge",
      "round_no": 3,
      "first": 9,
      "second": 10,
      "source": "mmadecisions"
    },
    {
      "judge": "David Lethaby",
      "round_no": 1,
      "first": 9,
      "second": 10,
      "source": "mmadecisions"
    },
    {
      "judge": "David Lethaby",
      "round_no": 2,
      "first": 10,
      "second": 9,
      "source": "mmadecisions"
    },
    {
      "judge": "David Lethaby",
      "round_no": 3,
      "first": 9,
      "second": 10,
      "source": "mmadecisions"
    },
    {
      "judge": "Vito Paolillo",
      "round_no": 1,
      "first": 10,
      "second": 9,
      "source": "mmadecisions"
    },
    {
      "judge": "Vito Paolillo",
      "round_no": 2,
      "first": 10,
      "second": 9,
      "source": "mmadecisions"
    },
    {
      "judge": "Vito Paolillo",
      "round_no": 3,
      "first": 9,
      "second": 10,
      "source": "mmadecisions"
    }
  ]
}
```

## GET /api/v1/fights/5c3c4bcc6c746ca0/statistical-scorecard

Independent 0–100 scores per side per round. winner_side 0 means even, 1 first, 2 second.

```json
{
  "fight_id": "5c3c4bcc6c746ca0",
  "fighter_order": [
    "d661ce4da776fc20",
    "b50a426a33da0012"
  ],
  "score_maximum": 100,
  "verdict": {
    "rounds_a": 2,
    "rounds_b": 1,
    "ties": 0,
    "winner_side": 1
  },
  "status": "available",
  "items": [
    {
      "round_no": 1,
      "side": 1,
      "fighter_id": "d661ce4da776fc20",
      "score": 30.010990606892477
    },
    {
      "round_no": 1,
      "side": 2,
      "fighter_id": "b50a426a33da0012",
      "score": 25.299373495656738
    },
    {
      "round_no": 2,
      "side": 1,
      "fighter_id": "d661ce4da776fc20",
      "score": 51.15941242456262
    },
    {
      "round_no": 2,
      "side": 2,
      "fighter_id": "b50a426a33da0012",
      "score": 22.55629251186124
    },
    {
      "round_no": 3,
      "side": 1,
      "fighter_id": "d661ce4da776fc20",
      "score": 33.05811116251614
    },
    {
      "round_no": 3,
      "side": 2,
      "fighter_id": "b50a426a33da0012",
      "score": 40.96636538461538
    }
  ]
}
```

## GET /api/v1/rankings?limit=1&division=Welterweight

Global or divisional ratings. Provisional entries hidden by default.

```json
{
  "total": 313,
  "offset": 0,
  "next_offset": 1,
  "items": [
    {
      "fighter_id": "6506c1d34da9c013",
      "name": "Georges St-Pierre",
      "division": "Welterweight",
      "rank": 1,
      "rating": 1725.7447518709166,
      "bouts": 21,
      "provisional": 0
    }
  ]
}
```

## GET /api/v1/fighters/d661ce4da776fc20/elo?limit=1

Global or divisional rating and history. Each record includes before and after.

```json
{
  "total": 17,
  "offset": 0,
  "next_offset": 1,
  "items": [
    {
      "fight_id": "e262f5e588b149a6",
      "date": "2026-10-24",
      "before": 1634.837638387435,
      "after": 1652.4298868572384
    }
  ],
  "current": {
    "fighter_id": "d661ce4da776fc20",
    "division": "ALL",
    "rank": 17,
    "rating": 1652.4298868572384,
    "bouts": 17,
    "provisional": 0
  }
}
```

## GET /api/v1/divisions/Bantamweight/statistics

Completed five-minute fighter-rounds. Each metric lists count, mean and quartiles.

```json
{
  "round_seconds": 300,
  "items": [
    {
      "division": "Bantamweight",
      "metric": "body_attempted",
      "n": 3266,
      "mean": 5.7366809552969995,
      "p25": 2.0,
      "median": 5.0,
      "p75": 8.0
    },
    {
      "division": "Bantamweight",
      "metric": "body_landed",
      "n": 3266,
      "mean": 3.8548683404776485,
      "p25": 1.0,
      "median": 3.0,
      "p75": 5.0
    },
    {
      "division": "Bantamweight",
      "metric": "clinch_attempted",
      "n": 3266,
      "mean": 2.65523576240049,
      "p25": 0.0,
      "median": 1.0,
      "p75": 3.0
    },
    {
      "division": "Bantamweight",
      "metric": "clinch_landed",
      "n": 3266,
      "mean": 1.85793018983466,
      "p25": 0.0,
      "median": 1.0,
      "p75": 2.0
    },
    {
      "division": "Bantamweight",
      "metric": "control_seconds",
      "n": 3266,
      "mean": 54.20728720146969,
      "p25": 0.0,
      "median": 19.0,
      "p75": 90.0
    },
    {
      "division": "Bantamweight",
      "metric": "distance_attempted",
      "n": 3266,
      "mean": 36.80832823025107,
      "p25": 17.0,
      "median": 33.0,
      "p75": 51.0
    },
    {
      "division": "Bantamweight",
      "metric": "distance_landed",
      "n": 3266,
      "mean": 14.60287813839559,
      "p25": 6.0,
      "median": 13.0,
      "p75": 20.0
    },
    {
      "division": "Bantamweight",
      "metric": "ground_attempted",
      "n": 3266,
      "mean": 2.254439681567667,
      "p25": 0.0,
      "median": 0.0,
      "p75": 2.0
    },
    {
      "division": "Bantamweight",
      "metric": "ground_landed",
      "n": 3266,
      "mean": 1.5551132884262093,
      "p25": 0.0,
      "median": 0.0,
      "p75": 1.0
    },
    {
      "division": "Bantamweight",
      "metric": "head_attempted",
      "n": 3266,
      "mean": 32.0786895284752,
      "p25": 16.0,
      "median": 29.0,
      "p75": 43.0
    },
    {
      "division": "Bantamweight",
      "metric": "head_landed",
      "n": 3266,
      "mean": 11.065523576240048,
      "p25": 4.0,
      "median": 9.0,
      "p75": 15.0
    },
    {
      "division": "Bantamweight",
      "metric": "knockdowns",
      "n": 3266,
      "mean": 0.04592774035517452,
      "p25": 0.0,
      "median": 0.0,
      "p75": 0.0
    },
    {
      "division": "Bantamweight",
      "metric": "leg_attempted",
      "n": 3266,
      "mean": 3.90263319044703,
      "p25": 1.0,
      "median": 3.0,
      "p75": 6.0
    },
    {
      "division": "Bantamweight",
      "metric": "leg_landed",
      "n": 3266,
      "mean": 3.095529699938763,
      "p25": 1.0,
      "median": 2.0,
      "p75": 4.0
    },
    {
      "division": "Bantamweight",
      "metric": "reversals",
      "n": 3266,
      "mean": 0.06889161053276179,
      "p25": 0.0,
      "median": 0.0,
      "p75": 0.0
    },
    {
      "division": "Bantamweight",
      "metric": "significant_attempted",
      "n": 3266,
      "mean": 41.718003674219226,
      "p25": 23.0,
      "median": 39.0,
      "p75": 56.0
    },
    {
      "division": "Bantamweight",
      "metric": "significant_landed",
      "n": 3266,
      "mean": 18.01592161665646,
      "p25": 9.0,
      "median": 16.0,
      "p75": 24.0
    },
    {
      "division": "Bantamweight",
      "metric": "submission_attempts",
      "n": 3266,
      "mean": 0.11390079608083283,
      "p25": 0.0,
      "median": 0.0,
      "p75": 0.0
    },
    {
      "division": "Bantamweight",
      "metric": "takedowns_attempted",
      "n": 3266,
      "mean": 1.4877526025719534,
      "p25": 0.0,
      "median": 1.0,
      "p75": 2.0
    },
    {
      "division": "Bantamweight",
      "metric": "takedowns_landed",
      "n": 3266,
      "mean": 0.515003061849357,
      "p25": 0.0,
      "median": 0.0,
      "p75": 1.0
    },
    {
      "division": "Bantamweight",
      "metric": "total_attempted",
      "n": 3266,
      "mean": 50.19565217391305,
      "p25": 33.0,
      "median": 47.0,
      "p75": 64.0
    },
    {
      "division": "Bantamweight",
      "metric": "total_landed",
      "n": 3266,
      "mean": 25.300367421922843,
      "p25": 15.0,
      "median": 23.0,
      "p75": 33.0
    }
  ]
}
```
