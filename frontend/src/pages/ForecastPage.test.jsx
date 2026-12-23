import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";

import ForecastPage from "./ForecastPage.jsx";


describe("demand forecast page", () => {
  it("renders the single V6 workflow without a history-source selector", () => {
    const html = renderToStaticMarkup(<ForecastPage />);
    expect(html).toContain("Generate an estimate");
    expect(html).toContain("Ingredient");
    expect(html).toContain("Generate estimate");
    expect(html).not.toMatch(/History source/i);
    expect(html).not.toMatch(/Recorded daily consumption/i);
    expect(html).not.toMatch(/Quantities I enter/i);
    expect(html).not.toMatch(/Demonstration dataset/i);
    expect(html).not.toMatch(/original LSTM/i);
  });
});
