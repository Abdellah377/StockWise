/**
 * Financial Analytics Service
 * Provides inventory valuation, Daily Cost of Goods Consumed (COGS),
 * predicted spend projections, and top ingredient expenditures.
 */
import api from "./api.js";
import {
  mockFinancialOverview,
  mockDailyCogs,
  mockTopSpenders,
  mockCostCategoryBreakdown
} from "../mocks/financials.js";

export const financialService = {
  /**
   * Fetch overarching financial KPIs (Inventory Value, MTD Consumed, Predicted 7d Spend).
   * FastAPI Route: GET /financials/overview
   */
  async getOverview() {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 140));
      return { data: mockFinancialOverview, isMock: true };
    }

    const result = await api.get("/financials/overview");
    return { data: result, isMock: false };
  },

  /**
   * Fetch Daily Cost of Goods Consumed (COGS) time series.
   * FastAPI Route: GET /financials/daily-cogs
   */
  async getDailyCogs(days = 10) {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 160));
      return { data: mockDailyCogs.slice(-days), isMock: true };
    }

    const result = await api.get(`/financials/daily-cogs?days=${days}`);
    return {
      data: Array.isArray(result) ? result : (result.cogs || []),
      isMock: false
    };
  },

  /**
   * Fetch Top Spender ingredients (MTD).
   * FastAPI Route: GET /financials/top-spenders
   */
  async getTopSpenders() {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 130));
      return { data: mockTopSpenders, isMock: true };
    }

    const result = await api.get("/financials/top-spenders");
    return {
      data: Array.isArray(result) ? result : (result.top_spenders || []),
      isMock: false
    };
  },

  /**
   * Fetch detailed category breakdown for reports.
   * FastAPI Route: GET /financials/categories
   */
  async getCategoryBreakdown() {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 120));
      return { data: mockCostCategoryBreakdown, isMock: true };
    }

    const result = await api.get("/financials/categories");
    return { data: result, isMock: false };
  }
};

export default financialService;
