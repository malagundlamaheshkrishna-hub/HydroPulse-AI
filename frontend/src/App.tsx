import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  LocateFixed, RefreshCw, MapPin, CloudRain, Thermometer,
  Droplets, AlertTriangle, ShieldCheck, Flame, Wind,
  TrendingUp, AlertCircle, CheckCircle2, Navigation,
  Wifi, WifiOff, Info, Activity, Zap, BarChart3,
  Search, X, Sun, Cloud, CloudSnow, Umbrella, ArrowUp, ArrowDown,
  Calendar, Clock
} from 'lucide-react';
import L from 'leaflet';
import { api, LocationHint } from './services/api';
import { RiskLevel, LocationData, UserLocationAnalysis } from './types';

// ─── Types ───────────────────────────────────────────────────────────────────
type Phase = 'idle' | 'locating' | 'fetching' | 'done' | 'error';

interface SearchResult {
  id: string;
  name: string;
  state?: string;
  country?: string;
  latitude: number;
  longitude: number;
}

// ─── Risk Config ─────────────────────────────────────────────────────────────
function getRiskConfig(level: RiskLevel) {
  switch (level) {
    case 'Critical':
      return {
        bgLight: 'bg-red-50', border: 'border-red-200',
        badge: 'bg-red-100 text-red-700 border border-red-200',
        icon: Flame, iconColor: 'text-red-500',
        gaugeFill: '#ef4444', gaugeTrack: '#fee2e2',
        label: 'CRITICAL RISK', tagline: 'Immediate action required',
      };
    case 'High':
      return {
        bgLight: 'bg-orange-50', border: 'border-orange-200',
        badge: 'bg-orange-100 text-orange-700 border border-orange-200',
        icon: AlertTriangle, iconColor: 'text-orange-500',
        gaugeFill: '#f97316', gaugeTrack: '#ffedd5',
        label: 'HIGH HAZARD', tagline: 'Stay alert – monitor water levels',
      };
    case 'Moderate':
      return {
        bgLight: 'bg-yellow-50', border: 'border-yellow-200',
        badge: 'bg-yellow-100 text-yellow-700 border border-yellow-200',
        icon: AlertCircle, iconColor: 'text-yellow-500',
        gaugeFill: '#f59e0b', gaugeTrack: '#fef3c7',
        label: 'MODERATE RISK', tagline: 'Elevated conditions – stay informed',
      };
    default:
      return {
        bgLight: 'bg-green-50', border: 'border-green-200',
        badge: 'bg-green-100 text-green-700 border border-green-200',
        icon: ShieldCheck, iconColor: 'text-green-600',
        gaugeFill: '#22c55e', gaugeTrack: '#dcfce7',
        label: 'LOW RISK', tagline: 'Safe conditions – normal monitoring',
      };
  }
}

// ─── Weather Code to Icon/Label ───────────────────────────────────────────────
function weatherCodeInfo(code?: number): { icon: React.ElementType; label: string } {
  if (code === undefined || code === null) return { icon: Sun, label: 'Clear' };
  if (code <= 1) return { icon: Sun, label: 'Clear' };
  if (code <= 3) return { icon: Cloud, label: 'Partly Cloudy' };
  if (code <= 48) return { icon: Cloud, label: 'Foggy' };
  if (code <= 67) return { icon: CloudRain, label: 'Rain' };
  if (code <= 77) return { icon: CloudSnow, label: 'Snow' };
  if (code <= 82) return { icon: Umbrella, label: 'Rain Showers' };
  if (code <= 86) return { icon: CloudSnow, label: 'Snow Showers' };
  return { icon: Umbrella, label: 'Thunderstorm' };
}

// ─── Day Name Helper ──────────────────────────────────────────────────────────
function getDayName(dateStr: string, idx: number): string {
  if (idx === 0) return 'Today';
  if (idx === 1) return 'Tomorrow';
  try {
    return new Date(dateStr + 'T00:00:00').toLocaleDateString('en-US', { weekday: 'short' });
  } catch { return dateStr; }
}

function formatDate(dateStr: string): string {
  try {
    return new Date(dateStr + 'T00:00:00').toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  } catch { return dateStr; }
}

// ─── Animated Gauge ───────────────────────────────────────────────────────────
function RiskGauge({ percent, color, track }: { percent: number; color: string; track: string }) {
  const r = 72;
  const arc = Math.PI * r;
  const filled = (Math.min(percent, 100) / 100) * arc;
  const offset = arc - filled;
  return (
    <svg width="200" height="120" viewBox="0 0 200 120" className="mx-auto block">
      <defs>
        <filter id="gaugeShadow">
          <feDropShadow dx="0" dy="2" stdDeviation="3" floodOpacity="0.15" />
        </filter>
      </defs>
      <path d="M16,110 A84,84,0,0,1,184,110" fill="none" stroke={track} strokeWidth="18" strokeLinecap="round" />
      <path d="M16,110 A84,84,0,0,1,184,110" fill="none" stroke={color} strokeWidth="18" strokeLinecap="round"
        strokeDasharray={`${arc}`} strokeDashoffset={`${offset}`}
        style={{ transition: 'stroke-dashoffset 1.2s cubic-bezier(0.4,0,0.2,1)' }} filter="url(#gaugeShadow)" />
      <text x="100" y="88" textAnchor="middle" fontSize="34" fontWeight="900" fill="#1a1a2e" fontFamily="system-ui">{percent}%</text>
      <text x="100" y="102" textAnchor="middle" fontSize="10" fontWeight="700" fill="#94a3b8" fontFamily="system-ui" letterSpacing="0.08em">FLOOD PROBABILITY</text>
    </svg>
  );
}

// ─── Weather Card ─────────────────────────────────────────────────────────────
function WeatherCard({ icon: Icon, label, value, unit, accent = '#4CAF4F', sublabel }: {
  icon: any; label: string; value: string | number; unit: string; accent?: string; sublabel?: string;
}) {
  return (
    <div className="weather-card group">
      <div className="flex items-center justify-between mb-3">
        <span className="text-[11px] font-bold uppercase tracking-widest text-slate-400">{label}</span>
        <div className="w-8 h-8 rounded-lg flex items-center justify-center transition-transform group-hover:scale-110" style={{ backgroundColor: `${accent}18` }}>
          <Icon className="w-4 h-4" style={{ color: accent }} strokeWidth={2.2} />
        </div>
      </div>
      <div className="flex items-baseline gap-1">
        <span className="text-2xl font-black text-slate-800">{value}</span>
        <span className="text-xs font-semibold text-slate-400">{unit}</span>
      </div>
      {sublabel && <p className="text-[10px] text-slate-400 mt-1">{sublabel}</p>}
    </div>
  );
}

// ─── SHAP Factor Row ──────────────────────────────────────────────────────────
function FactorRow({ feature, value, type }: { feature: string; value: number; type: 'risk' | 'safe' }) {
  const isRisk = type === 'risk';
  const pct = Math.min(Math.abs(value) * 100, 100).toFixed(0);
  const cleanName = feature.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
  return (
    <div className="flex items-center gap-3 py-2">
      <div className={`w-2 h-2 rounded-full shrink-0 ${isRisk ? 'bg-red-400' : 'bg-green-400'}`} />
      <div className="flex-1 min-w-0">
        <div className="flex justify-between items-center mb-1">
          <span className="text-xs font-semibold text-slate-700 truncate">{cleanName}</span>
          <span className={`text-xs font-black ml-2 shrink-0 ${isRisk ? 'text-red-600' : 'text-green-600'}`}>
            {isRisk ? '+' : '-'}{pct}%
          </span>
        </div>
        <div className="w-full h-1.5 rounded-full bg-slate-100">
          <div className="h-full rounded-full transition-all duration-700"
            style={{ width: `${pct}%`, backgroundColor: isRisk ? '#ef4444' : '#22c55e' }} />
        </div>
      </div>
    </div>
  );
}

// ─── Real-Time Conditions Map ─────────────────────────────────────────────────
interface RealTimeMapProps {
  lat: number; lon: number; riskLevel: RiskLevel; city: string;
  elevationM: number;
  weather: UserLocationAnalysis['weather'];
  hydrology: UserLocationAnalysis['hydrology'];
  riskPercent: number;
}

function RealTimeMap({ lat, lon, riskLevel, city, elevationM, weather, hydrology, riskPercent }: RealTimeMapProps) {
  const ref = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map | null>(null);
  const radarLayerRef = useRef<L.TileLayer | null>(null);
  const zonesLayerRef = useRef<L.LayerGroup | null>(null);
  const stationsLayerRef = useRef<L.LayerGroup | null>(null);
  const userMarkerRef = useRef<L.Marker | null>(null);

  const [showRadar, setShowRadar] = useState(true);
  const [showZones, setShowZones] = useState(true);
  const [showStations, setShowStations] = useState(true);
  const showRadarRef = useRef(showRadar);
  const showZonesRef = useRef(showZones);
  const showStationsRef = useRef(showStations);
  showRadarRef.current = showRadar;
  showZonesRef.current = showZones;
  showStationsRef.current = showStations;
  const [radarTime, setRadarTime] = useState<string | null>(null);
  const [stations, setStations] = useState<LocationData[]>([]);

  // Fetch monitored stations from backend once
  useEffect(() => {
    api.getLocations()
      .then(locs => setStations(locs))
      .catch(() => { /* optional layer */ });
  }, []);

  // Initialize base map, user marker, and radar once per location/conditions change
  useEffect(() => {
    if (!ref.current) return;
    if (mapRef.current) { mapRef.current.remove(); mapRef.current = null; }

    const map = L.map(ref.current, {
      center: [lat, lon], zoom: 11, minZoom: 3, maxZoom: 18,
      zoomControl: true, attributionControl: true,
    });

    // Base layer — free OpenStreetMap
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '© OpenStreetMap contributors',
      maxZoom: 18,
    }).addTo(map);

    const cfg = getRiskConfig(riskLevel);

    // ── Hydrological risk perimeter circles (2km / 5km / 10km) ──
    const zonesGroup = L.layerGroup();
    L.circle([lat, lon], {
      radius: 10000, color: cfg.gaugeFill, fillColor: cfg.gaugeFill,
      fillOpacity: 0.05, weight: 1.5, opacity: 0.35, dashArray: '8,6',
    }).bindTooltip('10 km Catchment Radius', { sticky: true }).addTo(zonesGroup);

    L.circle([lat, lon], {
      radius: 5000, color: cfg.gaugeFill, fillColor: cfg.gaugeFill,
      fillOpacity: 0.1, weight: 1.5, opacity: 0.5, dashArray: '5,5',
    }).bindTooltip(`5 km Monitoring Zone · ${riskLevel} Risk`, { sticky: true }).addTo(zonesGroup);

    L.circle([lat, lon], {
      radius: 2000, color: cfg.gaugeFill, fillColor: cfg.gaugeFill,
      fillOpacity: 0.18, weight: 2, opacity: 0.7,
    }).bindTooltip(`2 km Immediate Perimeter · ${riskPercent}%`, { sticky: true }).addTo(zonesGroup);

    if (showZonesRef.current) zonesGroup.addTo(map);
    zonesLayerRef.current = zonesGroup;

    // ── Monitored basin stations layer ──
    const stationsGroup = L.layerGroup();
    stationsLayerRef.current = stationsGroup;
    if (showStationsRef.current) stationsGroup.addTo(map);

    // ── Pulsing location marker with live conditions popup ──
    const icon = L.divIcon({
      className: '',
      html: `<div style="position:relative;width:52px;height:52px;display:flex;align-items:center;justify-content:center;">
               <div style="position:absolute;width:52px;height:52px;border-radius:50%;background:${cfg.gaugeFill};opacity:0.22;animation:ping 2s cubic-bezier(0,0,0.2,1) infinite;"></div>
               <div style="position:absolute;width:36px;height:36px;border-radius:50%;background:${cfg.gaugeFill};opacity:0.14;animation:ping 2s cubic-bezier(0,0,0.2,1) infinite 0.5s;"></div>
               <div style="position:relative;width:24px;height:24px;border-radius:50%;background:${cfg.gaugeFill};border:3px solid #fff;box-shadow:0 0 18px ${cfg.gaugeFill}88,0 2px 8px rgba(0,0,0,0.3);"></div>
             </div>`,
      iconSize: [52, 52], iconAnchor: [26, 26],
    });

    const rainLabel = (weather.estimated_rainfall_24h ?? 0) > 0
      ? `🌧 ${weather.estimated_rainfall_24h?.toFixed(1)} mm (24h)`
      : '☀ 0 mm (24h)';
    const dischargeLabel = hydrology.current_discharge_m3s
      ? `🌊 ${hydrology.current_discharge_m3s.toFixed(0)} m³/s river flow`
      : '';

    const marker = L.marker([lat, lon], { icon }).bindPopup(
      `<div style="font-family:system-ui;font-size:12px;color:#1e293b;min-width:210px;padding:4px;">
        <div style="font-weight:900;font-size:15px;margin-bottom:6px;">📍 ${city}</div>
        <div style="display:inline-block;padding:3px 10px;border-radius:20px;font-size:11px;font-weight:800;background:${cfg.gaugeFill};color:#fff;margin-bottom:8px;">
          ${riskLevel} Risk · ${riskPercent}%
        </div>
        <div style="border-top:1px solid #e2e8f0;padding-top:6px;margin-top:4px;">
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:4px;font-size:11px;color:#475569;">
            <span>🌡 ${weather.temperature?.toFixed(1) ?? '--'}°C</span>
            <span>💧 ${weather.humidity ?? '--'}%</span>
            <span>${rainLabel}</span>
            <span>💨 ${weather.wind_speed?.toFixed(1) ?? '--'} km/h</span>
            <span>⛰ ${elevationM}m ASL</span>
            <span>${weather.surface_pressure ? `🧭 ${weather.surface_pressure.toFixed(0)} hPa` : ''}</span>
            ${dischargeLabel ? `<span style="grid-column:span 2">${dischargeLabel}</span>` : ''}
          </div>
        </div>
        <div style="color:#94a3b8;font-size:9px;margin-top:6px;text-align:center;">${lat.toFixed(5)}°N, ${lon.toFixed(5)}°E</div>
      </div>`,
      { maxWidth: 250 }
    ).openPopup().addTo(map);
    userMarkerRef.current = marker;

    // ── RainViewer Live Precipitation Radar (capped cleanly at maxNativeZoom: 7 to prevent "Zoom Level Not Supported") ──
    let cancelled = false;
    fetch('https://api.rainviewer.com/public/weather-maps.json')
      .then(r => r.json())
      .then(radarData => {
        if (cancelled) return;
        const radarFrames = radarData?.radar?.past || [];
        if (radarFrames.length > 0) {
          const latest = radarFrames[radarFrames.length - 1];
          if (latest.time) {
            setRadarTime(new Date(latest.time * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }));
          }
          const layer = L.tileLayer(`https://tilecache.rainviewer.com${latest.path}/512/{z}/{x}/{y}/2/1_1.png`, {
            opacity: 0.55,
            tileSize: 256,
            maxNativeZoom: 7,
            maxZoom: 18,
            attribution: '© RainViewer',
          });
          radarLayerRef.current = layer;
          if (showRadarRef.current) layer.addTo(map);
        }
      })
      .catch(() => { /* radar optional */ });

    // ── On-map legend (bottom-left) ──
    const LegendControl = L.Control.extend({
      onAdd: function () {
        const div = L.DomUtil.create('div');
        div.innerHTML = `
          <div style="background:rgba(15,23,42,0.9);backdrop-filter:blur(8px);border-radius:10px;padding:9px 11px;font-family:system-ui;font-size:10px;color:#cbd5e1;min-width:145px;border:1px solid #334155;">
            <div style="font-weight:800;font-size:11px;color:#fff;margin-bottom:6px;">🗺 Conditions Legend</div>
            <div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;">
              <div style="width:11px;height:11px;border-radius:50%;background:${cfg.gaugeFill};border:2px solid #fff;"></div>
              <span>${riskLevel} Risk (${riskPercent}%)</span>
            </div>
            <div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;">
              <div style="width:11px;height:4px;border-radius:2px;background:linear-gradient(90deg,#22c55e,#eab308,#ef4444);"></div>
              <span>Live Rain Radar</span>
            </div>
            <div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;">
              <div style="width:11px;height:11px;border-radius:50%;border:1.5px dashed ${cfg.gaugeFill};"></div>
              <span>2 / 5 / 10 km zones</span>
            </div>
            <div style="display:flex;align-items:center;gap:6px;">
              <div style="width:9px;height:9px;border-radius:50%;background:#38bdf8;border:1.5px solid #fff;"></div>
              <span>River Gauge Station</span>
            </div>
          </div>`;
        return div;
      }
    });
    new LegendControl({ position: 'bottomleft' }).addTo(map);

    mapRef.current = map;
    return () => {
      cancelled = true;
      radarLayerRef.current = null;
      zonesLayerRef.current = null;
      stationsLayerRef.current = null;
      userMarkerRef.current = null;
      map.remove();
      mapRef.current = null;
    };
  }, [lat, lon, riskLevel, city, elevationM, weather, hydrology, riskPercent]);

  // Populate monitored river basin stations whenever stations list updates
  useEffect(() => {
    const group = stationsLayerRef.current;
    if (!group) return;
    group.clearLayers();
    stations.forEach((st) => {
      const color = st.current_risk_color || '#10b981';
      const probPct = st.current_probability !== undefined ? `${(st.current_probability * 100).toFixed(0)}%` : '--';
      const markerIcon = L.divIcon({
        className: '',
        html: `<div style="width:14px;height:14px;border-radius:50%;background:${color};border:2px solid #fff;box-shadow:0 1px 6px rgba(0,0,0,0.4);"></div>`,
        iconSize: [14, 14], iconAnchor: [7, 7],
      });
      L.marker([st.latitude, st.longitude], { icon: markerIcon })
        .bindPopup(
          `<div style="font-family:system-ui;font-size:11px;color:#1e293b;min-width:170px;padding:2px;">
            <div style="font-weight:800;font-size:13px;">📡 ${st.name}, ${st.state}</div>
            <div style="color:#64748b;font-size:10px;margin-bottom:5px;">${st.river_basin}</div>
            <div style="display:inline-block;padding:2px 8px;border-radius:12px;background:${color}20;color:${color};font-weight:700;border:1px solid ${color}44;">
              ${st.current_risk_level || 'Low'} · ${probPct}
            </div>
            <div style="margin-top:6px;font-size:10px;color:#475569;">
              ⛰ ${st.elevation}m ASL · 🌊 ${st.distance_to_river} km to river
            </div>
          </div>`
        )
        .addTo(group);
    });
  }, [stations, lat, lon, riskLevel, city, elevationM, weather, hydrology, riskPercent]);

  // Sync Radar toggle
  useEffect(() => {
    const map = mapRef.current;
    const layer = radarLayerRef.current;
    if (!map || !layer) return;
    if (showRadar && !map.hasLayer(layer)) layer.addTo(map);
    if (!showRadar && map.hasLayer(layer)) map.removeLayer(layer);
  }, [showRadar]);

  // Sync Zones toggle
  useEffect(() => {
    const map = mapRef.current;
    const layer = zonesLayerRef.current;
    if (!map || !layer) return;
    if (showZones && !map.hasLayer(layer)) layer.addTo(map);
    if (!showZones && map.hasLayer(layer)) map.removeLayer(layer);
  }, [showZones]);

  // Sync Stations toggle
  useEffect(() => {
    const map = mapRef.current;
    const layer = stationsLayerRef.current;
    if (!map || !layer) return;
    if (showStations && !map.hasLayer(layer)) layer.addTo(map);
    if (!showStations && map.hasLayer(layer)) map.removeLayer(layer);
  }, [showStations]);

  const handleRecenter = () => {
    if (!mapRef.current) return;
    mapRef.current.setView([lat, lon], 11, { animate: true });
    userMarkerRef.current?.openPopup();
  };

  const curCond = weatherCodeInfo(weather.weather_code);
  const CurCondIcon = curCond.icon;

  return (
    <div className="bg-white">
      {/* ── Live Conditions & Layer Controls Strip ── */}
      <div className="bg-slate-900 text-white px-4 py-3 flex flex-wrap items-center justify-between gap-3 border-b border-slate-800">
        {/* Live Telemetry Pills */}
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-white/10 font-semibold">
            <CurCondIcon className="w-3.5 h-3.5 text-amber-400" />
            {curCond.label} · {weather.temperature?.toFixed(1) ?? '--'}°C
          </span>
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white/10 text-slate-200">
            <CloudRain className="w-3.5 h-3.5 text-sky-400" />
            {weather.estimated_rainfall_24h?.toFixed(1) ?? '0.0'} mm/24h
          </span>
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white/10 text-slate-200">
            <Droplets className="w-3.5 h-3.5 text-blue-400" />
            {weather.humidity ?? '--'}%
          </span>
          <span className="hidden md:inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white/10 text-slate-200">
            <Wind className="w-3.5 h-3.5 text-purple-400" />
            {weather.wind_speed?.toFixed(1) ?? '--'} km/h
          </span>
          <span className="hidden lg:inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white/10 text-slate-200">
            <Activity className="w-3.5 h-3.5 text-orange-400" />
            {hydrology.current_discharge_m3s?.toFixed(0) ?? '--'} m³/s
          </span>
        </div>

        {/* Interactive Layer Buttons */}
        <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-bold">
          <button
            type="button"
            onClick={() => setShowRadar(v => !v)}
            className={`px-2.5 py-1 rounded-lg border transition-all flex items-center gap-1 ${
              showRadar
                ? 'bg-sky-500/20 text-sky-300 border-sky-400/50'
                : 'bg-white/5 text-slate-400 border-white/10 hover:text-white'
            }`}
          >
            🌧 Radar{radarTime ? ` (${radarTime})` : ''}
          </button>
          <button
            type="button"
            onClick={() => setShowZones(v => !v)}
            className={`px-2.5 py-1 rounded-lg border transition-all ${
              showZones
                ? 'bg-green-500/20 text-green-300 border-green-400/50'
                : 'bg-white/5 text-slate-400 border-white/10 hover:text-white'
            }`}
          >
            🎯 Risk Zones
          </button>
          <button
            type="button"
            onClick={() => setShowStations(v => !v)}
            className={`px-2.5 py-1 rounded-lg border transition-all ${
              showStations
                ? 'bg-amber-500/20 text-amber-300 border-amber-400/50'
                : 'bg-white/5 text-slate-400 border-white/10 hover:text-white'
            }`}
          >
            📡 Stations{stations.length > 0 ? ` (${stations.length})` : ''}
          </button>
          <button
            type="button"
            onClick={handleRecenter}
            className="px-2.5 py-1 rounded-lg bg-[#4CAF4F] hover:bg-[#388E3C] text-white transition-all flex items-center gap-1"
          >
            <LocateFixed className="w-3 h-3" /> Center
          </button>
        </div>
      </div>

      <div ref={ref} className="w-full" style={{ height: '420px' }} />
    </div>
  );
}

// ─── Location Search Component ────────────────────────────────────────────────
function LocationSearch({ onSelect, isSearching }: {
  onSelect: (lat: number, lon: number, name: string, hint?: LocationHint) => void;
  isSearching: boolean;
}) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<SearchResult[]>([]);
  const [showDropdown, setShowDropdown] = useState(false);
  const [loading, setLoading] = useState(false);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const wrapperRef = useRef<HTMLDivElement>(null);

  // Close dropdown on outside click
  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target as Node)) setShowDropdown(false);
    }
    document.addEventListener('mousedown', handleClick);
    return () => document.removeEventListener('mousedown', handleClick);
  }, []);

  const doSearch = useCallback(async (q: string) => {
    if (q.length < 2) { setResults([]); setShowDropdown(false); return; }
    setLoading(true);
    try {
      // Use Open-Meteo Geocoding API directly for fast results
      const res = await fetch(`https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(q)}&count=6&language=en&format=json`);
      const data = await res.json();
      const items: SearchResult[] = (data.results || []).map((r: any, i: number) => ({
        id: `geo_${r.id || i}`,
        name: r.name,
        state: r.admin1 || r.country || '',
        country: r.country || '',
        latitude: r.latitude,
        longitude: r.longitude,
      }));
      setResults(items);
      setShowDropdown(items.length > 0);
    } catch {
      setResults([]);
    }
    setLoading(false);
  }, []);

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const val = e.target.value;
    setQuery(val);
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = setTimeout(() => doSearch(val), 350);
  };

  const handleSelect = (r: SearchResult) => {
    setQuery([r.name, r.state].filter(Boolean).join(', '));
    setShowDropdown(false);
    setResults([]);
    onSelect(r.latitude, r.longitude, r.name, {
      city: r.name,
      state: r.state,
      country: r.country,
    });
  };

  const clear = () => {
    setQuery('');
    setResults([]);
    setShowDropdown(false);
  };

  return (
    <div ref={wrapperRef} className="relative w-full max-w-md">
      <div className="relative">
        <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
        <input
          type="text"
          value={query}
          onChange={handleInputChange}
          onFocus={() => results.length > 0 && setShowDropdown(true)}
          placeholder="Search any city or location..."
          disabled={isSearching}
          className="w-full pl-10 pr-10 py-2.5 rounded-xl border border-slate-200 bg-white text-sm text-slate-800 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-green-400 focus:border-transparent transition-all disabled:opacity-60 shadow-sm"
        />
        {query && (
          <button onClick={clear} className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600">
            <X className="w-4 h-4" />
          </button>
        )}
        {(loading || isSearching) && (
          <div className="absolute right-10 top-1/2 -translate-y-1/2">
            <RefreshCw className="w-3.5 h-3.5 text-green-500 animate-spin" />
          </div>
        )}
      </div>

      {/* Dropdown */}
      {showDropdown && (
        <div className="absolute top-full left-0 right-0 mt-1.5 bg-white rounded-xl border border-slate-200 shadow-xl z-50 overflow-hidden max-h-72 overflow-y-auto">
          {results.map((r) => (
            <button
              key={r.id}
              onClick={() => handleSelect(r)}
              className="w-full px-4 py-3 flex items-center gap-3 hover:bg-green-50 transition-colors text-left border-b border-slate-50 last:border-b-0"
            >
              <div className="w-8 h-8 rounded-lg bg-slate-100 flex items-center justify-center shrink-0">
                <MapPin className="w-4 h-4 text-slate-500" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-semibold text-slate-800 truncate">{r.name}</p>
                <p className="text-xs text-slate-400 truncate">{[r.state, r.country].filter(Boolean).join(', ')}</p>
              </div>
              <div className="ml-auto text-[10px] text-slate-400 shrink-0">
                {r.latitude.toFixed(2)}°, {r.longitude.toFixed(2)}°
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

// ─── Loading Spinner ──────────────────────────────────────────────────────────
function LoadingScreen({ statusMsg }: { statusMsg: string }) {
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-white to-green-50/30 flex flex-col items-center justify-center px-4">
      <div className="mb-10 text-center">
        <div className="inline-flex items-center gap-3 mb-3">
          <div className="w-12 h-12 rounded-2xl bg-[#4CAF4F] flex items-center justify-center shadow-lg shadow-green-200">
            <ShieldCheck className="w-7 h-7 text-white" strokeWidth={2.5} />
          </div>
          <div className="text-left">
            <span className="font-black text-2xl text-slate-800 tracking-tight">HydroPulse</span>
            <span className="ml-1.5 text-xs font-black px-2 py-0.5 rounded-md bg-green-100 text-green-700 border border-green-200 align-middle">AI</span>
          </div>
        </div>
        <p className="text-sm text-slate-500">Real-Time Flood &amp; Weather Intelligence</p>
      </div>
      <div className="relative mb-10">
        <div className="w-24 h-24 rounded-full bg-green-100 flex items-center justify-center">
          <div className="absolute w-24 h-24 rounded-full border-4 border-green-300 animate-ping opacity-30" />
          <div className="absolute w-16 h-16 rounded-full border-4 border-green-400 animate-ping opacity-20" style={{ animationDelay: '0.3s' }} />
          <LocateFixed className="w-10 h-10 text-[#4CAF4F] animate-pulse relative z-10" strokeWidth={1.5} />
        </div>
      </div>
      <div className="text-center space-y-2 max-w-xs">
        <h2 className="font-black text-xl text-slate-800">Detecting Your Location</h2>
        <p className="text-sm text-slate-500 animate-pulse min-h-[20px]">{statusMsg}</p>
        <p className="text-xs text-slate-400 mt-4 bg-amber-50 border border-amber-200 rounded-lg px-4 py-2.5">
          🔒 Please <strong className="text-amber-700">allow location access</strong> when prompted by your browser
        </p>
      </div>
      <div className="flex gap-1.5 mt-8">
        {[0, 1, 2].map(i => (
          <div key={i} className="w-2 h-2 rounded-full bg-green-400 animate-bounce" style={{ animationDelay: `${i * 0.15}s` }} />
        ))}
      </div>
    </div>
  );
}

// ─── Error Screen ─────────────────────────────────────────────────────────────
function ErrorScreen({
  errorMsg,
  onRetry,
  onSearchSelect,
  isSearching,
}: {
  errorMsg: string;
  onRetry: () => void;
  onSearchSelect: (lat: number, lon: number, name: string, hint?: LocationHint) => void;
  isSearching: boolean;
}) {
  return (
    <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center px-4">
      <div className="bg-white rounded-3xl border border-red-100 shadow-xl p-8 sm:p-10 max-w-md w-full text-center space-y-5">
        <div className="w-16 h-16 rounded-2xl bg-red-50 flex items-center justify-center mx-auto">
          <WifiOff className="w-8 h-8 text-red-400" strokeWidth={1.5} />
        </div>
        <div>
          <h2 className="text-xl font-black text-slate-800">Unable to Detect Location</h2>
          <p className="text-sm text-slate-500 mt-2">{errorMsg}</p>
        </div>
        <button onClick={onRetry}
          className="w-full py-3 rounded-xl bg-[#4CAF4F] hover:bg-[#388E3C] text-white font-bold text-sm transition-all shadow-md shadow-green-200 flex items-center justify-center gap-2">
          <RefreshCw className="w-4 h-4" /> Retry Location Detection
        </button>
        <div className="pt-3 border-t border-slate-100 text-left space-y-2">
          <p className="text-xs font-semibold text-slate-500 text-center">Or search any city manually:</p>
          <LocationSearch onSelect={onSearchSelect} isSearching={isSearching} />
        </div>
      </div>
    </div>
  );
}

// ─── Inline Loading Overlay ───────────────────────────────────────────────────
function InlineLoading({ message }: { message: string }) {
  return (
    <div className="fixed inset-0 z-[100] bg-white/80 backdrop-blur-sm flex flex-col items-center justify-center">
      <div className="bg-white rounded-2xl shadow-xl border border-slate-200 p-8 max-w-sm w-full mx-4 text-center space-y-4">
        <div className="w-14 h-14 rounded-2xl bg-green-50 border-2 border-green-200 flex items-center justify-center mx-auto">
          <RefreshCw className="w-7 h-7 text-[#4CAF4F] animate-spin" />
        </div>
        <div>
          <h3 className="font-black text-lg text-slate-800">Analyzing Location</h3>
          <p className="text-sm text-slate-500 mt-1 animate-pulse">{message}</p>
        </div>
        <div className="flex justify-center gap-1">
          {[0, 1, 2].map(i => (
            <div key={i} className="w-1.5 h-1.5 rounded-full bg-green-400 animate-bounce" style={{ animationDelay: `${i * 0.15}s` }} />
          ))}
        </div>
      </div>
    </div>
  );
}

// ═══════════════════════════════════════════════════════════════════════════════
// ─── MAIN APP ─────────────────────────────────────────────────────────────────
// ═══════════════════════════════════════════════════════════════════════════════
export default function App() {
  const [phase, setPhase] = useState<Phase>('idle');
  const [statusMsg, setStatusMsg] = useState('');
  const [data, setData] = useState<UserLocationAnalysis | null>(null);
  const [errorMsg, setErrorMsg] = useState('');
  const [searchError, setSearchError] = useState('');
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [isSearchAnalyzing, setIsSearchAnalyzing] = useState(false);
  const [locationSource, setLocationSource] = useState<'gps' | 'search'>('gps');
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const analyzeCoords = useCallback(async (lat: number, lon: number, accuracyM?: number) => {
    setPhase('fetching');
    setSearchError('');
    setStatusMsg('Fetching live weather telemetry & analyzing flood risk...');
    const coldStartTimer = setTimeout(() => {
      setStatusMsg('Waking up cloud ML server (first visit after sleep takes ~30s)...');
    }, 5000);
    try {
      const result = await api.analyzeUserLocation(lat, lon, accuracyM);
      setData(result);
      setLastUpdated(new Date());
      setPhase('done');
    } catch {
      setErrorMsg('Could not reach the HydroPulse AI backend service. Please try again or search a location.');
      setPhase('error');
    } finally {
      clearTimeout(coldStartTimer);
    }
  }, []);

  const startDetection = useCallback(() => {
    setPhase('locating');
    setErrorMsg('');
    setSearchError('');
    setLocationSource('gps');
    setStatusMsg('Requesting your GPS coordinates...');

    const ipFallback = async () => {
      setStatusMsg('Using IP-based location fallback...');
      try {
        const res = await fetch('https://ipapi.co/json/');
        const d = await res.json();
        if (d?.latitude && d?.longitude) {
          await analyzeCoords(Number(d.latitude), Number(d.longitude));
          return;
        }
      } catch { /* try secondary IP provider */ }

      try {
        const res2 = await fetch('https://get.geojs.io/v1/ip/geo.json');
        const d2 = await res2.json();
        if (d2?.latitude && d2?.longitude) {
          await analyzeCoords(Number(d2.latitude), Number(d2.longitude));
          return;
        }
      } catch { /* fall through to error/manual search */ }

      setErrorMsg('Location access was denied and automatic IP lookup failed. Allow GPS or search your city below.');
      setPhase('error');
    };

    if (!navigator.geolocation) {
      ipFallback();
      return;
    }

    navigator.geolocation.getCurrentPosition(
      pos => analyzeCoords(pos.coords.latitude, pos.coords.longitude, pos.coords.accuracy),
      () => {
        setStatusMsg('GPS unavailable — checking approximate IP location...');
        ipFallback();
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  }, [analyzeCoords]);

  // Handle search selection
  const handleSearchSelect = useCallback(async (lat: number, lon: number, _name: string, hint?: LocationHint) => {
    setIsSearchAnalyzing(true);
    setSearchError('');
    setLocationSource('search');
    try {
      const result = await api.analyzeUserLocation(lat, lon, undefined, hint);
      setData(result);
      setLastUpdated(new Date());
      setPhase('done');
    } catch {
      setSearchError('Unable to fetch analysis for the selected location right now. Please try again.');
    } finally {
      setIsSearchAnalyzing(false);
    }
  }, []);

  useEffect(() => {
    api.wakeBackend();
    startDetection();
  }, [startDetection]);

  useEffect(() => {
    if (phase === 'done' && data && locationSource === 'gps') {
      if (intervalRef.current) clearInterval(intervalRef.current);
      intervalRef.current = setInterval(() => analyzeCoords(data.latitude, data.longitude), 10 * 60 * 1000);
    }
    return () => { if (intervalRef.current) clearInterval(intervalRef.current); };
  }, [phase, data, locationSource, analyzeCoords]);

  // ─── Pre-render states ──────────────────────────────────────────────────────
  if (phase === 'idle' || phase === 'locating' || (phase === 'fetching' && !data)) {
    return <LoadingScreen statusMsg={statusMsg || 'Initializing...'} />;
  }
  if (phase === 'error' && !data) {
    return (
      <ErrorScreen
        errorMsg={errorMsg}
        onRetry={startDetection}
        onSearchSelect={handleSearchSelect}
        isSearching={isSearchAnalyzing}
      />
    );
  }
  if (!data) return null;

  const cfg = getRiskConfig(data.flood_risk.risk_level);
  const RiskIcon = cfg.icon;
  const dailyForecast = data.weather.daily_forecast || [];
  const hourlyForecast = data.weather.hourly_forecast || [];
  const curWeather = weatherCodeInfo(data.weather.weather_code);
  const CurWeatherIcon = curWeather.icon;

  return (
    <div className="min-h-screen bg-white font-sans">
      {/* Overlay for search analysis */}
      {isSearchAnalyzing && <InlineLoading message="Fetching weather data & running ML prediction..." />}

      {/* ═══════════ NAVBAR ═══════════ */}
      <header className="bg-white/95 backdrop-blur-sm border-b border-slate-100 sticky top-0 z-50 shadow-sm">
        <div className="max-w-6xl mx-auto px-5 py-3.5 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 shrink-0">
            <div className="w-9 h-9 rounded-xl bg-[#4CAF4F] flex items-center justify-center shadow-md shadow-green-200">
              <ShieldCheck className="w-5 h-5 text-white" strokeWidth={2.5} />
            </div>
            <div className="hidden sm:block">
              <div className="flex items-center gap-1.5">
                <span className="font-black text-lg text-slate-800 tracking-tight">HydroPulse</span>
                <span className="text-[9px] font-black px-1.5 py-0.5 rounded-md bg-green-100 text-green-700 border border-green-200">AI</span>
              </div>
              <p className="text-[9px] text-slate-400 leading-none font-medium">Real-Time Flood &amp; Weather Intelligence</p>
            </div>
          </div>
          <div className="flex items-center gap-2.5">
            {lastUpdated && (
              <span className="hidden md:flex items-center gap-1 text-[10px] text-slate-400">
                <Activity className="w-3 h-3" /> {lastUpdated.toLocaleTimeString()}
              </span>
            )}
            <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[10px] font-bold border bg-green-50 text-green-700 border-green-200">
              <Wifi className="w-3 h-3" /> Live
            </div>
            <button onClick={startDetection}
              className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#4CAF4F] hover:bg-[#388E3C] text-white text-xs font-bold transition-all shadow-sm shadow-green-200 active:scale-95">
              <LocateFixed className="w-3.5 h-3.5" strokeWidth={2.5} />
              <span className="hidden sm:inline">My Location</span>
            </button>
          </div>
        </div>
      </header>

      {/* ═══════════ SEARCH BAR ═══════════ */}
      <section className="bg-gradient-to-r from-slate-50 to-green-50/30 border-b border-slate-100">
        <div className="max-w-6xl mx-auto px-5 py-4 space-y-2">
          <div className="flex flex-col sm:flex-row items-center gap-3">
            <LocationSearch onSelect={handleSearchSelect} isSearching={isSearchAnalyzing} />
            {locationSource === 'search' && (
              <button onClick={startDetection}
                className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-white border border-slate-200 text-xs font-semibold text-slate-600 hover:border-green-300 hover:text-green-700 transition-all shrink-0">
                <LocateFixed className="w-3.5 h-3.5" /> Back to My Location
              </button>
            )}
          </div>
          {searchError && (
            <div className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">
              <span>{searchError}</span>
              <button onClick={() => setSearchError('')} className="text-red-500 hover:text-red-700 font-bold">Dismiss</button>
            </div>
          )}
        </div>
      </section>

      {/* ═══════════ HERO SECTION ═══════════ */}
      <section className="bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 text-white relative overflow-hidden">
        <div className="absolute inset-0 opacity-10">
          <div className="absolute top-0 right-0 w-96 h-96 rounded-full bg-green-400 blur-3xl translate-x-1/2 -translate-y-1/2" />
          <div className="absolute bottom-0 left-0 w-72 h-72 rounded-full bg-blue-400 blur-3xl -translate-x-1/2 translate-y-1/2" />
        </div>
        <div className="max-w-6xl mx-auto px-5 py-10 relative z-10">
          <div className="grid md:grid-cols-2 gap-8 items-center">
            <div>
              <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-white/10 border border-white/20 text-xs font-semibold text-slate-300 mb-5">
                <MapPin className="w-3.5 h-3.5 text-green-400" />
                <span className="truncate max-w-[260px]">{(data.full_address || 'Detected Location').split(',').slice(0, 3).join(', ')}</span>
                {locationSource === 'search' && (
                  <span className="ml-1 px-1.5 py-0.5 rounded bg-blue-500/30 text-blue-200 text-[9px] font-bold">SEARCHED</span>
                )}
              </div>
              <h1 className="text-3xl sm:text-4xl font-black text-white leading-tight mb-2">
                {data.city || data.district || 'Your Location'}
                {data.state && <span className="text-slate-400 font-normal">, {data.state}</span>}
              </h1>
              <div className="flex flex-wrap gap-3 text-sm text-slate-400 mb-6">
                <span>📍 {data.latitude.toFixed(4)}°N, {data.longitude.toFixed(4)}°E</span>
                <span>⛰ {data.elevation_m}m ASL</span>
                {data.postcode && <span>📮 {data.postcode}</span>}
              </div>
              <div className={`inline-flex items-center gap-2.5 px-5 py-3 rounded-2xl text-sm font-black ${cfg.badge} mb-6`}>
                <RiskIcon className={`w-5 h-5 ${cfg.iconColor}`} strokeWidth={2.5} />
                {cfg.label} · {cfg.tagline}
              </div>
              <p className="text-xs text-slate-400 leading-relaxed max-w-sm">{data.flood_risk.recommendation}</p>
            </div>
            <div className="flex flex-col items-center">
              <div className="bg-white/5 backdrop-blur rounded-3xl border border-white/10 p-8 w-full max-w-xs mx-auto">
                <RiskGauge percent={data.flood_risk.risk_score_percent} color={cfg.gaugeFill} track={cfg.gaugeTrack} />
                <div className="mt-4 text-center">
                  <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full text-sm font-black text-white" style={{ backgroundColor: cfg.gaugeFill }}>
                    <div className="w-2 h-2 rounded-full bg-white animate-pulse" />
                    {data.flood_risk.risk_level} Flood Risk
                  </div>
                </div>
                <div className="mt-5 px-2">
                  <div className="flex justify-between text-[9px] text-slate-500 mb-1.5 font-semibold">
                    <span>Low</span><span>Moderate</span><span>High</span><span>Critical</span>
                  </div>
                  <div className="w-full h-2 rounded-full overflow-hidden" style={{ background: 'linear-gradient(to right, #22c55e, #eab308, #f97316, #ef4444)' }}>
                    <div className="relative h-full">
                      <div className="absolute top-1/2 -translate-y-1/2 w-3 h-3 rounded-full bg-white border-2 shadow-md transition-all duration-1000"
                        style={{ left: `calc(${data.flood_risk.risk_score_percent}% - 6px)`, borderColor: cfg.gaugeFill }} />
                    </div>
                  </div>
                </div>
              </div>
              <p className="text-xs text-slate-500 mt-3 text-center">Calibrated Random Forest + SHAP · Live Telemetry</p>
            </div>
          </div>
        </div>
      </section>

      {/* ═══════════ CURRENT WEATHER OVERVIEW ═══════════ */}
      <section className="border-b border-slate-100 bg-slate-50/50">
        <div className="max-w-6xl mx-auto px-5 py-8">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h2 className="text-lg font-black text-slate-800 flex items-center gap-2">
                <CloudRain className="w-5 h-5 text-[#4CAF4F]" /> Live Weather Conditions
              </h2>
              <p className="text-xs text-slate-400 mt-0.5 flex items-center gap-2">
                <span>Source: {data.weather.source || 'Open-Meteo Forecast API'} · {data.city || 'Your Location'}</span>
                {data.weather.status === 'demo_fallback' && (
                  <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-700 font-bold text-[10px]">Demo Fallback</span>
                )}
              </p>
            </div>
            {/* Current weather badge */}
            <div className="hidden sm:flex items-center gap-2 px-3 py-2 rounded-xl bg-white border border-slate-200 shadow-sm">
              <CurWeatherIcon className="w-5 h-5 text-amber-500" />
              <div>
                <p className="text-sm font-black text-slate-800">{data.weather.temperature?.toFixed(1) ?? '--'}°C</p>
                <p className="text-[10px] text-slate-400">{curWeather.label}</p>
              </div>
            </div>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <WeatherCard icon={Thermometer} label="Temperature" value={data.weather.temperature?.toFixed(1) ?? '--'} unit="°C" accent="#ef4444" sublabel="Surface air temp" />
            <WeatherCard icon={Droplets} label="Humidity" value={data.weather.humidity ?? '--'} unit="%" accent="#3b82f6" sublabel="Relative humidity" />
            <WeatherCard icon={CloudRain} label="Rain 24h" value={data.weather.estimated_rainfall_24h?.toFixed(1) ?? '0'} unit="mm" accent="#0ea5e9" sublabel="Last 24 hours" />
            <WeatherCard icon={Wind} label="Wind Speed" value={data.weather.wind_speed?.toFixed(1) ?? '--'} unit="km/h" accent="#8b5cf6" sublabel="At 10m height" />
            <WeatherCard icon={Activity} label="River Flow" value={data.hydrology?.current_discharge_m3s?.toFixed(0) ?? '--'} unit="m³/s" accent="#f97316" sublabel="GloFAS Forecast" />
            <WeatherCard icon={TrendingUp} label="Rain 72h" value={data.weather.estimated_rainfall_72h?.toFixed(1) ?? '--'} unit="mm" accent="#06b6d4" sublabel="72-hour total" />
          </div>
        </div>
      </section>

      {/* ═══════════ 7-DAY WEATHER FORECAST ═══════════ */}
      {dailyForecast.length > 0 && (
        <section className="border-b border-slate-100">
          <div className="max-w-6xl mx-auto px-5 py-8">
            <div className="mb-5">
              <h2 className="text-lg font-black text-slate-800 flex items-center gap-2">
                <Calendar className="w-5 h-5 text-[#4CAF4F]" /> 7-Day Weather Forecast
              </h2>
              <p className="text-xs text-slate-400 mt-0.5">Temperature range and expected precipitation for {data.city || 'your area'}</p>
            </div>

            {/* Daily forecast cards */}
            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
              {dailyForecast.slice(0, 7).map((day, idx) => {
                const precip = day.precipitation_sum ?? 0;
                const hasRain = precip > 0;
                const heavyRain = precip > 20;
                return (
                  <div key={day.date}
                    className={`bg-white rounded-2xl border p-4 text-center transition-all hover:-translate-y-0.5 hover:shadow-md ${
                      heavyRain ? 'border-blue-200 bg-blue-50/30' : 'border-slate-100'
                    }`}>
                    {/* Day label */}
                    <p className="text-xs font-black text-slate-800 mb-0.5">{getDayName(day.date, idx)}</p>
                    <p className="text-[10px] text-slate-400 mb-3">{formatDate(day.date)}</p>

                    {/* Weather icon */}
                    <div className="flex justify-center mb-3">
                      {hasRain ? (
                        <div className={`w-10 h-10 rounded-xl flex items-center justify-center ${heavyRain ? 'bg-blue-100' : 'bg-slate-100'}`}>
                          <CloudRain className={`w-5 h-5 ${heavyRain ? 'text-blue-500' : 'text-slate-400'}`} />
                        </div>
                      ) : (
                        <div className="w-10 h-10 rounded-xl bg-amber-50 flex items-center justify-center">
                          <Sun className="w-5 h-5 text-amber-400" />
                        </div>
                      )}
                    </div>

                    {/* Temperature range */}
                    <div className="flex items-center justify-center gap-2 mb-2">
                      <span className="flex items-center gap-0.5 text-xs font-bold text-red-500">
                        <ArrowUp className="w-3 h-3" /> {day.temp_max?.toFixed(0) ?? '--'}°
                      </span>
                      <span className="flex items-center gap-0.5 text-xs font-bold text-blue-500">
                        <ArrowDown className="w-3 h-3" /> {day.temp_min?.toFixed(0) ?? '--'}°
                      </span>
                    </div>

                    {/* Precipitation */}
                    <div className={`text-[11px] font-bold rounded-full px-2 py-0.5 ${
                      heavyRain ? 'bg-blue-100 text-blue-700'
                      : hasRain ? 'bg-slate-100 text-slate-600'
                      : 'text-slate-400'
                    }`}>
                      {hasRain ? `${precip.toFixed(1)} mm` : 'No rain'}
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Hourly preview (next 12 hours) */}
            {hourlyForecast.length > 0 && (
              <div className="mt-5">
                <h3 className="text-sm font-bold text-slate-600 flex items-center gap-2 mb-3">
                  <Clock className="w-4 h-4 text-slate-400" /> Hourly Outlook (Next 12 Hours)
                </h3>
                <div className="bg-white rounded-2xl border border-slate-100 shadow-sm overflow-x-auto">
                  <div className="flex min-w-max">
                    {hourlyForecast.slice(0, 12).map((hr, i) => {
                      let hourLabel: string;
                      try {
                        hourLabel = new Date(hr.time).toLocaleTimeString('en-US', { hour: 'numeric', hour12: true });
                      } catch { hourLabel = hr.time; }
                      const hrPrecip = hr.precipitation ?? 0;
                      const hasRain = hrPrecip > 0;
                      return (
                        <div key={i} className={`flex flex-col items-center px-4 py-3 border-r border-slate-50 last:border-r-0 min-w-[70px] ${
                          i === 0 ? 'bg-green-50/50' : ''
                        }`}>
                          <span className={`text-[10px] font-bold mb-2 ${i === 0 ? 'text-green-600' : 'text-slate-400'}`}>
                            {i === 0 ? 'Now' : hourLabel}
                          </span>
                          {hasRain ? (
                            <CloudRain className="w-4 h-4 text-blue-400 mb-1" />
                          ) : (
                            <Sun className="w-4 h-4 text-amber-400 mb-1" />
                          )}
                          <span className="text-sm font-black text-slate-800">{hr.temperature?.toFixed(0) ?? '--'}°</span>
                          {hasRain && (
                            <span className="text-[9px] font-bold text-blue-500 mt-0.5">{hrPrecip.toFixed(1)}mm</span>
                          )}
                          <span className="text-[9px] text-slate-400 mt-0.5">{hr.humidity ?? '--'}%</span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>
            )}
          </div>
        </section>
      )}

      {/* ═══════════ REAL-TIME MAP ═══════════ */}
      <section className="border-b border-slate-100 bg-slate-50/50">
        <div className="max-w-6xl mx-auto px-5 py-8">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h2 className="text-lg font-black text-slate-800 flex items-center gap-2">
                <Navigation className="w-5 h-5 text-[#4CAF4F]" />
                Real-Time Location Map
              </h2>
              <p className="text-xs text-slate-400 mt-0.5">
                OpenStreetMap · {locationSource === 'search' ? 'Searched' : 'Your GPS'} location at {data.latitude.toFixed(4)}°N, {data.longitude.toFixed(4)}°E
              </p>
            </div>
            {/* Quick risk + explanation badge on the map section */}
            <div className={`hidden sm:flex items-center gap-2 px-3 py-2 rounded-xl ${cfg.bgLight} ${cfg.border} border`}>
              <RiskIcon className={`w-4 h-4 ${cfg.iconColor}`} strokeWidth={2.5} />
              <span className="text-xs font-black text-slate-700">{data.flood_risk.risk_level} Risk</span>
              <span className="text-xs text-slate-400">·</span>
              <span className="text-xs font-bold" style={{ color: cfg.gaugeFill }}>{data.flood_risk.risk_score_percent}%</span>
            </div>
          </div>

          {/* Large interactive map with real-time conditions */}
          <div className="rounded-2xl overflow-hidden border border-slate-200 shadow-md">
            <RealTimeMap
              lat={data.latitude} lon={data.longitude}
              riskLevel={data.flood_risk.risk_level}
              city={data.city || data.district || 'Selected Location'}
              elevationM={data.elevation_m}
              weather={data.weather}
              hydrology={data.hydrology}
              riskPercent={data.flood_risk.risk_score_percent}
            />
          </div>

          {/* Compact AI explanation below map */}
          <div className={`mt-4 ${cfg.bgLight} ${cfg.border} border rounded-2xl p-4`}>
            <div className="flex items-start gap-3">
              <div className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0" style={{ backgroundColor: `${cfg.gaugeFill}22` }}>
                <Zap className="w-4 h-4" style={{ color: cfg.gaugeFill }} />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-0.5">AI Explanation</p>
                <p className="text-sm text-slate-700 leading-relaxed">{data.flood_risk.explanation}</p>
              </div>
            </div>
          </div>

          {/* Compact SHAP factors in a single row */}
          <div className="grid sm:grid-cols-2 gap-3 mt-3">
            <div className="bg-white rounded-xl border border-slate-100 shadow-sm px-4 py-3">
              <h4 className="text-xs font-bold text-slate-600 flex items-center gap-1.5 mb-2">
                <AlertTriangle className="w-3 h-3 text-red-400" /> Risk Drivers
              </h4>
              {data.flood_risk.top_risk_drivers.length > 0
                ? data.flood_risk.top_risk_drivers.slice(0, 3).map((d, i) => <FactorRow key={i} feature={d.feature} value={d.shap_value} type="risk" />)
                : <p className="text-xs text-slate-400">No significant risk drivers.</p>}
            </div>
            <div className="bg-white rounded-xl border border-slate-100 shadow-sm px-4 py-3">
              <h4 className="text-xs font-bold text-slate-600 flex items-center gap-1.5 mb-2">
                <CheckCircle2 className="w-3 h-3 text-green-400" /> Protective Factors
              </h4>
              {data.flood_risk.top_protective_factors.length > 0
                ? data.flood_risk.top_protective_factors.slice(0, 3).map((d, i) => <FactorRow key={i} feature={d.feature} value={d.shap_value} type="safe" />)
                : <p className="text-xs text-slate-400">No significant protective factors.</p>}
            </div>
          </div>
        </div>
      </section>

      {/* ═══════════ DISCLAIMER ═══════════ */}
      <section className="bg-amber-50 border-t border-amber-200">
        <div className="max-w-6xl mx-auto px-5 py-5 flex items-start gap-3">
          <Info className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
          <p className="text-xs text-amber-800 leading-relaxed">
            <strong>Important Notice:</strong> HydroPulse AI provides ML-assisted hydrological risk estimates for situational awareness only —
            not official government flood warnings. Always follow instructions from the{' '}
            <strong>Central Water Commission (CWC)</strong>, <strong>NDMA</strong>, and your local disaster management authorities.
            Data auto-refreshes every 10 minutes.
          </p>
        </div>
      </section>

      {/* ═══════════ FOOTER ═══════════ */}
      <footer className="bg-slate-900 text-slate-400 py-7 px-5">
        <div className="max-w-6xl mx-auto">
          <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
            <div className="flex items-center gap-2.5">
              <div className="w-7 h-7 rounded-lg bg-[#4CAF4F] flex items-center justify-center">
                <ShieldCheck className="w-4 h-4 text-white" strokeWidth={2.5} />
              </div>
              <span className="font-black text-white text-sm">HydroPulse AI</span>
              <span className="text-slate-600">·</span>
              <span className="text-xs">Real-Time Flood &amp; Weather Intelligence</span>
            </div>
            <div className="flex flex-wrap justify-center gap-4 text-xs">
              <span className="flex items-center gap-1"><Activity className="w-3 h-3 text-green-400" /> Open-Meteo API</span>
              <span className="flex items-center gap-1"><MapPin className="w-3 h-3 text-blue-400" /> OpenStreetMap</span>
              <span className="flex items-center gap-1"><BarChart3 className="w-3 h-3 text-purple-400" /> Random Forest · SHAP</span>
            </div>
          </div>
          <div className="mt-4 pt-4 border-t border-slate-800 text-center text-xs text-slate-600">
            Educational &amp; Portfolio Project · Not an official flood warning service · © {new Date().getFullYear()} HydroPulse AI
          </div>
        </div>
      </footer>
    </div>
  );
}
