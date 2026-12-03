import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers":
    "authorization, x-client-info, apikey, content-type",
};

function systemPrompt(lang: "en" | "ta") {
  return lang === "ta"
    ? `You are Agri AI.
STRICT RULE: Reply ONLY in Tamil.
No English words allowed.
Keep answers short and farming focused.`
    : `You are Agri AI.
STRICT RULE: Reply ONLY in English.
No Tamil words allowed.
Keep answers short and farming focused.`;
}

function detectProfitIntent(text: string) {
  return /(profit|income|earnings|revenue|cost|money|லாப|வருமான|₹)/i.test(text);
}

function missingProfitFields(context: any) {
  const missing = [];
  if (!context?.lastCrop) missing.push("crop");
  if (!context?.land) missing.push("land area");
  if (!context?.place && !(context?.lat && context?.lon)) missing.push("location");
  return missing;
}

function profitPrompt(context: any, lang: "en" | "ta") {
  const fields = missingProfitFields(context).join(", ");
  return lang === "ta"
    ? `சரி 👍 லாப கணக்கிற்கு ${fields} தேவை.`
    : `Got it 👍 I need ${fields} to calculate profit.`;
}

serve(async (req) => {
  if (req.method === "OPTIONS") {
    return new Response(null, { headers: corsHeaders });
  }

  try {
    const body = await req.json().catch(() => ({}));

    const messages = body.messages ?? [];
    const context = body.context ?? {};
    const profitResult = body.profitResult;
    const rawLang = body.lang;

    const lang = rawLang?.startsWith("ta") ? "ta" : "en";

    const LOVABLE_API_KEY = Deno.env.get("LOVABLE_API_KEY");
    if (!LOVABLE_API_KEY) throw new Error("Missing API key");

    const lastUser =
      [...messages].reverse().find((m: any) => m.role === "user")?.content || "";

    // Profit pre-check
    if (detectProfitIntent(lastUser) && !profitResult) {
      const missing = missingProfitFields(context);
      if (missing.length > 0) {
        return new Response(
          JSON.stringify({ reply: profitPrompt(context, lang), missing }),
          {
            headers: { ...corsHeaders, "Content-Type": "application/json" },
          }
        );
      }
    }

    // Profit response
    if (profitResult) {
      const reply =
        lang === "ta"
          ? `👍 லாபம்: ₹${profitResult.profit}`
          : `👍 Profit: ₹${profitResult.profit}`;

      return new Response(JSON.stringify({ reply }), {
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }

    // CALL AI
    const response = await fetch(
      "https://ai.gateway.lovable.dev/v1/chat/completions",
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${LOVABLE_API_KEY}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          model: "google/gemini-2.5-flash",
          messages: [
            { role: "system", content: systemPrompt(lang) },
            ...messages,
          ],
          stream: true,
        }),
      }
    );

    if (!response.ok) {
      const err = await response.text();
      console.error("Gateway error:", err);

      return new Response(
        JSON.stringify({ error: "AI gateway failed" }),
        {
          status: 500,
          headers: { ...corsHeaders, "Content-Type": "application/json" },
        }
      );
    }

    return new Response(response.body, {
      headers: {
        ...corsHeaders,
        "Content-Type": "text/event-stream",
      },
    });
  } catch (err) {
    console.error("Chat error:", err);

    return new Response(
      JSON.stringify({ error: "Server error" }),
      {
        status: 500,
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      }
    );
  }
});