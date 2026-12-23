import api from "./api.js";

const modelTimeout = { timeout: 180000 };

export const ingredientsApi = {
  list: () => api.get("/api/ingredients"),
  create: (body) => api.post("/api/ingredients", body),
  update: (id, body) => api.put(`/api/ingredients/${id}`, body),
  remove: (id) => api.delete(`/api/ingredients/${id}`),
};

export const servicesApi = {
  list: () => api.get("/api/services"),
  create: (body) => api.post("/api/services", body),
  update: (id, body) => api.put(`/api/services/${id}`, body),
  remove: (id) => api.delete(`/api/services/${id}`),
};

// Dishes and sales still require a service row. The interface never asks the
// user to choose Breakfast, Lunch, or Dinner. New dishes use this named row,
// found or created through the existing services API. A sale copies the
// service already stored on the selected dish.
export const INTERNAL_SERVICE_NAME = "Restaurant";

export async function ensureInternalService() {
  const services = await servicesApi.list();
  const existing = (services || []).find(
    (service) => service.name.trim().toLowerCase() === INTERNAL_SERVICE_NAME.toLowerCase()
  );
  if (existing) return existing;
  return servicesApi.create({
    name: INTERNAL_SERVICE_NAME,
    description: "Internal link required by dishes and sales. Not a meal period.",
  });
}

export const dishesApi = {
  list: () => api.get("/api/plats"),
  create: (body) => api.post("/api/plats", body),
  update: (id, body) => api.put(`/api/plats/${id}`, body),
  remove: (id) => api.delete(`/api/plats/${id}`),
};

export const recipesApi = {
  list: () => api.get("/api/recettes"),
  create: (body) => api.post("/api/recettes", body),
  ingredients: (id) => api.get(`/api/recettes/${id}/ingredients`),
  addIngredient: (id, body) => api.post(`/api/recettes/${id}/ingredients`, body),
  remove: (id) => api.delete(`/api/recettes/${id}`),
};

export const salesApi = {
  list: () => api.get("/api/ventes"),
  create: (body) => api.post("/api/ventes", body),
  cancel: (id) => api.post(`/api/ventes/${id}/annulation`, {}),
};

export const consumptionApi = {
  theoreticalForSale: (saleId) => api.get(`/api/consommations/theoriques/vente/${saleId}`),
  records: () => api.get("/api/consommations/reelles"),
  record: (body) => api.post("/api/consommations/reelles", body),
};

export const stockApi = {
  list: () => api.get("/api/stocks"),
  movements: () => api.get("/api/stocks/mouvements"),
  low: () => api.get("/api/stocks/faibles"),
  entry: (body) => api.post("/api/stocks/entrees", body),
  exit: (body) => api.post("/api/stocks/sorties", body),
};

export const lotsApi = {
  list: () => api.get("/api/lots"),
  expiring: () => api.get("/api/lots/proches-expiration"),
  expired: () => api.get("/api/lots/expires"),
  create: (body) => api.post("/api/lots", body),
  update: (id, body) => api.put(`/api/lots/${id}`, body),
  remove: (id) => api.delete(`/api/lots/${id}`),
  modelProduct: (id) => api.get(`/api/lots/${id}/model-product`, modelTimeout),
  estimate: (id, body) => api.post(`/api/lots/${id}/estimate-quality`, body, modelTimeout),
};

export const predictionsApi = {
  catalog: () => api.get("/api/predictions/catalog", modelTimeout),
  modelProduct: (ingredientId) => api.get(`/api/predictions/model-product/${ingredientId}`, modelTimeout),
  mappings: () => api.get("/api/predictions/mappings"),
  confirmMapping: (body) => api.post("/api/predictions/mappings", body, modelTimeout),
  generate: (body) => api.post("/api/predictions/generate", body, modelTimeout),
  create: (body) => api.post("/api/predictions", body),
  list: () => api.get("/api/predictions"),
  trainingReport: () => api.get("/api/predictions/training-report"),
};

export const assistantApi = {
  chat: (body, options = {}) => api.post("/api/assistant/chat", body, { timeout: 300000, ...options }),
  conversations: () => api.get("/api/assistant/conversations", { timeout: 30000 }),
  conversation: (id) => api.get(`/api/assistant/conversations/${encodeURIComponent(id)}`, { timeout: 30000 }),
  removeConversation: (id) => api.delete(`/api/assistant/conversations/${encodeURIComponent(id)}`, { timeout: 30000 }),
};

export const purchasingApi = {
  recommend: (body) => api.post("/api/optimisations/recommend", body, modelTimeout),
  generate: (body) => api.post("/api/optimisations/generate", body, modelTimeout),
  create: (body) => api.post("/api/optimisations", body),
  list: () => api.get("/api/optimisations"),
};

export const analyticsApi = {
  dashboard: () => api.get("/api/analytics/dashboard"),
  alerts: () => api.get("/api/analytics/alertes"),
};

export function qty(value) {
  if (value == null || value === "") return "—";
  const number = Number(value);
  if (!Number.isFinite(number)) return String(value);
  return new Intl.NumberFormat("en-US", { maximumFractionDigits: 3 }).format(number);
}

export function day(value) {
  if (!value) return "—";
  return String(value).slice(0, 10);
}
