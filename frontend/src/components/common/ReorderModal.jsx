import React, { useState } from "react";
import { X, ShoppingBag, CheckCircle, Clock, Truck, AlertCircle } from "lucide-react";
import { useApp } from "../../context/AppContext.jsx";
import inventoryService from "../../services/inventoryService.js";

export default function ReorderModal({ product, onClose, onSuccess }) {
  const { formatMoney } = useApp();
  const [quantity, setQuantity] = useState(
    product ? Math.max(1, Math.ceil((product.parLevel || 20) - (product.currentStock || 0))) : 10
  );
  const [submitting, setSubmitting] = useState(false);
  const [successResult, setSuccessResult] = useState(null);
  const [error, setError] = useState(null);

  if (!product) return null;

  const estimatedCost = (Number(quantity) || 0) * (product.unitPrice || 100);

  async function handleOrderSubmit(e) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);

    try {
      const payload = {
        productId: product.id,
        productName: product.name,
        quantity: Number(quantity),
        unit: product.unit,
        estimatedCost,
        supplier: product.supplier || "Preferred Vendor",
        leadTimeDays: product.leadTimeDays || 2
      };

      const result = await inventoryService.createReorder(payload);
      setSuccessResult(result);
      if (onSuccess) onSuccess(result);
    } catch (err) {
      setError(err.message || "Failed to submit purchase order to backend");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-2xl border border-slate-100 animate-in fade-in zoom-in-95 duration-150">
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 mb-5">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-emerald-50 text-emerald-700 flex items-center justify-center">
              <ShoppingBag className="w-5 h-5" />
            </div>
            <div>
              <h4 className="font-bold text-slate-900 text-base">Restock Ingredient</h4>
              <p className="text-xs text-slate-400">Automated purchase order requisition</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {successResult ? (
          <div className="text-center py-6">
            <CheckCircle className="w-12 h-12 text-emerald-600 mx-auto mb-3" />
            <h5 className="font-bold text-slate-900 text-lg">Purchase Order Created</h5>
            <p className="text-sm text-slate-600 mt-1 max-w-sm mx-auto">
              PO #{successResult.data?.orderId || "PO-94812"} dispatched to {product.supplier || "Supplier"}. Expected delivery in {product.leadTimeDays || 2} days.
            </p>
            <div className="mt-4 p-3 bg-emerald-50 text-emerald-800 rounded-xl text-xs font-medium inline-block">
              New Projected Stock: {(product.currentStock + quantity).toFixed(1)} {product.unit}
            </div>
            <div className="mt-6 flex justify-center">
              <button
                onClick={onClose}
                className="px-6 py-2.5 bg-emerald-600 text-white rounded-xl text-xs font-semibold hover:bg-emerald-700 transition-colors shadow-sm"
              >
                Close & Return
              </button>
            </div>
          </div>
        ) : (
          <form onSubmit={handleOrderSubmit} className="space-y-4">
            {error && (
              <div className="p-3 rounded-xl bg-rose-50 text-rose-700 text-xs flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            {/* Product Snapshot */}
            <div className="p-4 bg-slate-50 rounded-xl border border-slate-100 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-bold text-slate-900 text-sm">{product.name}</span>
                <span className="text-xs font-mono text-slate-400">{product.sku}</span>
              </div>
              <div className="grid grid-cols-3 gap-2 pt-2 border-t border-slate-200/60 text-xs text-slate-600">
                <div>
                  <span className="text-slate-400 block text-[11px]">Current Stock</span>
                  <span className="font-bold font-mono text-slate-800">
                    {product.currentStock} {product.unit}
                  </span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[11px]">Par Level</span>
                  <span className="font-bold font-mono text-slate-800">
                    {product.parLevel} {product.unit}
                  </span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[11px]">Unit Price</span>
                  <span className="font-bold font-mono text-slate-800">
                    {formatMoney(product.unitPrice)}
                  </span>
                </div>
              </div>
            </div>

            {/* Reorder Quantity Input */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Reorder Quantity ({product.unit})
              </label>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setQuantity(Math.max(1, quantity - 1))}
                  className="w-10 h-10 rounded-xl border border-slate-200 flex items-center justify-center text-slate-700 font-bold hover:bg-slate-50 text-base"
                >
                  -
                </button>
                <input
                  type="number"
                  min="1"
                  step="0.5"
                  value={quantity}
                  onChange={(e) => setQuantity(Math.max(1, parseFloat(e.target.value) || 1))}
                  className="flex-1 h-10 px-3 bg-white border border-slate-200 rounded-xl text-center font-mono font-bold text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500"
                />
                <button
                  type="button"
                  onClick={() => setQuantity(quantity + 1)}
                  className="w-10 h-10 rounded-xl border border-slate-200 flex items-center justify-center text-slate-700 font-bold hover:bg-slate-50 text-base"
                >
                  +
                </button>
              </div>
            </div>

            {/* Reorder Details Strip */}
            <div className="space-y-2 pt-2 text-xs text-slate-600">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-slate-500">
                  <Truck className="w-3.5 h-3.5" /> Supplier
                </span>
                <span className="font-semibold text-slate-800">{product.supplier || "Direct Wholesaler"}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-slate-500">
                  <Clock className="w-3.5 h-3.5" /> Expected Lead Time
                </span>
                <span className="font-semibold text-slate-800">{product.leadTimeDays || 2} Days</span>
              </div>
              <div className="flex items-center justify-between pt-2 border-t border-slate-100 font-semibold">
                <span className="text-slate-800">Total Purchase Cost</span>
                <span className="font-bold text-base font-mono text-emerald-700">
                  {formatMoney(estimatedCost)}
                </span>
              </div>
            </div>

            {/* Actions */}
            <div className="pt-4 flex items-center justify-end gap-3">
              <button
                type="button"
                onClick={onClose}
                className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-600 hover:bg-slate-100 transition-colors"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-5 py-2.5 bg-emerald-600 text-white rounded-xl text-xs font-semibold hover:bg-emerald-700 transition-colors shadow-sm disabled:opacity-50 flex items-center gap-2"
              >
                {submitting ? "Transmitting PO..." : "Confirm & Dispatch Reorder"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
