"""
FloodGuard AI - Open-Meteo Weather & Hydrological Service
Integrates Open-Meteo Forecast API, Historical API, Flood API (GloFAS),
and Geocoding API with caching, timeouts, retry logic, and realistic fallback.
"""

import time
import requests
from typing import Dict, Any, List, Optional
from datetime import datetime

# In-memory cache: key -> {"timestamp": float, "data": dict}
CACHE_STORE: Dict[str, Dict[str, Any]] = {}
CACHE_TTL_SECONDS = 900  # 15 minutes

# Default predefined monitoring locations across India
PREDEFINED_LOCATIONS = [
    {"id": "IND_AS_01", "name": "Guwahati", "state": "Assam", "basin": "Brahmaputra Basin", "latitude": 26.1445, "longitude": 91.7362, "elevation": 54.0, "risk_baseline": "High"},
    {"id": "IND_BR_01", "name": "Patna", "state": "Bihar", "basin": "Ganga Basin", "latitude": 25.5941, "longitude": 85.1376, "elevation": 53.0, "risk_baseline": "High"},
    {"id": "IND_OD_01", "name": "Cuttack", "state": "Odisha", "basin": "Mahanadi Basin", "latitude": 20.4625, "longitude": 85.8830, "elevation": 36.0, "risk_baseline": "Moderate"},
    {"id": "IND_MH_01", "name": "Mumbai", "state": "Maharashtra", "basin": "Mithi River & Coastal Lowland", "latitude": 19.0760, "longitude": 72.8777, "elevation": 14.0, "risk_baseline": "High"},
    {"id": "IND_KL_01", "name": "Kochi - Aluva", "state": "Kerala", "basin": "Periyar Basin", "latitude": 10.1076, "longitude": 76.3516, "elevation": 8.0, "risk_baseline": "Critical"},
    {"id": "IND_TN_01", "name": "Chennai", "state": "Tamil Nadu", "basin": "Adyar / Cooum Basins", "latitude": 13.0827, "longitude": 80.2707, "elevation": 6.7, "risk_baseline": "Moderate"},
    {"id": "IND_UP_01", "name": "Prayagraj", "state": "Uttar Pradesh", "basin": "Ganga-Yamuna Confluence", "latitude": 25.4358, "longitude": 81.8463, "elevation": 98.0, "risk_baseline": "Moderate"},
    {"id": "IND_AP_01", "name": "Vijayawada", "state": "Andhra Pradesh", "basin": "Krishna Basin", "latitude": 16.5062, "longitude": 80.6480, "elevation": 11.0, "risk_baseline": "Low"},
    {"id": "IND_GJ_01", "name": "Surat", "state": "Gujarat", "basin": "Tapi Basin", "latitude": 21.1702, "longitude": 72.8311, "elevation": 13.0, "risk_baseline": "Moderate"},
    {"id": "IND_DL_01", "name": "New Delhi", "state": "Delhi", "basin": "Yamuna River Floodplain", "latitude": 28.6139, "longitude": 77.2090, "elevation": 216.0, "risk_baseline": "Moderate"},
    {"id": "IND_WB_01", "name": "Kolkata", "state": "West Bengal", "basin": "Hooghly / Ganga Delta", "latitude": 22.5726, "longitude": 88.3639, "elevation": 9.0, "risk_baseline": "Moderate"},
    {"id": "IND_KA_01", "name": "Bengaluru", "state": "Karnataka", "basin": "Vrishabhavathi Basin", "latitude": 12.9716, "longitude": 77.5946, "elevation": 920.0, "risk_baseline": "Low"}
]

class WeatherService:
    def __init__(self, timeout: int = 8):
        self.timeout = timeout

    def _get_cache(self, key: str) -> Optional[Dict[str, Any]]:
        cached = CACHE_STORE.get(key)
        if cached and (time.time() - cached["timestamp"]) < CACHE_TTL_SECONDS:
            return cached["data"]
        return None

    def _set_cache(self, key: str, data: Any):
        now = time.time()
        # Prune expired entries if cache grows to keep cloud memory footprint small
        if len(CACHE_STORE) >= 400:
            expired = [k for k, v in CACHE_STORE.items() if (now - v["timestamp"]) >= CACHE_TTL_SECONDS]
            for k in expired:
                CACHE_STORE.pop(k, None)
            if len(CACHE_STORE) >= 500:
                oldest_key = min(CACHE_STORE, key=lambda k: CACHE_STORE[k]["timestamp"])
                CACHE_STORE.pop(oldest_key, None)
        CACHE_STORE[key] = {"timestamp": now, "data": data}

    def get_locations(self) -> List[Dict[str, Any]]:
        return PREDEFINED_LOCATIONS

    def search_locations(self, query: str) -> List[Dict[str, Any]]:
        """
        Searches locations using Open-Meteo Geocoding API with local fallback.
        """
        cache_key = f"geo_{query.lower().strip()}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        # First check predefined locations
        local_matches = [
            loc for loc in PREDEFINED_LOCATIONS
            if query.lower() in loc["name"].lower() or query.lower() in loc["state"].lower()
        ]

        try:
            url = f"https://geocoding-api.open-meteo.com/v1/search?name={query}&count=5&language=en&format=json"
            res = requests.get(url, timeout=self.timeout)
            if res.status_code == 200:
                results = res.json().get("results", [])
                api_matches = [
                    {
                        "id": f"GEO_{r.get('id', idx)}",
                        "name": r.get("name"),
                        "state": r.get("admin1", r.get("country", "")),
                        "country": r.get("country", "India"),
                        "latitude": r.get("latitude"),
                        "longitude": r.get("longitude"),
                        "elevation": r.get("elevation", 50.0),
                        "basin": "Regional Catchment",
                        "risk_baseline": "Unknown"
                    }
                    for idx, r in enumerate(results)
                ]
                combined = local_matches + [m for m in api_matches if not any(l["name"].lower() == m["name"].lower() for l in local_matches)]
                self._set_cache(cache_key, combined)
                return combined
        except Exception as e:
            print(f"[!] Geocoding API warning: {e}")

        return local_matches

    def get_current_weather(self, latitude: float, longitude: float) -> Dict[str, Any]:
        """
        Retrieves real-time atmospheric variables from Open-Meteo.
        """
        cache_key = f"cur_{latitude:.3f}_{longitude:.3f}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        try:
            url = (
                f"https://api.open-meteo.com/v1/forecast?"
                f"latitude={latitude}&longitude={longitude}&"
                f"current=temperature_2m,relative_humidity_2m,precipitation,rain,weather_code,wind_speed_10m,surface_pressure&"
                f"hourly=temperature_2m,relative_humidity_2m,precipitation,rain,soil_moisture_0_to_7cm&"
                f"daily=temperature_2m_max,temperature_2m_min,precipitation_sum,rain_sum&"
                f"timezone=auto&past_days=7&forecast_days=7"
            )
            res = requests.get(url, timeout=self.timeout)
            if res.status_code == 200:
                data = res.json()
                current = data.get("current", {})
                daily = data.get("daily", {})
                hourly = data.get("hourly", {})

                # Locate current local hour & today index
                hourly_times = hourly.get("time") or []
                daily_times = daily.get("time") or []
                cur_time_str = str(current.get("time") or "")
                cur_hour_prefix = cur_time_str[:13]
                cur_date_prefix = cur_time_str[:10]

                now_idx = next(
                    (i for i, t in enumerate(hourly_times) if cur_hour_prefix and t.startswith(cur_hour_prefix)),
                    max(0, len(hourly_times) - 168)
                )
                today_idx = next(
                    (i for i, d in enumerate(daily_times) if cur_date_prefix and d >= cur_date_prefix),
                    max(0, len(daily_times) - 7)
                )

                # Observed past 24h / 72h / 7d precipitation ending at current hour
                rain_hourly = hourly.get("rain") or hourly.get("precipitation") or []
                daily_precip = daily.get("precipitation_sum") or [0.0]
                today_rain = float(daily_precip[today_idx]) if today_idx < len(daily_precip) and daily_precip[today_idx] is not None else 0.0

                def _sum_window(hours: int, fallback: float) -> float:
                    if not rain_hourly:
                        return fallback
                    start = max(0, now_idx - hours + 1)
                    return sum(float(v or 0.0) for v in rain_hourly[start:now_idx + 1])

                rain_24h = _sum_window(24, today_rain)
                rain_72h = _sum_window(72, rain_24h * 2.2)
                rain_7d = _sum_window(168, rain_72h * 1.4)

                sm_series = hourly.get("soil_moisture_0_to_7cm") or []
                sm_raw = sm_series[now_idx] if now_idx < len(sm_series) else None
                soil_moisture_pct = (
                    round(min(100.0, max(5.0, float(sm_raw) / 0.45 * 100.0)), 1)
                    if sm_raw is not None else None
                )

                result = {
                    "source": "Open-Meteo Forecast API",
                    "status": "live",
                    "retrieved_at": datetime.now().isoformat(),
                    "latitude": latitude,
                    "longitude": longitude,
                    "temperature": current.get("temperature_2m"),
                    "humidity": current.get("relative_humidity_2m"),
                    "current_precipitation": current.get("precipitation", 0.0),
                    "wind_speed": current.get("wind_speed_10m"),
                    "surface_pressure": current.get("surface_pressure"),
                    "weather_code": current.get("weather_code", 0),
                    "estimated_rainfall_24h": round(float(rain_24h), 1),
                    "estimated_rainfall_72h": round(float(rain_72h), 1),
                    "estimated_rainfall_7d": round(float(rain_7d), 1),
                    "soil_moisture": soil_moisture_pct,
                    "daily_forecast": [
                        {
                            "date": daily_times[i],
                            "temp_max": daily["temperature_2m_max"][i],
                            "temp_min": daily["temperature_2m_min"][i],
                            "precipitation_sum": daily["precipitation_sum"][i]
                        }
                        for i in range(today_idx, min(today_idx + 7, len(daily_times)))
                    ],
                    "hourly_forecast": [
                        {
                            "time": hourly_times[i],
                            "temperature": hourly["temperature_2m"][i],
                            "precipitation": hourly["precipitation"][i],
                            "humidity": hourly["relative_humidity_2m"][i]
                        }
                        for i in range(now_idx, min(now_idx + 24, len(hourly_times)))
                    ],
                    "units": {
                        "temperature": "°C",
                        "humidity": "%",
                        "precipitation": "mm",
                        "wind_speed": "km/h",
                        "surface_pressure": "hPa"
                    }
                }
                self._set_cache(cache_key, result)
                return result
        except Exception as e:
            print(f"[!] Weather API error ({e}). Trying MET Norway fallback.")

        # Secondary real weather API fallback (avoids shared cloud IP 429s from Open-Meteo)
        metno = self._fetch_metno_weather(latitude, longitude)
        if metno:
            self._set_cache(cache_key, metno)
            return metno

        return self._generate_fallback_weather(latitude, longitude)

    def _fetch_metno_weather(self, latitude: float, longitude: float) -> Optional[Dict[str, Any]]:
        """
        Secondary live weather fallback using MET Norway Locationforecast API (free, no key).
        """
        try:
            url = f"https://api.met.no/weatherapi/locationforecast/2.0/compact?lat={latitude:.4f}&lon={longitude:.4f}"
            headers = {"User-Agent": "HydroPulseAI/1.0 (https://github.com/malagundlamaheshkrishna-hub/HydroPulse-AI)"}
            res = requests.get(url, headers=headers, timeout=self.timeout)
            if res.status_code != 200:
                return None

            ts = res.json().get("properties", {}).get("timeseries", [])
            if not ts:
                return None

            first = ts[0].get("data", {})
            inst = first.get("instant", {}).get("details", {})
            next1h = first.get("next_1_hours", {}).get("details", {})
            wind_kmh = round(float(inst.get("wind_speed", 0.0)) * 3.6, 1)

            rain_24h = 0.0
            rain_72h = 0.0
            hourly_list = []
            daily_buckets: Dict[str, Dict[str, Any]] = {}

            for idx, entry in enumerate(ts):
                d = entry.get("data", {})
                det = d.get("instant", {}).get("details", {})
                temp = det.get("air_temperature")
                hum = det.get("relative_humidity")
                precip = (
                    d.get("next_1_hours", {}).get("details", {}).get("precipitation_amount")
                    if "next_1_hours" in d
                    else d.get("next_6_hours", {}).get("details", {}).get("precipitation_amount", 0.0)
                ) or 0.0

                if idx < 24:
                    rain_24h += float(precip)
                if idx < 72:
                    rain_72h += float(precip)

                t_str = entry.get("time", "")
                if len(hourly_list) < 24 and temp is not None:
                    hourly_list.append({
                        "time": t_str,
                        "temperature": temp,
                        "precipitation": round(float(precip), 1),
                        "humidity": hum,
                    })

                date_key = t_str[:10]
                if date_key and temp is not None:
                    b = daily_buckets.setdefault(date_key, {"temps": [], "precip": 0.0})
                    b["temps"].append(float(temp))
                    b["precip"] += float(precip)

            daily_forecast = [
                {
                    "date": k,
                    "temp_max": round(max(v["temps"]), 1),
                    "temp_min": round(min(v["temps"]), 1),
                    "precipitation_sum": round(v["precip"], 1),
                }
                for k, v in list(daily_buckets.items())[:7]
            ]

            return {
                "source": "MET Norway Weather API",
                "status": "live",
                "retrieved_at": datetime.now().isoformat(),
                "latitude": latitude,
                "longitude": longitude,
                "temperature": inst.get("air_temperature"),
                "humidity": inst.get("relative_humidity"),
                "current_precipitation": round(float(next1h.get("precipitation_amount", 0.0)), 1),
                "wind_speed": wind_kmh,
                "surface_pressure": inst.get("air_pressure_at_sea_level"),
                "weather_code": 1,
                "estimated_rainfall_24h": round(rain_24h, 1),
                "estimated_rainfall_72h": round(rain_72h, 1),
                "daily_forecast": daily_forecast,
                "hourly_forecast": hourly_list,
                "units": {
                    "temperature": "°C",
                    "humidity": "%",
                    "precipitation": "mm",
                    "wind_speed": "km/h",
                    "surface_pressure": "hPa",
                },
            }
        except Exception as e:
            print(f"[!] MET Norway fallback warning: {e}")
            return None

    def get_river_discharge(self, latitude: float, longitude: float) -> Dict[str, Any]:
        """
        Retrieves river streamflow discharge from Open-Meteo Flood API (GloFAS model).
        """
        cache_key = f"flood_{latitude:.3f}_{longitude:.3f}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        try:
            url = (
                f"https://flood-api.open-meteo.com/v1/flood?"
                f"latitude={latitude}&longitude={longitude}&"
                f"daily=river_discharge,river_discharge_mean,river_discharge_max&"
                f"forecast_days=7"
            )
            res = requests.get(url, timeout=self.timeout)
            if res.status_code == 200:
                data = res.json()
                daily = data.get("daily", {})
                discharge_vals = daily.get("river_discharge", [])
                
                # Filter out None values
                valid_discharge = [d for d in discharge_vals if d is not None]
                current_discharge = valid_discharge[0] if valid_discharge else 0.0

                result = {
                    "source": "Open-Meteo GloFAS Flood API",
                    "status": "live",
                    "retrieved_at": datetime.now().isoformat(),
                    "latitude": latitude,
                    "longitude": longitude,
                    "current_discharge_m3s": round(float(current_discharge), 1),
                    "daily_discharge_forecast": [
                        {
                            "date": daily["time"][i],
                            "discharge": daily["river_discharge"][i] if i < len(discharge_vals) else None
                        }
                        for i in range(min(7, len(daily.get("time", []))))
                    ],
                    "units": "m³/s"
                }
                self._set_cache(cache_key, result)
                return result
        except Exception as e:
            print(f"[!] Flood API error ({e}). Returning demo discharge.")

        return {
            "source": "GloFAS Hydrological Model (Baseline Fallback)",
            "status": "demo_fallback",
            "retrieved_at": datetime.now().isoformat(),
            "latitude": latitude,
            "longitude": longitude,
            "current_discharge_m3s": 1820.0,
            "daily_discharge_forecast": [
                {"date": datetime.now().strftime("%Y-%m-%d"), "discharge": 1820.0}
            ],
            "units": "m³/s"
        }

    def reverse_geocode(self, latitude: float, longitude: float) -> Dict[str, Any]:
        """
        Reverse geocodes geographic coordinates to retrieve precise address,
        district, state, and country details using OpenStreetMap Nominatim.
        """
        cache_key = f"rev_{latitude:.4f}_{longitude:.4f}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        try:
            url = f"https://nominatim.openstreetmap.org/reverse?format=json&lat={latitude}&lon={longitude}&zoom=14&addressdetails=1"
            headers = {"User-Agent": "HydroPulseAI/1.0 (Emergency Hydrological Monitoring)"}
            res = requests.get(url, headers=headers, timeout=self.timeout)
            if res.status_code == 200:
                data = res.json()
                addr = data.get("address", {})
                
                city = (
                    addr.get("city") or 
                    addr.get("town") or 
                    addr.get("village") or 
                    addr.get("suburb") or 
                    addr.get("municipality") or 
                    "Local Area"
                )
                district = addr.get("district") or addr.get("county") or addr.get("state_district") or ""
                state = addr.get("state") or addr.get("region") or ""
                country = addr.get("country") or "India"
                postcode = addr.get("postcode")
                full_address = data.get("display_name") or f"{city}, {state}, {country}"

                result = {
                    "full_address": full_address,
                    "city": city,
                    "district": district,
                    "state": state,
                    "country": country,
                    "postcode": postcode,
                    "source": "OpenStreetMap Nominatim Reverse Geocoding"
                }
                self._set_cache(cache_key, result)
                return result
        except Exception as e:
            print(f"[!] Reverse geocode warning: {e}")

        # Fallback if external API is unreachable
        return {
            "full_address": f"Coordinates ({latitude:.4f}°, {longitude:.4f}°)",
            "city": "Current Location",
            "district": "Local Catchment",
            "state": "Regional Basin",
            "country": "India",
            "postcode": None,
            "source": "Coordinate Fallback"
        }

    def get_elevation(self, latitude: float, longitude: float) -> float:
        """
        Retrieves elevation ASL (above sea level) in meters from Open-Meteo elevation API.
        """
        cache_key = f"elev_{latitude:.3f}_{longitude:.3f}"
        cached = self._get_cache(cache_key)
        if cached and "elevation" in cached:
            return float(cached["elevation"])

        try:
            url = f"https://api.open-meteo.com/v1/elevation?latitude={latitude}&longitude={longitude}"
            res = requests.get(url, timeout=self.timeout)
            if res.status_code == 200:
                data = res.json()
                elev_list = data.get("elevation", [])
                if elev_list and elev_list[0] is not None:
                    elev = float(elev_list[0])
                    self._set_cache(cache_key, {"elevation": elev})
                    return elev
        except Exception as e:
            print(f"[!] Elevation API warning: {e}")

        return 35.0  # Regional average fallback

    def _generate_fallback_weather(self, latitude: float, longitude: float) -> Dict[str, Any]:
        """
        Reliable demo fallback when external network is temporarily throttled or offline.
        """
        return {
            "source": "HydroPulse Environmental Simulation (Demo Mode)",
            "status": "demo_fallback",
            "retrieved_at": datetime.now().isoformat(),
            "latitude": latitude,
            "longitude": longitude,
            "temperature": 27.4,
            "humidity": 68.0,
            "current_precipitation": 0.0,
            "wind_speed": 12.5,
            "surface_pressure": 1012.0,
            "weather_code": 1,
            "estimated_rainfall_24h": 14.5,
            "estimated_rainfall_72h": 32.0,
            "daily_forecast": [
                {"date": datetime.now().strftime("%Y-%m-%d"), "temp_max": 31.0, "temp_min": 24.0, "precipitation_sum": 12.0}
            ],
            "hourly_forecast": [
                {"time": datetime.now().strftime("%Y-%m-%dT%H:00"), "temperature": 27.4, "precipitation": 0.5, "humidity": 68.0}
            ],
            "units": {
                "temperature": "°C",
                "humidity": "%",
                "precipitation": "mm",
                "wind_speed": "km/h",
                "surface_pressure": "hPa"
            }
        }

_weather_service_instance = None

def get_weather_service() -> WeatherService:
    global _weather_service_instance
    if _weather_service_instance is None:
        _weather_service_instance = WeatherService()
    return _weather_service_instance
