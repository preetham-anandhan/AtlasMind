"""
Domain-Adaptive Analytics & Anomaly Detection Engine for AtlasMind.

Inspects fetched MongoDB collections and fields dynamically for each of the 6 supported
domains (streaming, ecommerce, retail, fintech, healthcare, saas) and produces structured
KPIs, Recharts series, interactive filter slices, statistical Z-score / cohort outliers,
and grounded Gemini executive insights for Pages 2 & 3.
"""

from collections import Counter, defaultdict
import json
import math
import os
import random
import re
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from google import genai
from google.genai import types

from .config import Settings, get_settings

VALID_DOMAINS = ("streaming", "ecommerce", "retail", "fintech", "healthcare", "saas")

DOMAIN_META: Dict[str, Dict[str, str]] = {
    "streaming": {
        "label": "Streaming & Media",
        "page2Title": "Content Virality & Binge-Velocity Hub",
        "page2Subtitle": "Watch-time leaders, genre share, and rating vs. engagement telemetry",
        "page3Title": "Subscriber Churn & Drop-Off Radar",
        "page3Subtitle": "Subscription tier risk cohorts, inactive/low-rating anomalies, and retention alerts",
    },
    "ecommerce": {
        "label": "E-Commerce",
        "page2Title": "Revenue & SKU Profitability Matrix",
        "page2Subtitle": "Top-selling SKUs, category revenue share, and Pareto 80/20 concentration",
        "page3Title": "Customer RFM & Return-Risk Detector",
        "page3Subtitle": "RFM segmentation (VIP, Repeat, At-Risk) and refund/cancellation anomaly radar",
    },
    "retail": {
        "label": "Retail & Inventory",
        "page2Title": "Multi-Store Sales & Basket Pulse",
        "page2Subtitle": "Branch revenue comparison, category sales share, and peak basket dynamics",
        "page3Title": "Stockout Crisis & Dead-Stock Early Warning",
        "page3Subtitle": "Inventory health segmentation, low-stock alerts, and overstocked dead inventory",
    },
    "fintech": {
        "label": "FinTech & Banking",
        "page2Title": "Payment Gateway Health & Volume Flow",
        "page2Subtitle": "Success vs. failure breakdown by payment method and transaction volume flow",
        "page3Title": "Fraud Velocity & Z-Score Outlier Scanner",
        "page3Subtitle": "Statistical Z-score outlier detection (Z > 2.5) and gateway failure code radar",
    },
    "healthcare": {
        "label": "Healthcare & Ops",
        "page2Title": "Department Utilization & Peak Load Tracker",
        "page2Subtitle": "Appointment volume by department/doctor, completion rates, and peak load",
        "page3Title": "Patient No-Show & Bottleneck Forecaster",
        "page3Subtitle": "Cancellation/no-show breakdown, turnaround delay outliers, and diagnosis trends",
    },
    "saas": {
        "label": "SaaS & Product Analytics",
        "page2Title": "Feature Adoption & MRR Expansion Pulse",
        "page2Subtitle": "Plan-tier revenue breakdown, top active features, and DAU/usage telemetry",
        "page3Title": "Workspace Churn & Seat-Drop Radar",
        "page3Subtitle": "Inactive workspace cohorts, seat-downgrade/low-engagement risks, and retention insights",
    },
}

_LABEL_KEYS = (
    "title",
    "name",
    "sku_name",
    "product_name",
    "product",
    "sku",
    "item",
    "movie",
    "show",
    "merchant",
    "store_name",
    "store",
    "branch",
    "doctor_name",
    "doctor",
    "patient_name",
    "patient",
    "department",
    "username",
    "full_name",
    "fullName",
    "email",
    "order_id",
    "transaction_id",
    "tx_id",
    "appointment_id",
    "code",
)

_ID_EXCLUDE_PATTERNS = ("_id", "uuid", "token", "hash", "password", "secret")


def _to_float(val: Any) -> Optional[float]:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val) if math.isfinite(val) else None
    if isinstance(val, str):
        cleaned = re.sub(r"[,$₹€£%\s]", "", val.strip())
        if not cleaned:
            return None
        try:
            num = float(cleaned)
            return num if math.isfinite(num) else None
        except ValueError:
            return None
    return None


def _flatten_record(entry: Dict[str, Any]) -> Dict[str, Any]:
    """Flatten a document entry {database, collection, document} up to 2 levels."""
    doc = entry.get("document", {}) if "document" in entry else entry
    flat: Dict[str, Any] = {
        "_collection": entry.get("collection", "records"),
        "_database": entry.get("database", "default"),
        "_id": str(doc.get("_id", "")),
    }
    if not isinstance(doc, dict):
        return flat
    for k, v in doc.items():
        if isinstance(v, dict):
            for nk, nv in v.items():
                if not isinstance(nv, dict):
                    flat[f"{k}.{nk}"] = nv
                if nk not in flat:
                    flat[nk] = nv
        else:
            flat[k] = v
    return flat


def _extract_tokens(field_name: str) -> List[str]:
    spaced = re.sub(r"([a-z])([A-Z])", r"\1_\2", field_name)
    return [t for t in re.split(r"[._\-\s]+", spaced.lower()) if t]


def _find_field(
    records: Sequence[Dict[str, Any]],
    keywords: Sequence[str],
    kind: str = "numeric",
    exclude_fields: Sequence[str] = (),
) -> Optional[str]:
    """Find the best matching field name by semantic keyword priority and value type."""
    if not records:
        return None

    excluded = {f.lower() for f in exclude_fields}
    candidate_stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"num": 0, "str": 0, "total": 0, "distinct": set()})

    sample = records[:400]
    for rec in sample:
        for k, v in rec.items():
            if k.startswith("_") or k.lower() in excluded:
                continue
            if any(pat in k.lower() for pat in _ID_EXCLUDE_PATTERNS) and k.lower() not in ("order_id", "transaction_id"):
                continue
            stats = candidate_stats[k]
            stats["total"] += 1
            num = _to_float(v)
            if num is not None:
                stats["num"] += 1
            elif isinstance(v, str) and v.strip():
                stats["str"] += 1
                if len(stats["distinct"]) < 50:
                    stats["distinct"].add(v.strip())
            elif isinstance(v, list) and v and all(isinstance(x, str) for x in v):
                stats["str"] += 1
                if len(stats["distinct"]) < 50:
                    stats["distinct"].add(str(v[0]).strip())

    best_field: Optional[str] = None
    best_score = -1.0

    for field_name, stats in candidate_stats.items():
        if stats["total"] == 0:
            continue
        if kind == "numeric" and stats["num"] / stats["total"] < 0.45:
            continue
        if kind == "categorical" and stats["str"] / stats["total"] < 0.45:
            continue

        lower_name = field_name.lower()
        leaf_name = lower_name.split(".")[-1]
        tokens = set(_extract_tokens(leaf_name))

        kw_score = 0.0
        for idx, kw in enumerate(keywords):
            weight = (len(keywords) - idx) * 2.0
            kw_l = kw.lower()
            if leaf_name == kw_l:
                kw_score += 12.0 + weight
            elif kw_l in tokens:
                kw_score += 8.0 + weight
            elif kw_l in leaf_name:
                kw_score += 4.0 + weight

        if kw_score <= 0:
            continue

        if kind == "categorical":
            distinct_cnt = len(stats["distinct"])
            if 1 < distinct_cnt <= 30:
                kw_score += 3.0
            elif distinct_cnt == 1:
                kw_score -= 1.5

        if kw_score > best_score:
            best_score = kw_score
            best_field = field_name

    return best_field


def _find_any_numeric(records: Sequence[Dict[str, Any]], exclude: Sequence[str] = ()) -> Optional[str]:
    excluded = {e.lower() for e in exclude}
    counts: Counter = Counter()
    for rec in records[:250]:
        for k, v in rec.items():
            if k.startswith("_") or k.lower() in excluded:
                continue
            if _to_float(v) is not None:
                counts[k] += 1
    return counts.most_common(1)[0][0] if counts else None


def _find_any_categorical(records: Sequence[Dict[str, Any]], exclude: Sequence[str] = ()) -> Optional[str]:
    excluded = {e.lower() for e in exclude}
    distinct: Dict[str, set] = defaultdict(set)
    counts: Counter = Counter()
    for rec in records[:250]:
        for k, v in rec.items():
            if k.startswith("_") or k.lower() in excluded:
                continue
            if any(pat in k.lower() for pat in _ID_EXCLUDE_PATTERNS):
                continue
            if isinstance(v, str) and 0 < len(v.strip()) <= 50:
                counts[k] += 1
                if len(distinct[k]) < 40:
                    distinct[k].add(v.strip())
    best = None
    best_s = -1
    for k, cnt in counts.items():
        d_len = len(distinct[k])
        if 2 <= d_len <= 25 and cnt > best_s:
            best_s = cnt
            best = k
    return best


def _pick_label(rec: Dict[str, Any], preferred_fields: Sequence[Optional[str]] = ()) -> str:
    for f in preferred_fields:
        if f and rec.get(f) is not None and str(rec.get(f)).strip():
            return str(rec[f]).strip()[:42]
    for key in _LABEL_KEYS:
        for rk, rv in rec.items():
            if rk.split(".")[-1].lower() == key.lower() and rv is not None and str(rv).strip():
                return str(rv).strip()[:42]
    for rk, rv in rec.items():
        if not rk.startswith("_") and isinstance(rv, str) and 1 <= len(rv.strip()) <= 45:
            return rv.strip()[:42]
    return str(rec.get("_id") or "Record")[:24]


def _extract_categories(val: Any) -> List[str]:
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if isinstance(val, str) and val.strip():
        if "," in val and len(val) < 80:
            return [p.strip() for p in val.split(",") if p.strip()]
        return [val.strip()]
    return []


def _format_compact(num: float) -> str:
    abs_v = abs(num)
    if abs_v >= 1_000_000:
        return f"{num / 1_000_000:.2f}M"
    if abs_v >= 1_000:
        return f"{num / 1_000:.1f}K"
    if abs_v == int(abs_v):
        return f"{int(num):,}"
    return f"{num:,.2f}"


def _compute_z_stats(values: Sequence[float]) -> Tuple[float, float, List[float]]:
    if not values:
        return 0.0, 0.0, []
    mean = sum(values) / len(values)
    variance = sum((v - mean) ** 2 for v in values) / len(values)
    std = math.sqrt(variance)
    if std <= 1e-9:
        return mean, 0.0, [0.0 for _ in values]
    return mean, std, [(v - mean) / std for v in values]


def _severity_from_z(z: float, force_high: bool = False) -> str:
    az = abs(z)
    if az >= 2.8:
        return "critical"
    if az >= 2.0 or force_high:
        return "high"
    if az >= 1.2:
        return "medium"
    return "low"


def _build_severity_counts(anomalies: Sequence[Dict[str, Any]]) -> Dict[str, int]:
    counts = {"all": len(anomalies), "critical": 0, "high": 0, "medium": 0, "low": 0}
    for item in anomalies:
        sev = item.get("severity", "low")
        if sev in counts:
            counts[sev] += 1
    return counts


def _build_donut(counter: Counter, limit: int = 7) -> List[Dict[str, Any]]:
    total = sum(counter.values()) or 1
    items = counter.most_common(limit)
    out = []
    for name, val in items:
        out.append(
            {
                "name": str(name)[:28],
                "value": round(float(val), 2),
                "share": round((float(val) / total) * 100.0, 1),
            }
        )
    return out


def _group_records_by_collection(documents: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for entry in documents:
        col = entry.get("collection", "records")
        grouped[col].append(_flatten_record(entry))
    return grouped


def _pick_collection(
    grouped: Dict[str, List[Dict[str, Any]]],
    preferred_names: Sequence[str],
) -> List[Dict[str, Any]]:
    if not grouped:
        return []
    for kw in preferred_names:
        for col_name, recs in grouped.items():
            if kw in col_name.lower() and recs:
                return recs
    # Fallback to largest collection
    return max(grouped.values(), key=len)


def _all_records(grouped: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    combined: List[Dict[str, Any]] = []
    for recs in grouped.values():
        combined.extend(recs)
    return combined


# ---------------------------------------------------------------------------
# 1. STREAMING & MEDIA
# ---------------------------------------------------------------------------
def _analyze_streaming(
    grouped: Dict[str, List[Dict[str, Any]]],
    static_summary: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    all_recs = _all_records(grouped)
    content_recs = _pick_collection(grouped, ("movie", "title", "content", "show", "track", "song", "video", "stream"))
    user_recs = _pick_collection(grouped, ("user", "subscriber", "member", "account", "viewer", "profile"))

    watch_field = _find_field(content_recs, ("watch_time", "watch_hours", "views", "streams", "plays", "minutes", "popularity", "count"), "numeric") or _find_any_numeric(content_recs)
    rating_field = _find_field(content_recs, ("rating", "score", "imdb", "stars", "completion", "completion_rate"), "numeric", exclude_fields=[watch_field or ""])
    genre_field = _find_field(content_recs, ("genre", "genres", "category", "type", "mood"), "categorical") or "_collection"

    def _compute_p2_slice(recs: List[Dict[str, Any]]) -> Dict[str, Any]:
        sorted_items = []
        genre_counter: Counter = Counter()
        scatter_points = []
        total_watch = 0.0
        ratings = []

        for r in recs:
            lbl = _pick_label(r)
            w_val = _to_float(r.get(watch_field)) if watch_field else 1.0
            w_val = w_val if w_val is not None else 0.0
            r_val = _to_float(r.get(rating_field)) if rating_field else None
            cats = _extract_categories(r.get(genre_field)) or [str(r.get("_collection", "Catalog"))]
            for c in cats:
                genre_counter[c] += max(w_val, 1.0) if watch_field else 1.0
            total_watch += w_val
            if r_val is not None:
                ratings.append(r_val)
            sorted_items.append({"name": lbl, "value": round(w_val, 2), "rating": r_val or 0.0, "genre": cats[0]})
            if r_val is not None and len(scatter_points) < 60:
                scatter_points.append({"name": lbl, "x": round(r_val, 2), "y": round(w_val, 2)})

        sorted_items.sort(key=lambda x: x["value"], reverse=True)
        top_titles = sorted_items[:10]
        avg_rating = (sum(ratings) / len(ratings)) if ratings else 0.0
        top_title_name = top_titles[0]["name"] if top_titles else "N/A"

        kpis = [
            {"label": "Catalog Titles", "value": f"{len(recs):,}", "subtext": f"From {len(grouped)} collection(s)", "tone": "forest"},
            {"label": f"Total {(watch_field or 'Engagement').replace('_', ' ').title()}", "value": _format_compact(total_watch), "subtext": "Aggregate watch volume", "tone": "emerald"},
            {"label": f"Avg {(rating_field or 'Rating').replace('_', ' ').title()}", "value": f"{avg_rating:.2f}" if ratings else "N/A", "subtext": "Audience quality score", "tone": "mint"},
            {"label": "Top Performing Title", "value": top_title_name[:22], "subtext": f"{_format_compact(top_titles[0]['value']) if top_titles else 0} peak", "tone": "slate"},
        ]

        if not scatter_points:
            scatter_points = [{"name": item["name"], "x": idx + 1, "y": item["value"]} for idx, item in enumerate(top_titles)]

        return {
            "kpis": kpis,
            "primaryData": top_titles,
            "secondaryData": _build_donut(genre_counter),
            "tertiaryData": scatter_points,
        }

    # Build genre options
    all_genres: Counter = Counter()
    for r in content_recs:
        for c in (_extract_categories(r.get(genre_field)) or [str(r.get("_collection", "Catalog"))]):
            all_genres[c] += 1
    genre_options = [g for g, _ in all_genres.most_common(12)]

    slices: Dict[str, Any] = {"ALL": _compute_p2_slice(content_recs)}
    for g in genre_options:
        filtered = [
            r for r in content_recs
            if g in (_extract_categories(r.get(genre_field)) or [str(r.get("_collection", "Catalog"))])
        ]
        if filtered:
            slices[g] = _compute_p2_slice(filtered)

    # Page 3: Subscriber Churn & Drop-Off Radar
    tier_field = _find_field(user_recs, ("tier", "plan", "subscription", "membership", "segment"), "categorical") or "_collection"
    inactive_field = _find_field(user_recs, ("inactive_days", "days_inactive", "churn_score", "risk", "drop_off", "skip_rate", "watch_hours", "engagement"), "numeric") or _find_any_numeric(user_recs)
    status_field = _find_field(user_recs, ("status", "churned", "state", "active"), "categorical")

    cohort_buckets: Dict[str, Dict[str, int]] = defaultdict(lambda: {"highRisk": 0, "mediumRisk": 0, "healthy": 0})
    anomalies: List[Dict[str, Any]] = []
    outlier_points: List[Dict[str, Any]] = []

    vals_for_z = [
        (_to_float(r.get(inactive_field)) or 0.0)
        for r in user_recs
        if inactive_field and _to_float(r.get(inactive_field)) is not None
    ]
    mean_v, std_v, z_list = _compute_z_stats(vals_for_z)
    z_idx = 0

    for idx, rec in enumerate(user_recs):
        tier = str(rec.get(tier_field) or rec.get("_collection") or "Standard")[:24]
        status_str = str(rec.get(status_field) or "").lower() if status_field else ""
        num_val = _to_float(rec.get(inactive_field)) if inactive_field else None
        z_val = 0.0
        if num_val is not None and z_idx < len(z_list):
            z_val = z_list[z_idx]
            z_idx += 1

        is_low_engagement = False
        if inactive_field and any(k in inactive_field.lower() for k in ("watch", "engagement", "rating", "session")):
            is_low_engagement = z_val < -1.0
        else:
            is_low_engagement = z_val > 1.0

        is_churn_flag = any(w in status_str for w in ("churn", "cancel", "inactive", "suspended", "paused", "at_risk", "risk"))

        if is_churn_flag or abs(z_val) >= 1.8:
            cohort_buckets[tier]["highRisk"] += 1
        elif is_low_engagement or abs(z_val) >= 0.9:
            cohort_buckets[tier]["mediumRisk"] += 1
        else:
            cohort_buckets[tier]["healthy"] += 1

        if is_churn_flag or is_low_engagement or abs(z_val) >= 1.2:
            sev = "critical" if (is_churn_flag and abs(z_val) >= 1.8) or abs(z_val) >= 2.6 else ("high" if is_churn_flag or abs(z_val) >= 1.7 else "medium")
            anomalies.append(
                {
                    "id": str(rec.get("_id") or f"u-{idx}"),
                    "collection": str(rec.get("_collection", "users")),
                    "title": _pick_label(rec),
                    "cohort": tier,
                    "metricLabel": (inactive_field or "status").replace("_", " "),
                    "metricValue": f"{num_val:,.2f}" if num_val is not None else (status_str or "flagged"),
                    "zScore": round(z_val, 2),
                    "severity": sev,
                    "reason": f"Tier '{tier}' subscriber shows {'churn/inactive flag' if is_churn_flag else 'engagement drop-off outlier'} (Z={z_val:+.2f})",
                    "recommendedAction": "Trigger win-back recommendation campaign & personalized watchlist digest",
                }
            )
        if num_val is not None and len(outlier_points) < 60:
            outlier_points.append({"name": _pick_label(rec), "x": idx + 1, "y": round(num_val, 2), "z": round(z_val, 2)})

    # Ensure at least a few informative low/medium cohorts if dataset has very uniform rows
    if not anomalies and all_recs:
        for idx, rec in enumerate(all_recs[:6]):
            anomalies.append(
                {
                    "id": str(rec.get("_id") or f"s-{idx}"),
                    "collection": str(rec.get("_collection", "catalog")),
                    "title": _pick_label(rec),
                    "cohort": str(rec.get(tier_field) or "General"),
                    "metricLabel": (inactive_field or "records"),
                    "metricValue": str(rec.get(inactive_field) or "baseline"),
                    "zScore": 0.5,
                    "severity": "low",
                    "reason": "Baseline monitoring cohort; no severe churn outlier detected",
                    "recommendedAction": "Maintain standard engagement cadence",
                }
            )

    anomalies.sort(key=lambda a: ({"critical": 4, "high": 3, "medium": 2, "low": 1}[a["severity"]], abs(a["zScore"])), reverse=True)
    cohort_data = [{"segment": k, **v} for k, v in list(cohort_buckets.items())[:8]]
    sev_counts = _build_severity_counts(anomalies)
    at_risk_total = sev_counts["critical"] + sev_counts["high"]
    churn_pct = (at_risk_total / max(len(user_recs), 1)) * 100.0

    meta = DOMAIN_META["streaming"]
    page2 = {
        "domain": "streaming",
        "domainLabel": meta["label"],
        "title": meta["page2Title"],
        "subtitle": meta["page2Subtitle"],
        "filterConfig": {
            "label": f"Filter by {genre_field.replace('_', ' ').title()}",
            "allLabel": "All Genres / Segments",
            "options": genre_options,
        },
        "primaryChart": {
            "title": f"Top 10 Titles by {(watch_field or 'Engagement').replace('_', ' ').title()}",
            "subtitle": "Ranked by observed watch volume",
            "type": "horizontal_bar",
            "xKey": "name",
            "series": [{"key": "value", "label": (watch_field or "Watch Volume").replace("_", " ").title(), "color": "#00684A"}],
        },
        "secondaryChart": {
            "title": "Genre / Content Distribution",
            "subtitle": "Share across catalog categories",
            "type": "donut",
            "nameKey": "name",
            "valueKey": "value",
        },
        "tertiaryChart": {
            "title": "Rating vs. Watch Engagement",
            "subtitle": "Title quality score plotted against watch velocity",
            "type": "scatter",
            "xKey": "x",
            "yKey": "y",
            "xLabel": (rating_field or "Index").replace("_", " ").title(),
            "yLabel": (watch_field or "Watch Volume").replace("_", " ").title(),
        },
        "slices": slices,
        "aiTakeaways": [
            f"Analyzed {len(content_recs):,} streaming catalog records across {static_summary.get('totalCollections', 1)} collection(s).",
            f"Top title '{slices['ALL']['primaryData'][0]['name'] if slices['ALL']['primaryData'] else 'N/A'}' leads engagement with {_format_compact(slices['ALL']['primaryData'][0]['value']) if slices['ALL']['primaryData'] else 0}.",
            f"Leading genre/segment is '{slices['ALL']['secondaryData'][0]['name'] if slices['ALL']['secondaryData'] else 'N/A'}' ({slices['ALL']['secondaryData'][0]['share'] if slices['ALL']['secondaryData'] else 0}% share).",
        ],
    }

    page3 = {
        "domain": "streaming",
        "domainLabel": meta["label"],
        "title": meta["page3Title"],
        "subtitle": meta["page3Subtitle"],
        "kpis": [
            {"label": "Subscribers Evaluated", "value": f"{len(user_recs):,}", "subtext": "Cohort records scanned", "tone": "slate"},
            {"label": "High/Critical Churn Risk", "value": f"{at_risk_total:,}", "subtext": f"{churn_pct:.1f}% of evaluated cohort", "tone": "coral"},
            {"label": "Flagged Drop-Offs", "value": f"{len(anomalies):,}", "subtext": "Statistical & status alerts", "tone": "amber"},
            {"label": "Subscription Tiers", "value": f"{len(cohort_data)}", "subtext": "Active risk segments", "tone": "forest"},
        ],
        "cohortChart": {
            "title": "Churn Risk by Subscription Tier",
            "subtitle": "Stacked subscriber risk distribution per tier",
            "type": "stacked_bar",
            "xKey": "segment",
            "series": [
                {"key": "highRisk", "label": "High Risk", "color": "#E11D48"},
                {"key": "mediumRisk", "label": "Medium Risk", "color": "#D97706"},
                {"key": "healthy", "label": "Healthy", "color": "#00684A"},
            ],
            "data": cohort_data,
        },
        "outlierChart": {
            "title": f"Drop-Off Outlier Distribution ({(inactive_field or 'Engagement').replace('_', ' ').title()})",
            "subtitle": f"Mean={mean_v:.2f}, StdDev={std_v:.2f}",
            "type": "scatter",
            "xKey": "x",
            "yKey": "y",
            "xLabel": "Record Index",
            "yLabel": (inactive_field or "Metric").replace("_", " ").title(),
            "data": outlier_points,
        },
        "anomalies": anomalies[:40],
        "severityCounts": sev_counts,
        "aiInsights": [
            f"{at_risk_total} subscribers/records show critical or high churn risk ({churn_pct:.1f}% of cohort).",
            f"Highest concentration of risk appears in tier '{cohort_data[0]['segment'] if cohort_data else 'N/A'}'.",
            "Prioritize automated re-engagement nudges for users exceeding 1.7 SD inactivity or flagged as cancelled/paused.",
        ],
    }
    return page2, page3


# ---------------------------------------------------------------------------
# 2. E-COMMERCE
# ---------------------------------------------------------------------------
def _analyze_ecommerce(
    grouped: Dict[str, List[Dict[str, Any]]],
    static_summary: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    order_recs = _pick_collection(grouped, ("order", "sale", "transaction", "checkout", "invoice"))
    prod_recs = _pick_collection(grouped, ("product", "sku", "item", "catalog", "order"))
    primary_recs = order_recs if order_recs else prod_recs

    rev_field = _find_field(primary_recs, ("total", "revenue", "amount", "price", "sales", "subtotal", "gmv", "profit"), "numeric") or _find_any_numeric(primary_recs)
    qty_field = _find_field(primary_recs, ("quantity", "qty", "units", "count", "sold"), "numeric", exclude_fields=[rev_field or ""])
    cat_field = _find_field(primary_recs, ("category", "department", "product_category", "segment", "type"), "categorical") or "_collection"
    sku_field = _find_field(primary_recs, ("sku", "product_name", "product", "title", "item", "name"), "categorical", exclude_fields=[cat_field])

    def _compute_p2_slice(recs: List[Dict[str, Any]]) -> Dict[str, Any]:
        sku_rev: Counter = Counter()
        cat_rev: Counter = Counter()
        total_rev = 0.0
        total_units = 0.0

        for r in recs:
            rev = _to_float(r.get(rev_field)) if rev_field else 0.0
            rev = rev if rev is not None else 0.0
            qty = _to_float(r.get(qty_field)) if qty_field else 1.0
            qty = qty if qty is not None else 1.0
            total_rev += rev
            total_units += qty
            sku_lbl = _pick_label(r, preferred_fields=[sku_field])
            sku_rev[sku_lbl] += rev if rev > 0 else qty
            cats = _extract_categories(r.get(cat_field)) or [str(r.get("_collection", "General"))]
            for c in cats:
                cat_rev[c] += rev if rev > 0 else 1.0

        top_skus = [{"name": k, "value": round(v, 2)} for k, v in sku_rev.most_common(10)]
        # Build Pareto 80/20 curve across top 12 SKUs
        pareto_items = sku_rev.most_common(12)
        pareto_sum = sum(v for _, v in pareto_items) or 1.0
        cum = 0.0
        pareto_data = []
        for name, val in pareto_items:
            cum += val
            pareto_data.append(
                {
                    "name": name[:18],
                    "revenue": round(val, 2),
                    "cumulativePct": round((cum / pareto_sum) * 100.0, 1),
                }
            )

        aov = total_rev / max(len(recs), 1)
        kpis = [
            {"label": "Orders / Records", "value": f"{len(recs):,}", "subtext": "Evaluated transactions", "tone": "forest"},
            {"label": "Gross Revenue", "value": f"${_format_compact(total_rev)}", "subtext": f"Avg order value ${aov:,.2f}", "tone": "emerald"},
            {"label": "Units / Volume", "value": _format_compact(total_units), "subtext": "Aggregate SKU units", "tone": "mint"},
            {"label": "Top SKU Revenue", "value": top_skus[0]["name"][:20] if top_skus else "N/A", "subtext": f"${_format_compact(top_skus[0]['value']) if top_skus else 0}", "tone": "slate"},
        ]
        return {
            "kpis": kpis,
            "primaryData": top_skus,
            "secondaryData": _build_donut(cat_rev),
            "tertiaryData": pareto_data,
        }

    cat_counts: Counter = Counter()
    for r in primary_recs:
        for c in (_extract_categories(r.get(cat_field)) or [str(r.get("_collection", "General"))]):
            cat_counts[c] += 1
    cat_options = [c for c, _ in cat_counts.most_common(12)]
    slices: Dict[str, Any] = {"ALL": _compute_p2_slice(primary_recs)}
    for cat in cat_options:
        filtered = [
            r for r in primary_recs
            if cat in (_extract_categories(r.get(cat_field)) or [str(r.get("_collection", "General"))])
        ]
        if filtered:
            slices[cat] = _compute_p2_slice(filtered)

    # Page 3: Customer RFM & Return-Risk Detector
    cust_field = _find_field(primary_recs, ("customer_id", "customer", "user_id", "email", "buyer", "client"), "categorical")
    status_field = _find_field(primary_recs, ("status", "order_status", "return_status", "state", "refunded"), "categorical")
    return_field = _find_field(primary_recs, ("return_rate", "refund_amount", "refund", "returns", "discount"), "numeric")

    cust_orders: Counter = Counter()
    cust_spend: Counter = Counter()
    for r in primary_recs:
        cid = str(r.get(cust_field) or _pick_label(r))[:28]
        cust_orders[cid] += 1
        cust_spend[cid] += (_to_float(r.get(rev_field)) or 0.0) if rev_field else 1.0

    rfm_counts = Counter({"VIP": 0, "Repeat": 0, "Promising": 0, "At-Risk": 0})
    spend_vals = list(cust_spend.values())
    high_spend_thresh = sorted(spend_vals)[int(len(spend_vals) * 0.75)] if spend_vals else 0

    anomalies: List[Dict[str, Any]] = []
    rev_values = [(_to_float(r.get(rev_field)) or 0.0) for r in primary_recs if rev_field and _to_float(r.get(rev_field)) is not None]
    mean_r, std_r, z_r = _compute_z_stats(rev_values)
    z_pos = 0

    for cid, cnt in cust_orders.items():
        if cnt >= 3 and cust_spend[cid] >= high_spend_thresh:
            rfm_counts["VIP"] += 1
        elif cnt >= 2:
            rfm_counts["Repeat"] += 1
        elif cust_spend[cid] > 0:
            rfm_counts["Promising"] += 1
        else:
            rfm_counts["At-Risk"] += 1

    outlier_points: List[Dict[str, Any]] = []
    for idx, r in enumerate(primary_recs):
        status_s = str(r.get(status_field) or "").lower() if status_field else ""
        ret_v = _to_float(r.get(return_field)) if return_field else None
        rev_v = _to_float(r.get(rev_field)) if rev_field else None
        zv = 0.0
        if rev_v is not None and z_pos < len(z_r):
            zv = z_r[z_pos]
            z_pos += 1

        is_return_or_cancel = any(k in status_s for k in ("return", "refund", "cancel", "dispute", "chargeback", "fail"))
        if is_return_or_cancel:
            rfm_counts["At-Risk"] += 1

        if is_return_or_cancel or (ret_v and ret_v > 0) or abs(zv) >= 2.0:
            sev = "critical" if (is_return_or_cancel and abs(zv) >= 1.5) or abs(zv) >= 2.8 else ("high" if is_return_or_cancel or abs(zv) >= 2.0 else "medium")
            anomalies.append(
                {
                    "id": str(r.get("_id") or f"o-{idx}"),
                    "collection": str(r.get("_collection", "orders")),
                    "title": _pick_label(r, preferred_fields=[sku_field, cust_field]),
                    "cohort": status_s.title() if status_s else "Outlier Order",
                    "metricLabel": (rev_field or return_field or "status").replace("_", " "),
                    "metricValue": f"${rev_v:,.2f}" if rev_v is not None else (status_s or "flagged"),
                    "zScore": round(zv, 2),
                    "severity": sev,
                    "reason": f"{'Refund/cancellation risk' if is_return_or_cancel else 'High-value/return Z-score outlier'} (Z={zv:+.2f})",
                    "recommendedAction": "Audit return reason codes & verify fulfillment quality",
                }
            )
        if rev_v is not None and len(outlier_points) < 60:
            outlier_points.append({"name": _pick_label(r), "x": idx + 1, "y": round(rev_v, 2)})

    anomalies.sort(key=lambda a: ({"critical": 4, "high": 3, "medium": 2, "low": 1}[a["severity"]], abs(a["zScore"])), reverse=True)
    sev_counts = _build_severity_counts(anomalies)
    rfm_data = [{"segment": seg, "customers": cnt} for seg, cnt in rfm_counts.items()]

    meta = DOMAIN_META["ecommerce"]
    page2 = {
        "domain": "ecommerce",
        "domainLabel": meta["label"],
        "title": meta["page2Title"],
        "subtitle": meta["page2Subtitle"],
        "filterConfig": {
            "label": f"Filter by {cat_field.replace('_', ' ').title()}",
            "allLabel": "All Categories",
            "options": cat_options,
        },
        "primaryChart": {
            "title": "Top 10 Selling SKUs / Items",
            "subtitle": f"Ranked by {(rev_field or 'volume').replace('_', ' ')}",
            "type": "horizontal_bar",
            "xKey": "name",
            "series": [{"key": "value", "label": "Revenue ($)", "color": "#00684A"}],
        },
        "secondaryChart": {
            "title": "Category Revenue Share",
            "subtitle": "Revenue contribution by category",
            "type": "donut",
            "nameKey": "name",
            "valueKey": "value",
        },
        "tertiaryChart": {
            "title": "Pareto 80/20 Revenue Concentration",
            "subtitle": "SKU revenue bars vs. cumulative revenue % curve",
            "type": "composed_pareto",
            "xKey": "name",
            "barKey": "revenue",
            "lineKey": "cumulativePct",
        },
        "slices": slices,
        "aiTakeaways": [
            f"Evaluated {len(primary_recs):,} e-commerce records totaling ${_format_compact(sum(_to_float(r.get(rev_field)) or 0 for r in primary_recs))}.",
            f"Top SKU '{slices['ALL']['primaryData'][0]['name'] if slices['ALL']['primaryData'] else 'N/A'}' anchors catalog revenue.",
            "Use the Pareto 80/20 curve to identify top-decile SKUs driving majority margin.",
        ],
    }

    page3 = {
        "domain": "ecommerce",
        "domainLabel": meta["label"],
        "title": meta["page3Title"],
        "subtitle": meta["page3Subtitle"],
        "kpis": [
            {"label": "RFM Cohorts", "value": f"{sum(rfm_counts.values()):,}", "subtext": f"{rfm_counts['VIP']} VIP · {rfm_counts['At-Risk']} At-Risk", "tone": "slate"},
            {"label": "Return / Cancel Alerts", "value": f"{sev_counts['critical'] + sev_counts['high']:,}", "subtext": "High & critical severity", "tone": "coral"},
            {"label": "Total Flagged Anomalies", "value": f"{len(anomalies):,}", "subtext": "Refunds, cancels & outliers", "tone": "amber"},
            {"label": "Mean Order Value", "value": f"${mean_r:,.2f}", "subtext": f"StdDev ${std_r:,.2f}", "tone": "forest"},
        ],
        "cohortChart": {
            "title": "Customer RFM Segment Distribution",
            "subtitle": "VIP, Repeat, Promising, and At-Risk breakdown",
            "type": "bar",
            "xKey": "segment",
            "series": [{"key": "customers", "label": "Accounts / Orders", "color": "#00684A"}],
            "data": rfm_data,
        },
        "outlierChart": {
            "title": "Order Value Outlier Distribution",
            "subtitle": "Individual order values across sequence",
            "type": "scatter",
            "xKey": "x",
            "yKey": "y",
            "xLabel": "Order Index",
            "yLabel": "Order Value ($)",
            "data": outlier_points,
        },
        "anomalies": anomalies[:40],
        "severityCounts": sev_counts,
        "aiInsights": [
            f"Detected {sev_counts['critical'] + sev_counts['high']} high/critical return or cancellation anomalies.",
            f"RFM segmentation shows {rfm_counts['At-Risk']} At-Risk accounts alongside {rfm_counts['VIP']} VIP buyers.",
            "Target At-Risk repeat buyers with store-credit recovery offers before churn solidifies.",
        ],
    }
    return page2, page3


# ---------------------------------------------------------------------------
# 3. RETAIL & INVENTORY
# ---------------------------------------------------------------------------
def _analyze_retail(
    grouped: Dict[str, List[Dict[str, Any]]],
    static_summary: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    sales_recs = _pick_collection(grouped, ("sale", "pos", "receipt", "order", "transaction", "store"))
    inv_recs = _pick_collection(grouped, ("inventory", "stock", "product", "warehouse", "item", "sku"))
    p2_recs = sales_recs if sales_recs else inv_recs

    rev_field = _find_field(p2_recs, ("revenue", "sales", "total", "amount", "price", "value"), "numeric") or _find_any_numeric(p2_recs)
    qty_field = _find_field(p2_recs, ("quantity", "qty", "units", "items", "basket_size", "stock"), "numeric", exclude_fields=[rev_field or ""])
    store_field = _find_field(p2_recs, ("store", "branch", "location", "city", "outlet", "warehouse"), "categorical") or "_collection"
    cat_field = _find_field(p2_recs, ("category", "department", "aisle", "section", "type"), "categorical", exclude_fields=[store_field]) or "_collection"

    def _compute_p2_slice(recs: List[Dict[str, Any]]) -> Dict[str, Any]:
        store_rev: Counter = Counter()
        cat_rev: Counter = Counter()
        daily_rev: Counter = Counter()
        total_rev = 0.0
        total_basket = 0.0

        for idx, r in enumerate(recs):
            rev = _to_float(r.get(rev_field)) if rev_field else 0.0
            rev = rev if rev is not None else 0.0
            qty = _to_float(r.get(qty_field)) if qty_field else 1.0
            qty = qty if qty is not None else 1.0
            total_rev += rev
            total_basket += qty
            st = str(r.get(store_field) or "Main Store")[:24]
            store_rev[st] += rev if rev > 0 else qty
            ct = str(r.get(cat_field) or "General")[:24]
            cat_rev[ct] += rev if rev > 0 else 1.0
            bucket_label = str(r.get("date") or r.get("day") or r.get("shift") or f"Batch {(idx // max(len(recs) // 8, 1)) + 1}")[:12]
            daily_rev[bucket_label] += rev if rev > 0 else qty

        branch_data = [{"name": k, "value": round(v, 2)} for k, v in store_rev.most_common(10)]
        peak_data = [{"name": k, "sales": round(v, 2)} for k, v in list(daily_rev.items())[:12]]
        avg_basket = total_rev / max(len(recs), 1)
        avg_units = total_basket / max(len(recs), 1)

        kpis = [
            {"label": "Branch / Store Sales", "value": f"${_format_compact(total_rev)}", "subtext": f"Across {len(store_rev)} store(s)", "tone": "forest"},
            {"label": "Avg Basket Value", "value": f"${avg_basket:,.2f}", "subtext": f"{avg_units:.1f} avg units/basket", "tone": "emerald"},
            {"label": "Transactions / SKUs", "value": f"{len(recs):,}", "subtext": "Retail records analyzed", "tone": "mint"},
            {"label": "Top Store", "value": branch_data[0]["name"][:20] if branch_data else "N/A", "subtext": f"${_format_compact(branch_data[0]['value']) if branch_data else 0}", "tone": "slate"},
        ]
        return {
            "kpis": kpis,
            "primaryData": branch_data,
            "secondaryData": _build_donut(cat_rev),
            "tertiaryData": peak_data,
        }

    store_counts = Counter(str(r.get(store_field) or "Main Store")[:24] for r in p2_recs)
    store_options = [s for s, _ in store_counts.most_common(12)]
    slices: Dict[str, Any] = {"ALL": _compute_p2_slice(p2_recs)}
    for st in store_options:
        filtered = [r for r in p2_recs if str(r.get(store_field) or "Main Store")[:24] == st]
        if filtered:
            slices[st] = _compute_p2_slice(filtered)

    # Page 3: Stockout Crisis & Dead-Stock Early Warning
    stock_field = _find_field(inv_recs, ("stock", "quantity", "qty", "on_hand", "available", "inventory", "units"), "numeric") or _find_any_numeric(inv_recs)
    reorder_field = _find_field(inv_recs, ("reorder_level", "reorder", "min_stock", "threshold", "safety_stock"), "numeric", exclude_fields=[stock_field or ""])
    velocity_field = _find_field(inv_recs, ("daily_sales", "velocity", "sold", "turnover", "units_sold"), "numeric", exclude_fields=[stock_field or "", reorder_field or ""])

    stock_vals = [_to_float(r.get(stock_field)) or 0.0 for r in inv_recs if stock_field and _to_float(r.get(stock_field)) is not None]
    mean_s, std_s, _ = _compute_z_stats(stock_vals)
    high_stock_cutoff = max(mean_s + 1.5 * std_s, 100.0) if stock_vals else 100.0

    health_buckets = Counter({"Critical Stockout": 0, "Low Stock": 0, "Healthy": 0, "Overstocked / Dead": 0})
    anomalies: List[Dict[str, Any]] = []
    scatter_inv: List[Dict[str, Any]] = []

    for idx, r in enumerate(inv_recs):
        qty = _to_float(r.get(stock_field)) if stock_field else None
        reorder = _to_float(r.get(reorder_field)) if reorder_field else None
        vel = _to_float(r.get(velocity_field)) if velocity_field else None
        if qty is None:
            continue

        threshold = reorder if reorder is not None else max(10.0, mean_s * 0.25)
        zv = ((qty - mean_s) / std_s) if std_s > 1e-9 else 0.0

        if qty <= max(3.0, threshold * 0.35):
            health_buckets["Critical Stockout"] += 1
            anomalies.append(
                {
                    "id": str(r.get("_id") or f"inv-{idx}"),
                    "collection": str(r.get("_collection", "inventory")),
                    "title": _pick_label(r),
                    "cohort": "Stockout Alert",
                    "metricLabel": (stock_field or "stock").replace("_", " "),
                    "metricValue": f"{qty:g} units",
                    "zScore": round(zv, 2),
                    "severity": "critical",
                    "reason": f"On-hand stock ({qty:g}) is critically below safety threshold ({threshold:g})",
                    "recommendedAction": "Issue urgent PO replenishment / inter-branch stock transfer",
                }
            )
        elif qty <= threshold:
            health_buckets["Low Stock"] += 1
            anomalies.append(
                {
                    "id": str(r.get("_id") or f"inv-{idx}"),
                    "collection": str(r.get("_collection", "inventory")),
                    "title": _pick_label(r),
                    "cohort": "Low Stock",
                    "metricLabel": (stock_field or "stock").replace("_", " "),
                    "metricValue": f"{qty:g} units",
                    "zScore": round(zv, 2),
                    "severity": "high",
                    "reason": f"Stock ({qty:g}) fell at or below reorder point ({threshold:g})",
                    "recommendedAction": "Schedule replenishment in next supplier cycle",
                }
            )
        elif qty >= high_stock_cutoff or (vel is not None and vel <= 1 and qty > mean_s):
            health_buckets["Overstocked / Dead"] += 1
            anomalies.append(
                {
                    "id": str(r.get("_id") or f"inv-{idx}"),
                    "collection": str(r.get("_collection", "inventory")),
                    "title": _pick_label(r),
                    "cohort": "Dead / Overstock",
                    "metricLabel": (stock_field or "stock").replace("_", " "),
                    "metricValue": f"{qty:g} units",
                    "zScore": round(zv, 2),
                    "severity": "medium",
                    "reason": f"Excess inventory ({qty:g} units, Z={zv:+.2f}) risking working-capital tie-up",
                    "recommendedAction": "Run bundle markdown or cross-store clearance campaign",
                }
            )
        else:
            health_buckets["Healthy"] += 1

        if len(scatter_inv) < 60:
            scatter_inv.append({"name": _pick_label(r), "x": idx + 1, "y": round(qty, 2)})

    anomalies.sort(key=lambda a: ({"critical": 4, "high": 3, "medium": 2, "low": 1}[a["severity"]], abs(a["zScore"])), reverse=True)
    sev_counts = _build_severity_counts(anomalies)
    health_chart = [{"segment": k, "skus": v} for k, v in health_buckets.items()]

    meta = DOMAIN_META["retail"]
    page2 = {
        "domain": "retail",
        "domainLabel": meta["label"],
        "title": meta["page2Title"],
        "subtitle": meta["page2Subtitle"],
        "filterConfig": {
            "label": f"Filter by {store_field.replace('_', ' ').title()}",
            "allLabel": "All Branches / Stores",
            "options": store_options,
        },
        "primaryChart": {
            "title": "Branch-by-Branch Revenue Comparison",
            "subtitle": "Total revenue / volume across store locations",
            "type": "bar",
            "xKey": "name",
            "series": [{"key": "value", "label": "Revenue ($)", "color": "#00684A"}],
        },
        "secondaryChart": {
            "title": "Category Sales Share",
            "subtitle": "Department mix across branches",
            "type": "donut",
            "nameKey": "name",
            "valueKey": "value",
        },
        "tertiaryChart": {
            "title": "Peak Sales Breakdown",
            "subtitle": "Sales distribution across time buckets / batches",
            "type": "area",
            "xKey": "name",
            "series": [{"key": "sales", "label": "Sales", "color": "#10B981"}],
        },
        "slices": slices,
        "aiTakeaways": [
            f"Tracked {len(store_options)} store/branch locations across {len(p2_recs):,} retail records.",
            f"Top branch '{slices['ALL']['primaryData'][0]['name'] if slices['ALL']['primaryData'] else 'N/A'}' generates highest store turnover.",
            "Monitor basket size variance between top and bottom branches to tune local merchandising.",
        ],
    }

    page3 = {
        "domain": "retail",
        "domainLabel": meta["label"],
        "title": meta["page3Title"],
        "subtitle": meta["page3Subtitle"],
        "kpis": [
            {"label": "SKUs Inspected", "value": f"{len(inv_recs):,}", "subtext": "Inventory items checked", "tone": "forest"},
            {"label": "Critical Stockouts", "value": f"{health_buckets['Critical Stockout']:,}", "subtext": "Immediate reorder needed", "tone": "coral"},
            {"label": "Low-Stock Warnings", "value": f"{health_buckets['Low Stock']:,}", "subtext": "Below safety threshold", "tone": "amber"},
            {"label": "Overstocked / Dead", "value": f"{health_buckets['Overstocked / Dead']:,}", "subtext": "Clearance candidates", "tone": "slate"},
        ],
        "cohortChart": {
            "title": "Inventory Health Breakdown",
            "subtitle": "SKUs classified by stockout risk vs. dead-stock surplus",
            "type": "bar",
            "xKey": "segment",
            "series": [{"key": "skus", "label": "SKU Count", "color": "#00684A"}],
            "data": health_chart,
        },
        "outlierChart": {
            "title": "Stock On-Hand Distribution",
            "subtitle": f"Mean={mean_s:.1f} units, High cutoff={high_stock_cutoff:.1f}",
            "type": "scatter",
            "xKey": "x",
            "yKey": "y",
            "xLabel": "SKU Index",
            "yLabel": "Units On Hand",
            "data": scatter_inv,
        },
        "anomalies": anomalies[:40],
        "severityCounts": sev_counts,
        "aiInsights": [
            f"{health_buckets['Critical Stockout']} SKUs are at critical stockout risk and require immediate PO replenishment.",
            f"{health_buckets['Overstocked / Dead']} SKUs exceed normal stock bands and tie up capital.",
            "Rebalance surplus stock across branches before placing new vendor orders.",
        ],
    }
    return page2, page3


# ---------------------------------------------------------------------------
# 4. FINTECH & BANKING
# ---------------------------------------------------------------------------
def _analyze_fintech(
    grouped: Dict[str, List[Dict[str, Any]]],
    static_summary: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    tx_recs = _pick_collection(grouped, ("transaction", "payment", "tx", "transfer", "ledger", "payout", "charge"))

    amt_field = _find_field(tx_recs, ("amount", "value", "total", "volume", "tx_amount", "fee", "balance"), "numeric") or _find_any_numeric(tx_recs)
    method_field = _find_field(tx_recs, ("method", "payment_method", "channel", "gateway", "rail", "type", "card_type"), "categorical") or "_collection"
    status_field = _find_field(tx_recs, ("status", "state", "result", "outcome", "tx_status"), "categorical")
    err_field = _find_field(tx_recs, ("error_code", "failure_reason", "fail_code", "reason", "decline_code", "code"), "categorical", exclude_fields=[method_field, status_field or ""])

    def _is_failed(rec: Dict[str, Any]) -> bool:
        s = str(rec.get(status_field) or "").lower() if status_field else ""
        if any(w in s for w in ("fail", "declin", "error", "reject", "timeout", "fraud", "block", "charg")):
            return True
        if rec.get("failed") is True or rec.get("is_fraud") is True:
            return True
        return False

    def _compute_p2_slice(recs: List[Dict[str, Any]]) -> Dict[str, Any]:
        method_health: Dict[str, Dict[str, int]] = defaultdict(lambda: {"success": 0, "failed": 0})
        method_vol: Counter = Counter()
        trend_vol: Counter = Counter()
        total_vol = 0.0
        fail_cnt = 0

        for idx, r in enumerate(recs):
            amt = _to_float(r.get(amt_field)) if amt_field else 1.0
            amt = amt if amt is not None else 0.0
            m = str(r.get(method_field) or "Standard")[:20]
            failed = _is_failed(r)
            if failed:
                method_health[m]["failed"] += 1
                fail_cnt += 1
            else:
                method_health[m]["success"] += 1
            method_vol[m] += max(amt, 1.0)
            total_vol += amt
            bucket = str(r.get("date") or r.get("hour") or f"Window {(idx // max(len(recs) // 8, 1)) + 1}")[:12]
            trend_vol[bucket] += amt

        stacked_data = [{"name": k, **v} for k, v in list(method_health.items())[:10]]
        trend_data = [{"name": k, "volume": round(v, 2)} for k, v in list(trend_vol.items())[:12]]
        success_rate = ((len(recs) - fail_cnt) / max(len(recs), 1)) * 100.0

        kpis = [
            {"label": "Transactions", "value": f"{len(recs):,}", "subtext": f"{fail_cnt:,} failed / declined", "tone": "forest"},
            {"label": "Total Volume", "value": f"${_format_compact(total_vol)}", "subtext": "Processed gateway throughput", "tone": "emerald"},
            {"label": "Gateway Success Rate", "value": f"{success_rate:.1f}%", "subtext": "Authorization health", "tone": "mint" if success_rate >= 90 else "amber"},
            {"label": "Payment Rails", "value": f"{len(method_health)}", "subtext": "Active payment methods", "tone": "slate"},
        ]
        return {
            "kpis": kpis,
            "primaryData": stacked_data,
            "secondaryData": _build_donut(method_vol),
            "tertiaryData": trend_data,
        }

    method_counts = Counter(str(r.get(method_field) or "Standard")[:20] for r in tx_recs)
    method_options = [m for m, _ in method_counts.most_common(10)]
    slices: Dict[str, Any] = {"ALL": _compute_p2_slice(tx_recs)}
    for m in method_options:
        filtered = [r for r in tx_recs if str(r.get(method_field) or "Standard")[:20] == m]
        if filtered:
            slices[m] = _compute_p2_slice(filtered)

    # Page 3: Fraud Velocity & Z-Score Outlier Scanner
    amt_vals = [_to_float(r.get(amt_field)) or 0.0 for r in tx_recs if amt_field and _to_float(r.get(amt_field)) is not None]
    mean_a, std_a, z_list = _compute_z_stats(amt_vals)
    z_idx = 0

    failure_codes: Counter = Counter()
    scatter_tx: List[Dict[str, Any]] = []
    anomalies: List[Dict[str, Any]] = []
    z25_count = 0

    for idx, r in enumerate(tx_recs):
        amt = _to_float(r.get(amt_field)) if amt_field else None
        zv = 0.0
        if amt is not None and z_idx < len(z_list):
            zv = z_list[z_idx]
            z_idx += 1

        failed = _is_failed(r)
        err_code = str(r.get(err_field) or ("DECLINED" if failed else "")).strip()
        if failed:
            failure_codes[err_code or "GATEWAY_FAIL"] += 1

        if abs(zv) > 2.5:
            z25_count += 1

        if abs(zv) >= 2.0 or failed or r.get("is_fraud") is True:
            if abs(zv) >= 2.5 or r.get("is_fraud") is True:
                sev = "critical"
            elif abs(zv) >= 2.0 or (failed and amt and amt > mean_a):
                sev = "high"
            else:
                sev = "medium"

            anomalies.append(
                {
                    "id": str(r.get("_id") or f"tx-{idx}"),
                    "collection": str(r.get("_collection", "transactions")),
                    "title": _pick_label(r),
                    "cohort": str(r.get(method_field) or "Gateway")[:20],
                    "metricLabel": (amt_field or "amount").replace("_", " "),
                    "metricValue": f"${amt:,.2f}" if amt is not None else "N/A",
                    "zScore": round(zv, 2),
                    "severity": sev,
                    "reason": f"{'Z-score outlier (Z>2.5)' if abs(zv) > 2.5 else ('Failed/declined tx: ' + (err_code or 'FAIL')) if failed else 'Elevated velocity Z-score'}",
                    "recommendedAction": "Hold for step-up 3DS/OTP verification & velocity rule check",
                }
            )

        if amt is not None and len(scatter_tx) < 70:
            scatter_tx.append({"name": _pick_label(r), "x": round(zv, 2), "y": round(amt, 2)})

    if not failure_codes:
        failure_codes["NONE_DETECTED"] = 0

    anomalies.sort(key=lambda a: ({"critical": 4, "high": 3, "medium": 2, "low": 1}[a["severity"]], abs(a["zScore"])), reverse=True)
    sev_counts = _build_severity_counts(anomalies)
    failure_chart = [{"segment": k[:22], "failures": v} for k, v in failure_codes.most_common(8)]

    meta = DOMAIN_META["fintech"]
    page2 = {
        "domain": "fintech",
        "domainLabel": meta["label"],
        "title": meta["page2Title"],
        "subtitle": meta["page2Subtitle"],
        "filterConfig": {
            "label": f"Filter by {method_field.replace('_', ' ').title()}",
            "allLabel": "All Payment Methods",
            "options": method_options,
        },
        "primaryChart": {
            "title": "Success vs. Failure by Payment Method",
            "subtitle": "Stacked authorization outcomes per gateway rail",
            "type": "stacked_bar",
            "xKey": "name",
            "series": [
                {"key": "success", "label": "Success", "color": "#00684A"},
                {"key": "failed", "label": "Failed", "color": "#E11D48"},
            ],
        },
        "secondaryChart": {
            "title": "Payment Volume Share",
            "subtitle": "Throughput split across methods",
            "type": "donut",
            "nameKey": "name",
            "valueKey": "value",
        },
        "tertiaryChart": {
            "title": "Transaction Volume Trend",
            "subtitle": "Processed payment flow across windows",
            "type": "area",
            "xKey": "name",
            "series": [{"key": "volume", "label": "Volume ($)", "color": "#10B981"}],
        },
        "slices": slices,
        "aiTakeaways": [
            f"Processed {len(tx_recs):,} payment records with {slices['ALL']['kpis'][2]['value']} gateway success rate.",
            f"Payment rails tracked: {', '.join(method_options[:5]) or 'Standard'}.",
            "Monitor rails with rising failure ratios for issuer timeout or 3DS friction.",
        ],
    }

    page3 = {
        "domain": "fintech",
        "domainLabel": meta["label"],
        "title": meta["page3Title"],
        "subtitle": meta["page3Subtitle"],
        "kpis": [
            {"label": "Z > 2.5 Outliers", "value": f"{z25_count:,}", "subtext": "Extreme amount deviations", "tone": "coral"},
            {"label": "Failed Transactions", "value": f"{sum(failure_codes.values()):,}", "subtext": "Declines & gateway errors", "tone": "amber"},
            {"label": "Mean Transaction", "value": f"${mean_a:,.2f}", "subtext": f"StdDev ${std_a:,.2f}", "tone": "forest"},
            {"label": "Total Flagged Alerts", "value": f"{len(anomalies):,}", "subtext": "Requiring risk review", "tone": "slate"},
        ],
        "cohortChart": {
            "title": "Failure Code & Decline Breakdown",
            "subtitle": "Top transaction failure drivers",
            "type": "bar",
            "xKey": "segment",
            "series": [{"key": "failures", "label": "Failed Count", "color": "#E11D48"}],
            "data": failure_chart,
        },
        "outlierChart": {
            "title": "Transaction Z-Score vs. Amount Scatter",
            "subtitle": "Points with |Z| > 2.5 indicate statistical anomalies",
            "type": "scatter",
            "xKey": "x",
            "yKey": "y",
            "xLabel": "Z-Score",
            "yLabel": "Transaction Amount ($)",
            "data": scatter_tx,
        },
        "anomalies": anomalies[:40],
        "severityCounts": sev_counts,
        "aiInsights": [
            f"Flagged {z25_count} extreme transaction outliers exceeding Z=2.5 (mean ${mean_a:,.2f}).",
            f"Top failure code: '{failure_chart[0]['segment'] if failure_chart else 'None'}' ({failure_chart[0]['failures'] if failure_chart else 0} events).",
            "Enforce velocity caps and automated step-up authentication on |Z| > 2.5 anomalies.",
        ],
    }
    return page2, page3


# ---------------------------------------------------------------------------
# 5. HEALTHCARE & OPS
# ---------------------------------------------------------------------------
def _analyze_healthcare(
    grouped: Dict[str, List[Dict[str, Any]]],
    static_summary: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    appt_recs = _pick_collection(grouped, ("appointment", "visit", "consultation", "patient", "lab", "diagnostic", "clinic"))

    dept_field = _find_field(appt_recs, ("department", "specialty", "ward", "clinic", "unit", "service"), "categorical") or "_collection"
    doc_field = _find_field(appt_recs, ("doctor", "physician", "provider", "clinician", "specialist"), "categorical", exclude_fields=[dept_field])
    status_field = _find_field(appt_recs, ("status", "visit_status", "outcome", "state"), "categorical")
    delay_field = _find_field(appt_recs, ("turnaround", "wait_time", "delay", "duration", "tat_hours", "cost", "fee"), "numeric") or _find_any_numeric(appt_recs)
    diag_field = _find_field(appt_recs, ("diagnosis", "condition", "reason", "procedure", "test_type"), "categorical", exclude_fields=[dept_field, status_field or ""])

    def _is_completed(rec: Dict[str, Any]) -> bool:
        s = str(rec.get(status_field) or "").lower() if status_field else ""
        return any(w in s for w in ("complet", "done", "finish", "discharg", "attend"))

    def _is_noshow_or_cancel(rec: Dict[str, Any]) -> bool:
        s = str(rec.get(status_field) or "").lower() if status_field else ""
        return any(w in s for w in ("no_show", "no-show", "noshow", "cancel", "miss", "delay", "overdue"))

    def _compute_p2_slice(recs: List[Dict[str, Any]]) -> Dict[str, Any]:
        dept_vol: Counter = Counter()
        status_vol: Counter = Counter()
        doc_vol: Counter = Counter()
        completed = 0
        tat_vals = []

        for r in recs:
            d_name = str(r.get(dept_field) or "General")[:24]
            dept_vol[d_name] += 1
            st_name = str(r.get(status_field) or "Scheduled")[:20] if status_field else "Recorded"
            status_vol[st_name] += 1
            if _is_completed(r):
                completed += 1
            doc_n = str(r.get(doc_field) or d_name)[:24] if doc_field else d_name
            doc_vol[doc_n] += 1
            tv = _to_float(r.get(delay_field)) if delay_field else None
            if tv is not None:
                tat_vals.append(tv)

        comp_rate = (completed / max(len(recs), 1)) * 100.0 if status_field else 100.0
        avg_tat = (sum(tat_vals) / len(tat_vals)) if tat_vals else 0.0
        dept_bars = [{"name": k, "appointments": v} for k, v in dept_vol.most_common(10)]
        peak_bars = [{"name": k, "load": v} for k, v in doc_vol.most_common(10)]

        kpis = [
            {"label": "Total Appointments / Ops", "value": f"{len(recs):,}", "subtext": f"Across {len(dept_vol)} dept(s)", "tone": "forest"},
            {"label": "Completion Rate", "value": f"{comp_rate:.1f}%", "subtext": f"{completed:,} completed visits", "tone": "emerald"},
            {"label": f"Avg {(delay_field or 'Turnaround').replace('_', ' ').title()}", "value": f"{avg_tat:.1f}" if tat_vals else "N/A", "subtext": "Operational cycle metric", "tone": "mint"},
            {"label": "Peak Department", "value": dept_bars[0]["name"][:20] if dept_bars else "N/A", "subtext": f"{dept_bars[0]['appointments'] if dept_bars else 0} visits", "tone": "slate"},
        ]
        return {
            "kpis": kpis,
            "primaryData": dept_bars,
            "secondaryData": _build_donut(status_vol),
            "tertiaryData": peak_bars,
        }

    dept_counts = Counter(str(r.get(dept_field) or "General")[:24] for r in appt_recs)
    dept_options = [d for d, _ in dept_counts.most_common(12)]
    slices: Dict[str, Any] = {"ALL": _compute_p2_slice(appt_recs)}
    for d in dept_options:
        filtered = [r for r in appt_recs if str(r.get(dept_field) or "General")[:24] == d]
        if filtered:
            slices[d] = _compute_p2_slice(filtered)

    # Page 3: Patient No-Show & Bottleneck Forecaster
    delay_vals = [_to_float(r.get(delay_field)) or 0.0 for r in appt_recs if delay_field and _to_float(r.get(delay_field)) is not None]
    mean_d, std_d, z_d = _compute_z_stats(delay_vals)
    z_idx = 0

    dept_cancel: Dict[str, Dict[str, int]] = defaultdict(lambda: {"noShowOrCancel": 0, "delayed": 0, "onTrack": 0})
    diag_counter: Counter = Counter()
    anomalies: List[Dict[str, Any]] = []
    scatter_tat: List[Dict[str, Any]] = []

    for idx, r in enumerate(appt_recs):
        dept = str(r.get(dept_field) or "General")[:22]
        dv = _to_float(r.get(delay_field)) if delay_field else None
        zv = 0.0
        if dv is not None and z_idx < len(z_d):
            zv = z_d[z_idx]
            z_idx += 1

        if diag_field and r.get(diag_field):
            diag_counter[str(r.get(diag_field))[:26]] += 1

        noshow = _is_noshow_or_cancel(r)
        is_delayed = zv >= 1.5

        if noshow:
            dept_cancel[dept]["noShowOrCancel"] += 1
        elif is_delayed:
            dept_cancel[dept]["delayed"] += 1
        else:
            dept_cancel[dept]["onTrack"] += 1

        if noshow or is_delayed:
            sev = "critical" if (noshow and is_delayed) or zv >= 2.5 else ("high" if noshow or zv >= 2.0 else "medium")
            anomalies.append(
                {
                    "id": str(r.get("_id") or f"hc-{idx}"),
                    "collection": str(r.get("_collection", "appointments")),
                    "title": _pick_label(r),
                    "cohort": dept,
                    "metricLabel": (delay_field or "status").replace("_", " "),
                    "metricValue": f"{dv:g}" if dv is not None else str(r.get(status_field) or "flagged"),
                    "zScore": round(zv, 2),
                    "severity": sev,
                    "reason": f"{'Patient no-show / cancellation' if noshow else 'Turnaround bottleneck outlier'} in {dept} (Z={zv:+.2f})",
                    "recommendedAction": "Send SMS reminder 24h prior & rebalance department slot capacity",
                }
            )
        if dv is not None and len(scatter_tat) < 60:
            scatter_tat.append({"name": _pick_label(r), "x": idx + 1, "y": round(dv, 2)})

    anomalies.sort(key=lambda a: ({"critical": 4, "high": 3, "medium": 2, "low": 1}[a["severity"]], abs(a["zScore"])), reverse=True)
    sev_counts = _build_severity_counts(anomalies)
    cohort_data = [{"segment": k, **v} for k, v in list(dept_cancel.items())[:8]]
    top_diag = ", ".join(f"{k} ({v})" for k, v in diag_counter.most_common(3)) or "General Clinical Ops"

    meta = DOMAIN_META["healthcare"]
    page2 = {
        "domain": "healthcare",
        "domainLabel": meta["label"],
        "title": meta["page2Title"],
        "subtitle": meta["page2Subtitle"],
        "filterConfig": {
            "label": f"Filter by {dept_field.replace('_', ' ').title()}",
            "allLabel": "All Departments",
            "options": dept_options,
        },
        "primaryChart": {
            "title": "Appointment Volume by Department",
            "subtitle": "Patient load across clinical units",
            "type": "bar",
            "xKey": "name",
            "series": [{"key": "appointments", "label": "Visits", "color": "#00684A"}],
        },
        "secondaryChart": {
            "title": "Visit Outcome / Status Mix",
            "subtitle": "Completion vs. pending/cancelled split",
            "type": "donut",
            "nameKey": "name",
            "valueKey": "value",
        },
        "tertiaryChart": {
            "title": "Provider / Peak Load Distribution",
            "subtitle": "Busiest clinicians or operational queues",
            "type": "bar",
            "xKey": "name",
            "series": [{"key": "load", "label": "Load", "color": "#10B981"}],
        },
        "slices": slices,
        "aiTakeaways": [
            f"Tracked {len(appt_recs):,} healthcare operations records across {len(dept_options)} department(s).",
            f"Overall appointment completion rate is {slices['ALL']['kpis'][1]['value']}.",
            f"Peak load concentrates in '{slices['ALL']['primaryData'][0]['name'] if slices['ALL']['primaryData'] else 'N/A'}'.",
        ],
    }

    page3 = {
        "domain": "healthcare",
        "domainLabel": meta["label"],
        "title": meta["page3Title"],
        "subtitle": meta["page3Subtitle"],
        "kpis": [
            {"label": "Records Screened", "value": f"{len(appt_recs):,}", "subtext": "Clinical & ops events", "tone": "forest"},
            {"label": "No-Shows / Cancels", "value": f"{sum(v['noShowOrCancel'] for v in dept_cancel.values()):,}", "subtext": "Missed slot capacity", "tone": "coral"},
            {"label": "Bottleneck Outliers", "value": f"{sum(v['delayed'] for v in dept_cancel.values()):,}", "subtext": f"Mean TAT={mean_d:.1f}", "tone": "amber"},
            {"label": "Top Diagnosis Trend", "value": diag_counter.most_common(1)[0][0][:20] if diag_counter else "Routine Ops", "subtext": top_diag[:38], "tone": "slate"},
        ],
        "cohortChart": {
            "title": "No-Show & Delay Breakdown by Department",
            "subtitle": "Stacked operational bottlenecks per clinical unit",
            "type": "stacked_bar",
            "xKey": "segment",
            "series": [
                {"key": "noShowOrCancel", "label": "No-Show / Cancel", "color": "#E11D48"},
                {"key": "delayed", "label": "Delayed TAT", "color": "#D97706"},
                {"key": "onTrack", "label": "On Track", "color": "#00684A"},
            ],
            "data": cohort_data,
        },
        "outlierChart": {
            "title": f"Turnaround & Delay Outlier Plot ({(delay_field or 'TAT').replace('_', ' ').title()})",
            "subtitle": f"Mean={mean_d:.2f}, StdDev={std_d:.2f}",
            "type": "scatter",
            "xKey": "x",
            "yKey": "y",
            "xLabel": "Visit Index",
            "yLabel": (delay_field or "Turnaround").replace("_", " ").title(),
            "data": scatter_tat,
        },
        "anomalies": anomalies[:40],
        "severityCounts": sev_counts,
        "aiInsights": [
            f"Top diagnosis / visit drivers: {top_diag}.",
            f"Flagged {len(anomalies)} no-show or turnaround bottlenecks across {len(cohort_data)} department(s).",
            "Introduce overbooking buffers or automated reminder workflows in departments with elevated no-show counts.",
        ],
    }
    return page2, page3


# ---------------------------------------------------------------------------
# 6. SAAS & PRODUCT ANALYTICS
# ---------------------------------------------------------------------------
def _analyze_saas(
    grouped: Dict[str, List[Dict[str, Any]]],
    static_summary: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    ws_recs = _pick_collection(grouped, ("workspace", "subscription", "account", "tenant", "org", "customer", "billing"))
    evt_recs = _pick_collection(grouped, ("event", "feature", "usage", "activity", "session", "telemetry", "workspace"))
    p2_recs = ws_recs if ws_recs else evt_recs

    mrr_field = _find_field(p2_recs, ("mrr", "arr", "revenue", "plan_price", "price", "amount", "monthly_fee"), "numeric") or _find_any_numeric(p2_recs)
    dau_field = _find_field(p2_recs, ("dau", "active_users", "seats", "active_seats", "usage_count", "events", "sessions"), "numeric", exclude_fields=[mrr_field or ""])
    plan_field = _find_field(p2_recs, ("plan", "tier", "subscription_tier", "package", "edition"), "categorical") or "_collection"
    feat_field = _find_field(evt_recs, ("feature", "feature_name", "event_name", "event", "module", "action"), "categorical") or "_collection"

    def _compute_p2_slice(recs: List[Dict[str, Any]], filtered_plan: Optional[str] = None) -> Dict[str, Any]:
        plan_mrr: Counter = Counter()
        feat_usage: Counter = Counter()
        usage_trend: Counter = Counter()
        total_mrr = 0.0
        total_dau = 0.0

        for idx, r in enumerate(recs):
            mrr = _to_float(r.get(mrr_field)) if mrr_field else 0.0
            mrr = mrr if mrr is not None else 0.0
            dau = _to_float(r.get(dau_field)) if dau_field else 1.0
            dau = dau if dau is not None else 1.0
            total_mrr += mrr
            total_dau += dau

            pl = str(r.get(plan_field) or "Standard")[:22]
            plan_mrr[pl] += mrr if mrr > 0 else dau

            ft = str(r.get(feat_field) or r.get("_collection") or "Core")[:24]
            feat_usage[ft] += max(dau, 1.0)

            bucket = str(r.get("date") or r.get("month") or r.get("cohort") or f"Cohort {(idx // max(len(recs) // 8, 1)) + 1}")[:12]
            usage_trend[bucket] += dau

        # Merge feature counts from event collection if separate from workspace collection
        if evt_recs is not p2_recs:
            feat_usage.clear()
            for r in evt_recs:
                if filtered_plan and str(r.get(plan_field) or "Standard")[:22] != filtered_plan and plan_field in r:
                    continue
                ft = str(r.get(feat_field) or "Core Feature")[:24]
                cnt = _to_float(r.get(dau_field)) if dau_field else 1.0
                feat_usage[ft] += max(cnt or 1.0, 1.0)

        top_features = [{"name": k, "usage": round(v, 2)} for k, v in feat_usage.most_common(10)]
        trend_data = [{"name": k, "dau": round(v, 2)} for k, v in list(usage_trend.items())[:12]]
        avg_dau = total_dau / max(len(recs), 1)
        arpu = total_mrr / max(len(recs), 1)

        kpis = [
            {"label": "Active Workspaces", "value": f"{len(recs):,}", "subtext": f"Across {len(plan_mrr)} plan tier(s)", "tone": "forest"},
            {"label": "Total MRR / Revenue", "value": f"${_format_compact(total_mrr)}", "subtext": f"Avg ARPA ${arpu:,.2f}", "tone": "emerald"},
            {"label": "Aggregate DAU / Usage", "value": _format_compact(total_dau), "subtext": f"{avg_dau:.1f} avg per account", "tone": "mint"},
            {"label": "Top Adopted Feature", "value": top_features[0]["name"][:20] if top_features else "N/A", "subtext": f"{_format_compact(top_features[0]['usage']) if top_features else 0} events", "tone": "slate"},
        ]
        return {
            "kpis": kpis,
            "primaryData": top_features,
            "secondaryData": _build_donut(plan_mrr),
            "tertiaryData": trend_data,
        }

    plan_counts = Counter(str(r.get(plan_field) or "Standard")[:22] for r in p2_recs)
    plan_options = [p for p, _ in plan_counts.most_common(12)]
    slices: Dict[str, Any] = {"ALL": _compute_p2_slice(p2_recs)}
    for pl in plan_options:
        filtered = [r for r in p2_recs if str(r.get(plan_field) or "Standard")[:22] == pl]
        if filtered:
            slices[pl] = _compute_p2_slice(filtered, filtered_plan=pl)

    # Page 3: Workspace Churn & Seat-Drop Radar
    inactive_field = _find_field(p2_recs, ("inactive_days", "days_inactive", "seats_dropped", "seat_drop", "churn_score", "dau", "seats"), "numeric") or _find_any_numeric(p2_recs)
    seat_drop_field = _find_field(p2_recs, ("seats_dropped", "seat_drop", "downgraded_seats", "churned_seats"), "numeric")
    status_field = _find_field(p2_recs, ("status", "churned", "downgraded", "health", "state"), "categorical")

    vals_for_z = [(_to_float(r.get(inactive_field)) or 0.0) for r in p2_recs if inactive_field and _to_float(r.get(inactive_field)) is not None]
    mean_u, std_u, z_list = _compute_z_stats(vals_for_z)
    z_idx = 0

    cohort_buckets: Dict[str, Dict[str, int]] = defaultdict(lambda: {"inactiveHighRisk": 0, "seatDropRisk": 0, "healthy": 0})
    anomalies: List[Dict[str, Any]] = []
    scatter_ws: List[Dict[str, Any]] = []

    for idx, r in enumerate(p2_recs):
        plan_name = str(r.get(plan_field) or "Standard")[:22]
        status_s = str(r.get(status_field) or "").lower() if status_field else ""
        num_v = _to_float(r.get(inactive_field)) if inactive_field else None
        drop_v = _to_float(r.get(seat_drop_field)) if seat_drop_field else None
        zv = 0.0
        if num_v is not None and z_idx < len(z_list):
            zv = z_list[z_idx]
            z_idx += 1

        is_usage_drop = False
        if inactive_field and any(k in inactive_field.lower() for k in ("dau", "active", "seat", "usage", "session")):
            is_usage_drop = zv < -1.0
        else:
            is_usage_drop = zv > 1.0

        is_downgrade = (drop_v is not None and drop_v > 0) or any(w in status_s for w in ("downgrad", "churn", "cancel", "inactive", "paused", "at_risk"))

        if is_downgrade and (abs(zv) >= 1.5 or (drop_v or 0) >= 3):
            cohort_buckets[plan_name]["inactiveHighRisk"] += 1
        elif is_downgrade or is_usage_drop or abs(zv) >= 1.2:
            cohort_buckets[plan_name]["seatDropRisk"] += 1
        else:
            cohort_buckets[plan_name]["healthy"] += 1

        if is_downgrade or is_usage_drop or abs(zv) >= 1.3:
            sev = "critical" if (is_downgrade and abs(zv) >= 1.8) or abs(zv) >= 2.5 else ("high" if is_downgrade or abs(zv) >= 1.7 else "medium")
            anomalies.append(
                {
                    "id": str(r.get("_id") or f"ws-{idx}"),
                    "collection": str(r.get("_collection", "workspaces")),
                    "title": _pick_label(r),
                    "cohort": plan_name,
                    "metricLabel": (seat_drop_field or inactive_field or "status").replace("_", " "),
                    "metricValue": f"{drop_v:g} seats" if drop_v is not None else (f"{num_v:,.2f}" if num_v is not None else (status_s or "flagged")),
                    "zScore": round(zv, 2),
                    "severity": sev,
                    "reason": f"Workspace in '{plan_name}' plan flagged for {'seat downgrade / churn status' if is_downgrade else 'low-engagement outlier'} (Z={zv:+.2f})",
                    "recommendedAction": "Assign CSM outreach & launch in-app feature adoption walkthrough",
                }
            )
        if num_v is not None and len(scatter_ws) < 60:
            scatter_ws.append({"name": _pick_label(r), "x": idx + 1, "y": round(num_v, 2)})

    if not anomalies and p2_recs:
        for idx, r in enumerate(p2_recs[:5]):
            anomalies.append(
                {
                    "id": str(r.get("_id") or f"ws-{idx}"),
                    "collection": str(r.get("_collection", "workspaces")),
                    "title": _pick_label(r),
                    "cohort": str(r.get(plan_field) or "Standard"),
                    "metricLabel": (inactive_field or "usage"),
                    "metricValue": str(r.get(inactive_field) or "baseline"),
                    "zScore": 0.4,
                    "severity": "low",
                    "reason": "Healthy baseline workspace cohort; monitor renewal window",
                    "recommendedAction": "Send quarterly value realization summary",
                }
            )

    anomalies.sort(key=lambda a: ({"critical": 4, "high": 3, "medium": 2, "low": 1}[a["severity"]], abs(a["zScore"])), reverse=True)
    sev_counts = _build_severity_counts(anomalies)
    cohort_data = [{"segment": k, **v} for k, v in list(cohort_buckets.items())[:8]]
    at_risk_ws = sev_counts["critical"] + sev_counts["high"]

    meta = DOMAIN_META["saas"]
    page2 = {
        "domain": "saas",
        "domainLabel": meta["label"],
        "title": meta["page2Title"],
        "subtitle": meta["page2Subtitle"],
        "filterConfig": {
            "label": f"Filter by {plan_field.replace('_', ' ').title()}",
            "allLabel": "All Plan Tiers",
            "options": plan_options,
        },
        "primaryChart": {
            "title": "Top Active Features & Modules",
            "subtitle": "Ranked by adoption & event usage",
            "type": "horizontal_bar",
            "xKey": "name",
            "series": [{"key": "usage", "label": "Usage / Events", "color": "#00684A"}],
        },
        "secondaryChart": {
            "title": "Plan-Tier Revenue Breakdown",
            "subtitle": "MRR / account share across subscription plans",
            "type": "donut",
            "nameKey": "name",
            "valueKey": "value",
        },
        "tertiaryChart": {
            "title": "DAU & Product Usage Trend",
            "subtitle": "Active seat & event momentum across cohorts",
            "type": "area",
            "xKey": "name",
            "series": [{"key": "dau", "label": "DAU / Usage", "color": "#10B981"}],
        },
        "slices": slices,
        "aiTakeaways": [
            f"Analyzed {len(p2_recs):,} SaaS workspaces across {len(plan_options)} plan tier(s).",
            f"Aggregate MRR stands at {slices['ALL']['kpis'][1]['value']} with {slices['ALL']['kpis'][2]['value']} DAU/usage.",
            f"Feature '{slices['ALL']['primaryData'][0]['name'] if slices['ALL']['primaryData'] else 'N/A'}' leads product stickiness.",
        ],
    }

    page3 = {
        "domain": "saas",
        "domainLabel": meta["label"],
        "title": meta["page3Title"],
        "subtitle": meta["page3Subtitle"],
        "kpis": [
            {"label": "Workspaces Scanned", "value": f"{len(p2_recs):,}", "subtext": "Tenant health evaluated", "tone": "slate"},
            {"label": "High/Critical Churn Risk", "value": f"{at_risk_ws:,}", "subtext": "Seat drops & inactive orgs", "tone": "coral"},
            {"label": "Flagged Cohort Alerts", "value": f"{len(anomalies):,}", "subtext": "Downgrade & usage outliers", "tone": "amber"},
            {"label": "Mean Usage Metric", "value": f"{mean_u:,.1f}", "subtext": f"StdDev {std_u:,.1f}", "tone": "forest"},
        ],
        "cohortChart": {
            "title": "Inactive & Seat-Drop Cohorts by Plan",
            "subtitle": "Stacked workspace health across subscription tiers",
            "type": "stacked_bar",
            "xKey": "segment",
            "series": [
                {"key": "inactiveHighRisk", "label": "Inactive / Critical", "color": "#E11D48"},
                {"key": "seatDropRisk", "label": "Seat-Drop / At-Risk", "color": "#D97706"},
                {"key": "healthy", "label": "Healthy", "color": "#00684A"},
            ],
            "data": cohort_data,
        },
        "outlierChart": {
            "title": f"Workspace Usage Outlier Plot ({(inactive_field or 'Usage').replace('_', ' ').title()})",
            "subtitle": f"Mean={mean_u:.2f}, StdDev={std_u:.2f}",
            "type": "scatter",
            "xKey": "x",
            "yKey": "y",
            "xLabel": "Workspace Index",
            "yLabel": (inactive_field or "Usage").replace("_", " ").title(),
            "data": scatter_ws,
        },
        "anomalies": anomalies[:40],
        "severityCounts": sev_counts,
        "aiInsights": [
            f"Identified {at_risk_ws} workspaces with critical/high churn or seat-downgrade signals.",
            f"Primary plan tiers monitored: {', '.join(plan_options[:4]) or 'Standard'}.",
            "Engage seat-dropping accounts early with executive ROI reviews and automated onboarding nudges.",
        ],
    }
    return page2, page3


_DOMAIN_ANALYZERS: Dict[str, Callable[[Dict[str, List[Dict[str, Any]]], Dict[str, Any]], Tuple[Dict[str, Any], Dict[str, Any]]]] = {
    "streaming": _analyze_streaming,
    "ecommerce": _analyze_ecommerce,
    "retail": _analyze_retail,
    "fintech": _analyze_fintech,
    "healthcare": _analyze_healthcare,
    "saas": _analyze_saas,
}


class DomainAnalyzer:
    """Computes domain-adaptive analytics (Pages 2 & 3) and optional Gemini insights."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self._genai_client: Optional[genai.Client] = None

    def _get_genai_client(self) -> Optional[genai.Client]:
        api_key = self.settings.gemini_api_key or os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key or api_key == "test-key":
            return None
        if self._genai_client is None:
            self._genai_client = genai.Client(api_key=api_key)
        return self._genai_client

    def _enrich_with_gemini(
        self,
        domain: str,
        page2: Dict[str, Any],
        page3: Dict[str, Any],
    ) -> None:
        """Ask Gemini for concise grounded executive takeaways for Page 2 & Page 3."""
        client = self._get_genai_client()
        if client is None:
            return

        compact_facts = {
            "domain": domain,
            "page2Kpis": page2.get("slices", {}).get("ALL", {}).get("kpis", []),
            "topItems": (page2.get("slices", {}).get("ALL", {}).get("primaryData", []))[:5],
            "categoryShare": (page2.get("slices", {}).get("ALL", {}).get("secondaryData", []))[:5],
            "page3Kpis": page3.get("kpis", []),
            "severityCounts": page3.get("severityCounts", {}),
            "topAnomalies": [
                {
                    "title": a.get("title"),
                    "cohort": a.get("cohort"),
                    "metric": f"{a.get('metricLabel')}: {a.get('metricValue')}",
                    "zScore": a.get("zScore"),
                    "severity": a.get("severity"),
                }
                for a in page3.get("anomalies", [])[:5]
            ],
        }

        prompt = (
            f"You are a senior data scientist reviewing MongoDB analytics for the '{domain}' domain.\n"
            "Given ONLY these computed facts, write:\n"
            "1. 'page2Takeaways': exactly 3 concise executive insights (1 sentence each) for the Intelligence Hub.\n"
            "2. 'page3Insights': exactly 3 concise actionable risk/anomaly insights (1 sentence each) for the Risk Radar.\n"
            "Return ONLY valid JSON: {\"page2Takeaways\": [\"...\", \"...\", \"...\"], \"page3Insights\": [\"...\", \"...\", \"...\"]}.\n\n"
            f"Facts:\n{json.dumps(compact_facts, ensure_ascii=False)}"
        )

        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=self.settings.gemini_chat_model,
                    contents=prompt,
                    config=types.GenerateContentConfig(temperature=0.2, max_output_tokens=600),
                )
                raw = (response.text or "").strip()
                cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE | re.DOTALL).strip()
                parsed = json.loads(cleaned)
                p2 = parsed.get("page2Takeaways")
                p3 = parsed.get("page3Insights")
                if isinstance(p2, list) and len(p2) >= 2:
                    page2["aiTakeaways"] = [str(x).strip() for x in p2[:3] if str(x).strip()]
                if isinstance(p3, list) and len(p3) >= 2:
                    page3["aiInsights"] = [str(x).strip() for x in p3[:3] if str(x).strip()]
                return
            except Exception as exc:
                msg = str(exc).lower()
                if attempt == 0 and ("429" in msg or "503" in msg):
                    time.sleep(0.8 + random.uniform(0.1, 0.4))
                    continue
                return

    def analyze(
        self,
        domain: str,
        documents: List[Dict[str, Any]],
        static_summary: Dict[str, Any],
        enable_ai: bool = True,
    ) -> Dict[str, Any]:
        """Run domain-adaptive analytics and return { page2Data, page3Data }."""
        normalized_domain = (domain or "").strip().lower()
        if normalized_domain not in _DOMAIN_ANALYZERS:
            raise ValueError(
                f"Invalid domain '{domain}'. Must be one of: {', '.join(VALID_DOMAINS)}"
            )

        grouped = _group_records_by_collection(documents)
        analyzer_fn = _DOMAIN_ANALYZERS[normalized_domain]
        page2, page3 = analyzer_fn(grouped, static_summary)

        if enable_ai:
            self._enrich_with_gemini(normalized_domain, page2, page3)

        return {
            "domain": normalized_domain,
            "page2Data": page2,
            "page3Data": page3,
        }
