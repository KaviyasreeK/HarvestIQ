import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { ChevronLeft, RefreshCw, ChevronDown, ChevronUp } from "lucide-react";
import { PhoneShell } from "@/components/PhoneShell";
import { BottomNav } from "@/components/BottomNav";
import { useI18n, localizeReason, localizeCropName, localizePlace } from "@/i18n/I18nContext";
import { toast } from "@/hooks/use-toast";

const API_BASE_URL = "";
const PROFIT_RECALC_URL = `${API_BASE_URL}/profit/recalculate`;

const COST_KEYS = [
  { key: "seed_cost",       i18nKey: "seedCost" },
  { key: "fertilizer_cost", i18nKey: "fertilizerCost" },
  { key: "pesticide_cost",  i18nKey: "pesticideCost" },
  { key: "labour_cost",     i18nKey: "labourCost" },
  { key: "irrigation_cost", i18nKey: "irrigationCost" },
  { key: "harvest_cost",    i18nKey: "harvestCost" },
  { key: "transport_cost",  i18nKey: "transportCost" },
  { key: "other_cost",      i18nKey: "otherCost" },
] as const;

type CostKey = (typeof COST_KEYS)[number]["key"];

// ─── Per-crop cost editor + recalculate ───────────────────────────────────────
function CostEditor({ crop, profit, context, land, inputs, onUpdate }: {
  crop: any;
  profit: any;
  context: any;
  land: number;
  inputs: any;
  onUpdate: (newProfit: any) => void;
}) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);

  // Initialise cost fields from cost_breakdown returned by backend
  const breakdown = profit?.cost_breakdown ?? {};
  const initCosts = () => {
    const obj: Record<CostKey, string> = {} as any;
    for (const { key } of COST_KEYS) {
      obj[key] = breakdown[key] !== undefined ? String(Math.round(breakdown[key])) : "0";
    }
    return obj;
  };
  const [costs, setCosts] = useState<Record<CostKey, string>>(initCosts);

  const handleChange = (key: CostKey, val: string) => {
    setCosts((prev) => ({ ...prev, [key]: val }));
  };

  const recalculate = async () => {
    setLoading(true);
    try {
      const overrides: Record<string, number> = {};
      for (const { key } of COST_KEYS) {
        const val = parseFloat(costs[key]);
        if (!isNaN(val) && val >= 0) overrides[key] = val;
      }

      const payload = {
        crop: crop.name,
        district:       context?.district       ?? inputs?.district ?? "",
        taluk:          context?.taluk           ?? inputs?.taluk   ?? "",
        internal_tract: context?.internal_tract  ?? inputs?.tract   ?? "",
        month:          context?.month            ?? inputs?.month   ?? 5,
        land_acres:     land,
        effective_rainfall_mm: context?.effective_rainfall ?? context?.rainfall ?? 100,
        rainfall_score: profit?.reason_details?.rainfall_score  ?? 0.5,
        temp_score:     profit?.reason_details?.temp_score      ?? 0.5,
        humidity_score: profit?.reason_details?.humidity_score  ?? 0.5,
        water_score:    profit?.water_score                      ?? 0.5,
        season_score:   profit?.season_score                     ?? 0.5,
        user_cost_overrides: overrides,
        agronomic_viability:   crop.reason_details?.agronomic_viability   ?? 1.0,
        rainfall_failure:      crop.reason_details?.severe_rainfall_mismatch ?? false,
        hard_climate_failures: crop.reason_details?.hard_climate_failures ?? [],
        severe_water_stress:   crop.reason_details?.severe_water_hard_block  ?? false,
      };


      const res = await fetch(PROFIT_RECALC_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        toast({ title: t("recalcFailed"), variant: "destructive" });
        return;
      }
      const updated = await res.json();
      onUpdate(updated);
      toast({ title: t("costUpdated"), variant: "default" });
      setOpen(false);
    } catch {
      toast({ title: t("connectionFailed"), variant: "destructive" });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mt-3 rounded-xl border border-border bg-muted/40">
      {/* Toggle header */}
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex justify-between items-center px-3 py-2 text-[12px] font-medium text-foreground"
      >
        <span>{t("costBreakdown")}</span>
        {open ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
      </button>

      {open && (
        <div className="px-3 pb-3 space-y-2">
          <p className="text-[11px] text-muted-foreground">{t("editCosts")}</p>

          <div className="grid grid-cols-2 gap-x-3 gap-y-2">
            {COST_KEYS.map(({ key, i18nKey }) => (
              <div key={key}>
                <label className="text-[11px] text-muted-foreground block mb-0.5">
                  {t(i18nKey as any)} (₹)
                </label>
                <input
                  type="number"
                  min="0"
                  value={costs[key]}
                  onChange={(e) => handleChange(key, e.target.value)}
                  className="w-full rounded-lg border border-border bg-background px-2 py-1 text-[12px] focus:outline-none focus:ring-1 focus:ring-primary"
                />
              </div>
            ))}
          </div>

          {/* Total preview */}
          <div className="flex justify-between text-[12px] font-medium pt-1 border-t border-border">
            <span className="text-muted-foreground">{t("totalCostAcre")}</span>
            <span className="text-red-500">
              ₹{COST_KEYS.reduce((sum, { key }) => sum + (parseFloat(costs[key]) || 0), 0).toLocaleString("en-IN")}
            </span>
          </div>

          <button
            onClick={recalculate}
            disabled={loading}
            className="w-full flex items-center justify-center gap-2 rounded-lg bg-primary text-primary-foreground py-2 text-[13px] font-medium mt-1 disabled:opacity-60"
          >
            <RefreshCw size={14} className={loading ? "animate-spin" : ""} />
            {loading ? t("recalculating") : t("recalculateProfit")}
          </button>
        </div>
      )}
    </div>
  );
}

// ─── Main result page ─────────────────────────────────────────────────────────
export default function CropResult() {
  const { t, lang } = useI18n();
  const nav = useNavigate();

  const loc = useLocation() as {
    state: { data: any; inputs: any } | null;
  };

  const rawData = loc.state?.data;
  const inputs  = loc.state?.inputs;

  // Keep a mutable local copy of recommendations so profit can be updated
  const [recs, setRecs] = useState<any[]>(() => rawData?.recommendations ?? []);

  if (!rawData) {
    return (
      <PhoneShell>
        <div className="bg-card border-b border-border">
          <div className="flex items-center px-4 py-3">
            <button onClick={() => nav(-1)} className="p-1 -ml-1">
              <ChevronLeft size={24} />
            </button>
            <h1 className="flex-1 text-center text-[16px] font-semibold pr-7">{t("cropRec")}</h1>
          </div>
        </div>
        <div className="flex-1 flex items-center justify-center p-6 text-center text-muted-foreground">
          {t("noRecommendationYet")} {t("submitFormFirst")}
        </div>
        <BottomNav />
      </PhoneShell>
    );
  }

  // Merge live recs with profit data
  const profitLookup: Record<string, any> = {};
  for (const rec of recs) {
    profitLookup[rec.crop] = rec.profit ?? {};
  }

  const merged = recs.map((rec: any) => ({
    rank:          rec.rank ?? 999,
    name:          rec.crop,
    confidence:    rec.confidence_percent ?? Math.round((rec.confidence || 0) * 100),
    confidenceBand: rec.confidence_band,
    reasons:       rec.reasons || [],
    warnings:      rec.warnings || [],
    reasonDetails: rec.reason_details || {},
    seasonStatus:  rec.season_status || "",
    profit:        rec.profit ?? {},
    // top-level convenience
    revenue:       rec.profit?.total_revenue ?? 0,
    cost:          rec.profit?.total_cost    ?? 0,
    totalProfit:   rec.profit?.total_profit  ?? 0,
    worstCase:     rec.profit?.worst_case_profit ?? 0,
    bestCase:      rec.profit?.best_case_profit  ?? 0,
  })).sort((a: any, b: any) => a.rank - b.rank);

  const top  = merged.slice(0, 3);
  const best = top[0];

  const acres     = inputs?.land ?? 1;
  const unit      = inputs?.unit || "acre";
  const unitLabel = unit === "cent" ? t("unitCent") : unit === "hectare" ? t("unitHectare") : t("unitAcre");

  const weather      = rawData.context;
  const districtLabel = weather?.district || inputs?.district || "Unknown";
  const fmt = (n: number) => `₹${Number(n ?? 0).toLocaleString("en-IN")}`;

  const colors = [
    "hsl(var(--primary-soft))",
    "hsl(var(--accent-blue))",
    "hsl(var(--accent-purple))",
  ];

  // Dynamic bar chart scaling: bars are proportional to actual profit differences
  // Ensures close values (e.g. ₹3k, ₹5k, ₹7k) still show meaningfully different heights
  const profitValues = top.map((c: any) => c.totalProfit);
  const minProfit = Math.min(...profitValues);
  const maxProfit = Math.max(...profitValues);
  const profitRange = maxProfit - minProfit;
  const MIN_BAR_HEIGHT = 18; // % — lowest bar is always visible
  const MAX_BAR_HEIGHT = 88; // % — highest bar doesn't overflow container

  const getBarHeight = (profit: number): number => {
    if (profitRange === 0) return (MIN_BAR_HEIGHT + MAX_BAR_HEIGHT) / 2; // all equal → same height
    return MIN_BAR_HEIGHT + ((profit - minProfit) / profitRange) * (MAX_BAR_HEIGHT - MIN_BAR_HEIGHT);
  };

  // Sort by profit descending so chart bars go highest → lowest (left to right)
  const sortedTop = [...top].sort((a: any, b: any) => b.totalProfit - a.totalProfit);

  const bars = sortedTop.map((c: any, i: number) => ({
    label:     localizeCropName(c.name, lang).split(" ")[0],
    fullLabel: c.name,
    rawProfit: c.totalProfit,
    val:       getBarHeight(c.totalProfit),
    color:     colors[top.indexOf(c) % colors.length],  // keep original rank color
    price:     fmt(c.totalProfit),
  }));

  // Handle per-crop profit update after recalculation
  const handleProfitUpdate = (cropName: string, newProfit: any) => {
    setRecs((prev) =>
      prev.map((rec) =>
        rec.crop === cropName ? { ...rec, profit: newProfit } : rec
      )
    );
  };

  return (
    <PhoneShell>
      {/* HEADER */}
      <div className="bg-card border-b border-border">
        <div className="flex items-center px-4 py-3">
          <button onClick={() => nav(-1)} className="p-1 -ml-1">
            <ChevronLeft size={24} />
          </button>
          <h1 className="flex-1 text-center text-[16px] font-semibold pr-7">{t("cropRec")}</h1>
        </div>
      </div>

      <div className="flex-1 screen-pad pt-4 pb-4 space-y-5 overflow-y-auto">

        {/* BEST CROP CARD */}
        <div className="rounded-2xl border border-border bg-card p-4">
          <div className="text-[12px] text-muted-foreground">{t("bestRecommended")}</div>
          <div className="text-[22px] font-bold mt-1">{localizeCropName(best?.name, lang)}</div>
          <span className="inline-block mt-2 text-[12px] font-medium text-primary bg-[hsl(122,45%,92%)] rounded-md px-2 py-1">
            {t("confidence")}: {t((best?.confidenceBand?.toLowerCase() || "standard") as any) || best?.confidenceBand || "Standard"}
          </span>
          {/* Band is already shown above */}
          <ul className="mt-2 text-[12px] text-muted-foreground space-y-1">
            {best?.reasons?.map((r: string, i: number) => {
              const txt = localizeReason(r, lang);
              return txt ? <li key={i}>- {txt}</li> : null;
            })}
          </ul>
        </div>

        {/* PROFIT ESTIMATION (BEST CROP) */}
        <div>
          <div className="text-[14px] font-semibold mb-2">
            {t("profitEstimation")} ({acres} {unitLabel})
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div className="card-box">
              <div className="text-xs">{t("revenue")}</div>
              <div className="font-bold text-primary">{fmt(best?.revenue)}</div>
            </div>
            <div className="card-box">
              <div className="text-xs">{t("cost")}</div>
              <div className="font-bold text-red-500">{fmt(best?.cost)}</div>
            </div>
            <div className="card-box">
              <div className="text-xs">{t("profit")}</div>
              <div className="font-bold text-green-600">{fmt(best?.totalProfit)}</div>
            </div>
          </div>
          {/* Range removed */}
        </div>

        {/* WEATHER */}
        {weather && (
          <div className="rounded-2xl border border-border bg-card p-4">
            <div className="text-[14px] font-semibold mb-2">{t("currentWeather")}</div>
            <div className="grid grid-cols-3 gap-2 text-sm">
              <div>
                <div className="text-muted-foreground">{t("temperature")}</div>
                <div className="font-semibold">{weather.temperature}°C</div>
              </div>
              <div>
                <div className="text-muted-foreground">{t("humidity")}</div>
                <div className="font-semibold">{weather.humidity}%</div>
              </div>
              <div>
                <div className="text-muted-foreground">{t("rainfall")}</div>
                <div className="font-semibold">{weather.rainfall ?? weather.effective_rainfall ?? 0} mm</div>
              </div>
            </div>
            <div className="mt-2 text-[11px] text-muted-foreground">
              {t("district")}: {localizePlace(districtLabel, lang)}
              {inputs?.taluk && ` | ${t("taluk")}: ${localizePlace(inputs.taluk, lang)}`}
              {inputs?.tract && ` | ${t("tract")}: ${localizePlace(inputs.tract, lang)}`}
            </div>
          </div>
        )}

        {/* TOP 3 CROPS — each with editable cost breakdown */}
        <div>
          <div className="text-[14px] font-semibold mb-3">{t("topCrops")}</div>
          <div className="space-y-4">
            {top.map((c: any, i: number) => (
              <div key={c.name} className="rounded-2xl border border-border bg-card p-4">
                {/* Crop header row */}
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span
                      className="w-6 h-6 rounded-full flex items-center justify-center text-[11px] font-bold text-white"
                      style={{ background: colors[i % colors.length] }}
                    >
                      {i + 1}
                    </span>
                    <span className="font-semibold text-[15px]">{localizeCropName(c.name, lang)}</span>
                  </div>
                  <span className="text-[12px] text-muted-foreground">
                    {t((c.confidenceBand?.toLowerCase() || "standard") as any) || c.confidenceBand || "Standard"}
                  </span>
                </div>

                {/* Revenue / Cost / Profit row */}
                <div className="grid grid-cols-3 gap-1 mt-3 text-center text-[11px]">
                  <div>
                    <div className="text-muted-foreground">{t("revenue")}</div>
                    <div className="font-semibold text-primary text-[12px]">{fmt(c.revenue)}</div>
                  </div>
                  <div>
                    <div className="text-muted-foreground">{t("cost")}</div>
                    <div className="font-semibold text-red-500 text-[12px]">{fmt(c.cost)}</div>
                  </div>
                  <div>
                    <div className="text-muted-foreground">{t("profit")}</div>
                    <div className={`font-semibold text-[12px] ${c.totalProfit >= 0 ? "text-green-600" : "text-red-600"}`}>
                      {fmt(c.totalProfit)}
                    </div>
                  </div>
                </div>

                {/* Secondary range removed */}

                {/* Editable cost breakdown */}
                <CostEditor
                  crop={c}
                  profit={c.profit}
                  context={weather}
                  land={acres}
                  inputs={inputs}
                  onUpdate={(newProfit) => handleProfitUpdate(c.name, newProfit)}
                />
              </div>
            ))}
          </div>
        </div>

        {/* PROFIT COMPARISON GRAPH */}
        <div>
          <div className="text-[14px] font-semibold mb-3">{t("profitComparison")}</div>
          <div className="flex items-end gap-6 h-64 border-b border-gray-200 p-2 pb-0">
            {bars.map((b, i) => (
              <div key={`${b.fullLabel}-${i}`} className="flex-1 h-full flex flex-col justify-end items-center">
                <span className="text-[10px] font-bold text-gray-600 mb-1">{b.price}</span>
                <div
                  className="w-24 rounded-t-md transition-all duration-700"
                  style={{
                    height: `${b.val}%`,
                    backgroundColor: b.color,
                    boxShadow: `0 -4px 14px ${b.color}44`,
                  }}
                />
                <span className="text-[11px] mt-2 font-medium text-center line-clamp-1">{b.label}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <BottomNav />
    </PhoneShell>
  );
}