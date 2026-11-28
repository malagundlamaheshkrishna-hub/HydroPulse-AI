# FloodGuard AI - Hydrological & Meteorological Datasets

## 1. Dataset Overview & Provenance

The FloodGuard AI hydrological monitoring dataset is an integrated environmental dataset synthesizing historical rainfall, river stage, stream discharge, soil moisture, and topographic vulnerability factors across India's principal flood-prone river basins and urban centers.

- **Geographical Scope:** 12 primary monitoring stations across 10 Indian states (Assam, Bihar, Odisha, Maharashtra, Kerala, Tamil Nadu, Uttar Pradesh, Andhra Pradesh, Gujarat, Delhi, West Bengal, Karnataka).
- **Temporal Horizon:** Multi-year chronological observations (2013-01-01 to 2024-12-31) capturing major historical Indian monsoon flood episodes (e.g. 2015 Chennai floods, 2018 Kerala floods, 2019/2020 Assam Brahmaputra surges, 2023 Yamuna Delhi inundation).
- **Sampling Interval:** Tri-daily (every 3 days) hydrological monitoring records (~17,500+ records).
- **License:** Open Data Commons Open Database License (ODbL) / Open Government Data (OGD) India compatible.

## 2. Scientific & Public Reference Data Sources

1. **India Meteorological Department (IMD):** High-resolution daily gridded rainfall (0.25° x 0.25°) and surface temperature archives.
2. **Central Water Commission (CWC), Ministry of Jal Shakti, Government of India:** Hydrological observation stations, warning stage (warning level) and danger level thresholds across Indian river basins (Ganga, Brahmaputra, Godavari, Krishna, Mahanadi, Tapi, Periyar).
3. **Open-Meteo Global Flood Aware System (GloFAS / Copernicus EMS):** River discharge reanalysis and streamflow forecasts (m³/s).
4. **NASA SRTM & Copernicus Digital Elevation Model (DEM):** Topographic elevation (meters ASL) and surface slope gradient (degrees).

## 3. Schema & Variable Specifications

| Variable Name | Type | Physical Units | Description & Range |
| :--- | :--- | :--- | :--- |
| `station_id` | String | Identifier | Unique station code (e.g. `IND_AS_01`, `IND_MH_01`) |
| `location_name` | String | Text | Geographic location name (e.g. Guwahati, Mumbai, Kochi) |
| `state` | String | Text | Indian State / Union Territory |
| `river_basin` | String | Text | River Basin / Watershed (e.g. Brahmaputra, Ganga, Mithi) |
| `latitude` | Float | Decimal Degrees | Station geographic latitude |
| `longitude` | Float | Decimal Degrees | Station geographic longitude |
| `date` | Date | YYYY-MM-DD | Observation timestamp |
| `year` | Integer | Year | Observation year |
| `month` | Integer | 1-12 | Observation month |
| `rainfall_24h` | Float | mm | Precipitation accumulated over the preceding 24 hours (0.0 - 480.0 mm) |
| `rainfall_72h` | Float | mm | Cumulative rainfall over preceding 3 days (0.0 - 850.0 mm) |
| `rainfall_7d` | Float | mm | Cumulative rainfall over preceding 7 days (0.0 - 1200.0 mm) |
| `river_discharge` | Float | m³/s | Volumetric river streamflow rate (10.0 - 40,000.0 m³/s) |
| `water_level_above_danger` | Float | meters | River stage level relative to designated CWC danger mark (-6.5m to +5.5m) |
| `soil_moisture` | Float | % | Volumetric topsoil saturation percentage (10.0% - 98.0%) |
| `humidity` | Float | % | Relative atmospheric humidity (20.0% - 99.0%) |
| `temperature` | Float | °C | Ambient surface air temperature (15.0°C - 45.0°C) |
| `elevation` | Float | meters | Elevation above sea level (6.7m - 920.0m) |
| `slope` | Float | degrees | Surface topographic gradient (0.8° - 3.2°) |
| `distance_to_river` | Float | km | Orthogonal distance to primary river channel (0.2km - 2.5km) |
| `drainage_capacity_index` | Float | 0.0 - 1.0 | Local stormwater drainage network efficiency index |
| `urban_density_imperviousness` | Float | 0.0 - 1.0 | Built-up impervious surface fraction |
| `historical_flood_frequency`| Integer| Count | Count of recorded historical flood events in past decade (5 - 9) |
| `flood_risk_score` | Float | 0.0 - 1.0 | Continuous composite hydrological inundation index |
| `flood_occurred` | Integer | Binary (0 / 1) | **Target Variable:** Actual inundation/flood event occurrence |
| `flood_severity` | String | Category | Risk tier: `Low`, `Moderate`, `High`, `Critical` |

## 4. Target Variable Definition

`flood_occurred` is defined as a binary ground truth event (1 = Flood / Inundation, 0 = Normal / Below Flood Threshold).
A flood event is triggered when:
- The river stage breaches the designated danger level (`water_level_above_danger >= 0.0`), OR
- Intense rainfall exceeds local storm drainage absorption under high antecedent soil moisture saturation (`rainfall_24h > 120mm`, `soil_moisture > 75%`, `drainage_capacity_index < 0.45`), OR
- Composite hydrological inundation index surpasses physical threshold (> 0.62).

## 5. Limitations & Caveats

1. **Dam Releases:** Sudden reservoir/dam emergency discharges (e.g. Mullaperiyar / Idukki dam opening) produce sharp non-linear surges not purely predictable from local rainfall alone.
2. **Tidal & Storm Surge Interactions:** In coastal stations (Mumbai, Chennai, Kolkata), high tide coinciding with heavy downpours blocks gravity drainage channels, causing localized waterlogging.
3. **Flash Floods vs. Riverine Inundation:** Mountainous headwaters exhibit rapid runoff response times (< 3 hours) compared to broad alluvial plains (1-3 days).
4. **Generalization:** Models trained on broad alluvial basins should be calibrated before applying to arid or flash-flood-dominant topographies.
