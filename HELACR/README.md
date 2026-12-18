# HELACR: energy and link-aware routing for wireless sensor networks

## You need
- Node.js 20 or newer (https://nodejs.org)
- Python 3.10 or newer (only to re-run the simulation)

## Run the dashboard
Results are already included, so this is enough for a demo.

    cd dashboard
    npm install
    npm run dev

The browser opens automatically. If not, open the link shown in the terminal. Stop with Ctrl+C.
The first `npm install` needs internet, so do it before presentation day.

## Re-run the simulation (optional)
From the HELACR folder:

    cd simulation
    python -m pip install -r requirements.txt
    python helacr_sim.py

Use `python3` on macOS/Linux if `python` is not found. It takes a few minutes at most and
overwrites `dashboard/public/results.json`. Reload the browser afterwards.
Settings (nodes, energy, range, seeds) are in `CFG` at the top of `helacr_sim.py`.

## Folders
    simulation/  helacr_sim.py, requirements.txt
    dashboard/   React app (src/App.jsx), public/results.json

## Limits to state honestly
- Link quality is modelled, not measured. Initial energy is 0.5 J per node.
- Baselines are Direct transmission and a simplified LEACH. HEED and PEGASIS are not implemented.
- The map is a replay of HELACR on one layout, with a snapshot every 50 rounds.
- Delay and throughput are not measured.
