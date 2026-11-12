/**
 * Realistic demand forecasting mock dataset.
 * Simulates operational outputs from a PyTorch LSTM model trained on restaurant consumption data.
 */

export const mockForecastMetrics = {
  modelAccuracyMae: 1.2,
  unit: "kg",
  maeTrend: -0.3,
  forecastHorizonDays: 7,
  predictedAnomaliesCount: 2,
  anomalyTrend: 1,
  modelArchitecture: "PyTorch 2-Layer LSTM with Attention",
  trainingEpochs: 150,
  confidenceInterval: "94.8%",
  lastTrainedDate: "2026-11-03T18:00:00Z"
};

/**
 * Global aggregated consumption forecast (Historical + AI Predicted)
 * Matching the coordinates shown in screenshot WhatsApp_Image_2026-11-01_at_21.30.50_d1623219.jpeg
 */
export const mockGlobalForecastSeries = {
  historical: [
    { date: "Oct 16", value: 42, label: "Oct 16" },
    { date: "Oct 17", value: 45, label: "Oct 17" },
    { date: "Oct 18", value: 40, label: "Oct 18" },
    { date: "Oct 19", value: 52, label: "Oct 19" },
    { date: "Oct 20", value: 68, label: "Oct 20" },
    { date: "Oct 21", value: 70, label: "Oct 21" },
    { date: "Oct 22", value: 41, label: "Oct 22" },
    { date: "Oct 23", value: 44, label: "Oct 23" },
    { date: "Oct 24", value: 46, label: "Oct 24" },
    { date: "Oct 25", value: 43, label: "Oct 25" },
    { date: "Oct 26", value: 55, label: "Oct 26" },
    { date: "Oct 27", value: 72, label: "Oct 27" },
    { date: "Oct 28", value: 75, label: "Oct 28" },
    { date: "Oct 29", value: 48, label: "Oct 29" },
    { date: "Oct 30", value: 46, label: "Oct 30" }
  ],
  predicted: [
    { date: "Oct 30", value: 46, label: "Oct 30 (Bridge)", isBridge: true },
    { date: "Oct 31", value: 45, label: "Oct 31" },
    { date: "Nov 01", value: 48, label: "Nov 01" },
    { date: "Nov 02", value: 58, label: "Nov 02" },
    { date: "Nov 03", value: 76, label: "Nov 03 (Weekend Peak)" },
    { date: "Nov 04", value: 78, label: "Nov 04 (Weekend Peak)" },
    { date: "Nov 05", value: 44, label: "Nov 05" }
  ]
};

/**
 * Product-level forecast projections and historical consumption
 */
export const mockProductForecasts = {
  "prod-001": {
    productId: "prod-001",
    productName: "Beef (Premium Tenderloin)",
    unit: "kg",
    historical: [
      { date: "Oct 24", value: 14 },
      { date: "Oct 25", value: 16 },
      { date: "Oct 26", value: 24 },
      { date: "Oct 27", value: 28 },
      { date: "Oct 28", value: 29 },
      { date: "Oct 29", value: 17 },
      { date: "Oct 30", value: 15 }
    ],
    predicted: [
      { date: "Oct 30", value: 15, isBridge: true },
      { date: "Oct 31", value: 16 },
      { date: "Nov 01", value: 18 },
      { date: "Nov 02", value: 25 },
      { date: "Nov 03", value: 31 },
      { date: "Nov 04", value: 32 },
      { date: "Nov 05", value: 16 }
    ],
    recommendedPrep: 28.5,
    confidenceScore: 96,
    anomalyDetected: false,
    reasoning: "High weekend demand projected for Prime Steak specials. Par level sufficient for weekdays but requires 10 kg reorder before Friday."
  },
  "prod-002": {
    productId: "prod-002",
    productName: "Salmon (Atlantic Fresh Fillet)",
    unit: "kg",
    historical: [
      { date: "Oct 24", value: 8 },
      { date: "Oct 25", value: 9 },
      { date: "Oct 26", value: 14 },
      { date: "Oct 27", value: 18 },
      { date: "Oct 28", value: 19 },
      { date: "Oct 29", value: 11 },
      { date: "Oct 30", value: 10 }
    ],
    predicted: [
      { date: "Oct 30", value: 10, isBridge: true },
      { date: "Oct 31", value: 11 },
      { date: "Nov 01", value: 12 },
      { date: "Nov 02", value: 17 },
      { date: "Nov 03", value: 22 },
      { date: "Nov 04", value: 21 },
      { date: "Nov 05", value: 9 }
    ],
    recommendedPrep: 16.0,
    confidenceScore: 92,
    anomalyDetected: true,
    reasoning: "Anomaly detected: Lot LOT-2026-SL-418 expires Nov 06. Recommend executing a Chef Special Salmon Dish to prevent 6 kg waste."
  },
  "prod-003": {
    productId: "prod-003",
    productName: "Cheese (Gruyere AOP Aged)",
    unit: "kg",
    historical: [
      { date: "Oct 24", value: 5 },
      { date: "Oct 25", value: 5 },
      { date: "Oct 26", value: 8 },
      { date: "Oct 27", value: 9 },
      { date: "Oct 28", value: 10 },
      { date: "Oct 29", value: 6 },
      { date: "Oct 30", value: 5 }
    ],
    predicted: [
      { date: "Oct 30", value: 5, isBridge: true },
      { date: "Oct 31", value: 5 },
      { date: "Nov 01", value: 6 },
      { date: "Nov 02", value: 8 },
      { date: "Nov 03", value: 11 },
      { date: "Nov 04", value: 10 },
      { date: "Nov 05", value: 5 }
    ],
    recommendedPrep: 8.0,
    confidenceScore: 95,
    anomalyDetected: false,
    reasoning: "Stock currently 14 kg. Expected weekly consumption is 17.5 kg. Recommend placing reorder of 10 kg by Wednesday."
  },
  "prod-004": {
    productId: "prod-004",
    productName: "Chicken Breast (Organic Free-Range)",
    unit: "kg",
    historical: [
      { date: "Oct 24", value: 12 },
      { date: "Oct 25", value: 13 },
      { date: "Oct 26", value: 18 },
      { date: "Oct 27", value: 22 },
      { date: "Oct 28", value: 24 },
      { date: "Oct 29", value: 15 },
      { date: "Oct 30", value: 14 }
    ],
    predicted: [
      { date: "Oct 30", value: 14, isBridge: true },
      { date: "Oct 31", value: 14 },
      { date: "Nov 01", value: 16 },
      { date: "Nov 02", value: 21 },
      { date: "Nov 03", value: 26 },
      { date: "Nov 04", value: 25 },
      { date: "Nov 05", value: 13 }
    ],
    recommendedPrep: 22.0,
    confidenceScore: 97,
    anomalyDetected: false,
    reasoning: "Steady consumption pattern. 40 kg current stock covers 8 days of prep safely."
  }
};

/**
 * Operational recommendations for restaurant managers.
 * Directly links inventory on-hand, predicted demand, lead time, and shortages.
 */
export const mockOperationalRecommendations = [
  {
    id: "rec-1",
    productId: "prod-001",
    productName: "Beef (Premium Tenderloin)",
    category: "Meat",
    currentStock: 32.0,
    parLevel: 25.0,
    unit: "kg",
    unitPrice: 387.5,
    predictedDemand: 48.0,
    suggestedPrep: 12.0,
    recommendedReorder: 20.0,
    shortageOrSurplus: -16.0, // Stock (32) - Demand (48) = -16 kg deficit
    status: "REORDER_NEEDED",
    urgency: "High",
    safetyBuffer: "+15%",
    leadTimeDays: 2,
    confidence: "96%",
    explanation: "Demand surges to 48 kg over the weekend. Current stock (32 kg) will be depleted by Sunday dinner service without a 20 kg restock order placed by Thursday."
  },
  {
    id: "rec-2",
    productId: "prod-002",
    productName: "Salmon (Atlantic Fresh Fillet)",
    category: "Seafood",
    currentStock: 18.0,
    parLevel: 20.0,
    unit: "kg",
    unitPrice: 455.55,
    predictedDemand: 26.0,
    suggestedPrep: 16.0,
    recommendedReorder: 15.0,
    shortageOrSurplus: -8.0,
    status: "URGENT_EXPIRING",
    urgency: "Urgent",
    safetyBuffer: "+10%",
    leadTimeDays: 1,
    confidence: "92%",
    explanation: "Lot LOT-2026-SL-418 expires in 48h. Prioritize 16 kg prep immediately for today's Chef Seafood Special, then order 15 kg for Friday delivery."
  },
  {
    id: "rec-3",
    productId: "prod-003",
    productName: "Cheese (Gruyere AOP Aged)",
    category: "Dairy",
    currentStock: 14.0,
    parLevel: 22.0,
    unit: "kg",
    unitPrice: 364.28,
    predictedDemand: 17.5,
    suggestedPrep: 8.0,
    recommendedReorder: 10.0,
    shortageOrSurplus: -3.5,
    status: "REORDER_SOON",
    urgency: "Medium",
    safetyBuffer: "+10%",
    leadTimeDays: 3,
    confidence: "95%",
    explanation: "Current 14 kg stock is below 22 kg par level. Predicted demand of 17.5 kg leaves a 3.5 kg deficit. 3-day supplier lead time requires ordering by Wednesday."
  },
  {
    id: "rec-4",
    productId: "prod-004",
    productName: "Chicken Breast (Organic)",
    category: "Meat",
    currentStock: 40.0,
    parLevel: 35.0,
    unit: "kg",
    unitPrice: 120.0,
    predictedDemand: 38.0,
    suggestedPrep: 18.0,
    recommendedReorder: 0.0,
    shortageOrSurplus: 2.0,
    status: "OPTIMAL",
    urgency: "Low",
    safetyBuffer: "+12%",
    leadTimeDays: 1,
    confidence: "97%",
    explanation: "On-hand stock (40 kg) comfortably satisfies the 38 kg predicted demand plus safety reserve. No reorder required this cycle."
  },
  {
    id: "rec-5",
    productId: "prod-008",
    productName: "Fresh Genovese Basil",
    category: "Produce",
    currentStock: 1.2,
    parLevel: 4.0,
    unit: "kg",
    unitPrice: 90.0,
    predictedDemand: 4.5,
    suggestedPrep: 3.5,
    recommendedReorder: 4.0,
    shortageOrSurplus: -3.3,
    status: "CRITICAL_SHORTAGE",
    urgency: "Critical",
    safetyBuffer: "+20%",
    leadTimeDays: 1,
    confidence: "91%",
    explanation: "Critical par shortage: 1.2 kg remaining vs 4.5 kg projected consumption. Kitchen will run out before tomorrow lunch service unless restocked today."
  },
  {
    id: "rec-6",
    productId: "prod-005",
    productName: "Arborio Risotto Rice",
    category: "Dry Goods",
    currentStock: 65.0,
    parLevel: 50.0,
    unit: "kg",
    unitPrice: 42.0,
    predictedDemand: 22.0,
    suggestedPrep: 10.0,
    recommendedReorder: 0.0,
    shortageOrSurplus: 43.0,
    status: "SURPLUS",
    urgency: "None",
    safetyBuffer: "+10%",
    leadTimeDays: 4,
    confidence: "98%",
    explanation: "Significant surplus (65 kg in dry store vs 22 kg weekly consumption). Hold all pending purchase orders to protect working capital."
  }
];

export const mockPrepRecommendations = mockOperationalRecommendations;
