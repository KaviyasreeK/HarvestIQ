import { useEffect, useState } from "react";
import { MapPin, ChevronRight, Leaf, Bug, MessageCircle, ShoppingCart, RotateCw, Loader2 } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { PhoneShell } from "@/components/PhoneShell";
import { BottomNav } from "@/components/BottomNav";
import { useI18n, localizePlace, localizeWeatherStatus } from "@/i18n/I18nContext";
import { syncDeviceLocation, type Geo } from "@/lib/geo";
import { toast } from "@/hooks/use-toast";

const API_BASE_URL = "";
const WEATHER_URL = `${API_BASE_URL}/weather`;
const LOCATION_CONTEXT_URL = `${API_BASE_URL}/location-context`;

type CardProps = { color: string; icon: React.ReactNode; title: string; desc: string; onClick: () => void };

export type HomeLocationContext = {
  district: string;
  taluk: string;
  internal_tract: string;
  distance_km: number;
  soil_type: string;
  n: number;
  p: number;
  k: number;
  ph: number;
  primary_water_source?: string;
  water_availability_status?: string;
  location_warning?: string | null;
};

function FeatureCard({ color, icon, title, desc, onClick }: CardProps) {
  return (
    <button onClick={onClick} className="feature-card w-full text-left" style={{ background: color }}>
      <div className="feature-icon">{icon}</div>
      <div className="flex-1 min-w-0">
        <div className="font-semibold text-[16px] leading-tight">{title}</div>
        <div className="text-[13px] opacity-95 mt-1 leading-snug">{desc}</div>
      </div>
      <ChevronRight size={22} className="opacity-90 shrink-0" />
    </button>
  );
}

export default function Home() {
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const [place, setPlace] = useState<string>(t("locating"));
  const [loadingLoc, setLoadingLoc] = useState(false);
  const [coords, setCoords] = useState<Geo | null>(null);
  const [locationContext, setLocationContext] = useState<HomeLocationContext | null>(null);
  const [weather, setWeather] = useState<{ temperature: number; humidity: number; rainfall: number; status?: string } | null>(null);

  useEffect(() => {
    setPlace(t("locating"));
    refreshLocation();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []); // Run only on mount to prevent duplicate requests on language toggling

  const refreshLocation = async () => {
    setLoadingLoc(true);
    try {
      // Prefill soil/weather context from localStorage while live GPS runs
      // BUT never use cached place name as the display — always get real GPS
      const cachedContext = localStorage.getItem("current_farm_context");
      if (cachedContext) {
        const parsed = JSON.parse(cachedContext);
        // Only restore non-location context (soil, NPK, weather) for fast UX
        setLocationContext(prev => prev ?? {
          district: parsed.district,
          taluk: parsed.taluk,
          internal_tract: parsed.tract || "",
          distance_km: 0,
          soil_type: parsed.soilType || "",
          n: parsed.rawResult?.context?.n || 0,
          p: parsed.rawResult?.context?.p || 0,
          k: parsed.rawResult?.context?.k || 0,
          ph: parsed.rawResult?.context?.ph || 0,
          primary_water_source: parsed.waterSource,
        });
        if (parsed.weather) {
          setWeather(prev => prev ?? {
            temperature: parsed.weather.temperature || 0,
            humidity: parsed.weather.humidity || 0,
            rainfall: parsed.weather.rainfall || 0,
            status: parsed.weather.status,
          });
        }
      }

      // 1. Always get live GPS coordinates — never use stale cached place name
      const g = await syncDeviceLocation(lang);
      setCoords(g);

      // 2. Fetch District, Taluk, Area (internal_tract), Soil & NPK from backend /location-context
      const locParams = new URLSearchParams({ lat: String(g.lat), lon: String(g.lon) });
      if (g.place) locParams.append("place", g.place);

      const locRes = await fetch(`${LOCATION_CONTEXT_URL}?${locParams.toString()}`);
      if (locRes.ok) {
        const locData = await locRes.json() as HomeLocationContext;
        setLocationContext(locData);
        // Build location display string from live GPS result only
        const locationParts = [locData.district, locData.taluk].filter(Boolean);
        const locationStr = locationParts.length > 0
          ? locationParts.join(", ")
          : (g.place || `${g.lat.toFixed(3)}, ${g.lon.toFixed(3)}`);
        setPlace(locationStr);
      } else {
        const display = g.place || `${g.lat.toFixed(3)}, ${g.lon.toFixed(3)}`;
        setPlace(display);
      }

      // 3. Fetch Weather for live GPS location
      const wRes = await fetch(`${WEATHER_URL}?lat=${g.lat}&lon=${g.lon}`);
      if (wRes.ok) {
        const wData = await wRes.json();
        setWeather(wData);
      }
    } catch (error) {
      // Graceful fallback: try cached place before showing error
      const cachedContext = localStorage.getItem("current_farm_context");
      if (cachedContext) {
        try {
          const parsed = JSON.parse(cachedContext);
          const fallbackPlace = [parsed.district, parsed.taluk].filter(Boolean).join(", ");
          if (fallbackPlace) {
            setPlace(fallbackPlace);
            setLoadingLoc(false);
            return;
          }
        } catch { /* ignore */ }
      }
      const message = error instanceof Error && error.message === "LOCATION_PERMISSION_DENIED"
        ? t("allowLocationAccess")
        : t("locationFailed");
      toast({ title: message, variant: "destructive" });
      setPlace(t("locationUnavailable"));
    } finally {
      setLoadingLoc(false);
    }
  };

  const handleNavigateToCrop = () => {
    // Pass detected locationContext, coords, and place to CropRecommendation page
    nav("/crop", {
      state: {
        locationContext,
        coords,
        place,
      },
    });
  };

  return (
    <PhoneShell statusDark>
      <header className="app-header justify-center">
        <h1 className="text-[18px] font-bold">{t("appName")}</h1>
      </header>

      <div className="flex-1 screen-pad pt-5 pb-4 space-y-4 overflow-y-auto">
        <div>
          <h2 className="text-[20px] font-bold text-foreground">{t("welcome")}</h2>
          <p className="text-[14px] text-muted-foreground mt-0.5">{t("helpToday")}</p>
        </div>

        <div className="space-y-3 pt-2">
          <FeatureCard
            color="hsl(var(--primary-soft))"
            icon={<Leaf className="text-primary-soft" size={24} />}
            title={t("cropRec")}
            desc={t("cropRecDesc")}
            onClick={handleNavigateToCrop}
          />
          <FeatureCard
            color="hsl(var(--accent-blue))"
            icon={<Bug className="text-accent-blue" size={24} />}
            title={t("diseaseDet")}
            desc={t("diseaseDesc")}
            onClick={() => nav("/disease")}
          />
          <FeatureCard
            color="hsl(var(--accent-purple))"
            icon={<MessageCircle className="text-accent-purple" size={24} />}
            title={t("chatbot")}
            desc={t("chatbotDesc")}
            onClick={() => nav("/chat")}
          />
          <FeatureCard
            color="hsl(38 92% 50%)"
            icon={<ShoppingCart className="text-amber-100" size={24} />}
            title={t("market")}
            desc={t("marketDesc")}
            onClick={() => nav("/market")}
          />
        </div>

        <div className="mt-2 rounded-[12px] bg-[hsl(122,45%,95%)] px-3 py-2.5 space-y-2">
          <div className="flex items-center gap-2 text-[13px] text-primary">
            <MapPin size={16} />
            <span className="flex-1 truncate">{t("locationLabel")}: {localizePlace(place, lang)}</span>
            <button aria-label={t("location")} onClick={() => {
              localStorage.removeItem("current_farm_context");
              refreshLocation();
            }} disabled={loadingLoc}>
              {loadingLoc ? <Loader2 size={15} className="animate-spin" /> : <RotateCw size={15} />}
            </button>
          </div>
          
          {locationContext && (
            <div className="text-[11px] text-primary/80 font-medium truncate">
              📍 {t("district")}: {localizePlace(locationContext.district, lang)} | {t("taluk")}: {localizePlace(locationContext.taluk, lang)} | {t("area")}: {localizePlace(locationContext.internal_tract, lang)}
            </div>
          )}

          {weather && (
            <div className="flex items-center justify-between border-t border-primary/10 pt-2 text-[12px] text-primary/80">
              <div className="flex items-center gap-4">
                <span>{t("temp")}: {weather.temperature}°C</span>
                <span>{t("hum")}: {weather.humidity}%</span>
                <span>{t("rain")}: {weather.rainfall ?? 0} mm</span>
              </div>
              {weather.status && <span className="font-medium capitalize">{localizeWeatherStatus(weather.status, lang)}</span>}
            </div>
          )}
        </div>
      </div>

      <BottomNav />
    </PhoneShell>
  );
}
