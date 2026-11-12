/**
 * Expiration and freshness tracking dataset.
 * Corresponds to the Expiration Lots entity in the MySQL schema.
 */
export const mockExpirationLots = [
  {
    lotId: "LOT-2026-SL-418",
    productId: "prod-002",
    productName: "Salmon (Atlantic Fresh Fillet)",
    category: "Seafood",
    batchQuantity: 18.0,
    unit: "kg",
    receivedDate: "2026-11-01",
    expirationDate: "2026-11-06",
    daysRemaining: 2,
    freshnessScore: 68,
    status: "URGENT",
    storageZone: "Walk-in Seafood Cooler (-1°C)",
    suggestedAction: "Feature in Weekend Chef's Special Prix Fixe"
  },
  {
    lotId: "LOT-2026-HC-619",
    productId: "prod-007",
    productName: "Heavy Cream (35% Fat)",
    category: "Dairy",
    batchQuantity: 6.0,
    unit: "L",
    receivedDate: "2026-10-27",
    expirationDate: "2026-11-06",
    daysRemaining: 2,
    freshnessScore: 62,
    status: "URGENT",
    storageZone: "Dairy Chiller (3°C)",
    suggestedAction: "Batch prep panna cotta or chowder base"
  },
  {
    lotId: "LOT-2026-BS-301",
    productId: "prod-008",
    productName: "Fresh Genovese Basil",
    category: "Produce",
    batchQuantity: 1.2,
    unit: "kg",
    receivedDate: "2026-11-02",
    expirationDate: "2026-11-05",
    daysRemaining: 1,
    freshnessScore: 45,
    status: "CRITICAL",
    storageZone: "Produce Cooler (5°C)",
    suggestedAction: "Prepare fresh pesto oil immediately"
  },
  {
    lotId: "LOT-2026-CK-804",
    productId: "prod-004",
    productName: "Chicken Breast (Organic)",
    category: "Meat",
    batchQuantity: 40.0,
    unit: "kg",
    receivedDate: "2026-11-02",
    expirationDate: "2026-11-09",
    daysRemaining: 5,
    freshnessScore: 84,
    status: "MONITOR",
    storageZone: "Walk-in Cooler 1 (1°C)",
    suggestedAction: "Standard prep rotation (FIFO)"
  },
  {
    lotId: "LOT-2026-BF-992",
    productId: "prod-001",
    productName: "Beef (Premium Tenderloin)",
    category: "Meat",
    batchQuantity: 32.0,
    unit: "kg",
    receivedDate: "2026-11-01",
    expirationDate: "2026-11-12",
    daysRemaining: 8,
    freshnessScore: 92,
    status: "OPTIMAL",
    storageZone: "Walk-in Cooler 1 (1°C)",
    suggestedAction: "Ageing and portioning as scheduled"
  },
  {
    lotId: "LOT-2026-CH-112",
    productId: "prod-003",
    productName: "Cheese (Gruyere AOP)",
    category: "Dairy",
    batchQuantity: 14.0,
    unit: "kg",
    receivedDate: "2026-10-15",
    expirationDate: "2026-11-28",
    daysRemaining: 24,
    freshnessScore: 96,
    status: "OPTIMAL",
    storageZone: "Dairy Chiller (3°C)",
    suggestedAction: "Properly sealed and wrapped"
  }
];
