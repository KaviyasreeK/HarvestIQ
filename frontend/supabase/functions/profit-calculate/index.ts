import { serve } from "https://deno.land/std@0.168.0/http/server.ts";
import { z } from "npm:zod";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers":
    "authorization, x-client-info, apikey, content-type, x-supabase-client-platform, x-supabase-client-platform-version, x-supabase-client-runtime, x-supabase-client-runtime-version",
};

const BodySchema = z
  .object({
    crop: z.string().min(1).max(120),
    soil: z.string().min(1).max(120).optional().nullable(),
    land: z.coerce.number().positive(),
    unit: z.string().min(1).max(20).optional().default("acre"),
    place: z.string().min(1).max(200).optional().nullable(),
    lat: z.number().optional().nullable(),
    lon: z.number().optional().nullable(),
    lang: z.enum(["en", "ta"]).optional().default("en"),
    weather: z.any().optional(),
    priorEstimate: z
      .object({
        revenue: z.number().optional(),
        cost: z.number().optional(),
        profit: z.number().optional(),
      })
      .optional()
      .nullable(),
  })
  .superRefine((value, ctx) => {
    const hasPlace = Boolean(value.place?.trim());
    const hasCoords = typeof value.lat === "number" && typeof value.lon === "number";
    if (!hasPlace && !hasCoords) {
      ctx.addIssue({ code: z.ZodIssueCode.custom, message: "Location is required." });
    }
  });

function toAcres(area: number, unit: string) {
  switch ((unit || "acre").toLowerCase()) {
    case "hectare":
      return area * 2.47105;
    case "cent":
      return area / 100;
    case "acre":
    default:
      return area;
  }
}

async function safeJson(url: string, init?: RequestInit) {
  try {
    const response = await fetch(url, init);
    if (!response.ok) return null;
    return await response.json();
  } catch {
    return null;
  }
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
    const parsed = BodySchema.safeParse(await req.json());
    if (!parsed.success) {
      return new Response(JSON.stringify({ error: parsed.error.flatten() }), {
        status: 400,
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }

    const { crop, soil, land, unit, place, lat, lon, lang, weather: inputWeather, priorEstimate } = parsed.data;
    const acres = toAcres(land, unit);

    let resolvedPlace = place?.trim() || null;
    let weather = inputWeather ?? null;

    if ((!resolvedPlace || !weather) && typeof lat === "number" && typeof lon === "number") {
      if (!resolvedPlace) {
        const geo = await safeJson(
          `https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lon}&zoom=10`,
          { headers: { "User-Agent": "AgriAI/1.0" } }
        );
        resolvedPlace = formatPlace(geo?.address) ?? geo?.display_name?.split(",").slice(0, 2).join(",") ?? null;
      }

      if (!weather) {
        const weatherData = await safeJson(
          `https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}` +
            `&current=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m` +
            `&daily=temperature_2m_max,temperature_2m_min,precipitation_sum&forecast_days=5&timezone=auto`
        );
        weather = weatherData?.current ?? null;
      }
    }

    const LOVABLE_API_KEY = Deno.env.get("LOVABLE_API_KEY");
    if (!LOVABLE_API_KEY) throw new Error("LOVABLE_API_KEY not configured");

    const seasonMonth = new Date().toLocaleString("en-IN", { month: "long" });
    const sys = `You are an Indian agricultural profit engine.
Always reply by CALLING the function "report_profit".
- Return realistic INR values for the FULL land area.
- Use Indian farming economics, current season (${seasonMonth}), location, soil, and weather when present.
- "crop" should keep the provided English crop name and add Tamil in brackets if natural, e.g. "Rice (அரிசி)".
- "crop_ta" should be the Tamil crop name only.
- "risk_level" must be exactly one of: Low, Medium, High.
- "reasoning" must be one short sentence in ${lang === "ta" ? "Tamil + English mix (Tanglish)" : "English"}.
- If priorEstimate is provided, use it as an anchor and only adjust moderately unless weather clearly changes the outcome.
- revenue must be greater than cost unless severe risk is obvious.`;

    const userPrompt = `Profit request:
- Crop: ${crop}
- Soil: ${soil ?? "unknown"}
- Land: ${acres.toFixed(2)} acres (entered as ${land} ${unit})
- Location: ${resolvedPlace ?? "unknown"}
- Current weather: ${weather ? JSON.stringify(weather) : "unknown"}
- Prior estimate: ${priorEstimate ? JSON.stringify(priorEstimate) : "none"}

Return revenue, cost, profit, risk level, and a short reason.`;

    const aiRes = await fetch("https://ai.gateway.lovable.dev/v1/chat/completions", {
      method: "POST",
      headers: {
        Authorization: `Bearer ${LOVABLE_API_KEY}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        model: "google/gemini-2.5-flash",
        messages: [
          { role: "system", content: sys },
          { role: "user", content: userPrompt },
        ],
        tools: [
          {
            type: "function",
            function: {
              name: "report_profit",
              description: "Return crop profit analysis in INR.",
              parameters: {
                type: "object",
                properties: {
                  crop: { type: "string" },
                  crop_ta: { type: "string" },
                  revenue: { type: "integer" },
                  cost: { type: "integer" },
                  profit: { type: "integer" },
                  risk_level: { type: "string", enum: ["Low", "Medium", "High"] },
                  reasoning: { type: "string" },
                },
                required: ["crop", "crop_ta", "revenue", "cost", "profit", "risk_level", "reasoning"],
              },
            },
          },
        ],
        tool_choice: { type: "function", function: { name: "report_profit" } },
      }),
    });

    if (!aiRes.ok) {
      const txt = await aiRes.text();
      console.error("profit-calculate AI error", aiRes.status, txt);
      if (aiRes.status === 429) {
        return new Response(JSON.stringify({ error: "rate_limit" }), {
          status: 429,
          headers: { ...corsHeaders, "Content-Type": "application/json" },
        });
      }
      if (aiRes.status === 402) {
        return new Response(JSON.stringify({ error: "credits" }), {
          status: 402,
          headers: { ...corsHeaders, "Content-Type": "application/json" },
        });
      }
      throw new Error("AI gateway failed");
    }

    const aiJson = await aiRes.json();
    const toolCall = aiJson.choices?.[0]?.message?.tool_calls?.[0];
    const args = toolCall ? JSON.parse(toolCall.function.arguments) : null;
    if (!args) throw new Error("AI returned no tool call");

    const revenue = Number(args.revenue) || 0;
    const cost = Number(args.cost) || 0;
    const computedProfit = revenue - cost;

    return new Response(
      JSON.stringify({
        crop: args.crop,
        crop_ta: args.crop_ta,
        revenue,
        cost,
        profit: computedProfit,
        risk_level: args.risk_level,
        reasoning: args.reasoning,
        place: resolvedPlace,
        acres,
        weather,
      }),
      { headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  } catch (error) {
    console.error("profit-calculate error", error);
    return new Response(JSON.stringify({ error: error instanceof Error ? error.message : "unknown" }), {
      status: 500,
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }
});