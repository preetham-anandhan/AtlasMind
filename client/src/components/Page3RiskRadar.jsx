import React, { useMemo, useState } from "react";
import { AlertTriangle, Search, ShieldAlert, Sparkles } from "lucide-react";
import { TONE_STYLES } from "../constants/domains.js";
import ChartCard from "./ChartCard.jsx";

const SEVERITY_PILLS = [
  { id: "all", label: "All Alerts" },
  { id: "critical", label: "Critical" },
  { id: "high", label: "High" },
  { id: "medium", label: "Medium" },
  { id: "low", label: "Low" },
];

const SEVERITY_BADGE = {
  critical: "bg-rose-50 text-rose-800 border-rose-600",
  high: "bg-amber-50 text-amber-800 border-amber-600",
  medium: "bg-[#E3FCF7] text-[#00684A] border-[#00684A]",
  low: "bg-slate-100 text-slate-800 border-[#64748B]",
};

export default function Page3RiskRadar({ page3Data }) {
  const [severityFilter, setSeverityFilter] = useState("all");
  const [searchQuery, setSearchQuery] = useState("");

  const filteredAnomalies = useMemo(() => {
    const items = page3Data?.anomalies || [];
    const q = searchQuery.trim().toLowerCase();
    return items.filter((item) => {
      if (severityFilter !== "all" && item.severity !== severityFilter) {
        return false;
      }
      if (!q) return true;
      return (
        String(item.title || "").toLowerCase().includes(q) ||
        String(item.cohort || "").toLowerCase().includes(q) ||
        String(item.reason || "").toLowerCase().includes(q) ||
        String(item.id || "").toLowerCase().includes(q)
      );
    });
  }, [page3Data, severityFilter, searchQuery]);

  if (!page3Data) {
    return (
      <div className="bg-white border-[1.5px] border-[#64748B] rounded-2xl p-8 text-center text-sm text-slate-600">
        Risk and anomaly metrics are not available for this session.
      </div>
    );
  }

  const sevCounts = page3Data.severityCounts || {};

  return (
    <div className="space-y-6">
      {/* Header + Severity Filter Pills */}
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 text-[11px] font-mono font-semibold uppercase tracking-wider text-rose-800 bg-rose-50 border-[1.5px] border-rose-600 px-2.5 py-1 rounded-md mb-2">
            Page 03 · {page3Data.domainLabel} Risk Radar
          </span>
          <h1 className="font-display text-2xl font-bold tracking-tight text-slate-900">
            {page3Data.title}
          </h1>
          <p className="text-sm text-slate-700 mt-1">{page3Data.subtitle}</p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {SEVERITY_PILLS.map((pill) => {
            const count = sevCounts[pill.id] ?? 0;
            const active = severityFilter === pill.id;
            return (
              <button
                key={pill.id}
                type="button"
                onClick={() => setSeverityFilter(pill.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold transition ${
                  active
                    ? "bg-[#00684A] text-white border-2 border-[#00684A] shadow-xs"
                    : "bg-white text-slate-800 border-[1.5px] border-[#64748B] hover:border-[#00684A] hover:bg-[#E3FCF7]"
                }`}
              >
                <span>{pill.label}</span>
                <span
                  className={`font-mono text-[11px] px-1.5 rounded-full ${
                    active ? "bg-[#00523A] text-[#00ED64]" : "bg-slate-200 text-slate-800"
                  }`}
                >
                  {count}
                </span>
              </button>
            );
          })}
        </div>
      </header>

      {/* Risk KPI Cards */}
      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {(page3Data.kpis || []).map((kpi) => {
          const tone = TONE_STYLES[kpi.tone] || TONE_STYLES.coral;
          return (
            <div
              key={kpi.label}
              className="bg-white border-[1.5px] border-[#64748B] rounded-2xl p-4 shadow-xs relative overflow-hidden"
            >
              <div className={`absolute top-0 left-0 right-0 h-1.5 ${tone.bar}`} />
              <div className="flex items-center justify-between gap-2 pt-0.5">
                <span className="text-xs font-semibold text-slate-600">{kpi.label}</span>
                <ShieldAlert className="w-3.5 h-3.5 text-slate-500" />
              </div>
              <div className="text-2xl font-bold text-slate-900 font-mono mt-1.5 truncate" title={kpi.value}>
                {kpi.value}
              </div>
              <div className="text-xs text-slate-600 mt-1 truncate">{kpi.subtext}</div>
            </div>
          );
        })}
      </section>

      {/* Cohort Risk + Outlier Distribution Charts */}
      <section className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-6">
          <ChartCard config={page3Data.cohortChart} data={page3Data.cohortChart?.data} height={290} />
        </div>
        <div className="xl:col-span-6">
          <ChartCard config={page3Data.outlierChart} data={page3Data.outlierChart?.data} height={290} />
        </div>
      </section>

      {/* Flagged Anomalies & Outliers Table */}
      <section className="bg-white border-[1.5px] border-[#64748B] rounded-2xl overflow-hidden shadow-xs">
        <div className="px-5 py-4 border-b-[1.5px] border-slate-300 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-600" />
            <h2 className="font-display text-sm font-bold text-slate-900">
              Flagged Anomalies &amp; Cohort Alerts
            </h2>
            <span className="text-xs font-mono text-slate-600">
              ({filteredAnomalies.length} shown)
            </span>
          </div>

          <div className="relative w-full sm:w-64">
            <Search className="w-3.5 h-3.5 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filter alerts by title, cohort, ID..."
              className="w-full bg-[#F6F8F7] border-[1.5px] border-[#64748B] rounded-lg pl-8 pr-3 py-1.5 text-xs text-slate-900 placeholder-slate-500 focus:bg-white focus:outline-none focus:border-2 focus:border-[#00684A]"
            />
          </div>
        </div>

        {filteredAnomalies.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-600">
            No anomalies match the selected severity filter.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-[#F6F8F7] border-b-[1.5px] border-[#64748B]">
                  <th className="px-4 py-3 font-semibold text-slate-900">Severity</th>
                  <th className="px-4 py-3 font-semibold text-slate-900">Record / Entity</th>
                  <th className="px-4 py-3 font-semibold text-slate-900">Cohort</th>
                  <th className="px-4 py-3 font-semibold text-slate-900">Observed Metric</th>
                  <th className="px-4 py-3 font-semibold text-slate-900">Z-Score</th>
                  <th className="px-4 py-3 font-semibold text-slate-900">Reason &amp; Action</th>
                </tr>
              </thead>
              <tbody>
                {filteredAnomalies.map((item, idx) => (
                  <tr
                    key={`${item.id}-${idx}`}
                    className="border-b border-slate-300 last:border-b-0 hover:bg-[#E3FCF7]/40 transition align-top"
                  >
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span
                        className={`inline-flex items-center px-2 py-0.5 rounded-md border-[1.5px] font-mono text-[11px] font-semibold uppercase ${
                          SEVERITY_BADGE[item.severity] || SEVERITY_BADGE.low
                        }`}
                      >
                        {item.severity}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{item.title}</div>
                      <div className="font-mono text-[11px] text-slate-500 mt-0.5">
                        {item.collection}:{item.id}
                      </div>
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span className="font-mono text-[11px] bg-[#F6F8F7] border border-[#64748B] text-slate-800 px-2 py-0.5 rounded">
                        {item.cohort}
                      </span>
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap font-mono text-slate-900">
                      <span className="text-slate-500 text-[11px] mr-1">{item.metricLabel}:</span>
                      <span className="font-semibold">{item.metricValue}</span>
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap font-mono">
                      <span
                        className={`px-2 py-0.5 rounded border-[1.5px] text-[11px] font-semibold ${
                          Math.abs(item.zScore) >= 2.5
                            ? "bg-rose-50 text-rose-800 border-rose-600"
                            : "bg-[#F6F8F7] text-slate-800 border-[#64748B]"
                        }`}
                      >
                        {item.zScore >= 0 ? `+${item.zScore}` : item.zScore}
                      </span>
                    </td>
                    <td className="px-4 py-3 max-w-md">
                      <p className="text-slate-900 font-medium">{item.reason}</p>
                      <p className="text-slate-600 mt-0.5">{item.recommendedAction}</p>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Actionable AI Insights */}
      <section className="bg-white border-[1.5px] border-[#64748B] rounded-2xl p-5 shadow-xs">
        <div className="flex items-center gap-2.5 mb-3">
          <div className="w-8 h-8 rounded-xl bg-[#E3FCF7] border-[1.5px] border-[#00684A] flex items-center justify-center text-[#00684A]">
            <Sparkles className="w-4 h-4" />
          </div>
          <div>
            <h3 className="font-display text-sm font-bold text-slate-900">
              Actionable Risk &amp; Forecaster Insights
            </h3>
            <p className="text-xs text-slate-600">Grounded in cohort Z-score &amp; anomaly detections</p>
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {(page3Data.aiInsights || []).map((insight, idx) => (
            <div
              key={idx}
              className="p-3.5 rounded-xl bg-[#F6F8F7] border-[1.5px] border-[#64748B] text-xs sm:text-sm text-slate-800 leading-relaxed"
            >
              <span className="inline-block font-mono text-[10px] font-bold uppercase tracking-wider text-[#00684A] bg-[#E3FCF7] border border-[#00684A] px-1.5 py-0.5 rounded mb-1.5">
                Recommendation 0{idx + 1}
              </span>
              <p>{insight}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
