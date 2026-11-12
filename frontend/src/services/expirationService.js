/**
 * Expiration and Freshness Service
 * Tracks lot-level expiration dates, refrigeration zones, and food spoilage prevention.
 */
import api from "./api.js";
import { mockExpirationLots } from "../mocks/expiration.js";

let currentMockLots = [...mockExpirationLots];

export const expirationService = {
  /**
   * Fetch all active inventory lots with expiration dates and freshness scores.
   * FastAPI Route: GET /expiration/lots
   */
  async getLots(params = {}) {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 140));
      let filtered = [...currentMockLots];
      if (params.status && params.status !== "ALL") {
        filtered = filtered.filter(l => l.status === params.status);
      }
      return { data: filtered, isMock: true };
    }

    const query = new URLSearchParams(params).toString();
    const endpoint = `/expiration/lots${query ? `?${query}` : ""}`;
    const result = await api.get(endpoint);
    return {
      data: Array.isArray(result) ? result : (result.lots || []),
      isMock: false
    };
  },

  /**
   * Get count of lots that expire in less than 48 hours.
   */
  async getUrgentCount() {
    if (api.getIsMockMode()) {
      const urgent = currentMockLots.filter(l => l.daysRemaining <= 2);
      return { count: urgent.length, isMock: true };
    }

    try {
      const result = await api.get("/expiration/urgent-count");
      return { count: result.count || 0, isMock: false };
    } catch {
      return { count: 3, isMock: false, isFallback: true };
    }
  },

  /**
   * Log ingredient waste if an item expired or was spoiled.
   * FastAPI Route: POST /expiration/waste-log
   */
  async logWaste(wasteData) {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 200));
      return {
        success: true,
        message: "Waste recorded for analytics auditing",
        isMock: true
      };
    }

    const result = await api.post("/expiration/waste-log", wasteData);
    return { success: true, data: result, isMock: false };
  }
};

export default expirationService;
