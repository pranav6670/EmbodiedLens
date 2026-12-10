# Web Dashboard

This directory contains the complete responsive web dashboard source used for the deployed EmbodiedLens mockup.

## Run locally

```bash
cd source
npm install
npm run dev
```

## Production validation

```bash
npm run lint
npm run build
```

## Design system

- 24 px graph-paper minor grid with a 120 px major grid.
- Handwritten/xkcd-like UI labels; monospace values for changing numbers.
- Dark ink borders, irregular card radii, and offset paper shadows.
- Exact chart geometry: handwritten styling never distorts data.
- Lime = healthy, blue = informational/primary, coral = warning/critical, yellow = power/attention.
- Every state has a text/icon cue; color is never the only signal.

## Current data mode

All pages use deterministic simulated values. Replace the data generators in `components/dashboard-pages.tsx` and `components/subsystem-pages.tsx` with a typed WebSocket store conforming to `../../docs/Telemetry_Data_Contract.json`.

