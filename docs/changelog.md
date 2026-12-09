# Changelog

## 1.0.2 - Room for the Map

- Removed the two inner headings in Earth / Local Traffic. The globe remains square and both illustrations use more of the pane.
- Moved the Caltrans report timestamp above the corridor map and expanded the raster into the old footer space. Roads, geographic coverage, closure selection and timestamp semantics are unchanged.
- Added a dedicated engineering wiki guide for the isolated GTK/Wayland smoke test. No deployment or runtime-data migration is needed.

## 1.0.1 — Opposite inks

- Workbench author colors stay visually distinct even where the old reversed ramp met the original ramp. The original Dot gradient, logical entry identity, wrapping and scroll behavior are retained.
- Market cards reserve the existing quote region and use Cairo text extents to set an optional muted-gold instrument name between the ticker symbol and quote. Long names are shortened with an ellipsis; where no legible name fits, the symbol and quote take priority.
- The portable build does not ship the house watchlist or provider caches. It recognizes bundled crypto and index names and uses optional equity-provider metadata without issuing new requests. The home Pi has a separate local label catalog.
- Removed the two internal Earth / Local Traffic rules; spacing separates the globe and corridor map without changing projection or coverage. Both inner headings use regular font weight.
- Updated the technical wiki and release documentation. Market price collection, chart traces, layout and Solar Instrument data are unchanged.

## 1.0.0 — A Shared Sky

First portable checkpoint. Native GTK 4/Cairo dashboard with shared sky, pixel Chop and Solar Instrument, Workbench and calendar, and optional read-only tmux preview. The original home Pi provisioning and private state are outside this distribution.
