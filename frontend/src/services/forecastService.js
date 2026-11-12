/**
 * Demand Forecasting & Recommendations Service
 * Handles operational predictions, historical consumption, and actionable restock recommendations.
 * Integrates with FastAPI /predict, /product/{id}/history, and /recommendations endpoints.
 */
import api from "./api.js";
import {
  mockGlobalForecastSeries,
  mockProductForecasts,
  mockOperationalRecommendations
} from "../mocks/forecasts.js";

export const forecastService = {
  /**
   * Get the global aggregated daily consumption forecast (Historical + AI Predicted).
   * FastAPI Route: GET /forecast/global
   */
  async getGlobalForecast() {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 160));
      return { data: mockGlobalForecastSeries, isMock: true };
    }

    const result = await api.get("/forecast/global");
    return { data: result, isMock: false };
  },

  /**
   * Run or retrieve an LSTM PyTorch prediction for a specific product and horizon.
   * FastAPI Route: POST /predict
   * Body: { product_id: string, horizon_days: number }
   */
  async getPredictions(productId, horizonDays = 7) {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 350));
      const forecast = mockProductForecasts[productId] || {
        productId,
        productName: "Ingredient",
        unit: "kg",
        historical: mockProductForecasts["prod-001"].historical,
        predicted: mockProductForecasts["prod-001"].predicted,
        recommendedPrep: 15.0,
        confidenceScore: 94,
        anomalyDetected: false,
        reasoning: "Steady consumption profile projected across the chosen horizon."
      };

      // Filter by horizon days if requested
      const sliceCount = Math.min(Number(horizonDays) + 1, forecast.predicted.length);
      const adapted = {
        ...forecast,
        predicted: forecast.predicted.slice(0, sliceCount)
      };

      return { data: adapted, isMock: true };
    }

    const payload = {
      product_id: productId,
      horizon_days: Number(horizonDays)
    };

    const result = await api.post("/predict", payload);
    return { data: result, isMock: false };
  },

  /**
   * Fetch historical daily consumption records for a product.
   * FastAPI Route: GET /product/{id}/history
   */
  async getProductHistory(productId, days = 14) {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 150));
      const forecast = mockProductForecasts[productId] || mockProductForecasts["prod-001"];
      return { data: forecast.historical, isMock: true };
    }

    const result = await api.get(`/product/${productId}/history?days=${days}`);
    return { data: result, isMock: false };
  },

  /**
   * Fetch operational recommendations (reorder quantities, shortages, prep quantities).
   * FastAPI Route: GET /recommendations
   */
  async getRecommendations(params = {}) {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 180));
      let recs = [...mockOperationalRecommendations];
      if (params.status && params.status !== "ALL") {
        recs = recs.filter(r => r.status === params.status);
      }
      return { data: recs, isMock: true };
    }

    try {
      const query = new URLSearchParams(params).toString();
      const endpoint = `/recommendations${query ? `?${query}` : ""}`;
      const result = await api.get(endpoint);
      return {
        data: Array.isArray(result) ? result : (result.recommendations || []),
        isMock: false
      };
    } catch {
      return { data: mockOperationalRecommendations, isMock: false, isFallback: true };
    }
  },

  /**
   * Legacy alias for backward compatibility.
   */
  async getPrepRecommendations() {
    return this.getRecommendations();
  }
};

export default forecastService;
