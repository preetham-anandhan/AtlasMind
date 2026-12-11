import React, { useMemo, useState } from "react";
import { Filter, Sparkles, TrendingUp } from "lucide-react";
import { TONE_STYLES } from "../constants/domains.js";
import ChartCard from "./ChartCard.jsx";

export default function Page2Intelligence({ page2Data }) {
  const [selectedFilter, setSelectedFilter] = useState("ALL");

  const activeSlice = useMemo(() => {
    if (!page2Data?.slices) return null;
    return page2Data.slices[selectedFilter] || page2Data.slices.ALL || null;
  }, [page2Data, selectedFilter]);

  if (!page2Data || !activeSlice) {
    return (
      <div className="bg-white border-[1.5px] border-[#64748B] rounded-2xl p-8 text-center text-sm text-slate-600">
        Domain intelligence metrics are not available for this session.
      </div>
    );
  }

  const filterCfg = page2Data.filterConfig || { label: "Filter", allLabel: "All", options: [] };
  const kpis = activeSlice.kpis || [];

  return (
    <div className="space-y-6">
      {/* Header + Interactive Filter Dropdown */}
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-2">
            <span className="inline-flex items-center gap-1.5 text-[11px] font-mono font-semibold uppercase tracking-wider text-[#00684A] bg-[#E3FCF7] border-[1.5px] border-[#00684A] px-2.5 py-1 rounded-md">
              Page 02 · {page2Data.domainLabel}
            </span>
          </div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-slate-900">
            {page2Data.title}
          </h1>
          <p className="text-sm text-slate-700 mt-1">{page2Data.subtitle}</p>
        </div>

        {/* Interactive Category / Collection / Facet Filter */}
        <div className="bg-white border-[1.5px] border-[#64748B] rounded-xl px-3.5 py-2 flex items-center gap-2.5 shadow-xs">
          <Filter className="w-4 h-4 text-[#00684A] shrink-0" />
          <label htmlFor="page2-facet-filter" className="text-xs font-semibold text-slate-700 whitespace-nowrap">
            {filterCfg.label}:
          </label>
          <select
            id="page2-facet-filter"
            value={selectedFilter}
            onChange={(e) => setSelectedFilter(e.target.value)}
            className="text-xs font-semibold text-slate-900 bg-[#F6F8F7] border-[1.5px] border-[#64748B] rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-2 focus:border-[#00684A]"
          >
            <option value="ALL">{filterCfg.allLabel || "All"}</option>
            {(filterCfg.options || []).map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>
        </div>
      </header>

      {/* KPI Row */}
      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {kpis.map((kpi) => {
          const tone = TONE_STYLES[kpi.tone] || TONE_STYLES.forest;
          return (
            <div
              key={kpi.label}
              className="bg-white border-[1.5px] border-[#64748B] rounded-2xl p-4 shadow-xs relative overflow-hidden"
            >
              <div className={`absolute top-0 left-0 right-0 h-1.5 ${tone.bar}`} />
              <div className="flex items-center justify-between gap-2 pt-0.5">
                <span className="text-xs font-semibold text-slate-600">{kpi.label}</span>
                <TrendingUp className="w-3.5 h-3.5 text-[#00684A]" />
              </div>
              <div className="text-2xl font-bold text-slate-900 font-mono mt-1.5 truncate" title={kpi.value}>
                {kpi.value}
              </div>
              <div className="text-xs text-slate-600 mt-1 truncate">{kpi.subtext}</div>
            </div>
          );
        })}
      </section>

      {/* Primary + Secondary Charts */}
      <section className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-7">
          <ChartCard
            config={page2Data.primaryChart}
            data={activeSlice.primaryData}
            height={310}
          />
        </div>
        <div className="xl:col-span-5">
          <ChartCard
            config={page2Data.secondaryChart}
            data={activeSlice.secondaryData}
            height={310}
          />
        </div>
      </section>

      {/* Tertiary Chart + AI Executive Takeaways */}
      <section className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-stretch">
        <div className="xl:col-span-7">
          <ChartCard
            config={page2Data.tertiaryChart}
            data={activeSlice.tertiaryData}
            height={280}
          />
        </div>

        <div className="xl:col-span-5 bg-white border-[1.5px] border-[#64748B] rounded-2xl p-5 shadow-xs flex flex-col">
          <div className="flex items-center gap-2.5 mb-3">
            <div className="w-8 h-8 rounded-xl bg-[#E3FCF7] border-[1.5px] border-[#00684A] flex items-center justify-center text-[#00684A]">
              <Sparkles className="w-4 h-4" />
            </div>
            <div>
              <h3 className="font-display text-sm font-bold text-slate-900">AI Executive Takeaways</h3>
              <p className="text-xs text-slate-600">Synthesized from computed domain telemetry</p>
            </div>
          </div>

          <ul className="space-y-3 flex-1 mt-1">
            {(page2Data.aiTakeaways || []).map((takeaway, idx) => (
              <li
                key={idx}
                className="flex items-start gap-3 p-3 rounded-xl bg-[#F6F8F7] border-[1.5px] border-[#64748B] text-xs sm:text-sm text-slate-800 leading-relaxed"
              >
                <span className="font-mono text-[11px] font-bold text-[#00684A] bg-[#E3FCF7] border border-[#00684A] px-1.5 py-0.5 rounded shrink-0 mt-0.5">
                  0{idx + 1}
                </span>
                <span>{takeaway}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>
    </div>
  );
}
