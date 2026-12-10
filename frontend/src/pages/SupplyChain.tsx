import React, { useState } from "react";
import { AlertTriangle, Building2, Check, Minus, PackageCheck, Pencil, Plus, Warehouse as WarehouseIcon, X } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import type { InventoryItem, Supplier, Warehouse } from "../types";

interface SupplyChainProps {
  suppliers: Supplier[];
  warehouses: Warehouse[];
  inventory: InventoryItem[];
  onAdjustInventory: (id: number, delta: number) => void;
  onSetInventoryTotal: (id: number, totalQuantity: number) => void;
}

export const SupplyChain: React.FC<SupplyChainProps> = ({
  suppliers,
  warehouses,
  inventory,
  onAdjustInventory,
  onSetInventoryTotal,
}) => {
  const [selectedWarehouse, setSelectedWarehouse] = useState<string>("ALL");
  const [selectedCategory, setSelectedCategory] = useState<string>("ALL");
  const [editingId, setEditingId] = useState<number | null>(null);
  const [draftTotal, setDraftTotal] = useState<number>(0);

  const lowStockItems = inventory.filter((i) => i.is_low_stock);
  const categories = Array.from(new Set(inventory.map((i) => i.supply_category)));

  const filteredInventory = inventory.filter((i) => {
    if (selectedWarehouse !== "ALL" && i.warehouse_code !== selectedWarehouse) return false;
    if (selectedCategory !== "ALL" && i.supply_category !== selectedCategory) return false;
    return true;
  });

  return (
    <div className="space-y-4">
      {lowStockItems.length > 0 && (
        <div className="bg-amber-500/10 border border-amber-500/35 rounded-lg p-3 flex items-center gap-2 text-xs text-amber-200">
          <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
          <span>
            <strong>LOW STOCK ALERT:</strong> {lowStockItems.length} inventory line(s) at or below minimum
            threshold:{" "}
            {lowStockItems
              .map((i) => `${i.warehouse_code} ${i.item_name} (${i.available_quantity} left)`)
              .join(", ")}
          </span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="cmd-surface rounded-lg p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-3 flex items-center gap-2">
            <WarehouseIcon className="w-4 h-4 text-sky-400" strokeWidth={1.75} /> Regional Warehouses ({warehouses.length})
          </h2>
          <div className="space-y-2.5">
            {warehouses.map((wh) => {
              const totalAvail = wh.inventory_items.reduce((s, i) => s + i.available_quantity, 0);
              const totalRes = wh.inventory_items.reduce((s, i) => s + i.reserved_quantity, 0);
              const totalStock = totalAvail + totalRes;
              const reservedPct = totalStock > 0 ? Math.round((totalRes / totalStock) * 100) : 0;

              return (
                <div
                  key={wh.id}
                  className="cmd-inset rounded-md p-3 text-xs space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-bold text-sky-300">{wh.code}</span>
                        <span className="font-semibold text-white">{wh.name}</span>
                      </div>
                      <div className="text-[11px] text-slate-400 mt-0.5">
                        {wh.location_name} ({wh.latitude.toFixed(4)}, {wh.longitude.toFixed(4)})
                      </div>
                    </div>
                    <div className="text-right font-mono text-[11px] tabular-nums">
                      <StatusBadge value={wh.status} />
                      <div className="text-slate-300 mt-1">
                        Avail: {totalAvail.toLocaleString()} | Res: {totalRes.toLocaleString()}
                      </div>
                    </div>
                  </div>
                  <div className="w-full h-1 bg-white/[0.06] rounded-full overflow-hidden">
                    <div
                      className="h-full bg-amber-400 transition-all duration-300"
                      style={{ width: `${reservedPct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="cmd-surface rounded-lg p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-3 flex items-center gap-2">
            <Building2 className="w-4 h-4 text-sky-400" strokeWidth={1.75} /> Regional Suppliers Directory ({suppliers.length})
          </h2>
          <div className="space-y-2.5">
            {suppliers.map((sup) => (
              <div
                key={sup.id}
                className="cmd-inset rounded-md p-3 text-xs flex items-start justify-between gap-2"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-bold text-sky-300">{sup.code}</span>
                    <span className="font-semibold text-white">{sup.name}</span>
                  </div>
                  <div className="text-[11px] text-slate-400 mt-0.5">
                    Contact: {sup.contact_name} ({sup.phone}) | {sup.location_name}
                  </div>
                  <div className="flex flex-wrap gap-1 mt-2">
                    {sup.supply_categories.map((c) => (
                      <span
                        key={c}
                        className="px-2 py-0.5 text-[10px] font-mono rounded-md bg-[#101520] text-slate-300 border border-white/10"
                      >
                        {c.replace(/_/g, " ")}
                      </span>
                    ))}
                  </div>
                </div>
                <div className="text-right shrink-0">
                  <StatusBadge value={sup.status} />
                  <div className="text-[11px] font-mono tabular-nums text-emerald-300 mt-1.5">
                    Reliability {Math.round(sup.reliability_score * 100)}%
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="cmd-surface rounded-lg p-4">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300 flex items-center gap-2">
            <PackageCheck className="w-4 h-4 text-emerald-400" strokeWidth={1.75} /> Warehouse Inventory &amp; Stock Reservations
          </h2>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              aria-label="Filter by warehouse"
              value={selectedWarehouse}
              onChange={(e) => setSelectedWarehouse(e.target.value)}
              className="bg-[#07090e] border border-white/15 rounded-md px-2.5 py-1.5 text-slate-200 focus:outline-none focus:border-sky-400"
            >
              <option value="ALL">All Warehouses</option>
              {warehouses.map((w) => (
                <option key={w.id} value={w.code}>
                  {w.code} : {w.name}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter by supply category"
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              className="bg-[#07090e] border border-white/15 rounded-md px-2.5 py-1.5 text-slate-200 focus:outline-none focus:border-sky-400"
            >
              <option value="ALL">All Supply Categories</option>
              {categories.map((c) => (
                <option key={c} value={c}>
                  {c.replace(/_/g, " ")}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-white/10 text-[11px] font-mono uppercase tracking-wider text-slate-400">
                <th scope="col" className="py-2.5 pr-3">Warehouse</th>
                <th scope="col" className="py-2.5 pr-3">Category</th>
                <th scope="col" className="py-2.5 pr-3">Item</th>
                <th scope="col" className="py-2.5 pr-3 text-right">Total</th>
                <th scope="col" className="py-2.5 pr-3 text-right">Reserved</th>
                <th scope="col" className="py-2.5 pr-3 text-right">Available</th>
                <th scope="col" className="py-2.5 pr-3">Status</th>
                <th scope="col" className="py-2.5 text-right">Adjust Stock</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.06] tabular-nums">
              {filteredInventory.map((item) => (
                <tr key={item.id} className="hover:bg-white/[0.02] transition-colors">
                  <td className="py-2.5 pr-3 font-mono text-sky-300 font-bold">
                    {item.warehouse_code}
                  </td>
                  <td className="py-2.5 pr-3 font-mono text-slate-300">
                    {item.supply_category.replace(/_/g, " ")}
                  </td>
                  <td className="py-2.5 pr-3 text-white font-medium">{item.item_name}</td>
                  <td className="py-2.5 pr-3 text-right font-mono">{item.total_quantity}</td>
                  <td className="py-2.5 pr-3 text-right font-mono text-amber-300">
                    {item.reserved_quantity}
                  </td>
                  <td className="py-2.5 pr-3 text-right font-mono font-bold text-emerald-300">
                    {item.available_quantity} {item.unit}
                  </td>
                  <td className="py-2.5 pr-3">
                    {item.is_low_stock ? (
                      <StatusBadge value="HIGH" />
                    ) : (
                      <StatusBadge value="OPERATIONAL" />
                    )}
                  </td>
                  <td className="py-2.5 text-right">
                    {editingId === item.id ? (
                      <div className="inline-flex items-center gap-1">
                        <input
                          type="number"
                          min={item.reserved_quantity}
                          aria-label={`Set total quantity for ${item.item_name}`}
                          value={draftTotal}
                          onChange={(e) => setDraftTotal(Math.max(0, parseInt(e.target.value || "0", 10)))}
                          className="w-20 bg-[#07090e] border border-sky-400 rounded-md px-2 py-1 font-mono text-xs text-white focus:outline-none"
                        />
                        <button
                          onClick={() => {
                            onSetInventoryTotal(item.id, draftTotal);
                            setEditingId(null);
                          }}
                          aria-label={`Save stock quantity for ${item.item_name}`}
                          className="p-1 rounded-md bg-emerald-500 hover:bg-emerald-400 text-slate-950 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                          title="Save exact stock"
                        >
                          <Check className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => setEditingId(null)}
                          aria-label={`Cancel editing ${item.item_name}`}
                          className="p-1 rounded-md bg-[#07090e] border border-white/15 text-slate-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                          title="Cancel"
                        >
                          <X className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    ) : (
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          onClick={() => {
                            setEditingId(item.id);
                            setDraftTotal(item.total_quantity);
                          }}
                          className="px-2 py-1 rounded-md bg-[#07090e] border border-white/10 hover:border-sky-400/50 text-sky-300 inline-flex items-center gap-1 transition-colors"
                          title="Edit exact total stock"
                        >
                          <Pencil className="w-3 h-3" /> Edit
                        </button>
                        <button
                          onClick={() => onAdjustInventory(item.id, -100)}
                          className="px-2 py-1 rounded-md bg-[#07090e] border border-white/10 hover:border-amber-500/50 text-slate-300 inline-flex items-center gap-0.5 transition-colors"
                          title="Remove 100 units"
                        >
                          <Minus className="w-3 h-3" /> 100
                        </button>
                        <button
                          onClick={() => onAdjustInventory(item.id, 250)}
                          className="px-2 py-1 rounded-md bg-[#07090e] border border-white/10 hover:border-emerald-500/50 text-emerald-300 inline-flex items-center gap-0.5 transition-colors"
                          title="Restock 250 units"
                        >
                          <Plus className="w-3 h-3" /> 250
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
