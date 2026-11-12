/**
 * Model Evaluation Service
 * Interfaces with FastAPI /evaluation/* endpoints to retrieve validation metrics,
 * actual vs predicted series, error distributions, horizon reliability, and anomalies.
 * Operates in both Mock Mode and Live FastAPI mode.
 */
import api from "./api.js";
import {
  mockEvaluationMetrics,
  mockActualVsPredicted,
  mockHorizonPerformance,
  mockIngredientErrors,
  mockResidualDistribution,
  mockDetectedAnomalies,
  mockModelInfo
} from "../mocks/modelEvaluation.js";

export const modelEvaluationService = {
  /**
   * Fetch overarching model accuracy KPI metrics (MAE, RMSE, R2, etc.).
   * FastAPI Route: GET /evaluation/summary
   */
  async getSummary() {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 120));
      return { data: mockEvaluationMetrics, isMock: true };
    }

    try {
      const result = await api.get("/evaluation/summary");
      return { data: result, isMock: false };
    } catch {
      // Fallback if backend endpoint is still pending deployment
      return { data: mockEvaluationMetrics, isMock: false, isFallback: true };
    }
  },

  /**
   * Fetch actual vs predicted consumption series for an ingredient and period.
   * FastAPI Route: GET /evaluation/actual-vs-predicted?product_id={id}&period={period}
   */
  async getActualVsPredicted(productId = "global", period = "14d") {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 160));
      const series = mockActualVsPredicted[productId] || mockActualVsPredicted.global;
      return { data: series, productId, period, isMock: true };
    }

    try {
      const query = new URLSearchParams({ product_id: productId, period }).toString();
      const result = await api.get(`/evaluation/actual-vs-predicted?${query}`);
      return {
        data: Array.isArray(result) ? result : (result.series || []),
        productId,
        period,
        isMock: false
      };
    } catch {
      const fallbackSeries = mockActualVsPredicted[productId] || mockActualVsPredicted.global;
      return { data: fallbackSeries, productId, period, isMock: false, isFallback: true };
    }
  },

  /**
   * Fetch prediction error metrics broken down by ingredient and residual distribution.
   * FastAPI Route: GET /evaluation/errors
   */
  async getErrorAnalysis() {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 140));
      return {
        data: {
          ingredientErrors: mockIngredientErrors,
          residualDistribution: mockResidualDistribution
        },
        isMock: true
      };
    }

    try {
      const result = await api.get("/evaluation/errors");
      return {
        data: {
          ingredientErrors: result.ingredientErrors || mockIngredientErrors,
          residualDistribution: result.residualDistribution || mockResidualDistribution
        },
        isMock: false
      };
    } catch {
      return {
        data: {
          ingredientErrors: mockIngredientErrors,
          residualDistribution: mockResidualDistribution
        },
        isMock: false,
        isFallback: true
      };
    }
  },

  /**
   * Fetch model performance across multiple prediction horizons (3, 7, 14 days).
   * FastAPI Route: GET /evaluation/horizons
   */
  async getHorizonAnalysis() {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 120));
      return { data: mockHorizonPerformance, isMock: true };
    }

    try {
      const result = await api.get("/evaluation/horizons");
      return {
        data: Array.isArray(result) ? result : (result.horizons || mockHorizonPerformance),
        isMock: false
      };
    } catch {
      return { data: mockHorizonPerformance, isMock: false, isFallback: true };
    }
  },

  /**
   * Fetch unusual consumption anomalies identified by the model.
   * FastAPI Route: GET /evaluation/anomalies
   */
  async getAnomalies() {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 130));
      return { data: mockDetectedAnomalies, isMock: true };
    }

    try {
      const result = await api.get("/evaluation/anomalies");
      return {
        data: Array.isArray(result) ? result : (result.anomalies || []),
        isMock: false
      };
    } catch {
      return { data: mockDetectedAnomalies, isMock: false, isFallback: true };
    }
  },

  /**
   * Fetch training metadata and model version information.
   * FastAPI Route: GET /evaluation/model-info
   */
  async getModelInfo() {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 100));
      return { data: mockModelInfo, isMock: true };
    }

    try {
      const result = await api.get("/evaluation/model-info");
      return { data: result || mockModelInfo, isMock: false };
    } catch {
      return { data: mockModelInfo, isMock: false, isFallback: true };
    }
  }
};

export default modelEvaluationService;
