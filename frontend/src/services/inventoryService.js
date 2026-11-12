/**
 * Inventory Service
 * Manages product catalogue, par levels, stock status, alerts, and reorder suggestions.
 * Fully interchangeable between FastAPI endpoints and mock data.
 */
import api from "./api.js";
import { mockProducts, mockAlerts } from "../mocks/products.js";

// In-memory state for mock updates during session
let currentMockProducts = [...mockProducts];
let currentMockAlerts = [...mockAlerts];

export const inventoryService = {
  /**
   * Fetch all inventory products with par levels, current stock, and expiration dates.
   * FastAPI Route: GET /products
   */
  async getProducts(params = {}) {
    if (api.getIsMockMode()) {
      // Simulate brief network latency for realistic feel
      await new Promise(r => setTimeout(r, 180));
      let filtered = [...currentMockProducts];
      
      if (params.category && params.category !== "ALL") {
        filtered = filtered.filter(p => p.category.toLowerCase() === params.category.toLowerCase());
      }
      if (params.search) {
        const q = params.search.toLowerCase();
        filtered = filtered.filter(p => p.name.toLowerCase().includes(q) || p.sku.toLowerCase().includes(q));
      }
      if (params.status && params.status !== "ALL") {
        filtered = filtered.filter(p => p.status === params.status);
      }
      return {
        data: filtered,
        total: filtered.length,
        isMock: true
      };
    }

    const query = new URLSearchParams(params).toString();
    const endpoint = `/products${query ? `?${query}` : ""}`;
    const result = await api.get(endpoint);
    return {
      data: Array.isArray(result) ? result : (result.data || result.products || []),
      total: result.total || (Array.isArray(result) ? result.length : 0),
      isMock: false
    };
  },

  /**
   * Get single product details by ID.
   * FastAPI Route: GET /products/{id}
   */
  async getProductById(id) {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 120));
      const product = currentMockProducts.find(p => p.id === id);
      if (!product) throw new Error(`Product with ID ${id} not found in inventory.`);
      return { data: product, isMock: true };
    }

    const result = await api.get(`/products/${id}`);
    return { data: result, isMock: false };
  },

  /**
   * Fetch low stock, critical, and expiration alerts.
   * FastAPI Route: GET /inventory-alerts
   */
  async getAlerts() {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 150));
      return { data: currentMockAlerts, isMock: true };
    }

    const result = await api.get("/inventory-alerts");
    return {
      data: Array.isArray(result) ? result : (result.alerts || []),
      isMock: false
    };
  },

  /**
   * Submit reorder suggestions to the backend.
   * FastAPI Route: POST /reorder-suggestion
   */
  async createReorder(reorderData) {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 300));
      const newOrder = {
        orderId: `PO-${Date.now().toString().slice(-5)}`,
        status: "CONFIRMED",
        createdAt: new Date().toISOString(),
        ...reorderData
      };

      // Optimistically update mock stock level
      currentMockProducts = currentMockProducts.map(p => {
        if (p.id === reorderData.productId) {
          return {
            ...p,
            currentStock: Number((p.currentStock + Number(reorderData.quantity || 0)).toFixed(1)),
            status: "IN_STOCK"
          };
        }
        return p;
      });

      return {
        success: true,
        data: newOrder,
        message: `Purchase order submitted successfully for ${reorderData.productName}`,
        isMock: true
      };
    }

    const result = await api.post("/reorder-suggestion", reorderData);
    return { success: true, data: result, isMock: false };
  },

  /**
   * Adjust or log ingredient stock count.
   * FastAPI Route: PUT /products/{id}/stock
   */
  async adjustStock(productId, newStock, reason = "Manual Count") {
    if (api.getIsMockMode()) {
      await new Promise(r => setTimeout(r, 200));
      currentMockProducts = currentMockProducts.map(p => {
        if (p.id === productId) {
          const status = newStock <= p.parLevel * 0.4 ? "CRITICAL" : newStock <= p.parLevel ? "LOW_STOCK" : "IN_STOCK";
          return { ...p, currentStock: Number(newStock), status };
        }
        return p;
      });
      return { success: true, isMock: true };
    }

    const result = await api.put(`/products/${productId}/stock`, {
      stock: newStock,
      reason
    });
    return { success: true, data: result, isMock: false };
  }
};

export default inventoryService;
