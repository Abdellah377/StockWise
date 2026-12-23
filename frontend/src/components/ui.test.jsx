import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";

import { Bars } from "./ui.jsx";


describe("bar chart", () => {
  it("renders no colored bar for a zero quantity but keeps the date and value", () => {
    const html = renderToStaticMarkup(
      <Bars
        items={[
          { label: "01-05", value: 6.714, display: "6.714 kg" },
          { label: "01-06", value: 0, display: "0 kg" },
        ]}
      />
    );
    const widths = [...html.matchAll(/width:\s*([^;"]+)/g)].map((match) => match[1].trim());
    expect(widths).toHaveLength(2);
    expect(widths[0]).not.toBe("0%");
    expect(widths[1]).toBe("0%");
    expect(html).toContain("01-06");
    expect(html).toContain("0 kg");
  });
});
