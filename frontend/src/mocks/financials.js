/**
 * Realistic financial analytics dataset for StockWise.
 * Replicates the figures and charts shown in screenshots WhatsApp_Image_2026-11-01_at_21.31.07_952ba871.jpeg,
 * WhatsApp_Image_2026-11-01_at_21.31.49_54e84f66.jpeg, and WhatsApp_Image_2026-11-01_at_21.31.50_223bd875.jpeg.
 */
export const mockFinancialOverview = {
  currency: "MAD",
  totalInventoryValue: 12450,
  inventoryValueTrend: 2.4, // +2.4% vs last period
  moneyConsumedMtd: 45200,
  moneyConsumedTrend: -1.1, // -1.1% vs last period
  predictedSpend7Days: 8400,
  predictedSpendTrend: 4.2, // vs last period
  budgetRemainingMtd: 14800,
  targetFoodCostPercentage: 29.5,
  currentFoodCostPercentage: 28.2,
  costSavingsEstimated: 3450 // savings from waste prevention
};

/**
 * Daily Cost of Goods Consumed (Oct 20 - Oct 29)
 * Values mapped to the exact bar heights shown in WhatsApp_Image_2026-11-01_at_21.31.49_54e84f66.jpeg
 */
export const mockDailyCogs = [
  { date: "Oct 20", cost: 3200, formatted: "3.2k", protein: 1800, produce: 600, dairy: 500, other: 300 },
  { date: "Oct 21", cost: 2100, formatted: "2.1k", protein: 1100, produce: 450, dairy: 350, other: 200 },
  { date: "Oct 22", cost: 2300, formatted: "2.3k", protein: 1250, produce: 500, dairy: 350, other: 200 },
  { date: "Oct 23", cost: 2450, formatted: "2.5k", protein: 1350, produce: 550, dairy: 350, other: 200 },
  { date: "Oct 24", cost: 2200, formatted: "2.2k", protein: 1200, produce: 480, dairy: 320, other: 200 },
  { date: "Oct 25", cost: 3800, formatted: "3.8k", protein: 2200, produce: 750, dairy: 550, other: 300 },
  { date: "Oct 26", cost: 4200, formatted: "4.2k", protein: 2500, produce: 800, dairy: 600, other: 300 },
  { date: "Oct 27", cost: 4500, formatted: "4.5k", protein: 2700, produce: 850, dairy: 650, other: 300 },
  { date: "Oct 28", cost: 2600, formatted: "2.6k", protein: 1450, produce: 550, dairy: 400, other: 200 },
  { date: "Oct 29", cost: 2400, formatted: "2.4k", protein: 1300, produce: 500, dairy: 400, other: 200 }
];

/**
 * Top Spenders (MTD)
 * Exactly matching items, percentages, and icons in WhatsApp_Image_2026-11-01_at_21.31.50_223bd875.jpeg
 */
export const mockTopSpenders = [
  {
    id: "spend-1",
    name: "Beef (Premium)",
    category: "Meat",
    spent: 12400,
    percentage: 28,
    emoji: "🥩",
    unit: "kg",
    consumedQty: 32.0,
    avgPrice: 387.5
  },
  {
    id: "spend-2",
    name: "Salmon",
    category: "Seafood",
    spent: 8200,
    percentage: 18,
    emoji: "🐟",
    unit: "kg",
    consumedQty: 18.0,
    avgPrice: 455.5
  },
  {
    id: "spend-3",
    name: "Cheese (Gruyere)",
    category: "Dairy",
    spent: 5100,
    percentage: 11,
    emoji: "🧀",
    unit: "kg",
    consumedQty: 14.0,
    avgPrice: 364.2
  },
  {
    id: "spend-4",
    name: "Chicken Breast",
    category: "Meat",
    spent: 4800,
    percentage: 10,
    emoji: "🍗",
    unit: "kg",
    consumedQty: 40.0,
    avgPrice: 120.0
  }
];

export const mockCostCategoryBreakdown = [
  { category: "Meat & Poultry", spent: 17200, percentage: 38, color: "#059669" },
  { category: "Seafood", spent: 8200, percentage: 18, color: "#0284C7" },
  { category: "Dairy & Cheese", spent: 7800, percentage: 17, color: "#D97706" },
  { category: "Fresh Produce", spent: 5800, percentage: 13, color: "#10B981" },
  { category: "Dry Goods & Pantry", spent: 4200, percentage: 9, color: "#6366F1" },
  { category: "Specialty Oils & Spices", spent: 2000, percentage: 5, color: "#EC4899" }
];
