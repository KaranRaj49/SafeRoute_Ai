# Routing & Spatial Intelligence Specification — SafeRoute AI

**Document Status:** Draft v1.0 (Specification Phase)  
**Libraries:** OSRM HTTP API (`/route/v1`), `shapely >= 2.2.0`, `pyproj`, `GeoAlchemy2 >= 0.21.0`

---

## 1. Core Architectural Principle

**OSRM is hazard-blind.** OSRM computes candidate paths solely on static OpenStreetMap road topology.  
SafeRoute AI's **Spatial Risk Engine** overlays active PostgreSQL/PostGIS hazard reports onto every candidate route using deterministic metric geometry calculations, producing transparent scores and rankings.

---

## 2. Geocoding Provider Abstraction

### Interface (`app/services/geocoding/base.py`)
- `geocode(query: str, city_hint: str = "Karachi") -> list[GeocodeCandidate]`
- `reverse_geocode(lat: float, lng: float) -> Optional[str]`

### `HybridKarachiGeocoder` Resolution Flow
1. **Local Karachi Gazetteer Check (`karachi_gazetteer.py`):**
   - Curated JSON/dict of 40+ high-frequency Karachi landmarks, intersections, hospitals, and corridors (e.g., *Jinnah Postgraduate Medical Centre (JPMC)*, *Aga Khan University Hospital*, *Teen Talwar*, *Nursery Flyover*, *FTC Building*, *Nagan Chowrangi*, *Korangi Causeway*, *Saddar Empress Market*, *Clifton Do Talwar*, *I.I. Chundrigar Road*, *Gulshan Chowrangi*, *Sohrab Goth*, *Mauripur Road*).
   - Matches normalized lowercase strings & aliases (`fuzzy/token overlap`). Exact/high-confidence gazetteer matches return `confidence >= 0.90`.
2. **Nominatim Fallback (`nominatim.py`):**
   - Queries `GET {NOMINATIM_BASE_URL}/search?q={query}, Karachi, Pakistan&format=jsonv2&limit=5&bounded=1&viewbox=66.80,25.20,67.45,24.70`.
   - Enforces rate limit (`>= 1.0s` spacing) and custom `User-Agent` header.
3. **Ambiguity Detection:**
   - `0` candidates -> `ambiguous=True` (requires human coordinates/clarification).
   - `>= 2` candidates with top two confidence delta `< 0.15` AND spatial separation `> 500m` -> `ambiguous=True` (surfaces candidate choices to user via HITL `interrupt()`).

---

## 3. OSRM Integration (`OSRMClient`)

### Request Contract
```http
GET {OSRM_BASE_URL}/route/v1/driving/{origin_lng},{origin_lat};{dest_lng},{dest_lat}
    ?alternatives=3&overview=full&geometries=geojson&steps=true
```
- Note coordinate order: OSRM requires **`longitude,latitude`** (whereas Leaflet uses `[latitude, longitude]`). Conversion helpers MUST enforce explicit named fields (`lat`, `lng`) everywhere.
- **Vehicle Profile Handling:**
  - MVP uses OSRM `driving` profile for `passenger_car`, `ambulance`, `heavy_truck` (with `motorcycle` using `driving` as approximation unless a dedicated profile is configured, explicitly noted in caveats).
  - Risk weighting adjusts by `vehicle_profile` (e.g., `flooding` carries higher penalty multiplier for `passenger_car` and `motorcycle` than `heavy_truck`; `ambulance` applies stricter `impassable`/`critical` avoidance penalty).

### Failure & Snap-Distance Handling
- Network timeout (`> OSRM_TIMEOUT_SECONDS`) or `code != "Ok"` raises `ExternalServiceUnavailableError("osrm")` or returns structured `routing_error` to Supervisor -> Verification Agent outputs `insufficient_information`.
- **Waypoint Snap Check:** Inspect OSRM `waypoints[i].distance` (meters from requested coordinate to nearest road). If `distance > 500.0` meters, record a `snap_warning` surfaced by `VerificationAgent` so operators know the origin/destination was snapped far from the requested pin.

---

## 4. Deterministic Spatial Risk Scoring Model

All spatial distance measurements project WGS84 (`EPSG:4326`) geometries into **UTM Zone 42N (`EPSG:32642`)** for Karachi using `pyproj.Transformer` (or PostGIS `GEOGRAPHY(4326)` spheroid meters) so buffers and distances are in exact **meters**.

### Step 1: Candidate Hazard Filtering
Query `hazard_reports` where `lifecycle_status = 'active'` AND `verification_status != 'rejected'`, spatially pre-filtered within `500 meters` of the route's bounding box (using PostGIS `ST_DWithin` in production/Postgres, or bounding-box SQL filter in isolated SQLite unit tests before passing to the identical `SpatialRiskEngine`).

### Step 2: Distance-to-Route Calculation
For each candidate route `LineString` $R$ and hazard `Point` $H$:
$$d_{\text{meters}}(R, H) = \text{route\_utm.distance}(\text{hazard\_utm})$$

A hazard affects route $R$ if $d_{\text{meters}} \le D_{\max}$ where $D_{\max} = 250\text{ m}$ (with tiered impact bands):

| Proximity Band | Distance $d$ | Distance Weight $W_d$ | Meaning |
| :--- | :--- | :--- | :--- |
| **Direct Intersection** | $d \le 50\text{ m}$ | `1.00` | On or immediately adjacent to road carriageway. |
| **Near Corridor** | $50\text{ m} < d \le 150\text{ m}$ | `0.60` | Immediate vicinity / junction spillover risk. |
| **Approach Buffer** | $150\text{ m} < d \le 250\text{ m}$ | `0.25` | Nearby road segment; monitor for detour impact. |
| **Outside Corridor** | $d > 250\text{ m}$ | `0.00` | Ignored for route penalty. |

### Step 3: Per-Hazard Penalty Formula
$$\text{Penalty}(H, R) = B_{\text{severity}} \times W_d \times W_{\text{verify}} \times W_{\text{recency}} \times W_{\text{profile}}$$

Where:
- **Severity Base $B_{\text{severity}}$:** `low = 10`, `medium = 25`, `high = 45`, `critical = 70`
- **Verification Weight $W_{\text{verify}}$:** `verified = 1.00`, `unverified = 0.65`, `needs_clarification = 0.50`
- **Recency Decay $W_{\text{recency}}$** (age $t$ in hours since `reported_at`):
  - $t \le 6\text{h}$: `1.00`
  - $6\text{h} < t \le 24\text{h}$: `0.85`
  - $24\text{h} < t \le 72\text{h}$: `0.60`
  - $t > 72\text{h}$: `0.35`
- **Vehicle Profile Multiplier $W_{\text{profile}}$:**
  - `flooding`: `motorcycle = 1.30`, `passenger_car = 1.20`, `ambulance = 1.25`, `heavy_truck = 0.85`
  - `road_blockage` / `fallen_tree`: `heavy_truck = 1.25`, `ambulance = 1.20`, `passenger_car = 1.10`, `motorcycle = 0.90`
  - All other types: `1.00`

### Step 4: Route Total Risk Score & Classification
$$\text{risk\_score}(R) = \min\left(100.0,\; \sum_{H \in \text{Matched}(R)} \text{Penalty}(H, R)\right)$$
- **Impassable Direct-Hit Floor:** If any matched hazard within `50m` (`Direct Intersection`) has `passability == "impassable"`, enforce `risk_score(R) >= 60.0` regardless of recency decay so active physical road blockages are never ranked low.

| `risk_score` Range | `risk_level` |
| :--- | :--- |
| `0.0` | `low` (`no_reported_hazards_found`) |
| `0.1 – 29.9` | `moderate` (`reported_hazard_detected`) |
| `30.0 – 59.9` | `high` (`reported_hazard_detected`) |
| `60.0 – 100.0` | `critical` (`reported_hazard_detected` or `requires_human_verification`) |

### Step 5: Assessment Status & Ranking Rules
- **Assessment Status Assignment:**
  - If `matched_hazards` is empty -> `no_reported_hazards_found`.
  - If any matched hazard has `severity == "critical"` AND `verification_status == "unverified"` -> `requires_human_verification`.
  - Else if `matched_hazards` is non-empty -> `reported_hazard_detected`.
- **Composite Ranking Key (ascending = better rank):**
  1. Primary sort: `risk_score` rounded to nearest `5.0` bucket (or composite cost: $\text{duration\_seconds} \times (1 + \frac{\text{risk\_score}}{50})$) so minor `5` point unverified bumps don't force massive detours unless risk is substantial, while `high`/`critical` hazards strongly push safer alternatives to Rank 1.
  - Exact deterministic formula:
    $$\text{CompositeCost}(R) = \text{duration\_seconds} \times \left(1 + \frac{\text{risk\_score}}{35.0}\right)$$
    Rank routes by ascending `CompositeCost(R)`, tie-breaking by ascending `risk_score`, then `distance_meters`.

---

## 5. Mandatory Wording Guardrails

- **Never display:** *"Safe Route"*, *"Completely Safe"*, *"100% Safe"*, *"Guaranteed Clear"*.
- **Always display:**
  - *"Reported hazard detected"* (with exact hazard count, type, and distance in meters).
  - *"No reported hazards found in available data"* (with timestamp & note that live traffic/unreported closures are not monitored).
  - *"Route requires human verification"* (when critical unverified hazards intersect).
  - *"Insufficient information"* (when OSRM or geocoding fails).

