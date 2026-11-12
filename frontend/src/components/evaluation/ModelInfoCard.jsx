import React from "react";
import { Cpu, Database, CheckCircle, Sliders } from "lucide-react";

export default function ModelInfoCard({ modelInfo = {} }) {
  if (!modelInfo || !modelInfo.modelName) return null;

  return (
    <div className="bg-white rounded-2xl border border-slate-100 p-6 shadow-2xs">
      <div className="flex items-center gap-3 pb-4 border-b border-slate-100 mb-5">
        <div className="w-10 h-10 rounded-xl bg-purple-50 text-purple-700 flex items-center justify-center shrink-0">
          <Cpu className="w-5 h-5" />
        </div>
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-base font-bold text-slate-900">
              {modelInfo.modelName}
            </h3>
            <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-purple-100 text-purple-800 font-mono">
              {modelInfo.modelVersion}
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-0.5">
            {modelInfo.modelType}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
        <div className="p-3 bg-slate-50/70 rounded-xl border border-slate-100">
          <span className="text-slate-400 block text-[11px] mb-1">Training Dataset</span>
          <span className="font-bold text-slate-900 leading-snug block">
            {modelInfo.trainingDatasetSize}
          </span>
        </div>

        <div className="p-3 bg-slate-50/70 rounded-xl border border-slate-100">
          <span className="text-slate-400 block text-[11px] mb-1">Evaluation Holdout</span>
          <span className="font-bold text-slate-900 leading-snug block">
            {modelInfo.evaluationDatasetSize}
          </span>
        </div>

        <div className="p-3 bg-slate-50/70 rounded-xl border border-slate-100">
          <span className="text-slate-400 block text-[11px] mb-1">Loss Function</span>
          <span className="font-bold text-slate-900 font-mono text-[11px] leading-snug block">
            {modelInfo.lossFunction}
          </span>
        </div>

        <div className="p-3 bg-slate-50/70 rounded-xl border border-slate-100">
          <span className="text-slate-400 block text-[11px] mb-1">Training Epochs</span>
          <span className="font-bold text-emerald-700 font-mono leading-snug block">
            {modelInfo.earlyStoppingEpoch} epochs (Early Stop)
          </span>
        </div>
      </div>

      <div className="mt-4 pt-3 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
        <span>Trained on: <strong className="text-slate-600 font-mono">{modelInfo.trainingDate}</strong></span>
        <span>Last evaluated: <strong className="text-slate-600 font-mono">{modelInfo.lastEvaluationDate}</strong></span>
      </div>
    </div>
  );
}
