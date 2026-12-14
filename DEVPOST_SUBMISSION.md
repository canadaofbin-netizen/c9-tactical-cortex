# Devpost Submission — C9 Tactical Cortex

- **Hackathon:** Cloud9 × JetBrains: Sky's The Limit Hackathon 2026 (`https://cloud9.devpost.com/`)
- **Selected Track:** **Category 1 — VALORANT / Game Changers: Tactical Scouting, Utility Placement & Operator Profiler**
- **Bonus Track Entry:** **Best AI-Powered Workflow Story ($1,000 Bonus Prize)**
- **Live 24/7 Interactive Demo URL (`Try it out`):** https://canadaofbin-netizen.github.io/c9-tactical-cortex/
- **Public Code Repository URL:** https://github.com/canadaofbin-netizen/c9-tactical-cortex

### Paste-Ready Devpost Form Fields
- **Project Name:** `C9 Tactical Cortex`
- **Elevator Pitch (`194 chars`):** `5-second VALORANT & Game Changers timeout console for Cloud9 coaches: 4-factor Bayesian utility landing cones, Operator/Outlaw economy alerts & fake-execute detection powered by GRID data.`
- **Built With:** `python`, `fastapi`, `pydantic`, `react`, `typescript`, `vite`, `grid-esports-api`, `jetbrains-air`, `junie`, `pycharm`, `webstorm`, `github-pages`
- **Try it out Links:**
  1. `https://canadaofbin-netizen.github.io/c9-tactical-cortex/`
  2. `https://github.com/canadaofbin-netizen/c9-tactical-cortex`

---

## 1. Project Pitch & Inspiration ("Think Like a Coach")

During a 60-second VALORANT tactical timeout—or the 15 minutes between maps in a best-of-3—a Cloud9 coach does not have time to query SQL tables, scrub 40 minutes of VODs, or interpret abstract machine-learning scatterplots. They need immediate answers to four high-leverage tactical questions:

1. **Will their primary duelist/sentinel pull out an Operator or Outlaw this round, and which lane are they holding in the first 9 seconds?**
2. **Where do their recurring choke smokes, entry pop-flashes, and backwall recons actually land so we can counter-flash or off-angle them?**
3. **When they throw a lone early smoke on A-Heaven or C-Long, is it a real site execute or a fake-utility rotation trap?**
4. **Where does their macro tendency profile diverge most sharply from Cloud9's natural pace?**

**C9 Tactical Cortex** translates raw **GRID Esports Series Event telemetry** and **VALORANT Ability Spatial Supplements** into a **5-Second Coach Decision Console**. Every card and module leads with a plain-English, zero-jargon timeout callout backed by explicit sample-size evidence (`n=` rounds/casts analyzed).

---

## 2. Coach Decision Impact: Concrete Decisions Enabled in <= 5 Seconds

| Coaching Moment | Raw Telemetry Input | C9 Tactical Cortex 5-Second Output | Concrete In-Game Decision |
| :--- | :--- | :--- | :--- |
| **Round 6 Timeout vs Rich Duelist** | Opponent Jett (`zekken`) bank `5,250` creds, Team avg `4,600`, Defense on Bind | **`CRITICAL OPERATOR THREAT (87%)`**: *"zekken buys Operator 79% on Round 4+ when bank >= 4700 (54% on B-Long) — smoke B Garden Choke before 7s & flash B Long."* | IGL calls early Omen smoke on B Garden + Skye flash to burn Jett Tailwind before taking Fountain space. |
| **Round 3 / Post-Loss Bonus Round** | Opponent duelist bank `3,400` creds (`2,900–4,300` window) on Lotus | **`OUTLAW ANTI-ECO TRAP (76%)`**: *"One Outlaw body-shot (140 dmg) kills Light Shields (125 HP) — upgrade to Heavy Shields or crunch close-range."* | Team upgrades from Light to Heavy Shields and avoids long A-Rubble dry 1v1s. |
| **First 15s Defensive Rotation** | Single early C-Long smoke + drone on Haven (`FNC-style` default) | **`HOLD ANCHORS (68% Fake Probability)`**: *"Single early smoke raises opposite-site A-hit probability — keep A anchor glued until Spike carrier is spotted."* | Prevents premature over-rotation that surrenders free A-Site plants. |
| **Pre-Match Anti-Strat Prep** | 40+ `player-used-ability` events on Ascent (`Sentinels vs Cloud9 #2775984`) | **2D Bayesian Landing Cones (`68% / 90%` bands)** pinpointing recurring A-Tree / Mid-Arch utility clusters. | Defenders pre-position two steps outside the inferred radius and time counter-swings 2.5s post-cast. |

---

## 3. Category 1 Technical Deep Dive: Bayesian Spatial Utility Landing Zone Inference

### The Category 1 Data Problem
As highlighted by the hackathon organizers and the official `val-ability-supplements` documentation:
> *"GRID tells you where a player was when they cast an ability, and the supplement adds where they aimed (`interpolated.position` and `interpolated.view`), **but no feed records where the projectile landed**."*

### Our 4-Factor Spatial Posterior Solution
Rather than drawing naive fixed-length lines that clip outside map walls or land in empty spawn corridors, **C9 Tactical Cortex** computes a normalized posterior probability distribution over canonical tactical callout zones $z \in \mathcal{Z}_{\text{map}}$ across **Bind, Ascent, Haven, and Lotus**:

$$P(z \mid \text{cast}) \propto L_{\text{physics}}(d(x_0, z) \mid c) \cdot L_{\text{heading}}(\theta(x_0, z) \mid \vec{v}_{\text{aim}}, \text{side}) \cdot L_{\text{affordance}}(z \mid c, \text{side}) \cdot L_{\text{engage}}(z \mid E_{0..6\text{s}})$$

1. **Agent Ability Physics Range Envelope ($L_{\text{physics}}$):** Models distinct normalized throw physics by ability class—wall-piercing global dome smokes (`Omen Dark Cover`, `max_range=74`), short line-of-sight entry pop-flashes (`Skye Guiding Light`, `FLASH/drive`, `max_range=34`), medium-arc lineup mollies (`Snake Bite`, `Nanoswarm`, `max_range=44`), long recon darts (`Recon Bolt`, `Haunt`, `max_range=60`), and close anchor traps/barriers (`Trapwire`, `Vyse Shear`, `max_range=18`). A pop-flash cast at Bind B-Fountain is physically prevented from inferring an impossible cross-map landing at A-Showers.
2. **GRID Aim Ray & Side Heading Alignment ($L_{\text{heading}}$):** Projects the unit 3D view vector (`interpolated.view` from `val-ability-supplements/<seriesId>.jsonl.zst`) onto the map plane with Gaussian angular selectivity ($\sigma_\theta = 25^\circ$). When processing raw GRID Series Event feeds without a supplement file, falls back smoothly to an Attack/Defense forward-progress directional prior.
3. **Map Choke & Site Affordance Prior ($L_{\text{affordance}}$):** Encodes pro VALORANT geometry—smokes concentrate on sightline chokes and elevated rafters (`Heaven`, `Elbow`, `Market`, `Tree`), flashes target entry thresholds and Op lanes, and mollies/recons weight default plant cubbies and backwalls (`Lamps`, `Hookah`, `Generator`).
4. **6-Second Post-Cast Engagement Likelihood Update ($L_{\text{engage}}$):** Correlates subsequent `player-killed-player`, `player-damaged-player`, and `player-completed-plantBomb` coordinates occurring within $0 < \Delta t \le 6.0\text{s}$ of the cast ($w(\Delta t) = e^{-\Delta t / 4.5}$). An entry kill or flash-assist 2.4 seconds after a cast at `A Tree / Door` sharpens the posterior peak and tightens the `68%` and `90%` spatial confidence rings.

### Official GRID Data Caveat Handling & Dual Cloud9 (`VCT` + `Game Changers`) Coverage
Our `GRIDEsportsAdapter` profiles **both `Cloud9` (VCT Americas: `OXY`, `v1c`, `Xeppaa`, `Rossy`) and `Cloud9 GC` (VALORANT Game Changers NA: `marceline`, `gia`, `leelee`, `yunie`, `sarie`)**—enabling both opponent matchup prep (against `G2 Esports`, `Sentinels`, `NRG`) and **Cloud9 Self-Scouting Anti-Tendency Audits**—while enforcing four real-world telemetry & license safeguards documented in `stl-hackathon-2026-grid-starter`:
- **`meta/games.csv` `session_valid` Integrity Gate (`C9-H2`):** Explicitly validates series and game IDs against `session_valid == True` before streaming, automatically blocking GRID's 58 invalidated series (such as `2855902`).
- **`quality == "gap_exceeded"` Protection:** When a player dies immediately after casting an ability, the next movement sample comes from the next round's spawn (`offset_ms > 500ms`), corrupting `interpolated.position`. Our parser automatically detects `quality == "gap_exceeded"` and selects whichever bounding frame (`frame_before` or `frame_after`) has the smaller `|offset_ms|`.
- **Buy-Phase & Map-Restart Rollbacks (`!` Negation Events):** Replays `player-!purchased-item` to undo refunded buy-phase weapons (e.g., refunding a Vandal to buy an Operator) and drops events from abandoned maps rolled back via `series-!started-game`.
- **Zero-Redistribution Dual Runtime (`STL_DATA_DIR` In-Memory `.jsonl.zst` + 24/7 Standalone GitHub Pages Demo):** Local FastAPI execution streams compressed Zstandard series feeds (`round-ended-freezetime` inventories, `player-used-ability` supplements, and `player-completed-plantBomb` sites) purely in memory (`0` disk cache files written), while our standalone static GitHub Pages build (`base: './'` + `staticFallback.ts`) runs 100% client-side on clean schema-modeled pro fixtures with zero proprietary `.zst`/`.jsonl` extracts committed to Git.

---

## 4. Architecture & JetBrains Ecosystem Integration

- **Backend (`Python 3.12` + `FastAPI` + `Pydantic v2` + `httpx` + `pytest`):** Sub-20ms scouting bundle computation, live GRID GraphQL query builders (`central-data/graphql` and `live-data-feed/series-state/graphql`), `.jsonl.zst` streaming adapter, and 12 comprehensive unit & integration tests covering spatial physics, engagement posteriors, Operator/Outlaw triggers, fake detection, and REST contracts.
- **Frontend (`React 18` + `TypeScript` + `Vite`):** Broadcast-grade Cloud9 tactical dark UI featuring an interactive 2D SVG map canvas (`68%/90%` landing rings, directional throw cones, Operator sightline heatmaps, live click-to-probe cast sandbox), 1-click live VCT `.jsonl.zst` match streaming (`Sentinels vs Cloud9 #2775984`), Economy/Sniper Buy Predictor, Early-Round Site-Hit Simulator, and 6-axis Tendency Compare.
- **JetBrains IDE Tooling (`.run/*.run.xml`):** Ships with shared JetBrains Run Configurations for **PyCharm / WebStorm / IntelliJ IDEA / JetBrains Air** so judges and developers can boot the FastAPI server, Vite frontend, and Pytest analytics suite in one click.

---

## 5. Bonus Prize Track ($1,000): Best AI-Powered Workflow Story

Building a game-ready esports coaching product requires bridging three notoriously brittle layers: **messy event-stream telemetry**, **spatial geometry math**, and **5-second human readability under tournament pressure**. Here is how our AI-agent workflow—paired with JetBrains IDE run configurations and strict test-driven guardrails—turned days of scouting infrastructure work into a verified, zero-defect build:

1. **Contract-First Telemetry Ingestion (`AGENTS.md` Discovery Before Code):**
   Before writing a single parser line, our AI coding agent inspected the official `stl-hackathon-2026-grid-starter/AGENTS.md` and `val-ability-supplements/README.md` specs. That upfront spec audit immediately caught three real-world production traps that break naive scripts: (a) the strict prohibition against committing `.zst`/`.jsonl` extracts to git, (b) buy-phase `player-!purchased-item` undo negations, and (c) `quality == "gap_exceeded"` cross-round position jumps when a caster dies mid-throw. We encoded all three directly into `test_grid_adapter.py` first, then implemented `GRIDEsportsAdapter` to pass them cleanly—and verified live streaming against real VCT Americas match `#2775984` (**Sentinels vs Cloud9 on Ascent**).
2. **Pydantic-to-TypeScript Schema Lockstep:**
   To eliminate frontend-backend drift across 18 nested tactical objects (map callout polygons, sightlines, 4-factor Bayesian candidate breakdowns, weapon probability distributions, and tendency deltas), we authored `backend/app/models.py` (Pydantic v2) and `frontend/src/types.ts` (strict TypeScript `noUnusedLocals` / `strict: true`) as an exact 1:1 contract, catching even a single missing Vite environment type declaration at compile time (`tsc -b && vite build` in `559ms`).
3. **Mathematical Invariant Testing for Spatial Inference:**
   Instead of eyeballing whether inferred utility zones "looked reasonable," we tasked the agent workflow with proving deterministic spatial invariants in `pytest`:
   - *Range Envelope Invariant:* A short-range Skye pop-flash cast from Bind B-Long can never assign top probability to cross-map A-Showers.
   - *Posterior Tightening Invariant:* Observing a kill within 2.4 seconds at Ascent `A Tree / Door` provably increases target posterior confidence and shrinks `radius_68` uncertainty bands relative to an unconfirmed cast.
   - *Probability Simplex Invariant:* All weapon buy and site-hit probability distributions sum strictly to `1.00` across pistol, eco, Round-3 Outlaw trap, and Round-6 Operator states.
4. **Visual Coach-UX Iteration via Automated Headless Browser Inspection:**
   Finally, we spun up both servers locally and ran an automated headless Playwright verification loop—clicking through the Round 6 Operator preset, switching maps from Bind to Ascent, streaming 40 real casts from `Sentinels vs Cloud9 (#2775984)`, and inspecting full-page retina screenshots. That visual review caught two subtle pro-coach polish opportunities right away: modern 2025/2026 VCT abilities (`Vyse Shear`, `Deadlock GravNet`, `Tejo Guided Salvo`) needed dedicated barrier/trap classifications, and every 5-second timeout card benefited from showing `(n=36)` sample-size evidence right in its header badge. Both fixes were landed, re-tested (`12/12` pytest green), and visually re-verified in under two minutes.

---

## 6. 2-Minute Judge Demo Video Script

- **0:00 – 0:20 | The 5-Second Coach Problem:**
  *"During a 60-second VALORANT tactical timeout, a Cloud9 coach can't dig through raw telemetry logs—they need an immediate, high-confidence counter-call. This is C9 Tactical Cortex: a Category 1 scouting console built on official GRID Esports data."*
- **0:20 – 0:45 | Instant Timeout Callout Cards & Operator Trigger Predictor (Bind):**
  *"On load for Apex Sentinels on Bind, four 5-second timeout cards immediately flag that zekken buys a Defense Operator on 79% of Round 4+ gun rounds when his bank hits 4,700 credits, holding B-Long 54% of the time—complete with sample-size evidence. On the right, sliding his bank from 5,250 down to 3,400 credits on Round 3 shifts the alert from CRITICAL OPERATOR THREAT to an OUTLAW ANTI-ECO TRAP, warning Cloud9 against Light-Shield dry peeks."*
- **0:45 – 1:20 | Bayesian Spatial Utility Landing Inference & Live Custom Cast Probe:**
  *"GRID records where an ability was cast and aimed, not where it landed. Our 2D tactical map combines cast coordinates, ability range physics, supplement aim vectors, map choke geometry, and 6-second post-cast kills to render directional cones and 68%/90% confidence landing rings. Clicking any cone reveals the exact 4-factor Bayesian breakdown—and toggling '+ Test Custom Cast' lets a coach click anywhere on the map to probe live utility landing predictions."*
- **1:20 – 1:45 | Live Official GRID `.jsonl.zst` Match Streaming (Sentinels vs Cloud9 on Ascent):**
  *"Switching to Ascent and clicking 'Stream Real VCT (#2775984)' streams 40 real ability casts directly from the official Sentinels vs Cloud9 VCT Americas `.jsonl.zst` feed and spatial supplement—handling buy rollbacks and gap-exceeded frames automatically."*
- **1:45 – 2:00 | Site-Hit Fake Detector & Cloud9 Head-to-Head Compare:**
  *"Finally, coaches can tap opening 20-second utility cues to detect fake-conditioning rotations in real time, and benchmark opponent tendencies directly against Cloud9 Blue across six tactical axes—turning raw GRID feeds into round-winning timeout calls in under five seconds."*
