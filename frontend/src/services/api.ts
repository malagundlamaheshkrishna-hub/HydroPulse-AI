/**
 * HydroPulse AI - API Client Service
 * Fetches live Open-Meteo & OpenStreetMap Nominatim telemetry directly from the user's
 * browser (preventing shared cloud IP throttling on Render), then runs ML + SHAP analysis.
 */

import { DischargeData, LocationData, UserLocationAnalysis, WeatherData } from '../types';

const API_BASE = (import.meta.env.VITE_API_URL || '/api').replace(/\/+$/, '');
const DEFAULT_TIMEOUT_MS = 65000; // Allows Render free-tier cold-start wakeups (~30-50s)
const EXTERNAL_TIMEOUT_MS = 7000;

export interface LocationHint {
  city?: string;
  state?: string;
  country?: string;
}

async function fetchJSON<T>(endpoint: string, options?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), DEFAULT_TIMEOUT_MS);

  try {
    const res = await fetch(`${API_BASE}${endpoint}`, {
      ...options,
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        ...(options?.headers || {}),
      },
    });
    if (!res.ok) {
      throw new Error(`API error (${res.status} ${res.statusText})`);
    }
    return await res.json();
  } finally {
    clearTimeout(timeoutId);
  }
}

async function fetchExternalJSON(url: string, timeoutMs: number = EXTERNAL_TIMEOUT_MS) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(url, { signal: controller.signal });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

async function fetchBrowserTelemetry(
  lat: number,
  lon: number,
  locationHint?: LocationHint
): Promise<{
  weather_override?: WeatherData;
  hydrology_override?: DischargeData;
  elevation_override?: number;
  location_override?: Record<string, any>;
}> {
  const forecastUrl =
    `https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}` +
    `&current=temperature_2m,relative_humidity_2m,precipitation,rain,weather_code,wind_speed_10m,surface_pressure` +
    `&hourly=temperature_2m,relative_humidity_2m,precipitation,rain,soil_moisture_0_to_7cm` +
    `&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,rain_sum&timezone=auto&past_days=7&forecast_days=7`;
  const floodUrl =
    `https://flood-api.open-meteo.com/v1/flood?latitude=${lat}&longitude=${lon}` +
    `&daily=river_discharge,river_discharge_mean,river_discharge_max&forecast_days=7`;
  const elevUrl = `https://api.open-meteo.com/v1/elevation?latitude=${lat}&longitude=${lon}`;
  const nominatimUrl =
    `https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lon}&zoom=14&addressdetails=1`;

  const [forecastRes, floodRes, elevRes, geoRes] = await Promise.all([
    fetchExternalJSON(forecastUrl),
    fetchExternalJSON(floodUrl),
    fetchExternalJSON(elevUrl),
    fetchExternalJSON(nominatimUrl, 5000),
  ]);

  let weather_override: WeatherData | undefined;
  if (forecastRes?.current) {
    const cur = forecastRes.current;
    const daily = forecastRes.daily || {};
    const hourly = forecastRes.hourly || {};
    const rainSeries: Array<number | null> = hourly.rain || hourly.precipitation || [];
    const hourlyTimes: string[] = hourly.time || [];
    const curTimeStr = typeof cur.time === 'string' ? cur.time : '';
    const curHourPrefix = curTimeStr.slice(0, 13);
    const curDatePrefix = curTimeStr.slice(0, 10);

    const matchedIdx = curHourPrefix ? hourlyTimes.findIndex(t => t.startsWith(curHourPrefix)) : -1;
    const nowIdx = matchedIdx >= 0 ? matchedIdx : Math.max(0, hourlyTimes.length - 168);

    // Observed past rainfall sums ending at the current hour
    const sumWindow = (hours: number) => {
      const start = Math.max(0, nowIdx - hours + 1);
      const slice = rainSeries.slice(start, nowIdx + 1);
      return slice.reduce<number>((acc, v) => acc + Number(v ?? 0), 0);
    };
    const rain24 = sumWindow(24);
    const rain72 = sumWindow(72);
    const rain7d = sumWindow(168);

    // Soil saturation proxy from Open-Meteo volumetric water content (0-0.45 m³/m³ -> 0-100%)
    const smSeries: Array<number | null> = hourly.soil_moisture_0_to_7cm || [];
    const smRaw = smSeries[nowIdx];
    const soilMoisturePct =
      smRaw !== null && smRaw !== undefined
        ? Number(Math.min(100, Math.max(5, (Number(smRaw) / 0.45) * 100)).toFixed(1))
        : undefined;

    const dailyTime: string[] = daily.time || [];
    const todayIdxRaw = curDatePrefix ? dailyTime.findIndex(d => d >= curDatePrefix) : 0;
    const todayIdx = todayIdxRaw >= 0 ? todayIdxRaw : Math.max(0, dailyTime.length - 7);
    const dailyForecast = dailyTime.slice(todayIdx, todayIdx + 7).map((date, offset) => {
      const i = todayIdx + offset;
      return {
        date,
        temp_max: Number(daily.temperature_2m_max?.[i] ?? 0),
        temp_min: Number(daily.temperature_2m_min?.[i] ?? 0),
        precipitation_sum: Number(daily.precipitation_sum?.[i] ?? 0),
      };
    });

    const hourlyForecast = hourlyTimes.slice(nowIdx, nowIdx + 24).map((time, offset) => {
      const idx = nowIdx + offset;
      return {
        time,
        temperature: Number(hourly.temperature_2m?.[idx] ?? cur.temperature_2m ?? 0),
        precipitation: Number(hourly.precipitation?.[idx] ?? 0),
        humidity: Number(hourly.relative_humidity_2m?.[idx] ?? cur.relative_humidity_2m ?? 0),
      };
    });

    weather_override = {
      source: 'Open-Meteo Forecast API (Live)',
      status: 'live',
      retrieved_at: new Date().toISOString(),
      latitude: lat,
      longitude: lon,
      temperature: Number(cur.temperature_2m ?? 0),
      humidity: Number(cur.relative_humidity_2m ?? 0),
      current_precipitation: Number(cur.precipitation ?? 0),
      wind_speed: Number(cur.wind_speed_10m ?? 0),
      surface_pressure: cur.surface_pressure != null ? Number(cur.surface_pressure) : undefined,
      weather_code: cur.weather_code != null ? Number(cur.weather_code) : 0,
      estimated_rainfall_24h: Number(rain24.toFixed(1)),
      estimated_rainfall_72h: Number(rain72.toFixed(1)),
      estimated_rainfall_7d: Number(rain7d.toFixed(1)),
      soil_moisture: soilMoisturePct,
      daily_forecast: dailyForecast,
      hourly_forecast: hourlyForecast,
      units: {
        temperature: '°C',
        humidity: '%',
        precipitation: 'mm',
        wind_speed: 'km/h',
        surface_pressure: 'hPa',
      },
    };
  }

  let hydrology_override: DischargeData | undefined;
  if (floodRes?.daily) {
    const fDaily = floodRes.daily;
    const vals: Array<number | null> = fDaily.river_discharge || [];
    const valid = vals.filter((v): v is number => v !== null && v !== undefined);
    const currentDischarge = valid.length > 0 ? valid[0] : 0;
    const fTimes: string[] = fDaily.time || [];
    hydrology_override = {
      source: 'Open-Meteo GloFAS Flood API (Live)',
      status: 'live',
      retrieved_at: new Date().toISOString(),
      latitude: lat,
      longitude: lon,
      current_discharge_m3s: Number(currentDischarge.toFixed(1)),
      daily_discharge_forecast: fTimes.slice(0, 7).map((date, i) => ({
        date,
        discharge: vals[i] ?? null,
      })),
      units: 'm³/s',
    };
  }

  const elevVal = elevRes?.elevation?.[0];
  const elevation_override =
    typeof elevVal === 'number' && !Number.isNaN(elevVal) ? elevVal : undefined;

  let location_override: Record<string, any> | undefined;
  const addr = geoRes?.address;
  if (addr || locationHint?.city) {
    const city =
      locationHint?.city ||
      addr?.city ||
      addr?.town ||
      addr?.village ||
      addr?.suburb ||
      addr?.municipality ||
      'Local Area';
    const district = addr?.district || addr?.county || addr?.state_district || '';
    const state = locationHint?.state || addr?.state || addr?.region || '';
    const country = locationHint?.country || addr?.country || '';
    const postcode = addr?.postcode || undefined;
    const full_address =
      geoRes?.display_name ||
      [city, district, state, country].filter(Boolean).join(', ');
    location_override = {
      city,
      district,
      state,
      country,
      postcode,
      full_address,
      source: geoRes ? 'OpenStreetMap Nominatim (Live)' : 'Geocoding Search',
    };
  }

  return { weather_override, hydrology_override, elevation_override, location_override };
}

export const api = {
  wakeBackend(): void {
    // Fire-and-forget ping so sleeping Render containers start booting while GPS runs
    fetch(`${API_BASE}/health`).catch(() => {});
  },

  async getLocations(): Promise<LocationData[]> {
    return fetchJSON<LocationData[]>('/locations');
  },

  async analyzeUserLocation(
    latitude: number,
    longitude: number,
    accuracy_m?: number,
    locationHint?: LocationHint
  ): Promise<UserLocationAnalysis> {
    const telemetry = await fetchBrowserTelemetry(latitude, longitude, locationHint);
    return fetchJSON<UserLocationAnalysis>('/location/analyze-exact', {
      method: 'POST',
      body: JSON.stringify({
        latitude,
        longitude,
        accuracy_m,
        ...telemetry,
      }),
    });
  },
};
