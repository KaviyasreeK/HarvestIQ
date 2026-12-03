// Crop Recommendation — hybrid rules + Lovable AI.
// Fetches: Open-Meteo (weather), Nominatim (reverse-geocode), SoilGrids (soil context).
// Then asks Gemini to rank crops + estimate profit, given live context.
import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers":
    "authorization, x-client-info, apikey, content-type, x-supabase-client-platform, x-supabase-client-platform-version, x-supabase-client-runtime, x-supabase-client-runtime-version",
};

// Convert any land unit → acres (canonical for profit math)
function toAcres(area: number, unit: string) {
  switch ((unit || "acre").toLowerCase()) {
    case "hectare": return area * 2.47105;
    case "cent": return area / 100;
    case "acre":
    default: return area;
  }
}

async function safeJson(url: string, init?: RequestInit) {
  try {
    const r = await fetch(url, init);
    if (!r.ok) return null;
    return await r.json();
  } catch { return null; }
}

function formatPlace(address: Record<string, string | undefined> | undefined) {
  if (!address) return null;
  const district = (address.county || address.state_district || address.district || address.city_district || "")
    .replace(/\s+district$/i, "")
    .trim();
  const locality = (address.city || address.town || address.village || address.municipality || address.hamlet || "").trim();
  const state = (address.state || "").trim();
  const primary = district || locality;
  return [primary, state].filter(Boolean).join(", ") || null;
}

serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: corsHeaders });

  try {
    const body = await req.json();
    const { soil, land, unit, ph, n, p, k, lat, lon, lang } = body as {
      soil: string; land: number; unit: string;
      ph?: number; n?: number; p?: number; k?: number;
      lat?: number; lon?: number; lang?: "en" | "ta";
    };

    const acres = toAcres(Number(land) || 1, unit || "acre");

    // 1) Reverse geocode + weather + soil (best-effort, all optional)
    let place: string | null = null;
    let weather: any = null;
    let soilCtx: any = null;
    if (typeof lat === "number" && typeof lon === "number") {
      const geo = await safeJson(
        `https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lon}&zoom=10`,
        { headers: { "User-Agent": "AgriAI/1.0" } }
      );
      place = formatPlace(geo?.address) ?? geo?.display_name?.split(",").slice(0, 2).join(",") ?? null;

      weather = await safeJson(
        `https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}` +
          `&current=temperature_2m,relative_humidity_2m,precipitation` +
          `&daily=temperature_2m_max,temperature_2m_min,precipitation_sum&forecast_days=7&timezone=auto`
      );

      soilCtx = await safeJson(
        `https://rest.isric.org/soilgrids/v2.0/properties/query?lon=${lon}&lat=${lat}` +
          `&property=phh2o&property=clay&property=sand&depth=0-5cm&value=mean`
      );
    }

    const LOVABLE_API_KEY = Deno.env.get("LOVABLE_API_KEY");
    if (!LOVABLE_API_KEY) throw new Error("LOVABLE_API_KEY not configured");

    const sys = `You are an expert Indian agronomist. Given live soil + weather context, recommend the SINGLE best crop and 2 alternatives for the farmer.
Always reply by CALLING the function "recommend_crops" with realistic data for India.
- Crop names should include English + Tamil in brackets, e.g. "Rice (அரிசி)".
- "confidence" 0-100 integer.
- All money in INR for the FULL land area (acres given). Use realistic ranges per crop.
- "reasoning" 1-2 short sentences in ${lang === "ta" ? "Tamil + English mix (Tanglish)" : "English"}.`;

    const userMsg = `Inputs:
- Soil: ${soil}
- Land: ${acres.toFixed(2)} acres (entered as ${land} ${unit})
- pH: ${ph ?? "unknown"}, N:${n ?? "?"} P:${p ?? "?"} K:${k ?? "?"}
- Place: ${place ?? "unknown"}
- Current weather: ${weather?.current ? JSON.stringify(weather.current) : "unknown"}
- 7-day rain (mm): ${weather?.daily?.precipitation_sum?.join(",") ?? "unknown"}
- SoilGrids (0-5cm): ${soilCtx?.properties?.layers ? JSON.stringify(soilCtx.properties.layers.map((l:any)=>({n:l.name,v:l.depths?.[0]?.values?.mean}))) : "unknown"}

Recommend best crop + 2 alternatives.`;

    const aiRes = await fetch("https://ai.gateway.lovable.dev/v1/chat/completions", {
      method: "POST",
      headers: { Authorization: `Bearer ${LOVABLE_API_KEY}`, "Content-Type": "application/json" },
      body: JSON.stringify({
        model: "google/gemini-2.5-flash",
        messages: [{ role: "system", content: sys }, { role: "user", content: userMsg }],
        tools: [{
          type: "function",
          function: {
            name: "recommend_crops",
            description: "Return ranked crop recommendations with profit estimates.",
            parameters: {
              type: "object",
              properties: {
                best: {
                  type: "object",
                  properties: {
                    name: { type: "string" },
                    confidence: { type: "integer" },
                    revenue: { type: "integer", description: "INR for full land" },
                    cost: { type: "integer" },
                    profit: { type: "integer" },
                    reasoning: { type: "string" },
                  },
                  required: ["name", "confidence", "revenue", "cost", "profit", "reasoning"],
                },
                alternatives: {
                  type: "array",
                  items: {
                    type: "object",
                    properties: {
                      name: { type: "string" },
                      profit: { type: "integer" },
                    },
                    required: ["name", "profit"],
                  },
                },
              },
              required: ["best", "alternatives"],
            },
          },
        }],
        tool_choice: { type: "function", function: { name: "recommend_crops" } },
      }),
    });

    if (!aiRes.ok) {
      const txt = await aiRes.text();
      console.error("AI error", aiRes.status, txt);
      if (aiRes.status === 429) return new Response(JSON.stringify({ error: "rate_limit" }), { status: 429, headers: { ...corsHeaders, "Content-Type": "application/json" } });
      if (aiRes.status === 402) return new Response(JSON.stringify({ error: "credits" }), { status: 402, headers: { ...corsHeaders, "Content-Type": "application/json" } });
      throw new Error("AI gateway failed");
    }
    const aiJson = await aiRes.json();
    const call = aiJson.choices?.[0]?.message?.tool_calls?.[0];
    const args = call ? JSON.parse(call.function.arguments) : null;
    if (!args) throw new Error("AI returned no tool call");

    return new Response(
      JSON.stringify({
        place, weather: weather?.current ?? null, acres,
        ...args,
      }),
      { headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  } catch (e) {
    console.error("crop-recommend error", e);
    return new Response(JSON.stringify({ error: e instanceof Error ? e.message : "unknown" }), {
      status: 500, headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }
});
