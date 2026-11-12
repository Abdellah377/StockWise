/**
 * Mock Model Evaluation Dataset
 * Realistic performance validation, residuals, anomaly detection, and metadata
 * for the PyTorch LSTM demand forecasting engine.
 */

export const mockEvaluationMetrics = {
  mae: 1.18,
  rmse: 1.64,
  r2Score: 0.924,
  mape: "6.8%",
  forecastHorizon: "7 Days",
  evaluatedPredictionsCount: 1280,
  lastEvaluationDate: "2026-11-04 02:30 UTC",
  evaluationSplit: "90-Day Holdout",
  maeTrend: -0.32, // Improvement vs prior checkpoint
  rmseTrend: -0.45,
  r2Trend: 0.038,
  isMock: true
};

export const mockActualVsPredicted = {
  global: [
    { date: "Oct 16", actual: 42.0, predicted: 43.1, residual: -1.1 },
    { date: "Oct 17", actual: 45.0, predicted: 44.2, residual: 0.8 },
    { date: "Oct 18", actual: 40.0, predicted: 41.5, residual: -1.5 },
    { date: "Oct 19", actual: 52.0, predicted: 50.8, residual: 1.2 },
    { date: "Oct 20", actual: 68.0, predicted: 65.5, residual: 2.5 },
    { date: "Oct 21", actual: 70.0, predicted: 68.4, residual: 1.6 },
    { date: "Oct 22", actual: 41.0, predicted: 42.0, residual: -1.0 },
    { date: "Oct 23", actual: 44.0, predicted: 43.2, residual: 0.8 },
    { date: "Oct 24", actual: 46.0, predicted: 45.0, residual: 1.0 },
    { date: "Oct 25", actual: 43.0, predicted: 44.8, residual: -1.8 },
    { date: "Oct 26", actual: 55.0, predicted: 53.6, residual: 1.4 },
    { date: "Oct 27", actual: 72.0, predicted: 70.2, residual: 1.8 },
    { date: "Oct 28", actual: 75.0, predicted: 73.1, residual: 1.9 },
    { date: "Oct 29", actual: 48.0, predicted: 49.5, residual: -1.5 },
    { date: "Oct 30", actual: 46.0, predicted: 46.8, residual: -0.8 }
  ],
  "prod-001": [
    { date: "Oct 24", actual: 14.0, predicted: 14.5, residual: -0.5 },
    { date: "Oct 25", actual: 16.0, predicted: 15.2, residual: 0.8 },
    { date: "Oct 26", actual: 24.0, predicted: 22.8, residual: 1.2 },
    { date: "Oct 27", actual: 28.0, predicted: 26.9, residual: 1.1 },
    { date: "Oct 28", actual: 29.0, predicted: 27.6, residual: 1.4 },
    { date: "Oct 29", actual: 17.0, predicted: 17.8, residual: -0.8 },
    { date: "Oct 30", actual: 15.0, predicted: 15.4, residual: -0.4 }
  ],
  "prod-002": [
    { date: "Oct 24", actual: 8.0, predicted: 8.4, residual: -0.4 },
    { date: "Oct 25", actual: 9.0, predicted: 8.7, residual: 0.3 },
    { date: "Oct 26", actual: 14.0, predicted: 13.1, residual: 0.9 },
    { date: "Oct 27", actual: 18.0, predicted: 17.0, residual: 1.0 },
    { date: "Oct 28", actual: 19.0, predicted: 17.9, residual: 1.1 },
    { date: "Oct 29", actual: 11.0, predicted: 11.6, residual: -0.6 },
    { date: "Oct 30", actual: 10.0, predicted: 10.5, residual: -0.5 }
  ],
  "prod-003": [
    { date: "Oct 24", actual: 5.0, predicted: 5.2, residual: -0.2 },
    { date: "Oct 25", actual: 5.0, predicted: 4.9, residual: 0.1 },
    { date: "Oct 26", actual: 8.0, predicted: 7.6, residual: 0.4 },
    { date: "Oct 27", actual: 9.0, predicted: 8.7, residual: 0.3 },
    { date: "Oct 28", actual: 10.0, predicted: 9.5, residual: 0.5 },
    { date: "Oct 29", actual: 6.0, predicted: 6.3, residual: -0.3 },
    { date: "Oct 30", actual: 5.0, predicted: 5.1, residual: -0.1 }
  ],
  "prod-004": [
    { date: "Oct 24", actual: 12.0, predicted: 12.6, residual: -0.6 },
    { date: "Oct 25", actual: 13.0, predicted: 12.8, residual: 0.2 },
    { date: "Oct 26", actual: 18.0, predicted: 17.1, residual: 0.9 },
    { date: "Oct 27", actual: 22.0, predicted: 20.8, residual: 1.2 },
    { date: "Oct 28", actual: 24.0, predicted: 22.9, residual: 1.1 },
    { date: "Oct 29", actual: 15.0, predicted: 15.7, residual: -0.7 },
    { date: "Oct 30", actual: 14.0, predicted: 14.3, residual: -0.3 }
  ]
};

export const mockHorizonPerformance = [
  {
    horizonDays: 3,
    label: "3 Days",
    mae: 0.74,
    rmse: 1.05,
    r2Score: 0.958,
    mape: "4.2%",
    reliability: "High",
    reliabilityScore: 96
  },
  {
    horizonDays: 7,
    label: "7 Days (Baseline)",
    mae: 1.18,
    rmse: 1.64,
    r2Score: 0.924,
    mape: "6.8%",
    reliability: "Optimal",
    reliabilityScore: 92
  },
  {
    horizonDays: 14,
    label: "14 Days",
    mae: 1.82,
    rmse: 2.51,
    r2Score: 0.846,
    mape: "11.4%",
    reliability: "Moderate",
    reliabilityScore: 82
  }
];

export const mockIngredientErrors = [
  {
    ingredientId: "prod-001",
    name: "Beef (Premium Tenderloin)",
    category: "Meat",
    mae: 0.92,
    rmse: 1.34,
    r2Score: 0.946,
    evaluatedSamples: 320
  },
  {
    ingredientId: "prod-002",
    name: "Salmon (Atlantic Fresh)",
    category: "Seafood",
    mae: 0.78,
    rmse: 1.12,
    r2Score: 0.932,
    evaluatedSamples: 280
  },
  {
    ingredientId: "prod-003",
    name: "Cheese (Gruyere AOP)",
    category: "Dairy",
    mae: 0.54,
    rmse: 0.81,
    r2Score: 0.961,
    evaluatedSamples: 300
  },
  {
    ingredientId: "prod-004",
    name: "Chicken Breast (Organic)",
    category: "Meat",
    mae: 1.15,
    rmse: 1.58,
    r2Score: 0.928,
    evaluatedSamples: 380
  }
];

export const mockResidualDistribution = [
  { bin: "-3 to -2 kg", count: 64, percentage: 5 },
  { bin: "-2 to -1 kg", count: 230, percentage: 18 },
  { bin: "-1 to 0 kg", count: 410, percentage: 32 },
  { bin: "0 to +1 kg", count: 358, percentage: 28 },
  { bin: "+1 to +2 kg", count: 166, percentage: 13 },
  { bin: "+2 to +3 kg", count: 52, percentage: 4 }
];

export const mockDetectedAnomalies = [
  {
    id: "anom-001",
    ingredient: "Salmon (Atlantic Fresh Fillet)",
    category: "Seafood",
    detectionDate: "Nov 02, 2026",
    actualConsumption: 24.5,
    expectedConsumption: 12.0,
    unit: "kg",
    deviationKg: "+12.5 kg",
    deviationPercent: "+104%",
    severity: "HIGH",
    status: "CONFIRMED_EVENT",
    explanation: "Unscheduled Chef seafood weekend special caused 2x demand spike beyond seasonal trend."
  },
  {
    id: "anom-002",
    ingredient: "Fresh Genovese Basil",
    category: "Produce",
    detectionDate: "Oct 28, 2026",
    actualConsumption: 0.4,
    expectedConsumption: 2.8,
    unit: "kg",
    deviationKg: "-2.4 kg",
    deviationPercent: "-85%",
    severity: "MEDIUM",
    status: "SUPPLIER_SHORTAGE",
    explanation: "Kitchen stockout during prep service forced culinary team to substitute dried herbs."
  },
  {
    id: "anom-003",
    ingredient: "Beef (Premium Tenderloin)",
    category: "Meat",
    detectionDate: "Oct 21, 2026",
    actualConsumption: 38.0,
    expectedConsumption: 22.0,
    unit: "kg",
    deviationKg: "+16.0 kg",
    deviationPercent: "+72%",
    severity: "HIGH",
    status: "CATERING_EVENT",
    explanation: "Unscheduled corporate banquet reservation for 45 covers booked 24h prior."
  }
];

export const mockModelInfo = {
  modelName: "StockWise-LSTM-Forecaster",
  modelType: "PyTorch 2-Layer Bidirectional LSTM with Multi-Head Attention",
  modelVersion: "v2.4.1-prod",
  trainingDate: "2026-11-03 18:00 UTC",
  lastEvaluationDate: "2026-11-04 02:30 UTC",
  trainingDatasetSize: "48,200 daily restaurant records (24 months)",
  evaluationDatasetSize: "3,600 records (90-day out-of-sample holdout)",
  lossFunction: "Smooth L1 (Huber) + Mean Absolute Error",
  hiddenUnits: 128,
  dropoutRate: 0.2,
  learningRate: "0.001 (AdamW with Cosine Annealing)",
  earlyStoppingEpoch: 112
};
