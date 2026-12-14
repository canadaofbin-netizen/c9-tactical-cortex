# C9 Tactical Cortex — VALORANT 5-Second Timeout, Utility Landing Inference & Operator Coach

**Cloud9 × JetBrains: Sky's The Limit Hackathon 2026 — Category 1 (VALORANT / Game Changers: Tactical Scouting, Utility Placement & Operator Profiler)**

- **Live 24/7 Interactive Demo (GitHub Pages):** https://canadaofbin-netizen.github.io/c9-tactical-cortex/
- **Public GitHub Repository:** https://github.com/canadaofbin-netizen/c9-tactical-cortex

C9 Tactical Cortex is a pro-coach tactical scouting and live-timeout decision console built for Cloud9 VALORANT & Game Changers coaching staff. Every screen obeys the **Dec 8 "Think Like a Coach" Rule**: zero raw telemetry clutter, explicit sample-size evidence (`n=` rounds/casts), and an immediate **<= 5-second plain-English coaching callout** connecting **what the opponent runs → exact trigger condition → Cloud9's counter-call**.

---

## Key Capabilities

1. **5-Second Coach Timeout Callout Strip (`CoachCalloutBanner`)**
   - Surfaces four immediate timeout cards per opponent and map (`OPERATOR ALERT`, `UTILITY HABIT`, `EXEC / FAKE TELL`, `ANTI-ECO TRAP`) with urgency grading and sample-size badges (`n=36` rounds / tracked casts).
   - Example output: *"Bind B-Site (B-Long Garden): zekken (Jett) buys Operator on 79% of Round 4+ gun rounds when bank >= 4700 — smoke B Garden Choke early & jump-spot/flash B Long before 9s."*

2. **Category 1 Bayesian Spatial Utility Landing Zone Inference (`utility_inference.py`)**
   - Official GRID VALORANT feeds (`player-used-ability` + `val-ability-supplements`) record where a player stood and aimed when casting, **not where the projectile landed**.
   - C9 Tactical Cortex infers high-probability target zones, directional throw cones, and **68% / 90% spatial confidence bands** across **Bind, Ascent, Haven, and Lotus** using a 4-factor spatial posterior:
     $$P(z \mid \text{cast}) \propto L_{\text{physics}}(d(x_0, z) \mid \text{category}) \cdot L_{\text{heading}}(\theta \mid \text{aim}, \text{side}) \cdot L_{\text{affordance}}(z \mid \text{choke/site}) \cdot L_{\text{engage}}(z \mid E_{0..6\text{s}})$$
   - Includes an interactive **"+ Test Custom Cast" Map Sandbox**: click anywhere on the 2D tactical canvas to query `POST /api/utility/infer` in real time and inspect the 4-factor posterior breakdown.

3. **Dual-Mode GRID Esports Data Adapter (`grid_adapter.py`)**
   - **Official `stl-hackathon-2026-grid-starter` `.jsonl.zst` In-Memory Streamer**: Memory-safe line-by-line Zstandard streaming joining `val/events_<seriesId>_grid.jsonl.zst` with `val-ability-supplements/<seriesId>.jsonl.zst` on `grid_event_id == events[].id` across **Cloud9 (VCT Americas)**, **Cloud9 GC (Game Changers NA)**, **G2 Esports**, **Sentinels**, and **NRG**.
     - **`session_valid` Integrity Gate (`C9-H2`)**: Validates every series and game session against `meta/games.csv` (`session_valid == True`), automatically rejecting GRID's 58 invalidated series (such as `2855902`).
     - Handles `val-ability-supplements` `quality == "gap_exceeded"` by selecting the closer `frame_before`/`frame_after` sample instead of corrupted cross-round interpolation.
     - Handles GRID negation rollbacks (`player-!purchased-item` buy-phase undos and `series-!started-game` abandoned-map restarts), extracts real `round-ended-freezetime` economy/inventory rounds in-memory (`0` disk cache files written), and projects dynamic `seriesState.games[].map.bounds`.
   - **Live GRID GraphQL Client**: Pre-wired for `https://api-op.grid.gg/central-data/graphql` and `https://api-op.grid.gg/live-data-feed/series-state/graphql` via `GRID_API_KEY` (`x-api-key` header).
   - **24/7 Standalone GitHub Pages Static Mode (`C9-H1` & `C9-H3`)**: Built with relative asset paths (`base: './'`) and a full client-side TypeScript tactical engine (`staticFallback.ts`) powered strictly by clean schema-modeled pro fixtures (`0` proprietary `.zst`/`.jsonl` or derived GRID extracts redistributed in Git or the frontend bundle), so judges visiting the GitHub Pages URL without a Python backend get 100% interactive maps, sliders, cue simulators, custom cast probes, and Cloud9 / Cloud9 GC comparisons.

4. **Round Economy & Operator / Outlaw Buy Predictor (`operator_economy.py`)**
   - Interactive timeout simulator enforcing exact VALORANT shop credit rules (**Pistol R1 & Half-Time R13 = `800`**, **Outlaw = `2,400`**, **Vandal/Phantom = `2,900`**, **Operator = `4,700`**, strict `1.00` probability simplex) and agent-specific escape callouts (`Jett Tailwind dash`, `Yoru Gatecrash TP`, `Neon High Gear slide`), flagging both **4,700+ cred Operator locks** and **2,400–4,300 cred Round-3 Outlaw anti-eco traps** (which 1-shot 125 HP Light Shields).

5. **Early-Round Site-Hit & Fake Conditioning Predictor (`site_hit_predictor.py`) + Opponent Tendency Compare (`coach_brief.py`)**
   - Updates `P(Site A / B / C)` and **Fake Conditioning Alert %** live as opening 0–20s utility cues are checked off, and benchmarks opponent tendencies head-to-head against **Cloud9 Blue (`C9`)** across 6 tactical axes.

---

## Repository Structure

```text
03_cloud9_jetbrains/
├── .gitignore                        # Enforces zero redistribution of GRID .zst/.jsonl data
├── .run/                             # 1-Click JetBrains IDE (PyCharm / WebStorm / IntelliJ) Run Configs
│   ├── Backend_FastAPI.run.xml
│   ├── Pytest_Analytics_Suite.run.xml
│   └── Frontend_Vite_Dashboard.run.xml
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py                   # FastAPI REST endpoints (/api/dashboard, /api/utility/infer, ...)
│   │   ├── models.py                 # Pydantic v2 domain & GRID telemetry schemas
│   │   ├── grid_adapter.py           # Live GraphQL + .jsonl.zst streamer + rollback state machine
│   │   ├── map_geometry.py           # Canonical 2D topology & sightlines (Bind, Ascent, Haven, Lotus)
│   │   ├── utility_inference.py      # 4-factor Bayesian spatial landing zone inference engine
│   │   ├── operator_economy.py       # Operator/Outlaw bank trigger profiler & buy simulator
│   │   ├── site_hit_predictor.py     # Opening utility cue -> site-hit & fake-rate predictor
│   │   ├── coach_brief.py            # 5-second timeout card generator & 6-axis tendency comparison
│   │   └── data/vct_grid_dataset.py  # Zero-downtime VCT multi-map baseline telemetry
│   └── tests/                        # 12 pytest unit & FastAPI integration tests (100% passing)
├── frontend/                         # React 18 + TypeScript + Vite tactical scouting dashboard
│   ├── src/components/
│   │   ├── CoachCalloutBanner.tsx
│   │   ├── TacticalMapCanvas.tsx
│   │   ├── EconomyOpPredictor.tsx
│   │   ├── SiteHitSimulator.tsx
│   │   └── TendencyCompare.tsx
│   └── vite.config.ts
├── README.md
└── DEVPOST_SUBMISSION.md
```

---

## Strict GRID Data License Compliance

Per the official `stl-hackathon-2026-grid-starter` license:
- **Zero proprietary GRID `.zst`, `.jsonl`, or `meta/*.csv` files are committed or redistributed in this project repository.**
- Set `STL_DATA_DIR` to point to a local sibling clone of `https://github.com/cloud9esports/stl-hackathon-2026-grid-starter` (auto-detected if placed at `../stl-hackathon-2026-grid-starter` or `./stl-hackathon-2026-grid-starter`).
- Verification check:
  ```bash
  git ls-files | grep -Ei '\.(zst|jsonl|parquet|sqlite|duckdb)$|stl-hackathon-2026-grid-starter'
  # Outputs nothing (0 proprietary data files tracked)
  ```

---

## Quickstart

### Option A: JetBrains IDEs (PyCharm / WebStorm / IntelliJ IDEA / JetBrains Air)
Open the project root in your JetBrains IDE — three preconfigured Run Configurations automatically appear in the top run toolbar:
1. **`Backend: FastAPI Scouting Engine (18301)`**
2. **`Frontend: Vite Tactical Dashboard (18302)`**
3. **`Tests: Pytest Category 1 Analytics Suite`**

### Option B: Command Line

**1. Backend API & Automated Pytest Suite**
```bash
cd backend
pip install -r requirements.txt

# Run full Category 1 analytics & GRID parser test suite
PYTHONPATH=. pytest -v

# Start FastAPI server on port 18301 (optional: export GRID_API_KEY=... or STL_DATA_DIR=...)
PYTHONPATH=. uvicorn app.main:app --host 127.0.0.1 --port 18301
```

**2. React + TypeScript Tactical Dashboard**
```bash
cd frontend
npm install
npm run build        # Verify zero TypeScript / Vite bundle errors
npm run dev          # Opens http://127.0.0.1:18302 (proxies /api -> 127.0.0.1:18301)
```
