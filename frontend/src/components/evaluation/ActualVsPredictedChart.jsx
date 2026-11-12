import React, { useState } from "react";

export default function ActualVsPredictedChart({
  series = [],
  ingredientName = "Global Consumption",
  unit = "kg",
  onIngredientChange,
  selectedIngredient = "global",
  ingredientsList = []
}) {
  const [hoveredPoint, setHoveredPoint] = useState(null);

  const svgWidth = 840;
  const svgHeight = 320;
  const padding = { top: 35, right: 35, bottom: 50, left: 50 };
  const chartWidth = svgWidth - padding.left - padding.right;
  const chartHeight = svgHeight - padding.top - padding.bottom;

  // Compute maximum Y dynamically from actual and predicted values
  const maxVal = series.reduce((max, pt) => Math.max(max, pt.actual, pt.predicted), 10);
  const maxY = Math.ceil((maxVal * 1.15) / 10) * 10 || 80;

  const totalPoints = series.length || 1;

  const getX = (index) => {
    return padding.left + (index / (totalPoints - 1 || 1)) * chartWidth;
  };

  const getY = (val) => {
    const clamped = Math.max(0, Math.min(maxY, val));
    return padding.top + chartHeight - (clamped / maxY) * chartHeight;
  };

  // Build Actual Path (Solid Blue #2563EB)
  const actualPath = series.reduce((acc, pt, idx) => {
    const x = getX(idx);
    const y = getY(pt.actual);
    return idx === 0 ? `M ${x} ${y}` : `${acc} L ${x} ${y}`;
  }, "");

  // Build Predicted Path (Dashed Emerald #059669)
  const predictedPath = series.reduce((acc, pt, idx) => {
    const x = getX(idx);
    const y = getY(pt.predicted);
    return idx === 0 ? `M ${x} ${y}` : `${acc} L ${x} ${y}`;
  }, "");

  const yTicks = [0, maxY * 0.25, maxY * 0.5, maxY * 0.75, maxY].map(v => Math.round(v));

  return (
    <div className="bg-white rounded-2xl border border-slate-100 p-6 shadow-2xs">
      {/* Chart Header & Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-base font-bold text-slate-900">
              Actual vs. Predicted Consumption
            </h3>
            <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-600 uppercase tracking-wider">
              Holdout Evaluation
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-0.5">
            Validation residuals for {ingredientName} across the test period ({series.length} data points)
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-4">
          {/* Ingredient Switcher */}
          {ingredientsList.length > 0 && (
            <select
              value={selectedIngredient}
              onChange={(e) => onIngredientChange && onIngredientChange(e.target.value)}
              className="h-8 px-2.5 bg-slate-50 border border-slate-200 rounded-lg text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-500/20"
            >
              {ingredientsList.map((ing) => (
                <option key={ing.id} value={ing.id}>
                  {ing.name}
                </option>
              ))}
            </select>
          )}

          {/* Legend */}
          <div className="flex items-center gap-4 text-xs font-medium text-slate-600">
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-[#2563EB]" />
              <span>Actual Consumption</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-[#059669]" />
              <span>Model Prediction</span>
            </div>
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
              <g key={tick}>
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

          {/* Shaded Area between curves (Residual error visualizer) */}
          {series.map((pt, idx) => {
            if (idx === 0) return null;
            const prev = series[idx - 1];
            const x1 = getX(idx - 1);
            const x2 = getX(idx);
            const yActual1 = getY(prev.actual);
            const yActual2 = getY(pt.actual);
            const yPred1 = getY(prev.predicted);
            const yPred2 = getY(pt.predicted);
            const areaPath = `M ${x1} ${yActual1} L ${x2} ${yActual2} L ${x2} ${yPred2} L ${x1} ${yPred1} Z`;

            return (
              <path
                key={`err-area-${idx}`}
                d={areaPath}
                fill={pt.residual >= 0 ? "rgba(37, 99, 235, 0.08)" : "rgba(234, 88, 12, 0.08)"}
              />
            );
          })}

          {/* Solid Blue Line: Actual Ground Truth */}
          {actualPath && (
            <path
              d={actualPath}
              fill="none"
              stroke="#2563EB"
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}

          {/* Dashed Emerald Line: Model Predicted */}
          {predictedPath && (
            <path
              d={predictedPath}
              fill="none"
              stroke="#059669"
              strokeWidth="2.5"
              strokeDasharray="4 4"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}

          {/* Data Nodes & Residual Indicators */}
          {series.map((pt, idx) => {
            const x = getX(idx);
            const yAct = getY(pt.actual);
            const yPred = getY(pt.predicted);
            const isHovered = hoveredPoint && hoveredPoint.index === idx;

            return (
              <g
                key={`node-${idx}`}
                className="cursor-pointer"
                onMouseEnter={() => setHoveredPoint({ ...pt, index: idx, x, y: yAct })}
                onMouseLeave={() => setHoveredPoint(null)}
              >
                {/* Vertical error line between actual and predicted */}
                <line
                  x1={x}
                  y1={yAct}
                  x2={x}
                  y2={yPred}
                  stroke="#94A3B8"
                  strokeWidth={isHovered ? 2 : 1}
                  strokeDasharray="2 2"
                />

                {/* Actual node */}
                <circle
                  cx={x}
                  cy={yAct}
                  r={isHovered ? 5.5 : 3.5}
                  fill="#2563EB"
                  className="transition-all"
                />

                {/* Predicted node */}
                <circle
                  cx={x}
                  cy={yPred}
                  r={isHovered ? 5 : 3}
                  fill="#059669"
                  className="transition-all"
                />

                {/* X-axis date labels */}
                {(idx % 2 === 0 || idx === series.length - 1) && (
                  <text
                    x={x}
                    y={svgHeight - 16}
                    textAnchor="middle"
                    className="text-[11px] font-sans fill-slate-400 font-medium"
                  >
                    {pt.date}
                  </text>
                )}
              </g>
            );
          })}
        </svg>

        {/* Hover Tooltip Overlay */}
        {hoveredPoint && (
          <div
            className="absolute z-10 pointer-events-none -translate-x-1/2 -translate-y-full mb-3 bg-slate-900 text-white rounded-xl px-3.5 py-2.5 text-xs shadow-xl min-w-[170px]"
            style={{
              left: `${(hoveredPoint.x / svgWidth) * 100}%`,
              top: `${(hoveredPoint.y / svgHeight) * 100}%`
            }}
          >
            <div className="font-bold text-slate-200 pb-1 border-b border-slate-700">
              {hoveredPoint.date} Evaluation
            </div>
            <div className="pt-2 space-y-1 font-mono text-[11px]">
              <div className="flex justify-between items-center text-blue-300">
                <span>Actual:</span>
                <span className="font-bold">{hoveredPoint.actual.toFixed(1)} {unit}</span>
              </div>
              <div className="flex justify-between items-center text-emerald-300">
                <span>Predicted:</span>
                <span className="font-bold">{hoveredPoint.predicted.toFixed(1)} {unit}</span>
              </div>
              <div className="pt-1 border-t border-slate-800 flex justify-between items-center">
                <span className="text-slate-400 font-sans">Residual:</span>
                <span className={`font-bold ${hoveredPoint.residual >= 0 ? "text-emerald-400" : "text-amber-400"}`}>
                  {hoveredPoint.residual > 0 ? `+${hoveredPoint.residual.toFixed(1)}` : hoveredPoint.residual.toFixed(1)} {unit}
                </span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
