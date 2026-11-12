import React, { useState } from "react";

export default function GlobalForecastChart({
  historical = [],
  predicted = [],
  title = "Global Consumption Forecast",
  subtitle = "Aggregated daily ingredient usage (kg)",
  unit = "kg",
  maxY = 80
}) {
  const [hoveredPoint, setHoveredPoint] = useState(null);

  // Combine points for timeline
  // Width and height of SVG canvas
  const svgWidth = 840;
  const svgHeight = 300;
  const padding = { top: 30, right: 35, bottom: 45, left: 45 };
  const chartWidth = svgWidth - padding.left - padding.right;
  const chartHeight = svgHeight - padding.top - padding.bottom;

  // Total domain of dates
  // Historical goes from index 0 to 14 (15 points)
  // Predicted continues from index 14 to 20 (7 points)
  const totalDays = historical.length + predicted.length - 1;

  const getX = (index) => {
    return padding.left + (index / (totalDays - 1)) * chartWidth;
  };

  const getY = (val) => {
    const clamped = Math.max(0, Math.min(maxY, val));
    return padding.top + chartHeight - (clamped / maxY) * chartHeight;
  };

  // Build SVG path for historical points (solid blue)
  let historicalPath = "";
  if (historical.length > 0) {
    historicalPath = historical.reduce((acc, pt, idx) => {
      const x = getX(idx);
      const y = getY(pt.value);
      return idx === 0 ? `M ${x} ${y}` : `${acc} L ${x} ${y}`;
    }, "");
  }

  // Build SVG path for predicted points (dashed orange, starts from last historical point)
  let predictedPath = "";
  if (predicted.length > 0) {
    const startIndex = historical.length - 1;
    predictedPath = predicted.reduce((acc, pt, idx) => {
      const pointIndex = startIndex + idx;
      const x = getX(pointIndex);
      const y = getY(pt.value);
      return idx === 0 ? `M ${x} ${y}` : `${acc} L ${x} ${y}`;
    }, "");
  }

  // Y-axis grid lines: 0, 20, 40, 60, 80
  const yTicks = [0, 20, 40, 60, 80];

  // Key X-axis dates matching screenshot: Oct 16, Oct 18, Oct 20, Oct 22, Oct 24, Oct 26, Oct 28, Oct 30, Nov 01, Nov 04
  const displayDates = [
    { label: "Oct 16", index: 0 },
    { label: "Oct 18", index: 2 },
    { label: "Oct 20", index: 4 },
    { label: "Oct 22", index: 6 },
    { label: "Oct 24", index: 8 },
    { label: "Oct 26", index: 10 },
    { label: "Oct 28", index: 12 },
    { label: "Oct 30", index: 14 },
    { label: "Nov 01", index: 16 },
    { label: "Nov 04", index: 19 }
  ];

  return (
    <div className="bg-white rounded-2xl border border-slate-100 p-6 shadow-2xs">
      {/* Chart Header & Legend */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-6">
        <div>
          <h3 className="text-base font-bold text-slate-900">{title}</h3>
          <p className="text-xs text-slate-400 mt-0.5">{subtitle}</p>
        </div>

        <div className="flex items-center gap-5 text-xs font-medium text-slate-600">
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-[#2563EB]" />
            <span>Historical</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-[#EA580C]" />
            <span>AI Predicted</span>
          </div>
        </div>
      </div>

      {/* SVG Canvas */}
      <div className="relative w-full overflow-x-auto">
        <svg
          viewBox={`0 0 ${svgWidth} ${svgHeight}`}
          className="w-full h-auto min-w-[620px] select-none"
        >
          {/* Horizontal Grid lines */}
          {yTicks.map((tick) => {
            const y = getY(tick);
            return (
              <g key={tick} className="text-slate-300">
                <line
                  x1={padding.left}
                  y1={y}
                  x2={svgWidth - padding.right}
                  y2={y}
                  stroke="#E2E8F0"
                  strokeWidth="1"
                  strokeDasharray={tick === 0 ? "none" : "3 3"}
                />
                <text
                  x={padding.left - 12}
                  y={y + 4}
                  textAnchor="end"
                  className="text-[11px] font-mono fill-slate-400"
                >
                  {tick}
                </text>
              </g>
            );
          })}

          {/* Solid Blue Line: Historical Usage */}
          {historicalPath && (
            <path
              d={historicalPath}
              fill="none"
              stroke="#2563EB"
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}

          {/* Dashed Orange Line: AI Predictions */}
          {predictedPath && (
            <path
              d={predictedPath}
              fill="none"
              stroke="#EA580C"
              strokeWidth="2.5"
              strokeDasharray="5 5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}

          {/* Historical Data Node Dots */}
          {historical.map((pt, idx) => {
            const x = getX(idx);
            const y = getY(pt.value);
            const isHovered = hoveredPoint && hoveredPoint.type === "historical" && hoveredPoint.index === idx;
            return (
              <circle
                key={`hist-${idx}`}
                cx={x}
                cy={y}
                r={isHovered ? 5 : 3}
                fill="#2563EB"
                className="cursor-pointer transition-all"
                onMouseEnter={() =>
                  setHoveredPoint({
                    type: "historical",
                    index: idx,
                    date: pt.date,
                    value: pt.value,
                    x,
                    y
                  })
                }
                onMouseLeave={() => setHoveredPoint(null)}
              />
            );
          })}

          {/* AI Predicted Data Node Dots */}
          {predicted.map((pt, idx) => {
            const pointIndex = historical.length - 1 + idx;
            const x = getX(pointIndex);
            const y = getY(pt.value);
            const isHovered = hoveredPoint && hoveredPoint.type === "predicted" && hoveredPoint.index === idx;
            return (
              <circle
                key={`pred-${idx}`}
                cx={x}
                cy={y}
                r={isHovered ? 5.5 : 3.5}
                fill="#EA580C"
                className="cursor-pointer transition-all"
                onMouseEnter={() =>
                  setHoveredPoint({
                    type: "predicted",
                    index: idx,
                    date: pt.date,
                    value: pt.value,
                    x,
                    y,
                    isBridge: pt.isBridge
                  })
                }
                onMouseLeave={() => setHoveredPoint(null)}
              />
            );
          })}

          {/* X-axis tick labels */}
          {displayDates.map((item) => {
            if (item.index >= totalDays) return null;
            const x = getX(item.index);
            return (
              <text
                key={item.label}
                x={x}
                y={svgHeight - 14}
                textAnchor="middle"
                className="text-[11px] font-sans fill-slate-400 font-medium"
              >
                {item.label}
              </text>
            );
          })}
        </svg>

        {/* Hover Tooltip Overlay */}
        {hoveredPoint && (
          <div
            className="absolute z-10 pointer-events-none -translate-x-1/2 -translate-y-full mb-2 bg-slate-900 text-white rounded-lg px-2.5 py-1.5 text-xs shadow-md"
            style={{
              left: `${(hoveredPoint.x / svgWidth) * 100}%`,
              top: `${(hoveredPoint.y / svgHeight) * 100}%`
            }}
          >
            <div className="font-semibold text-[11px] text-slate-300">
              {hoveredPoint.date}
            </div>
            <div className="font-bold flex items-center gap-1.5 mt-0.5">
              <span className={`w-2 h-2 rounded-full ${hoveredPoint.type === "historical" ? "bg-blue-400" : "bg-orange-400"}`} />
              <span>
                {hoveredPoint.type === "historical" ? "Recorded: " : "AI Forecast: "}
                <span className="font-mono">{hoveredPoint.value}</span> {unit}
              </span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
