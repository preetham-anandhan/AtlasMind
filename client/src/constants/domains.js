import {
  Activity,
  CreditCard,
  Film,
  Layers,
  Package,
  ShoppingBag,
} from "lucide-react";

export const DOMAIN_OPTIONS = [
  {
    id: "streaming",
    label: "Streaming & Media",
    examples: "e.g., Netflix, Spotify",
    page2Name: "Content Virality Hub",
    page3Name: "Churn & Drop-Off Radar",
    icon: Film,
  },
  {
    id: "ecommerce",
    label: "E-Commerce",
    examples: "e.g., Amazon, Flipkart",
    page2Name: "Revenue & SKU Matrix",
    page3Name: "RFM & Return-Risk Radar",
    icon: ShoppingBag,
  },
  {
    id: "retail",
    label: "Retail & Inventory",
    examples: "e.g., Walmart, DMart",
    page2Name: "Multi-Store Sales Pulse",
    page3Name: "Stockout & Dead-Stock Radar",
    icon: Package,
  },
  {
    id: "fintech",
    label: "FinTech & Banking",
    examples: "e.g., Razorpay, Stripe",
    page2Name: "Gateway Health & Flow",
    page3Name: "Fraud & Z-Score Scanner",
    icon: CreditCard,
  },
  {
    id: "healthcare",
    label: "Healthcare & Ops",
    examples: "e.g., Clinics, Diagnostics",
    page2Name: "Dept Utilization Tracker",
    page3Name: "No-Show & Bottleneck Radar",
    icon: Activity,
  },
  {
    id: "saas",
    label: "SaaS & Product Analytics",
    examples: "e.g., Subscriptions, User Events",
    page2Name: "Feature Adoption & MRR",
    page3Name: "Workspace Churn & Seat-Drop",
    icon: Layers,
  },
];

export const DOMAIN_MAP = Object.fromEntries(DOMAIN_OPTIONS.map((d) => [d.id, d]));

/* MongoDB Compass Green Recharts Palette (Zero Blue) */
export const CHART_PALETTE = [
  "#00684A", // MongoDB Forest Green
  "#10B981", // Emerald
  "#34D399", // Mint
  "#D97706", // Warm Amber
  "#334155", // Slate Charcoal
  "#E11D48", // Coral
];

export const TONE_STYLES = {
  forest: {
    badge: "bg-[#E3FCF7] text-[#00684A] border-[#00684A]",
    bar: "bg-[#00684A]",
    iconBg: "bg-[#E3FCF7] text-[#00684A] border-[#00684A]",
  },
  emerald: {
    badge: "bg-emerald-50 text-emerald-800 border-emerald-600",
    bar: "bg-emerald-600",
    iconBg: "bg-emerald-50 text-emerald-700 border-emerald-600",
  },
  mint: {
    badge: "bg-[#E3FCF7] text-[#00684A] border-[#10B981]",
    bar: "bg-[#00ED64]",
    iconBg: "bg-[#E3FCF7] text-[#00684A] border-[#10B981]",
  },
  amber: {
    badge: "bg-amber-50 text-amber-800 border-amber-600",
    bar: "bg-amber-600",
    iconBg: "bg-amber-50 text-amber-700 border-amber-600",
  },
  slate: {
    badge: "bg-slate-100 text-slate-800 border-[#64748B]",
    bar: "bg-slate-700",
    iconBg: "bg-slate-100 text-slate-700 border-[#64748B]",
  },
  coral: {
    badge: "bg-rose-50 text-rose-800 border-rose-600",
    bar: "bg-rose-600",
    iconBg: "bg-rose-50 text-rose-700 border-rose-600",
  },
};
