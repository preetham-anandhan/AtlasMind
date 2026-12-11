import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  Check,
  CheckCircle2,
  Database,
  Eye,
  EyeOff,
  Loader2,
  ShieldCheck,
} from "lucide-react";
import { DOMAIN_OPTIONS } from "../constants/domains.js";

const PROGRESS_STEPS = [
  "Connecting Read-Only to Atlas",
  "Extracting Schemas & Exact Counts",
  "Computing Domain Analytics & Outliers",
  "Indexing Vectors into ChromaDB",
];

export function isValidMongoUri(value) {
  const trimmed = (value || "").trim();
  if (!/^mongodb(\+srv)?:\/\//i.test(trimmed)) return false;
  const afterScheme = trimmed.replace(/^mongodb(\+srv)?:\/\//i, "");
  const hostPart = afterScheme.includes("@") ? afterScheme.split("@").pop() : afterScheme;
  const host = (hostPart || "").split("/")[0].split("?")[0].trim();
  return host.length >= 3 && !/\s/.test(trimmed);
}

export default function UriLandingBox({ onConnect, isLoading, error, completed }) {
  const [uri, setUri] = useState("");
  const [selectedDomain, setSelectedDomain] = useState(null);
  const [showUri, setShowUri] = useState(false);
  const [activeStep, setActiveStep] = useState(0);

  const uriValid = isValidMongoUri(uri);
  const canSubmit = uriValid && Boolean(selectedDomain) && !isLoading;

  useEffect(() => {
    if (!isLoading) {
      setActiveStep(completed ? 3 : 0);
      return;
    }

    setActiveStep(0);
    const t1 = setTimeout(() => setActiveStep(1), 900);
    const t2 = setTimeout(() => setActiveStep(2), 1800);
    const t3 = setTimeout(() => setActiveStep(3), 2900);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
      clearTimeout(t3);
    };
  }, [isLoading, completed]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!canSubmit) return;
    onConnect(uri.trim(), selectedDomain);
  };

  return (
    <div className="min-h-screen compass-grid-bg flex items-center justify-center px-4 py-10">
      <div className="w-full max-w-3xl">
        {/* Branding Header */}
        <div className="text-center mb-7">
          <div className="flex items-center justify-center gap-3 mb-3">
            <div className="w-12 h-12 rounded-xl bg-[#00684A] border-[1.5px] border-[#00523A] flex items-center justify-center text-[#00ED64] shadow-sm">
              <Database className="w-6 h-6" />
            </div>
            <h1 className="font-display text-3xl sm:text-4xl font-bold tracking-tight text-slate-900">
              Atlas<span className="text-[#00684A]">Mind</span>
            </h1>
          </div>
          <p className="text-slate-700 text-sm sm:text-base max-w-xl mx-auto">
            Paste your MongoDB Atlas connection string to inspect schemas, visual analytics, and chat with your data.
          </p>
        </div>

        {/* Main Elevated Card */}
        <div className="bg-white border-[1.5px] border-[#64748B] rounded-2xl p-6 sm:p-8 shadow-sm">
          <form onSubmit={handleSubmit} className="space-y-6">
            {/* Step 1 — MongoDB Atlas URI Input */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label
                  htmlFor="atlas-uri"
                  className="text-sm font-semibold text-slate-900 flex items-center gap-2"
                >
                  <span className="inline-flex items-center justify-center w-5 h-5 rounded-full bg-[#E3FCF7] text-[#00684A] border border-[#00684A] font-mono text-xs font-semibold">
                    1
                  </span>
                  MongoDB Atlas Compass Connection URI
                </label>
                {uri.trim().length > 0 && (
                  <span
                    className={`text-xs font-mono px-2 py-0.5 rounded-md border ${
                      uriValid
                        ? "bg-[#E3FCF7] text-[#00684A] border-[#00684A]"
                        : "bg-amber-50 text-amber-800 border-amber-600"
                    }`}
                  >
                    {uriValid ? "Valid URI format" : "Needs mongodb+srv:// or mongodb://"}
                  </span>
                )}
              </div>

              <div className="relative">
                <input
                  id="atlas-uri"
                  type={showUri ? "text" : "password"}
                  value={uri}
                  onChange={(e) => setUri(e.target.value)}
                  placeholder="mongodb+srv://username:password@cluster.mongodb.net/database"
                  disabled={isLoading}
                  autoComplete="off"
                  spellCheck="false"
                  className="w-full bg-white border-[1.5px] border-[#64748B] rounded-xl pl-4 pr-12 py-3.5 text-sm text-slate-900 placeholder-slate-400 focus:bg-[#E3FCF7]/30 focus:outline-none focus:border-2 focus:border-[#00684A] disabled:opacity-60 font-mono transition"
                />
                <button
                  type="button"
                  onClick={() => setShowUri((prev) => !prev)}
                  aria-label={showUri ? "Hide URI" : "Show URI"}
                  className="absolute right-3 top-1/2 -translate-y-1/2 p-1.5 text-slate-500 hover:text-[#00684A] rounded-lg hover:bg-[#E3FCF7] transition"
                >
                  {showUri ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            {/* Step 2 — 6 Domain Buttons Directly Below URI Input (none selected initially) */}
            <div>
              <div className="flex items-center justify-between mb-2.5">
                <span className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                  <span className="inline-flex items-center justify-center w-5 h-5 rounded-full bg-[#E3FCF7] text-[#00684A] border border-[#00684A] font-mono text-xs font-semibold">
                    2
                  </span>
                  Select Target Industry Domain
                </span>
                <span className="text-xs font-medium text-slate-600">
                  {selectedDomain ? "Domain selected" : "Choose 1 of 6 domains"}
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                {DOMAIN_OPTIONS.map((dom) => {
                  const Icon = dom.icon;
                  const isSelected = selectedDomain === dom.id;
                  return (
                    <button
                      key={dom.id}
                      type="button"
                      disabled={isLoading}
                      onClick={() => setSelectedDomain(dom.id)}
                      aria-pressed={isSelected}
                      className={`group relative text-left p-3.5 rounded-xl transition flex items-start gap-3 ${
                        isSelected
                          ? "bg-[#E3FCF7] border-2 border-[#00684A] shadow-xs"
                          : "bg-white border-[1.5px] border-[#64748B] hover:border-[#00684A] hover:bg-[#F6F8F7]"
                      } disabled:opacity-60`}
                    >
                      <div
                        className={`w-9 h-9 rounded-lg flex items-center justify-center shrink-0 border-[1.5px] transition ${
                          isSelected
                            ? "bg-[#00684A] text-[#00ED64] border-[#00684A]"
                            : "bg-[#F6F8F7] text-slate-700 border-[#64748B] group-hover:border-[#00684A] group-hover:text-[#00684A]"
                        }`}
                      >
                        <Icon className="w-4 h-4" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center justify-between gap-1">
                          <span className="font-display text-sm font-semibold text-slate-900 truncate">
                            {dom.label}
                          </span>
                          {isSelected && (
                            <Check className="w-4 h-4 text-[#00684A] shrink-0 stroke-[2.5]" />
                          )}
                        </div>
                        <p className="text-xs text-slate-600 truncate mt-0.5">
                          {dom.examples}
                        </p>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {error && (
              <div className="flex items-start gap-2.5 bg-rose-50 border-[1.5px] border-rose-600 text-rose-900 rounded-xl p-3.5 text-sm">
                <AlertCircle className="w-4 h-4 mt-0.5 shrink-0 text-rose-600" />
                <span>{error}</span>
              </div>
            )}

            {/* Step 3 — Gated Submit Button */}
            <div className="pt-1">
              <button
                type="submit"
                disabled={!canSubmit}
                className="w-full flex items-center justify-center gap-2 bg-[#00684A] hover:bg-[#00523A] disabled:bg-slate-200 disabled:text-slate-500 disabled:border-[1.5px] disabled:border-[#64748B] text-white font-semibold py-3.5 px-6 rounded-xl transition shadow-sm"
              >
                {isLoading ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Analyzing &amp; Vectorizing Database...</span>
                  </>
                ) : (
                  <>
                    <span>Connect &amp; Analyze</span>
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
              {!canSubmit && !isLoading && (
                <p className="text-center text-xs text-slate-600 mt-2">
                  {!uriValid && !selectedDomain
                    ? "Enter a valid MongoDB URI and select 1 of the 6 domains above to continue."
                    : !uriValid
                    ? "Enter a valid mongodb+srv:// or mongodb:// URI to continue."
                    : "Click one of the 6 domain buttons above to enable analysis."}
                </p>
              )}
            </div>
          </form>

          {/* Progress Indicator */}
          {(isLoading || completed) && (
            <div className="mt-6 pt-6 border-t-[1.5px] border-slate-300">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {PROGRESS_STEPS.map((label, idx) => {
                  const isDone = completed || idx < activeStep;
                  const isCurrent = !completed && isLoading && idx === activeStep;
                  return (
                    <div
                      key={label}
                      className={`flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl border-[1.5px] text-xs sm:text-sm transition ${
                        isDone
                          ? "bg-[#E3FCF7] border-[#00684A] text-[#00684A] font-medium"
                          : isCurrent
                          ? "bg-[#F6F8F7] border-[#00684A] text-slate-900 font-semibold"
                          : "bg-white border-slate-300 text-slate-500"
                      }`}
                    >
                      {isDone ? (
                        <CheckCircle2 className="w-4 h-4 text-[#00684A] shrink-0" />
                      ) : isCurrent ? (
                        <Loader2 className="w-4 h-4 text-[#00684A] animate-spin shrink-0" />
                      ) : (
                        <span className="w-4 h-4 rounded-full border-[1.5px] border-[#64748B] shrink-0" />
                      )}
                      <span className="truncate">{label}</span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Read-only Footer */}
          <div className="mt-6 pt-4 border-t border-slate-200 flex flex-wrap items-center justify-center gap-x-5 gap-y-2 text-xs text-slate-600">
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck className="w-3.5 h-3.5 text-[#00684A]" />
              Read-only Atlas connection
            </span>
            <span>·</span>
            <span className="font-mono text-[11px]">gemini-embedding-001 (768d)</span>
            <span>·</span>
            <span>Persistent Server ChromaDB</span>
          </div>
        </div>
      </div>
    </div>
  );
}
