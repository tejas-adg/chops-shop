# Data and attribution

The project publishes app source and static art assets, not a copy of the dashboard’s live caches. Separate providers govern their own data and terms. This checkpoint does not grant any third-party rights; no project license has been selected.

| Instrument | Source and interpretation |
| --- | --- |
| Morgan Hill weather | [Open-Meteo Forecast API](https://open-meteo.com/en/docs), sampled near the city center. Current conditions are model-based; later rows are forecasts. |
| Aviation WX | [NOAA Aviation Weather Center](https://aviationweather.gov/data/api/) METAR observations from selected western airports. Observations can be old or incomplete; this dashboard is not a flight-planning or dispatch product. |
| Map | [Caltrans District 4 lane closure reporting](https://cwwp2.dot.ca.gov/documentation/lcs/lcs.htm) and simplified [Caltrans highway postmile geometry](https://gisdata.dot.ca.gov/arcgis/rest/services/CHhighway/SHN_Postmiles/MapServer/0). Closures are not a traffic-speed feed. Check provider terms before reuse of the static geometry or live feed. |
| Globe | [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) public-domain 1:110m land polygons, rasterized once into the bundled lookup. [NOAA solar equations](https://gml.noaa.gov/grad/solcalc/solareqns.PDF) inform UTC lighting. |
| Solar Instrument | [JPL approximate planet positions](https://ssd.jpl.nasa.gov/planets/approx_pos.html), rendered as an educational visualization. For precision ephemerides use a scientific source, not the compressed display. |
| USD Market Board | [Coinbase Exchange](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles) for the three public crypto trackers. The equity allowlist is intentionally empty. The Yahoo Finance adapter activates only if you provide your own symbols; no private equity watchlist is shipped. Provider terms and delays apply; the display is informational, not investment or execution data. |

A feed can be delayed, can fail, or can change format. The interface may continue to show cached values while background refreshes recover. Private notes, appointments, original Workbench logs, private symbols, credentials and provisioning instructions specific to the original device are deliberately excluded.
