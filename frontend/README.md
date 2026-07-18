# BHUVAN-Infinity — AI-Powered Climate Intelligence Digital Twin for India

Frontend-only implementation. Dark, ISRO/mission-control-inspired UI with glassmorphism panels, a rotating 3D globe, live-style dashboards, and 9 fully built pages — all wired to typed mock data so it runs standalone today and can be pointed at a FastAPI backend later.

## Stack
React 19 - TypeScript - Tailwind CSS - Three.js (@react-three/fiber) - Framer Motion - Mapbox GL JS - Recharts - React Router

## Getting started
    npm install
    npm run dev

Open the printed local URL. Production build: `npm run build` (outputs to `dist/`).

## Mapbox (optional)
The Satellite/District map works with zero configuration — without a token it renders a schematic radar-style projection instead of calling Mapbox. To use the real basemap, copy `.env.example` to `.env` and set VITE_MAPBOX_TOKEN=your_mapbox_token.

## Design system
- Palette: deep space void (#060912), ISRO-flame signal orange (#FF6B35), telemetry cyan (#00D9FF), status greens/ambers/reds for severity.
- Type: Space Grotesk (display), Inter (body), JetBrains Mono (data/telemetry).
- Signature motif: HUD viewfinder corner brackets (.hud-corners) on every glass panel, echoing satellite-tracking reticles — the one recurring "instrument" element tying pages together.
- Dark mode is the only mode by design (mission-control aesthetic); a theme toggle stub lives in Settings -> Appearance.

## Structure
    src/
      components/
        layout/     Sidebar, Navbar, NotificationPanel, AppLayout
        ui/         GlassCard, Badge, Button, StatCard, Skeleton, ErrorState
        charts/     AnomalyChart, RiskBarChart (Recharts)
        widgets/    DistrictHeatmap, IndiaMap (Mapbox + fallback)
        three/      IndiaEarth (rotating 3D globe)
      data/         Typed mock datasets for every page
      pages/        Landing, Dashboard, ClimateMonitor, DisasterPrediction,
                    SatelliteExplorer, SimulationLab, AiAssistant, Reports, Settings
      types/        Shared TypeScript interfaces
      lib/          Utilities (cn, severity color maps, formatters)

## Connecting a backend
All data currently comes from src/data/*.ts. Swap those imports for API calls (e.g. fetch('/api/districts')) — the TypeScript interfaces in src/types/index.ts already describe the expected shapes for a FastAPI backend to implement.

## Notes
- No backend/API code is included by design.
- Chat in AI Assistant and job progress in Reports/Simulation Lab are simulated client-side (setTimeout) to demonstrate loading/streaming states.
