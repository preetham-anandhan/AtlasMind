import React, { useState } from "react";
import {
  BarChart3,
  Database,
  Menu,
  MessageSquareText,
  RefreshCw,
  ShieldAlert,
  TableProperties,
  X,
} from "lucide-react";
import { DOMAIN_MAP } from "../constants/domains.js";

export default function LeftSidebar({
  activePage,
  onSelectPage,
  domain,
  staticSummary,
  chunksIndexed,
  onNewConnection,
}) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const domainInfo = DOMAIN_MAP[domain] || DOMAIN_MAP.streaming;
  const DomainIcon = domainInfo.icon;

  const dbNames = (staticSummary?.databases || []).map((d) => d.name).join(", ") || "Atlas Cluster";

  const navItems = [
    {
      id: "overview",
      label: "Database Overview",
      sub: "Schemas & top-10 rows",
      icon: TableProperties,
    },
    {
      id: "intelligence",
      label: "Domain Intelligence",
      sub: domainInfo.page2Name,
      icon: BarChart3,
    },
    {
      id: "risk",
      label: "Risk & Anomaly Radar",
      sub: domainInfo.page3Name,
      icon: ShieldAlert,
    },
    {
      id: "chat",
      label: "RAG Chatbot",
      sub: "Grounded ChromaDB Q&A",
      icon: MessageSquareText,
    },
  ];

  const handleNavClick = (id) => {
    onSelectPage(id);
    setMobileOpen(false);
  };

  const sidebarBody = (
    <div className="flex flex-col h-full bg-white border-r-[1.5px] border-[#64748B] w-[240px]">
      {/* Brand */}
      <div className="px-4 py-4 border-b-[1.5px] border-slate-300 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-[#00684A] flex items-center justify-center text-[#00ED64] shadow-xs">
            <Database className="w-4 h-4" />
          </div>
          <div>
            <div className="font-display text-base font-bold tracking-tight text-slate-900 leading-none">
              Atlas<span className="text-[#00684A]">Mind</span>
            </div>
            <div className="text-[11px] font-mono text-slate-600 mt-0.5">
              Compass Explorer
            </div>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="md:hidden p-1 rounded-lg text-slate-600 hover:text-slate-900"
          aria-label="Close navigation"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Active Database & Domain Badge */}
      <div className="px-3.5 py-3 border-b-[1.5px] border-slate-300 bg-[#F6F8F7] space-y-2.5">
        <div className="bg-white border-[1.5px] border-[#64748B] rounded-xl p-2.5">
          <div className="flex items-center justify-between gap-1.5 mb-1">
            <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              Active Database
            </span>
            <span className="inline-flex items-center gap-1 text-[10px] font-mono font-semibold text-[#00684A] bg-[#E3FCF7] border border-[#00684A] px-1.5 py-0.5 rounded">
              <span className="w-1.5 h-1.5 rounded-full bg-[#00ED64]" />
              Live
            </span>
          </div>
          <div className="text-xs font-mono font-semibold text-slate-900 truncate" title={dbNames}>
            {dbNames}
          </div>
          <div className="mt-1.5 flex items-center gap-2 text-[11px] font-mono text-slate-600">
            <span>{staticSummary?.totalCollections || 0} cols</span>
            <span>·</span>
            <span>{(staticSummary?.totalDocuments || 0).toLocaleString()} rows</span>
          </div>
        </div>

        <div className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg bg-[#E3FCF7] border-[1.5px] border-[#00684A] text-[#00684A]">
          <DomainIcon className="w-3.5 h-3.5 text-[#00684A] shrink-0" />
          <span className="text-xs font-semibold truncate">{domainInfo.label}</span>
        </div>
      </div>

      {/* 4 Workspace Pages */}
      <nav className="flex-1 px-2.5 py-3 space-y-1.5 overflow-y-auto" aria-label="Workspace Pages">
        <div className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
          Workspace Pages
        </div>
        {navItems.map((item, idx) => {
          const Icon = item.icon;
          const isActive = activePage === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => handleNavClick(item.id)}
              className={`w-full text-left px-3 py-2.5 rounded-xl transition flex items-start gap-2.5 ${
                isActive
                  ? "bg-[#E3FCF7] border-2 border-[#00684A] text-[#00684A] shadow-xs"
                  : "bg-white border-[1.5px] border-transparent text-slate-700 hover:bg-[#F6F8F7] hover:border-[#64748B]"
              }`}
            >
              <Icon
                className={`w-4 h-4 mt-0.5 shrink-0 ${
                  isActive ? "text-[#00684A]" : "text-slate-500"
                }`}
              />
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-1">
                  <span className={`font-display text-xs font-bold truncate ${isActive ? "text-[#00684A]" : "text-slate-900"}`}>
                    {item.label}
                  </span>
                  <span className="text-[10px] font-mono text-slate-500">0{idx + 1}</span>
                </div>
                <p className="text-[11px] text-slate-600 truncate mt-0.5">{item.sub}</p>
              </div>
            </button>
          );
        })}
      </nav>

      {/* Bottom Footer + New Connection Button */}
      <div className="p-3 border-t-[1.5px] border-slate-300 space-y-2.5 bg-[#F6F8F7]">
        <div className="flex items-center justify-between text-[11px] px-1">
          <span className="text-slate-600 font-medium">Chroma Vectors</span>
          <span className="font-mono font-semibold text-[#00684A] bg-[#E3FCF7] border border-[#00684A] px-1.5 py-0.5 rounded">
            {chunksIndexed.toLocaleString()}
          </span>
        </div>
        <button
          type="button"
          onClick={onNewConnection}
          className="w-full inline-flex items-center justify-center gap-2 text-xs font-semibold bg-white hover:bg-[#E3FCF7] text-slate-900 border-[1.5px] border-[#64748B] hover:border-[#00684A] px-3 py-2.5 rounded-xl transition"
        >
          <RefreshCw className="w-3.5 h-3.5 text-[#00684A]" />
          <span>New Connection</span>
        </button>
      </div>
    </div>
  );

  return (
    <>
      {/* Mobile Header Trigger (hidden on md+ where fixed 240px sidebar is always visible) */}
      <div className="md:hidden fixed top-0 left-0 right-0 z-30 bg-white border-b-[1.5px] border-[#64748B] px-4 py-2.5 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-lg bg-[#00684A] flex items-center justify-center text-[#00ED64]">
            <Database className="w-3.5 h-3.5" />
          </div>
          <span className="font-display font-bold text-sm text-slate-900">
            Atlas<span className="text-[#00684A]">Mind</span>
          </span>
        </div>
        <button
          type="button"
          onClick={() => setMobileOpen(true)}
          className="p-1.5 rounded-lg border-[1.5px] border-[#64748B] text-slate-800 hover:bg-[#E3FCF7]"
          aria-label="Open sidebar navigation"
        >
          <Menu className="w-4 h-4" />
        </button>
      </div>

      {/* Mobile Drawer Overlay */}
      {mobileOpen && (
        <div className="md:hidden fixed inset-0 z-40 flex">
          <div
            className="fixed inset-0 bg-slate-900/35 backdrop-blur-[1px]"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-50 h-full">{sidebarBody}</div>
        </div>
      )}

      {/* Fixed 240px Left Sidebar on Desktop */}
      <aside className="hidden md:block fixed top-0 left-0 bottom-0 z-20 w-[240px]">
        {sidebarBody}
      </aside>
    </>
  );
}
