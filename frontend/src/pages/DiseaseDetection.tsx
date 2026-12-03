import { useRef, useState } from "react";
import { Leaf, Loader2, Camera } from "lucide-react";
import { PhoneShell } from "@/components/PhoneShell";
import { ScreenHeader } from "@/components/ScreenHeader";
import { BottomNav } from "@/components/BottomNav";
import { useI18n, localizeDiseaseName } from "@/i18n/I18nContext";
import { toast } from "@/hooks/use-toast";
import { getDeviceId } from "@/lib/device";
import { supabase } from "@/integrations/supabase/client";

const FN_URL = "/disease-detect";

type Result = { name: string; name_ta: string; confidence: number; solutions: string[]; solutions_ta?: string[]; is_unclear?: boolean; source?: string; api_used?: boolean };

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
      c.width = w;
      c.height = h;
      c.getContext("2d")!.drawImage(img, 0, 0, w, h);
      resolve(c.toDataURL("image/jpeg", 0.85));
    };
    img.onerror = reject;
    fr.readAsDataURL(file);
  });
}

export default function DiseaseDetection() {
  const { t, lang } = useI18n();
  const fileRef = useRef<HTMLInputElement>(null);
  const cameraRef = useRef<HTMLInputElement>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [loading, setLoading] = useState(false);

  const onPick = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setResult(null);
    setLoading(true);
    try {
      const dataUrl = await fileToDataUrl(file);
      setPreview(dataUrl);
      const [rEn, rTa] = await Promise.all([
        fetch(FN_URL, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY}`,
          },
          body: JSON.stringify({ imageBase64: dataUrl, lang: "en" }),
        }),
        fetch(FN_URL, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY}`,
          },
          body: JSON.stringify({ imageBase64: dataUrl, lang: "ta" }),
        }),
      ]);

      if (!rEn.ok && !rTa.ok) {
        toast({ title: t("uploadFailed"), variant: "destructive" });
        return;
      }

      const dataEn: Result | null = rEn.ok ? await rEn.json() : null;
      const dataTa: Result | null = rTa.ok ? await rTa.json() : null;
      const baseData = dataEn || dataTa;
      if (!baseData) {
        toast({ title: t("uploadFailed"), variant: "destructive" });
        return;
      }

      const combinedResult: Result = {
        ...baseData,
        name_ta: dataTa?.name_ta || baseData.name_ta || "",
        solutions: dataEn?.solutions || baseData.solutions || [],
        solutions_ta: dataTa?.solutions || [],
      };

      setResult(combinedResult);
      const device_id = getDeviceId();
      supabase.from("disease_queries").insert({
        device_id,
        disease: combinedResult.name,
        confidence: combinedResult.confidence,
        solutions: combinedResult.solutions,
      }).then();
      localStorage.setItem("last_disease_detection", JSON.stringify({
        disease: combinedResult.name,
        confidence: combinedResult.confidence,
        solutions: combinedResult.solutions,
        solutions_ta: combinedResult.solutions_ta,
        name_ta: combinedResult.name_ta,
      }));
    } catch (err) {
      console.error(err);
      toast({ title: t("uploadFailed"), variant: "destructive" });
    } finally {
      setLoading(false);
      if (fileRef.current) fileRef.current.value = "";
      if (cameraRef.current) cameraRef.current.value = "";
    }
  };

  return (
    <PhoneShell statusDark>
      <ScreenHeader title={t("diseaseDet")} />
      <div className="flex-1 screen-pad pt-5 pb-4 space-y-4 overflow-y-auto">
        <div className="rounded-2xl bg-card border border-border p-8 flex flex-col items-center text-center">
          <Leaf size={36} className="text-primary" />
          <div className="mt-3 text-[15px] font-semibold">{t("uploadLeaf")}</div>
          <div className="text-[13px] text-muted-foreground my-2">{t("or")}</div>
          <input ref={fileRef} type="file" accept="image/*" onChange={onPick} className="hidden" />
          <input ref={cameraRef} type="file" accept="image/*" capture="environment" onChange={onPick} className="hidden" />
          <div className="w-full max-w-[260px] space-y-2">
            <button onClick={() => fileRef.current?.click()} disabled={loading} className="btn-primary disabled:opacity-60 flex items-center justify-center gap-2">
              {loading && <Loader2 size={16} className="animate-spin" />}
              {loading ? t("detecting") : t("chooseGallery")}
            </button>
            <button
              onClick={() => cameraRef.current?.click()}
              disabled={loading}
              className="w-full text-[13px] text-primary flex items-center justify-center gap-1.5 py-1.5"
            >
              <Camera size={14} /> {t("takePhoto")}
            </button>
          </div>
        </div>

        {result && (
          <div className="rounded-2xl bg-card border border-border p-4 animate-fade-in">
            <div className="text-[12px] text-muted-foreground mb-2">{t("result")}</div>
            <div className="flex items-center gap-3">
              {preview && (
                <img src={preview} alt={result.name} width={72} height={72} className="w-[72px] h-[72px] rounded-xl object-cover" loading="lazy" />
              )}
              <div className="flex-1">
                <div className="text-[16px] font-bold leading-tight">
                  {lang === "ta" ? localizeDiseaseName(result.name_ta || result.name, lang) : result.name}
                </div>
                {lang !== "ta" && result.name_ta && (
                  <div className="text-[13px] text-muted-foreground" style={{ fontFamily: "'Noto Sans Tamil', sans-serif" }}>
                    ({result.name_ta})
                  </div>
                )}
                <div className="flex items-center gap-2 mt-1">
                  <span className={`inline-block text-[11px] font-medium rounded-md px-2 py-0.5 ${result.confidence < 70 ? "bg-muted text-muted-foreground" : "text-primary bg-accent"}`}>
                    {t("confidence")}: {result.confidence}%
                  </span>
                </div>
              </div>
            </div>
            <div className="border-t border-border mt-3 pt-3">
              <div className="text-[14px] font-semibold mb-2">{result.is_unclear ? t("clearImage") : t("solutions")}</div>
              <ul className="space-y-1.5">
                {(lang === "ta" && result.solutions_ta && result.solutions_ta.length > 0 ? result.solutions_ta : result.solutions).map((s, i) => (
                  <li key={i} className="flex items-start gap-2 text-[14px]">
                    <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-primary shrink-0" />
                    <span>{s}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </div>
      <BottomNav />
    </PhoneShell>
  );
}
