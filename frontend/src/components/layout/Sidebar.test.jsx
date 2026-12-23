import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";

vi.mock("../../context/AppContext.jsx", () => ({
  useApp: () => ({
    setIsSettingsOpen: () => {},
    backendHealth: { online: true },
  }),
}));

import Sidebar from "./Sidebar.jsx";


describe("sidebar navigation", () => {
  it("places AI assistant after Dashboard and removes Training report", () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <Sidebar />
      </MemoryRouter>
    );
    const dashboard = html.indexOf("Dashboard");
    const assistant = html.indexOf("AI assistant");
    const ingredients = html.indexOf("Ingredients");
    expect(dashboard).toBeGreaterThan(-1);
    expect(assistant).toBeGreaterThan(dashboard);
    expect(ingredients).toBeGreaterThan(assistant);
    expect(html).not.toContain("Training report");
    expect(html).toContain("Demand forecast");
    expect(html).toContain("Quality life");
    expect(html).toContain("Purchasing");
  });
});
