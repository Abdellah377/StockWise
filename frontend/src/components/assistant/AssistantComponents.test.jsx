import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";

import AssistantComponent from "./AssistantComponents.jsx";
import DemandForecastCard from "./DemandForecastCard.jsx";

const forecast = {
  ingredient_name: "Tomato",
  unit: "kg",
  forecast_start_date: "2026-01-01",
  weekly_total: 49.176,
  model_version: "lstm-demand-v6-multi-core",
  provenance: "simulation",
  daily_predictions: [
    { date: "2026-01-01", quantity: 7.721 },
    { date: "2026-01-02", quantity: 8.948 },
    { date: "2026-01-03", quantity: 9.928 },
    { date: "2026-01-04", quantity: 9.187 },
    { date: "2026-01-05", quantity: 6.714 },
    { date: "2026-01-06", quantity: 0 },
    { date: "2026-01-07", quantity: 6.678 },
  ],
};


describe("assistant generative UI", () => {
  it("renders the exact forecast values and a zero-length bar for the closure day", () => {
    const html = renderToStaticMarkup(<DemandForecastCard forecast={forecast} />);
    expect(html).toContain("Tomato");
    expect(html).toContain("49.176");
    expect(html).toContain("Simulation data");
    expect(html).toContain("01-06");
    expect(html).toContain("0 kg");
    const widths = [...html.matchAll(/width:\s*([^;"]+)/g)].map((match) => match[1].trim());
    expect(widths[5]).toBe("0%");
  });

  it("renders a purchasing plan with its summary", () => {
    const html = renderToStaticMarkup(
      <AssistantComponent
        component={{
          type: "purchasing_plan",
          id: "plan-1",
          data: {
            simulation: true,
            forecast_start_date: "2026-01-01",
            delivery_date: "2026-01-02",
            summary: {
              ingredients_considered: 41,
              ingredients_calculated: 41,
              ingredients_skipped: 0,
              purchase_needed_count: 37,
              estimated_total_cost: 9634.14,
              currency: "MAD",
              quantities_note: "Quantities stay in each unit.",
            },
            items: [
              {
                ingredient_name: "Tomato",
                unit: "kg",
                predicted_demand: 49.176,
                usable_stock: 8.852,
                safety_stock: 0,
                recommended_quantity: 40.324,
                purchase_needed: true,
                delivery_date: "2026-01-02",
                estimated_cost: 340.74,
              },
            ],
          },
        }}
      />
    );
    expect(html).toContain("Purchasing plan");
    expect(html).toContain("9,634.14");
    expect(html).toContain("40.324");
    expect(html).toContain("Simulation data");
  });

  it("ignores unknown component types", () => {
    const html = renderToStaticMarkup(
      <AssistantComponent component={{ type: "evil_jsx", id: "x", data: { code: "alert(1)" } }} />
    );
    expect(html).toBe("");
  });
});
