export type RiskLevel = 'Low' | 'Moderate' | 'High' | 'Critical';

export interface LocationData {
  id: string;
  name: string;
  state: string;
  river_basin: string;
  latitude: number;
  longitude: number;
  elevation: number;
  slope: number;
  distance_to_river: number;
  drainage_capacity_index: number;
  urban_density_imperviousness: number;
  historical_flood_frequency: number;
  current_risk_level?: RiskLevel;
  current_risk_color?: string;
  current_probability?: number;
}

export interface FeatureContribution {
  feature: string;
  shap_value: number;
  actual_value?: number;
  direction: 'increases_risk' | 'decreases_risk' | 'neutral';
}

export interface DailyForecast {
  date: string;
  temp_max: number;
  temp_min: number;
  precipitation_sum: number;
}

export interface HourlyForecast {
  time: string;
  temperature: number;
  precipitation: number;
  humidity: number;
}

export interface WeatherData {
  source: string;
  status: string;
  retrieved_at: string;
  latitude: number;
  longitude: number;
  temperature: number;
  humidity: number;
  current_precipitation: number;
  wind_speed: number;
  surface_pressure?: number;
  weather_code?: number;
  estimated_rainfall_24h?: number;
  estimated_rainfall_72h?: number;
  estimated_rainfall_7d?: number;
  soil_moisture?: number;
  daily_forecast?: DailyForecast[];
  hourly_forecast?: HourlyForecast[];
  units: Record<string, string>;
}

export interface DischargeData {
  source: string;
  status: string;
  retrieved_at: string;
  latitude: number;
  longitude: number;
  current_discharge_m3s: number;
  daily_discharge_forecast?: Array<{
    date: string;
    discharge: number | null;
  }>;
  units: string;
}

export interface UserLocationAnalysis {
  latitude: number;
  longitude: number;
  elevation_m: number;
  full_address: string;
  city: string;
  district: string;
  state: string;
  country: string;
  postcode?: string;
  weather: WeatherData;
  hydrology: DischargeData;
  flood_risk: {
    prediction: number;
    flood_probability: number;
    risk_score_percent: number;
    risk_level: RiskLevel;
    risk_color: string;
    recommendation: string;
    explanation: string;
    top_risk_drivers: FeatureContribution[];
    top_protective_factors: FeatureContribution[];
  };
}
