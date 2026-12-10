# EmbodiedLens UI Handoff Package

Complete design and implementation handoff for the Reachy Mini + Jetson Orin Nano Super observability, telepresence, and benchmarking experience.

## Start here

1. Read `docs/EmbodiedLens_Dashboard_UI_Specification.pdf` for the complete product and dashboard specification.
2. Open `ios-mockups/editable-prototype/index.html` for an editable graph-paper iPhone screen board.
3. Browse `ios-mockups/concept-boards/` for all 13 original visual explorations.
4. Run `web-dashboard/source/` to inspect the working seven-route web dashboard.
5. Use `docs/Dashboard_Structure.json` and `docs/Telemetry_Data_Contract.json` as implementation contracts.

## Package contents

- `docs/` - exhaustive UI specification, data contracts, alert policy, and integration checklist.
- `ios-mockups/` - original generated concept boards plus a self-contained editable HTML prototype.
- `web-dashboard/` - full responsive React/Vinext dashboard source with graph-paper styling and simulated telemetry.
- `reference/` - the original 20-page EmbodiedLens execution blueprint and extracted text.

## Working web routes

- `/` - system overview
- `/reachy` - Reachy pose, motors, I/O, and safety
- `/jetson` - Jetson compute, thermal, power, storage, and services
- `/telemetry` - synchronized time-series explorer
- `/latency` - stage percentiles, SLOs, and optional VLM path
- `/network` - WebRTC quality and glass-to-glass latency
- `/benchmarks` - architecture comparisons, Pareto plot, and normalized radar summary

## Important boundary

All values in the mockups are illustrative until connected to the Jetson telemetry adapter. The source UI labels this state as `Mock data`. Low-level Reachy motor current, torque, voltage, and temperature must only be shown if the actual installed hardware/API exposes them; the UI must not invent them.

