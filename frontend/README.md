# The Fourth Judge · Replay Arcade

This folder contains the Next.js source and local assets. The home screen builds from source. Historical search, scores, rankings and integration tests require a separately generated serving snapshot in the repository's `runtime/` directory. The older Python dashboard databases have a different schema. No databases or credentials are included here.

The [classic folder](classic/) holds the HTML, CSS, scripts and artwork served by FastAPI. See [GSP setup](../GSP.md) to generate the local snapshot.

The [legacy folder](legacy/) links to the existing HTML files used by the Python dashboard. Next.js renders the new pages from React components.

On macOS, after installing dependencies and supplying the snapshot, double-click **Start Replay.command** in the repository root. Open [the home screen](http://127.0.0.1:3000/) if it is already running. The launcher reuses a running instance or starts the local production server. Keep its Terminal window open. Control-C in that window stops the server it started.

## Play a historical fight

1. Open **Fight archive**. Select Decisions, Knockouts, Submissions or Disagreements. Disagreements includes decisions where the official result and model verdict differ, including winner versus draw. Search by event, name, or a pair like `Yan vs O'Malley` in either order. Clear filters when switching categories if you want to see all fights.
2. Pick a bout. **Go** starts the animation. **Skip** jumps to the result. **Replay** repeats it. Original human arcade characters represent the red and blue corners. They share the same designs across the archive. The moves are symbolic. With reduced motion enabled the result appears directly.
3. Open **Fight details** before the replay or **Deep Dive** after the result. Choose a round to compare its model points and raw stats. **Target** and **Position** break down the same significant strikes. **All stats** shows attempts and accuracy for context. Missing counts and undefined percentages appear as dashes. **Judges** opens available scorecards for decisions. Expand a judge for individual rounds. The agreement banner compares winners. Check [the curves](../docs/ENGINE.md) and [SQL audit](../docs/round_curve_audit.sql) for the six scoring categories.
4. **Elo rankings** shows the saved rating history from 2012 through 2026. Select a year and pool or see the boards together. Selecting a name opens that fighter's decisions.

| Example | Expected result in the current archive |
| --- | --- |
| [Yan vs O’Malley](http://127.0.0.1:3000/#fight/5c3c4bcc6c746ca0) | Model gives Yan two rounds. O’Malley won the official split decision. |
| [Gaethje vs Holloway](http://127.0.0.1:3000/#fight/cf5e8f98159c3971) | Holloway by punch in round five at 4:59. |
| [Nurmagomedov vs McGregor](http://127.0.0.1:3000/#fight/3eea92e7f26fb05b) | The source records a rear naked choke. |

## What the screen reads

The existing Java engine produces the scores and Elo history. The Next.js App Router serves a React client and a read-only GET route at `/api/archive`. It uses Node SQLite in read-only mode. It does not run the scoring engine, scrape sites, change the snapshot or require a separate Python server. The database stays outside the public folder.

- `?kind=decision&q=Yan&division=Bantamweight&offset=0` returns up to ten fights and the total. Use `?kind=disagreement` for the subset of decisions where the final results differ. Open `/#disagreements` for that view directly. Other categories are `knockout` and `submission`. These cover 8,799 fights in the checked snapshot. Other methods such as disqualifications are outside the replay categories.
- `?id=5c3c4bcc6c746ca0` returns the corners, result, method, timing and available statistics. The profile records count UFC archive fights up to and including the event date across divisions. On old tournament dates that includes all same-day bouts. The records exclude fights outside this archive. Static portraits are profile images and can come from a different date.
- Decisions read the verdict, model round scores and available judge evidence from `../runtime/serving.sqlite`. The saved verdict chooses the celebrating corner. Scores are shown to two decimals. A model draw leaves both arcade fighters standing. In the checked snapshot, 3,348 of 4,145 decisions have round cards, 721 have totals only and 76 have neither. Some panels are marked for review.
- The 2,930 KO/TKO finishes (including doctor stoppages) and 1,724 submissions use the recorded winner. Round rows come from `../runtime/builds/<release>/data/rounds.sqlite`. A finish description from `../runtime/feeds/all_fights.sqlite` is used only when the event, fight, participants, results, method and clock match. For 18 finishes only the general method is available. The animation groups techniques into families.
- `?year=2012` returns up to 15 fighters per pool, using the last saved Elo through that year. Each fighter needs three rated bouts in that pool. Retired fighters remain eligible. The latest year is limited by the snapshot.
- `?photo=<fighter id>` returns a local portrait when present. Other available photos load directly from UFC.com using the existing media index. Initials fill in when missing or offline. Countries appear only where recorded. The arena and fonts are local.

## Working on the UI

| File | Responsibility |
| --- | --- |
| `app/style.css` | Typography, mobile layout, stage and panels |
| `components/Arcade.jsx` | Navigation, fighter cards, replay states and verdict banner |
| `components/Panels.jsx` | Archive, judge sheets, standings and guide |
| `components/DeepDive.jsx`, `lib/analytics.mjs` | Round filters, comparisons and strike map |
| `lib/fighters.mjs` | Original arcade character rendering |
| `lib/animation.mjs` | Pixel characters, movement, poses and finish families |
| `lib/archive.mjs` | Read-only queries and source checks |
| `app/api/archive/route.js` | HTTP access and response handling |

Use Node 24 and npm in this directory. The included launcher can use the installed local Node runtime. For a fresh dependency install use `npm ci`. The snapshot and its matching round database must already exist in the local parent project. Run `npm test` for the local integration tests. Stop the production instance before using `npm run dev` or rebuilding. After editing, run `npm run build` and `npm start`. The launcher builds if there is no production build yet. A database refresh alone does not require rebuilding the UI.

The server listens on 127.0.0.1 only. There is no login on this local page. Anyone with access to the local machine may be able to read the displayed data. Keep it off public networks and do not expose it through a tunnel.

## Round interactions

Open **Fight details → Interactions** and choose a round. [Methods, limits and worked example](../docs/INTERACTIONS.md) cover the optional analysis fields in the local archive. Older snapshots omit this tab.

## The Apex

Open **The Apex** in the arcade for the [local validation lab and review workflow](../docs/APEX.md). The lab cache is created by the regular offline release build.
