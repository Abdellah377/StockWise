import React, { useState } from "react";
import { useApp } from "../../context/AppContext.jsx";

export default function DailyCogsChart({ data = [] }) {
  const { formatMoney } = useApp();
  const [hoveredBar, setHoveredBar] = useState(null);

  // Canvas geometry
  const svgWidth = 840;
  const svgHeight = 280;
  const padding = { top: 25, right: 30, bottom: 40, left: 50 };
  const chartWidth = svgWidth - padding.left - padding.right;
  const chartHeight = svgHeight - padding.top - padding.bottom;

  // Max scale is 6,000 MAD matching screenshot 4
  const maxY = 6000;
  const yTicks = [
    { value: 0, label: "0k" },
    { value: 1500, label: "1.5k" },
    { value: 3000, label: "3k" },
    { value: 4500, label: "4.5k" },
    { value: 6000, label: "6k" }
  ];

  const barWidth = 38;
  const totalSlots = data.length || 1;
  const slotWidth = chartWidth / totalSlots;

  return (
    <div className="bg-white rounded-2xl border border-slate-100 p-6 shadow-2xs">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-6">
        <div>
          <h3 className="text-base font-bold text-slate-900">Daily Cost of Goods Consumed</h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Cost value of ingredients used per day (MAD)
          </p>
        </div>
      </div>

      <div className="relative w-full overflow-x-auto">
        <svg
          viewBox={`0 0 ${svgWidth} ${svgHeight}`}
          className="w-full h-auto min-w-[580px] select-none"
        >
          {/* Horizontal Grid lines */}
          {yTicks.map((tick) => {
            const y = padding.top + chartHeight - (tick.value / maxY) * chartHeight;
            return (
              <g key={tick.label}>
                <line
                  x1={padding.left}
                  y1={y}
                  x2={svgWidth - padding.right}
                  y2={y}
                  stroke="#E2E8F0"
                  strokeWidth="1"
                  strokeDasharray="3 3"
                />
                <text
                  x={padding.left - 12}
                  y={y + 4}
                  textAnchor="end"
                  className="text-[11px] font-mono fill-slate-400"
                >
                  {tick.label}
                </text>
              </g>
            );
          })}

          {/* Vertical Green Bars */}
          {data.map((item, index) => {
            const barHeight = (item.cost / maxY) * chartHeight;
            const x = padding.left + index * slotWidth + (slotWidth - barWidth) / 2;
            const y = padding.top + chartHeight - barHeight;
            const isHovered = hoveredBar && hoveredBar.date === item.date;

            return (
              <g
                key={item.date}
                className="cursor-pointer transition-opacity"
                onMouseEnter={() =>
                  setHoveredBar({
                    ...item,
                    x: x + barWidth / 2,
                    y
                  })
                }
                onMouseLeave={() => setHoveredBar(null)}
              >
                {/* Background hover bar column highlight */}
                {isHovered && (
                  <rect
                    x={padding.left + index * slotWidth}
                    y={padding.top}
                    width={slotWidth}
                    height={chartHeight}
                    fill="#F1F5F9"
                    opacity="0.6"
                    rx="4"
                  />
                )}

                {/* The Green Bar (Emerald #059669 / #10B981) */}
                <rect
                  x={x}
                  y={y}
                  width={barWidth}
                  height={barHeight}
                  fill={isHovered ? "#047857" : "#059669"}
                  rx="4"
                  className="transition-colors duration-150"
                />

                {/* Date Label on X-axis */}
                <text
                  x={x + barWidth / 2}
                  y={svgHeight - 12}
                  textAnchor="middle"
                  className="text-[11px] font-sans fill-slate-400 font-medium"
                >
                  {item.date}
                </text>
              </g>
            );
          })}
        </svg>

        {/* Hover Tooltip Overlay */}
        {hoveredBar && (
          <div
            className="absolute z-10 pointer-events-none -translate-x-1/2 -translate-y-full mb-2 bg-slate-900 text-white rounded-lg px-3 py-2 text-xs shadow-lg min-w-[140px]"
            style={{
              left: `${(hoveredBar.x / svgWidth) * 100}%`,
              top: `${(hoveredBar.y / svgHeight) * 100}%`
            }}
          >
            <div className="font-semibold text-slate-300 pb-1 border-b border-slate-700">
              {hoveredBar.date} COGS
            </div>
            <div className="pt-1.5 flex items-baseline justify-between gap-3">
              <span className="text-slate-400">Total:</span>
              <span className="font-bold font-mono text-emerald-400">
                {formatMoney(hoveredBar.cost)}
              </span>
            </div>
            {hoveredBar.protein && (
              <div className="pt-0.5 text-[10px] text-slate-400 flex justify-between">
                <span>Proteins:</span>
                <span className="font-mono">{formatMoney(hoveredBar.protein)}</span>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
