// Disease Detection — Lovable AI Vision (Gemini) on a base64 leaf image.
import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers":
    "authorization, x-client-info, apikey, content-type, x-supabase-client-platform, x-supabase-client-platform-version, x-supabase-client-runtime, x-supabase-client-runtime-version",
};

serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: corsHeaders });

  try {
    const { imageBase64, lang } = await req.json() as { imageBase64: string; lang?: "en" | "ta" };
    if (!imageBase64) throw new Error("imageBase64 required");

    const LOVABLE_API_KEY = Deno.env.get("LOVABLE_API_KEY");
    if (!LOVABLE_API_KEY) throw new Error("LOVABLE_API_KEY not configured");

    const dataUrl = imageBase64.startsWith("data:") ? imageBase64 : `data:image/jpeg;base64,${imageBase64}`;

    const sys = `You are a plant pathologist for Indian farmers. Identify the disease in the leaf image.
Always reply by CALLING the function "report_disease".
- "name" is the disease in English (e.g. "Leaf Blight"). If healthy, name = "Healthy".
- "name_ta" is the same in Tamil.
- "confidence" 0-100 integer based on visual certainty.
- Use the full disease space and avoid repeating generic classes unless the visual evidence clearly supports it.
- If the image is blurry, badly lit, too zoomed out, or not clearly a crop leaf, set confidence below 70 and explain that a clearer image is needed.
- Confidence must vary realistically; do not default to 90-95.
- "solutions" is 4 short, practical treatment steps for an Indian smallholder farmer in ${lang === "ta" ? "Tamil" : "English"}.`;

    const aiRes = await fetch("https://ai.gateway.lovable.dev/v1/chat/completions", {
      method: "POST",
      headers: { Authorization: `Bearer ${LOVABLE_API_KEY}`, "Content-Type": "application/json" },
      body: JSON.stringify({
        model: "google/gemini-2.5-flash",
        messages: [
          { role: "system", content: sys },
            { role: "user", content: [
            { type: "text", text: "Identify the disease and recommend treatment. If unclear, return low confidence and ask for a clearer image." },
            { type: "image_url", image_url: { url: dataUrl } },
          ]},
        ],
        tools: [{
          type: "function",
          function: {
            name: "report_disease",
            description: "Report detected disease with confidence and solutions.",
            parameters: {
              type: "object",
              properties: {
                name: { type: "string" },
                name_ta: { type: "string" },
                confidence: { type: "integer" },
                solutions: { type: "array", items: { type: "string" }, minItems: 3, maxItems: 6 },
              },
              required: ["name", "name_ta", "confidence", "solutions"],
            },
          },
        }],
        tool_choice: { type: "function", function: { name: "report_disease" } },
      }),
    });

    if (!aiRes.ok) {
      const txt = await aiRes.text();
      console.error("AI error", aiRes.status, txt);
      if (aiRes.status === 429) return new Response(JSON.stringify({ error: "rate_limit" }), { status: 429, headers: { ...corsHeaders, "Content-Type": "application/json" } });
      if (aiRes.status === 402) return new Response(JSON.stringify({ error: "credits" }), { status: 402, headers: { ...corsHeaders, "Content-Type": "application/json" } });
      throw new Error("AI gateway failed");
    }

    const j = await aiRes.json();
    const call = j.choices?.[0]?.message?.tool_calls?.[0];
    const args = call ? JSON.parse(call.function.arguments) : null;
    if (!args) throw new Error("No tool call");

    if (typeof args.confidence === "number" && args.confidence < 70) {
      args.solutions = lang === "ta"
        ? [
            "படம் கொஞ்சம் blur ஆக இருக்கு — நல்ல வெளிச்சத்தில் மீண்டும் எடுக்கவும்.",
            "ஒரே ஒரு இலையை அருகில் focus செய்து upload செய்யவும்.",
            "இலையின் முன், பின் இரு பக்கங்களையும் காட்டவும்.",
            "தேவைப்பட்டால் crop பெயரையும் சேர்க்கவும்.",
          ]
        : [
            "The image is unclear — please retake it in good lighting.",
            "Capture a single affected leaf in close focus.",
            "Show both the front and back of the leaf if possible.",
            "Add the crop name if you know it.",
          ];
    }

    return new Response(JSON.stringify(args), {
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  } catch (e) {
    console.error("disease-detect error", e);
    return new Response(JSON.stringify({ error: e instanceof Error ? e.message : "unknown" }), {
      status: 500, headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }
});
