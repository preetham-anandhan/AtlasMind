import React, { useMemo, useState } from "react";
import {
  Braces,
  Database,
  Layers,
  Rows3,
  Sparkles,
  Table2,
} from "lucide-react";

function formatCellValue(value) {
  if (value === null || value === undefined) return "—";
  if (typeof value === "object") {
    const str = JSON.stringify(value);
    return str.length > 64 ? `${str.slice(0, 61)}...` : str;
  }
  const str = String(value);
  return str.length > 64 ? `${str.slice(0, 61)}...` : str;
}

export default function Page1Overview({ staticSummary, chunksIndexed }) {
  const [selectedKey, setSelectedKey] = useState("all");

  const collectionsList = useMemo(() => {
    const items = [];
    for (const db of staticSummary?.databases || []) {
      for (const col of db.collections || []) {
        items.push({
          key: `${db.name}.${col.name}`,
          database: db.name,
          ...col,
        });
      }
    }
    return items;
  }, [staticSummary]);

  const activeCollection = useMemo(() => {
    if (selectedKey === "all") return null;
    return collectionsList.find((c) => c.key === selectedKey) || null;
  }, [selectedKey, collectionsList]);

  const displayedRecords = useMemo(() => {
    if (activeCollection) {
      return (activeCollection.sampleRecords || []).slice(0, 10);
    }
    return (staticSummary?.topRecords || []).slice(0, 10);
  }, [activeCollection, staticSummary]);

  const columns = useMemo(() => {
    const keys = [];
    const seen = new Set();
    for (const row of displayedRecords) {
      for (const k of Object.keys(row || {})) {
        if (!seen.has(k)) {
          seen.add(k);
          keys.push(k);
        }
      }
    }
    return keys.slice(0, 10);
  }, [displayedRecords]);

  if (!staticSummary) return null;

  const kpiCards = [
    {
      label: "Total Databases",
      value: (staticSummary.databaseCount ?? 0).toLocaleString(),
      subtext: "Non-system Atlas DBs",
      icon: Database,
      accent: "text-[#00684A] bg-[#E3FCF7] border-[#00684A]",
    },
    {
      label: "Collections Discovered",
      value: (staticSummary.totalCollections ?? 0).toLocaleString(),
      subtext: "Active document collections",
      icon: Layers,
      accent: "text-emerald-800 bg-emerald-50 border-emerald-600",
    },
    {
      label: "Exact Total Rows",
      value: (staticSummary.totalDocuments ?? 0).toLocaleString(),
      subtext: "Verified via countDocuments",
      icon: Rows3,
      accent: "text-slate-800 bg-slate-100 border-[#64748B]",
    },
    {
      label: "Indexed Vectors",
      value: (chunksIndexed ?? 0).toLocaleString(),
      subtext: `${(staticSummary.fetchedDocuments ?? 0).toLocaleString()} docs processed`,
      icon: Sparkles,
      accent: "text-[#00684A] bg-[#E3FCF7] border-[#10B981]",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 text-[11px] font-mono font-semibold uppercase tracking-wider text-[#00684A] bg-[#E3FCF7] border-[1.5px] border-[#00684A] px-2.5 py-1 rounded-md mb-2">
            Page 01 · Static Snapshot
          </span>
          <h1 className="font-display text-2xl font-bold tracking-tight text-slate-900">
            Database Overview &amp; Schema Explorer
          </h1>
          <p className="text-sm text-slate-700 mt-1">
            Exact MongoDB Atlas collection counts, inferred BSON field schemas, and top 10 static records.
          </p>
        </div>
      </header>

      {/* 4 KPI Summary Cards */}
      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {kpiCards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="bg-white border-[1.5px] border-[#64748B] rounded-2xl p-4 shadow-xs flex items-start justify-between gap-3"
            >
              <div>
                <p className="text-xs font-semibold text-slate-600">{card.label}</p>
                <p className="text-2xl font-bold text-slate-900 font-mono mt-1">
                  {card.value}
                </p>
                <p className="text-xs text-slate-600 mt-1">{card.subtext}</p>
              </div>
              <div className={`w-9 h-9 rounded-xl border-[1.5px] flex items-center justify-center shrink-0 ${card.accent}`}>
                <Icon className="w-4 h-4" />
              </div>
            </div>
          );
        })}
      </section>

      {/* Collections & Inferred Schemas */}
      <section className="bg-white border-[1.5px] border-[#64748B] rounded-2xl overflow-hidden shadow-xs">
        <div className="px-5 py-4 border-b-[1.5px] border-slate-300 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Braces className="w-4 h-4 text-[#00684A]" />
            <h2 className="font-display text-sm font-bold text-slate-900">
              Collections, Exact Row Counts &amp; Inferred Field Schemas
            </h2>
          </div>
          {selectedKey !== "all" && (
            <button
              type="button"
              onClick={() => setSelectedKey("all")}
              className="text-xs font-semibold text-[#00684A] hover:text-[#00523A] underline underline-offset-2"
            >
              Reset Filter (Show Combined Top 10)
            </button>
          )}
        </div>

        <div className="p-4 grid grid-cols-1 lg:grid-cols-2 gap-3">
          {collectionsList.map((col) => {
            const isSelected = selectedKey === col.key;
            return (
              <button
                key={col.key}
                type="button"
                onClick={() => setSelectedKey(isSelected ? "all" : col.key)}
                className={`text-left p-4 rounded-xl transition ${
                  isSelected
                    ? "bg-[#E3FCF7] border-2 border-[#00684A]"
                    : "bg-[#F6F8F7] border-[1.5px] border-[#64748B] hover:border-[#00684A] hover:bg-white"
                }`}
              >
                <div className="flex items-center justify-between gap-3 mb-2.5">
                  <div className="min-w-0">
                    <span className="text-xs font-mono text-slate-500">{col.database}.</span>
                    <span className="text-sm font-bold font-mono text-slate-900">{col.name}</span>
                  </div>
                  <span className="text-xs font-mono font-semibold bg-white border-[1.5px] border-[#00684A] text-[#00684A] px-2.5 py-1 rounded-lg shrink-0">
                    {col.rowCount.toLocaleString()} rows
                  </span>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {(col.fields || []).slice(0, 12).map((field) => (
                    <span
                      key={field.name}
                      className="inline-flex items-center gap-1 text-[11px] font-mono bg-white border border-[#64748B] text-slate-800 px-2 py-0.5 rounded-md"
                    >
                      <span className="font-semibold text-slate-900">{field.name}</span>
                      <span className="text-slate-400">:</span>
                      <span className="text-[#00684A] font-medium">{(field.types || []).join("|")}</span>
                    </span>
                  ))}
                  {(col.fields || []).length > 12 && (
                    <span className="text-[11px] font-mono text-slate-600 px-1.5 py-0.5">
                      +{col.fields.length - 12} more
                    </span>
                  )}
                </div>
              </button>
            );
          })}
        </div>
      </section>

      {/* Top 10 Static Records Table */}
      <section className="bg-white border-[1.5px] border-[#64748B] rounded-2xl overflow-hidden shadow-xs">
        <div className="px-5 py-4 border-b-[1.5px] border-slate-300 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Table2 className="w-4 h-4 text-[#00684A]" />
            <h2 className="font-display text-sm font-bold text-slate-900">
              Top 10 Static Records{" "}
              <span className="font-mono font-medium text-slate-600">
                {activeCollection ? `(${activeCollection.database}.${activeCollection.name})` : "(Cluster Preview)"}
              </span>
            </h2>
          </div>
          <span className="text-xs font-mono text-slate-600">
            Showing {displayedRecords.length} record{displayedRecords.length === 1 ? "" : "s"}
          </span>
        </div>

        {displayedRecords.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-600">
            No sample records available for this collection.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-[#F6F8F7] border-b-[1.5px] border-[#64748B]">
                  {columns.map((col) => (
                    <th
                      key={col}
                      className="px-4 py-3 font-mono font-semibold text-slate-900 whitespace-nowrap"
                    >
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {displayedRecords.map((row, idx) => (
                  <tr
                    key={row._id ? `${row._id}-${idx}` : idx}
                    className="border-b border-slate-300 last:border-b-0 hover:bg-[#E3FCF7]/50 transition"
                  >
                    {columns.map((col) => (
                      <td
                        key={col}
                        className="px-4 py-2.5 text-slate-800 whitespace-nowrap max-w-[220px] truncate font-mono text-[11px]"
                        title={
                          row[col] !== undefined && row[col] !== null
                            ? typeof row[col] === "object"
                              ? JSON.stringify(row[col])
                              : String(row[col])
                            : ""
                        }
                      >
                        {formatCellValue(row[col])}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
