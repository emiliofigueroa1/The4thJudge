# Classic FastAPI arcade

This guide covers the earlier dashboard. For the current website use the [Next.js guide](../frontend/README.md).

Double-click **Start Arcade.command**. If the dashboard is already running on port 8445, this opens it again. Otherwise a local server starts. Close the terminal with Control-C when finished. Use the question mark for help. The original dashboard is available at [/classic](http://127.0.0.1:8445/classic).

## Imaginary bouts

Click the gold button or press Enter. Choose one division and three or five rounds. Select either nameplate to search fighters with recorded appearances in the selected division. The picker excludes the opposite fighter. The UFC record is the current win, loss and draw count across all eligible fights, with no contests listed separately. It can differ from the complete professional MMA record or the record on the event date.

This is a deterministic decision projection for comparing fighters. It uses existing Java performance outputs and makes no new prediction about injury, stoppages or odds. For each fighter and round number it uses the following calculation.

```text
projected round = (sum of previous same-number decision scores in the selected division
                   + career performance in the selected division)
                  / (number of those decision scores + 1)
```

The one extra observation is a design choice for this demonstration. That career performance includes finishes. When the round has no observations, it supplies the entire estimate. Open the explanation below the result for sample sizes. The calculation compares two independent historical profiles. Opponent style, pacing feedback and recency are absent. Results have no established predictive accuracy. The model awards one vote per round by the unrounded values, using the scoring engine’s tie tolerance. Changing corners reverses the display order.

## Decision archive

Search one name, two names separated by “vs”, an event, or a fight ID. Try [Pavlovich vs Volkov](http://127.0.0.1:8445/#history/cd3bb8a2824fbf22). The Scorecard button separates the existing statistical model, recorded judge panels with evidence links, and recorded counts by round. Historical scores stay independent of the simulation.

## Elo

Each year from 2012 uses the last recorded day-end Elo at or before December 31. The latest year stops on the latest ingested date. History before 2012 is included. The dashboard uses the Java history of all eligible results, including finishes. Each pool requires at least three rated fights, excluding no contests. Ratings remain after retirement. Ties sort by fighter ID. Each board stops at 15 or the number eligible. “Overall” uses the independent global pool. These are project ratings. Official UFC rankings use a separate system.

## Local implementation

- Edit the page in `frontend/classic/arcade.html`, styling in `frontend/classic/arcade.css`, interactions in `frontend/classic/arcade.js` and logo or fighter art in `frontend/classic/art.js`. The two arena backgrounds are original illustrations. Pixelify Sans and Press Start 2P are served locally with OFL license files in `api/`.
- `api/arcade.py` adds loopback GET views at `/archive/roster`, `/archive/form/{id}?division=Lightweight`, `/archive/boards?year=2012` and `/archive/portrait/{id}`. The 13 authenticated script routes retain their existing contract.
- `pipeline/arcade_media.py` indexes local UFC event pages in `runtime/arcade/ufc-*.html`. It matches a unique fighter ID by both opponents’ normalized names. Photo and country coverage is partial. These are representative event listings, which may differ by event. Cached PNG portraits load first. Viewing other matched fighters may request an image directly from UFC.com without a referrer. If unavailable, an original pixel avatar remains. There is no invented nationality. Run `../4thJudge/.venv/bin/python3 -B pipeline/arcade_media.py` to rebuild the index from existing local pages. No background collector was installed.
- `./verify.command` checks the yearly boards against a separate chronological pass, compares the latest year with Java, and exercises the paired search and local data routes.
