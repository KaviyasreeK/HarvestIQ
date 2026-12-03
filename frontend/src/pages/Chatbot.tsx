import { useState, useRef, useEffect, useCallback } from "react";
import { Send, Mic, MicOff, Paperclip, Camera } from "lucide-react";
import { PhoneShell } from "@/components/PhoneShell";
import { ScreenHeader } from "@/components/ScreenHeader";
import { BottomNav } from "@/components/BottomNav";
import { useI18n, localizeMessageContent } from "@/i18n/I18nContext";
import { toast } from "@/hooks/use-toast";
import { getDeviceId } from "@/lib/device";
import { syncDeviceLocation } from "@/lib/geo";
import { supabase } from "@/integrations/supabase/client";

type Msg = { id: number; role: "user" | "assistant"; content: string; time: string; image?: string };
type ProfitResult = { crop: string; crop_ta?: string; revenue: number; cost: number; profit: number; risk_level: string; reasoning: string; place?: string };
type Ctx = {
  place?: string;
  weather?: any;
  soil?: string;
  land?: number;
  unit?: string;
  lastCrop?: string;
  lat?: number;
  lon?: number;
  lastResult?: { revenue?: number; cost?: number; profit?: number };
  // Location context
  district?: string;
  taluk?: string;
  // Soil chemistry
  ph?: number;
  nitrogen?: number;
  phosphorus?: number;
  potassium?: number;
  // Full recommended crops list
  recommendedCrops?: string[];
  // Disease context
  lastDisease?: string;
  diseaseSolutions?: string[];
  diseaseConfidence?: number;
};

// ---------- Voice helpers (STT & TTS) ----------
// STT — webkitSpeechRecognition wrapper
type Recog = { start: () => void; stop: () => void; abort: () => void } & EventTarget;
function createRecognition(lang: string): Recog | null {
  const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
  if (!SR) return null;
  const r = new SR();
  r.lang = lang;
  r.interimResults = false;
  r.maxAlternatives = 1;
  return r;
}

// Preload voices list eagerly on startup to prevent WebView/Chrome TTS startup delays
if (typeof window !== "undefined" && window.speechSynthesis) {
  window.speechSynthesis.getVoices();
  if (window.speechSynthesis.addEventListener) {
    window.speechSynthesis.addEventListener("voiceschanged", () => {
      window.speechSynthesis.getVoices();
    });
  }
}

// ---------- TTS Manager — single instance, no overlap, stops on navigation ----------
// Active utterance reference so we can cancel instantly
let _activeUtterance: SpeechSynthesisUtterance | null = null;
let _ttsEnabled = true;

/** Cancel any active or pending speech immediately. */
function stopTts() {
  _ttsEnabled = false;
  _activeUtterance = null;
  if (window.speechSynthesis) {
    window.speechSynthesis.cancel();
  }
}

/** Re-enable TTS and clear cancellation flag. */
function enableTts() {
  _ttsEnabled = true;
}

/** Pick the best available voice for the given language code. */
function pickVoice(lang: string): SpeechSynthesisVoice | null {
  if (!window.speechSynthesis) return null;
  const voices = window.speechSynthesis.getVoices();
  if (!voices.length) return null;
  if (lang === "ta") {
    return (
      voices.find((v) => v.lang === "ta-IN") ??
      voices.find((v) => v.lang.startsWith("ta")) ??
      voices.find((v) => v.name.toLowerCase().includes("tamil")) ??
      null
    );
  }
  // English — prefer en-IN then en-US then any en-*
  return (
    voices.find((v) => v.lang === "en-IN") ??
    voices.find((v) => v.lang === "en-US") ??
    voices.find((v) => v.lang.startsWith("en")) ??
    null
  );
}

/**
 * Speak the full response text after generation is complete.
 * Waits for voices to load if not yet available (fixes Chrome TTS delayed startup).
 * Cancels any previous utterance before starting.
 */
function speakFull(text: string, lang: string) {
  if (!window.speechSynthesis) return;

  // Always cancel any existing speech first
  window.speechSynthesis.cancel();
  _activeUtterance = null;

  // Strip markdown, emoji, and excess whitespace
  const cleanText = text
    .replace(/[^\u0000-\u007E\u0B80-\u0BFF\s.,!?।]/gu, "") // keep ASCII + Tamil + punctuation
    .replace(/[*#_`~>]/g, "")
    .replace(/\s+/g, " ")
    .trim();

  if (!cleanText || !_ttsEnabled) return;

  const _doSpeak = () => {
    if (!_ttsEnabled) return;
    const utterance = new SpeechSynthesisUtterance(cleanText);
    utterance.lang = lang === "ta" ? "ta-IN" : "en-US";
    utterance.rate = lang === "ta" ? 0.90 : 1.0;
    utterance.pitch = 1.0;

    const bestVoice = pickVoice(lang);
    if (bestVoice) utterance.voice = bestVoice;

    utterance.onend = () => { _activeUtterance = null; };
    utterance.onerror = () => { _activeUtterance = null; };

    _activeUtterance = utterance;
    window.speechSynthesis.speak(utterance);
  };

  _doSpeak();
}


const CHAT_URL = "/chat";
const DISEASE_URL = "/disease-detect";
const PROFIT_URL = `${import.meta.env.VITE_SUPABASE_URL}/functions/v1/profit-calculate`;

function fileToDataUrl(file: File, maxDim = 1024): Promise<string> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    const fr = new FileReader();
    fr.onload = () => { img.src = fr.result as string; };
    fr.onerror = reject;
    img.onload = () => {
      const scale = Math.min(1, maxDim / Math.max(img.width, img.height));
      const w = Math.round(img.width * scale);
      const h = Math.round(img.height * scale);
      const c = document.createElement("canvas");
      c.width = w; c.height = h;
      c.getContext("2d")!.drawImage(img, 0, 0, w, h);
      resolve(c.toDataURL("image/jpeg", 0.85));
    };
    img.onerror = reject;
    fr.readAsDataURL(file);
  });
}

function isProfitIntent(text: string) {
  return /(profit|income|earnings|revenue|cost|money|rupees|₹|லாப|வருமான|சம்பாதி)/i.test(text);
}

async function fetchProfit(context: Ctx, lang: "en" | "ta"): Promise<ProfitResult> {
  const response = await fetch(PROFIT_URL, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY}`,
    },
    body: JSON.stringify({
      crop: context.lastCrop,
      soil: context.soil,
      land: context.land,
      unit: context.unit,
      place: context.place,
      lat: context.lat,
      lon: context.lon,
      lang,
      weather: context.weather,
      priorEstimate: context.lastResult,
    }),
  });

  if (!response.ok) {
    if (response.status === 429) throw new Error("rate_limit");
    if (response.status === 402) throw new Error("credits");
    throw new Error("profit_failed");
  }

  return response.json();
}

export default function Chatbot() {
  const { t, lang } = useI18n();

  // Returns the greeting text for the given language
  const getGreetingText = (l: string) =>
    l === "ta"
      ? "வணக்கம்! நான் உங்கள் விவசாய உதவியாளர். உங்களுக்கு என்ன உதவி வேண்டும்? (பயிர், உரம், வானிலை, நோய், விலை...)"
      : "Hello! I am your agriculture assistant. How can I help you today? (crops, fertilizer, weather, disease, market price...)";

  // Strict monolingual greeting
  const greeting: Msg = {
    id: 1,
    role: "assistant",
    content: getGreetingText(lang),
    time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
  };

  const [messages, setMessages] = useState<Msg[]>([greeting]);
  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [listening, setListening] = useState(false);
  const [ctx, setCtx] = useState<Ctx>({});
  const scrollRef = useRef<HTMLDivElement>(null);
  const recogRef = useRef<Recog | null>(null);
  const galleryRef = useRef<HTMLInputElement>(null);
  const cameraRef = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);

  // ── CRITICAL: Stop all speech and mic immediately when leaving the chatbot ──
  useEffect(() => {
    enableTts();
    return () => {
      // Cancel speech synchronously — this fires before the component unmounts
      stopTts();
      recogRef.current?.abort();
      recogRef.current = null;
    };
  }, []);

  // Handle image upload from gallery or camera → run disease detection inline
  const onImagePick = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (e.target) e.target.value = "";
    setUploading(true);
    const time = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    try {
      const dataUrl = await fileToDataUrl(file);
      setMessages((m) => [...m, { id: Date.now(), role: "user", content: lang === "ta" ? "📷 படம் அனுப்பப்பட்டது" : "📷 Image sent", time, image: dataUrl }]);
      const r = await fetch(DISEASE_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY}` },
        body: JSON.stringify({ imageBase64: dataUrl, lang }),
      });
      if (!r.ok) {
        toast({ title: t("uploadFailed"), variant: "destructive" });
        return;
      }
      const data = await r.json();
      const heading = lang === "ta" ? "🩺 கண்டறியப்பட்ட நோய்" : "🩺 Detected";
      const conf = t("confidence");
      const sols = t("solutions");
      const displayName = lang === "ta" ? (data.name_ta || data.name) : `${data.name}${data.name_ta ? ` (${data.name_ta})` : ""}`;
      const reply = `${heading}: ${displayName}\n${conf}: ${data.confidence}%\n\n${sols}:\n${(data.solutions || []).map((s: string) => `• ${s}`).join("\n")}`;
      setMessages((m) => [...m, { id: Date.now() + 1, role: "assistant", content: reply, time }]);
      // Update ctx so follow-up questions about this disease have full context
      setCtx((current) => ({
        ...current,
        lastDisease: data.name,
        diseaseSolutions: data.solutions ?? [],
        diseaseConfidence: data.confidence,
      }));
    } catch (err) {
      console.error(err);
      toast({ title: t("errorTitle"), variant: "destructive" });
    } finally {
      setUploading(false);
    }
  };

  // Auto-scroll
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  // When language changes: clear conversation and start fresh in new language
  useEffect(() => {
    stopTts();
    enableTts();
    const newGreetingText = getGreetingText(lang);
    // Reset messages to only the greeting in the new language
    const newGreeting: Msg = {
      id: 1,
      role: "assistant",
      content: newGreetingText,
      time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };
    setMessages([newGreeting]);
    speakFull(newGreetingText, lang);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lang]);

  // Load live context (last session, last crop)
  useEffect(() => {
    const device_id = getDeviceId();
    (async () => {
      // 1. Try reading client-side context (Rule 1 & Rule 3 & Rule 5 & Rule 6)
      const cachedContext = localStorage.getItem("current_farm_context");
      const cachedDisease = localStorage.getItem("last_disease_detection");
      
      const parsedCached = cachedContext ? JSON.parse(cachedContext) : null;
      const parsedDisease = cachedDisease ? JSON.parse(cachedDisease) : null;

      // Load latest disease detection from DB as fallback
      let lastDiseaseRow: any = null;
      if (!parsedDisease) {
        try {
          const { data } = await supabase
            .from("disease_queries")
            .select("disease, confidence, solutions")
            .eq("device_id", device_id)
            .order("created_at", { ascending: false })
            .limit(1)
            .maybeSingle();
          lastDiseaseRow = data;
        } catch (e) {
          console.error("Failed to query disease from Supabase:", e);
        }
      }

      if (parsedCached) {
        // Build map of crop profits for dynamic comparison engine lookup (Rule 6)
        const lastResultMap: Record<string, any> = {};
        if (parsedCached.rawResult?.profit_analysis) {
          parsedCached.rawResult.profit_analysis.forEach((p: any) => {
            lastResultMap[p.crop] = {
              revenue: p.total_revenue,
              cost: p.total_cost,
              profit: p.total_profit,
              water_need: p.water_need || "Moderate",
              risk: p.risk_level || "Low",
              climate_suitability: p.climate_suitability || "High"
            };
          });
        } else if (parsedCached.profit !== undefined && parsedCached.recommendedCrop) {
          lastResultMap[parsedCached.recommendedCrop] = {
            revenue: parsedCached.income,
            cost: parsedCached.cost,
            profit: parsedCached.profit,
            water_need: "Moderate",
            risk: "Moderate",
            climate_suitability: "High"
          };
        }

        setCtx({
          place:    parsedCached.tract || parsedCached.taluk || parsedCached.district,
          district: parsedCached.district,
          taluk:    parsedCached.taluk,
          soil:     parsedCached.soilType,
          ph:       parsedCached.rawResult?.context?.ph,
          nitrogen: parsedCached.rawResult?.context?.n,
          phosphorus: parsedCached.rawResult?.context?.p,
          potassium:  parsedCached.rawResult?.context?.k,
          land:     parsedCached.farmSize,
          unit:     parsedCached.farmUnit,
          recommendedCrops: parsedCached.topCrops,
          lastCrop: parsedCached.recommendedCrop,
          lastResult: lastResultMap,
          weather: parsedCached.weather,
          lastDisease:       parsedDisease?.disease ?? lastDiseaseRow?.disease ?? undefined,
          diseaseSolutions:  parsedDisease?.solutions ?? lastDiseaseRow?.solutions ?? undefined,
          diseaseConfidence: parsedDisease?.confidence ?? lastDiseaseRow?.confidence ?? undefined,
        });
      } else {
        // DB Fallback if localStorage is empty
        try {
          const { data: sess } = await supabase.from("user_sessions").select("*").eq("device_id", device_id).maybeSingle();
          const { data: lastCropRow } = await supabase
            .from("crop_queries")
            .select("result")
            .eq("device_id", device_id)
            .order("created_at", { ascending: false })
            .limit(1)
            .maybeSingle();

          const cropResult = lastCropRow?.result as any;
          const best = cropResult?.best;
          const cropContext = cropResult?.context ?? {};
          const recCrops: string[] = (cropResult?.recommendations ?? [])
            .slice(0, 3)
            .map((r: any) => r.crop || r.name)
            .filter(Boolean);

          setCtx({
            place:    sess?.place ?? undefined,
            district: cropContext?.district ?? sess?.district ?? undefined,
            taluk:    cropContext?.taluk    ?? sess?.taluk    ?? undefined,
            soil:     sess?.soil_type ?? cropContext?.soil_type ?? undefined,
            ph:       cropContext?.ph        ? Number(cropContext.ph)        : undefined,
            nitrogen: cropContext?.n         ? Number(cropContext.n)         : undefined,
            phosphorus: cropContext?.p       ? Number(cropContext.p)         : undefined,
            potassium:  cropContext?.k       ? Number(cropContext.k)         : undefined,
            land:     sess?.land_area ? Number(sess.land_area) : undefined,
            unit:     sess?.land_unit ?? undefined,
            lat:      typeof sess?.lat === "number" ? sess.lat : undefined,
            lon:      typeof sess?.lon === "number" ? sess.lon : undefined,
            lastCrop: best?.name,
            lastResult: best ? { [best.name]: { revenue: best.revenue, cost: best.cost, profit: best.profit } } : undefined,
            recommendedCrops: recCrops.length > 0 ? recCrops : (best?.name ? [best.name] : undefined),
            lastDisease:       lastDiseaseRow?.disease    ?? undefined,
            diseaseSolutions:  lastDiseaseRow?.solutions  ?? undefined,
            diseaseConfidence: lastDiseaseRow?.confidence ?? undefined,
          });
        } catch (e) {
          console.error("DB context fallback fetch failed:", e);
        }
      }

      try {
        const fresh = await syncDeviceLocation(lang);
        setCtx((current) => ({
          ...current,
          place: fresh.place ?? current.place,
          lat: fresh.lat,
          lon: fresh.lon,
        }));
      } catch {
        // Keep stored context if live GPS is unavailable.
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const suggestions =
    lang === "ta"
      ? ["எனக்கு எந்த பயிர் நல்லது?", "இலை மஞ்சளாகிறது", "இன்று மழை வருமா?", "உரம் பரிந்துரை"]
      : ["Best crop for me?", "Leaf turning yellow", "Will it rain today?", "Fertilizer advice"];

  // Send message
  const send = useCallback(
    async (textOverride?: string) => {
      const value = (textOverride ?? input).trim();
      if (!value || isStreaming) return;

      const time = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
      const userMsg: Msg = { id: Date.now(), role: "user", content: value, time };
      const history = [...messages, userMsg];
      setMessages(history);
      setInput("");
      setIsStreaming(true);

      // Stop any active TTS before sending — new response will speak after completion
      stopTts();
      enableTts();

      const botId = Date.now() + 1;

      try {
        const profitResult = isProfitIntent(value) && ctx.lastCrop && ctx.land && (ctx.place || (typeof ctx.lat === "number" && typeof ctx.lon === "number"))
          ? await fetchProfit(ctx, lang)
          : undefined;

        // Show typing indicator immediately
        setMessages((m) => [...m, { id: botId, role: "assistant", content: "", time }]);

        const resp = await fetch(CHAT_URL, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY}`,
          },
          body: JSON.stringify({
            messages: [
              {
                role: "system",
                content: lang === "ta"
                  ? "You are an expert agriculture assistant. YOU MUST RESPOND ONLY IN TAMIL. DO NOT use English words or characters. DO NOT mix languages. Ensure strict language enforcement. Use natural Tamil sentence formation instead of literal English translations. Use proper agricultural Tamil dictionary terms (e.g., உரங்கள் for fertilizers, பூச்சிக்கொல்லி for pesticides, மகசூல் for yield, மண் for soil)."
                  : "You are an expert agriculture assistant. YOU MUST RESPOND ONLY IN ENGLISH. DO NOT use Tamil or any other language."
              },
              ...history.map((m) => ({ role: m.role, content: m.content }))
            ],
            context: ctx,
            profitResult,
            lang,
          }),
        });

        // Persist user message
        const device_id = getDeviceId();
        supabase.from("chat_messages").insert({ device_id, role: "user", content: value }).then();

        if (!resp.ok) {
          // Remove typing indicator
          setMessages((m) => m.filter((x) => x.id !== botId));
          if (resp.status === 429) toast({ title: t("rateLimit"), description: t("rateLimitDesc"), variant: "destructive" });
          else if (resp.status === 402) toast({ title: t("aiCreditsExhausted"), description: t("aiCreditsDesc"), variant: "destructive" });
          else toast({ title: t("errorTitle"), description: t("failedToReach"), variant: "destructive" });
          setIsStreaming(false);
          return;
        }

        const contentType = resp.headers.get("content-type") || "";

        if (contentType.includes("application/json")) {
          const json = await resp.json();
          const rawFull = json.reply || "";
          const full = localizeMessageContent(rawFull, lang);

          // Replace typing indicator with actual response
          setMessages((m) => m.map((x) => (x.id === botId ? { ...x, content: full } : x)));

          if (full.trim()) {
            supabase.from("chat_messages").insert({ device_id, role: "assistant", content: full }).then();
            // Speak the full response AFTER it is displayed
            speakFull(full, lang);
          }
          return;
        }

        // SSE streaming path (if backend returns stream in future)
        if (!resp.body) {
          setMessages((m) => m.filter((x) => x.id !== botId));
          toast({ title: t("errorTitle"), description: t("emptyResponse"), variant: "destructive" });
          return;
        }

        const reader = resp.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        let full = "";
        let done = false;

        while (!done) {
          const { done: d, value: v } = await reader.read();
          if (d) break;
          buffer += decoder.decode(v, { stream: true });
          let nl: number;
          while ((nl = buffer.indexOf("\n")) !== -1) {
            let line = buffer.slice(0, nl);
            buffer = buffer.slice(nl + 1);
            if (line.endsWith("\r")) line = line.slice(0, -1);
            if (!line.startsWith("data: ")) continue;
            const jsonStr = line.slice(6).trim();
            if (jsonStr === "[DONE]") { done = true; break; }
            try {
              const parsed = JSON.parse(jsonStr);
              const delta = parsed.choices?.[0]?.delta?.content as string | undefined;
              if (delta) {
                full += delta;
                setMessages((m) => m.map((x) => (x.id === botId ? { ...x, content: full } : x)));
              }
            } catch {
              buffer = line + "\n" + buffer;
              break;
            }
          }
        }

        // Speak the complete streamed response after streaming is done
        if (full.trim()) {
          const localizedFull = localizeMessageContent(full, lang);
          supabase.from("chat_messages").insert({ device_id, role: "assistant", content: localizedFull }).then();
          speakFull(localizedFull, lang);
        }

      } catch (e) {
        // Remove typing indicator on error
        setMessages((m) => m.filter((x) => x.id !== botId));
        console.error(e);
        if (e instanceof Error && e.message === "rate_limit") {
          toast({ title: t("rateLimit"), description: t("rateLimitDesc"), variant: "destructive" });
        } else if (e instanceof Error && e.message === "credits") {
          toast({ title: t("aiCreditsExhausted"), description: t("aiCreditsDesc"), variant: "destructive" });
        } else {
          // Show user-friendly error for network/Ollama unavailability
          const errMsg = t("ollamaUnavailable");
          setMessages((m) => [...m, { id: Date.now() + 2, role: "assistant", content: errMsg, time }]);
        }
      } finally {
        setIsStreaming(false);
      }
    },
    [input, isStreaming, messages, ctx, lang]
  );

  // Mic input
  const toggleMic = () => {
    if (listening) {
      recogRef.current?.stop();
      setListening(false);
      return;
    }
    const r = createRecognition(lang === "ta" ? "ta-IN" : "en-US");
    if (!r) {
      toast({ title: t("micUnavailable") });
      return;
    }
    recogRef.current = r;
    setListening(true);
    (r as any).onresult = (e: any) => {
      const transcript = e.results[0][0].transcript;
      setListening(false);
      send(transcript);
    };
    (r as any).onerror = () => setListening(false);
    (r as any).onend = () => setListening(false);
    r.start();
  };

  return (
    <PhoneShell statusDark>
      <ScreenHeader title={t("chatbot")} />

      <div
        ref={scrollRef}
        className="flex-1 screen-pad pt-4 pb-2 space-y-3 overflow-y-auto"
        style={{ fontFamily: "'Noto Sans Tamil', 'Inter', sans-serif" }}
      >
        {messages.map((m) => (
          <div key={m.id} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
            <div
              className={`max-w-[82%] rounded-2xl px-3.5 py-2.5 text-[14px] whitespace-pre-wrap leading-relaxed ${
                m.role === "user"
                  ? "bg-bubble-user text-foreground rounded-br-md"
                  : "bg-bubble-bot text-foreground rounded-bl-md"
              }`}
            >
              {m.image && <img src={m.image} alt="upload" className="rounded-lg mb-1.5 max-w-full max-h-48 object-cover" loading="lazy" />}
              {m.content ? (
                <div>{m.role === "assistant" ? localizeMessageContent(m.content, lang) : m.content}</div>
              ) : isStreaming && m.role === "assistant" ? (
                /* Animated typing indicator — shows while Ollama is processing */
                <div className="flex items-center gap-1 py-1">
                  <span className="h-2 w-2 rounded-full bg-primary/60 animate-bounce" style={{ animationDelay: "0ms" }} />
                  <span className="h-2 w-2 rounded-full bg-primary/60 animate-bounce" style={{ animationDelay: "150ms" }} />
                  <span className="h-2 w-2 rounded-full bg-primary/60 animate-bounce" style={{ animationDelay: "300ms" }} />
                </div>
              ) : null}
              {(m.content || isStreaming) && (
                <div className="text-[10px] text-muted-foreground mt-1 text-right">{m.time}</div>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Suggestion chips */}
      <div className="px-4 pb-2 flex gap-2 overflow-x-auto">
        {suggestions.map((s) => (
          <button
            key={s}
            onClick={() => send(s)}
            disabled={isStreaming}
            className="shrink-0 text-[13px] text-primary bg-accent rounded-full px-3 py-1.5 disabled:opacity-50"
            style={{ fontFamily: "'Noto Sans Tamil', sans-serif" }}
          >
            {s}
          </button>
        ))}
      </div>

      {/* Input row */}
      <div className="px-4 pb-3">
        <input ref={galleryRef} type="file" accept="image/*" onChange={onImagePick} className="hidden" />
        <input ref={cameraRef} type="file" accept="image/*" capture="environment" onChange={onImagePick} className="hidden" />
        <div className="flex items-center gap-1.5 bg-muted rounded-full pl-2 pr-1.5 h-12 border border-border">
          <button
            onClick={() => galleryRef.current?.click()}
            disabled={isStreaming || uploading}
            aria-label="Attach image"
            className="h-8 w-8 rounded-full flex items-center justify-center text-muted-foreground hover:text-primary disabled:opacity-50"
          >
            <Paperclip size={16} />
          </button>
          <button
            onClick={() => cameraRef.current?.click()}
            disabled={isStreaming || uploading}
            aria-label="Take photo"
            className="h-8 w-8 rounded-full flex items-center justify-center text-muted-foreground hover:text-primary disabled:opacity-50"
          >
            <Camera size={16} />
          </button>
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && send()}
            placeholder={listening ? t("listening") : t("typeMessage")}
            disabled={isStreaming}
            className="flex-1 bg-transparent outline-none text-[14px] disabled:opacity-60"
            style={{ fontFamily: "'Noto Sans Tamil', 'Inter', sans-serif" }}
          />
          <button
            onClick={toggleMic}
            aria-label="Mic"
            className={`h-9 w-9 rounded-full flex items-center justify-center mr-1 ${
              listening ? "bg-destructive text-destructive-foreground animate-pulse" : "bg-accent text-primary"
            }`}
          >
            {listening ? <MicOff size={16} /> : <Mic size={16} />}
          </button>
          <button
            onClick={() => send()}
            disabled={isStreaming || !input.trim()}
            aria-label="Send"
            className="h-9 w-9 rounded-full bg-primary text-primary-foreground flex items-center justify-center disabled:opacity-50"
          >
            <Send size={16} />
          </button>
        </div>
      </div>

      <BottomNav />
    </PhoneShell>
  );
}
