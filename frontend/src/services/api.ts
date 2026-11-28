/**
 * FloodGuard AI - API Client Service
 * Handles communication with the FastAPI backend with request timeouts.
 */

import { LocationData, UserLocationAnalysis } from '../types';

const API_BASE = (import.meta.env.VITE_API_URL || '/api').replace(/\/+$/, '');
const DEFAULT_TIMEOUT_MS = 65000; // Allows Render free-tier cold-start wakeups (~30-50s)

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

export const api = {
  async getLocations(): Promise<LocationData[]> {
    return fetchJSON<LocationData[]>('/locations');
  },

  async analyzeUserLocation(
    latitude: number,
    longitude: number,
    accuracy_m?: number
  ): Promise<UserLocationAnalysis> {
    return fetchJSON<UserLocationAnalysis>('/location/analyze-exact', {
      method: 'POST',
      body: JSON.stringify({ latitude, longitude, accuracy_m }),
    });
  },
};
