import { useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { ChevronDown, Loader2, MapPin } from "lucide-react";
import { PhoneShell } from "@/components/PhoneShell";
import { ScreenHeader } from "@/components/ScreenHeader";
import { BottomNav } from "@/components/BottomNav";
import { useI18n, localizePlace } from "@/i18n/I18nContext";
import { toast } from "@/hooks/use-toast";
import { type Geo } from "@/lib/geo";
import { getDeviceId } from "@/lib/device";
import { supabase } from "@/integrations/supabase/client";

// Leaflet and React Leaflet imports
import { MapContainer, TileLayer, Marker, useMap, useMapEvents } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

const API_BASE_URL = "";
const API_URL = `${API_BASE_URL}/recommend`;
const SOIL_NPK_URL = `${API_BASE_URL}/soil-npk`;

const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
] as const;

// All soil types matching the backend schema exactly
const ALL_SOIL_TYPES: { value: string; i18nKey: string }[] = [
  { value: "Alluvial Soil",     i18nKey: "alluvialSoil" },
  { value: "Black Soil",        i18nKey: "blackSoil" },
  { value: "Black Cotton Soil", i18nKey: "blackCottonSoil" },
  { value: "Clay Soil",         i18nKey: "claySoil" },
  { value: "Coastal Sandy",     i18nKey: "coastalSandy" },
  { value: "Deep Red Loam",     i18nKey: "deepRedLoam" },
  { value: "Laterite Soil",     i18nKey: "lateriteSoil" },
  { value: "Loamy Soil",        i18nKey: "loamySoil" },
  { value: "Peaty Forest Soil", i18nKey: "peatyForestSoil" },
  { value: "Peaty Soil",        i18nKey: "peatySoil" },
  { value: "Red Calcareous",    i18nKey: "redCalcareous" },
  { value: "Red Loam",          i18nKey: "redLoam" },
  { value: "Red Sandy Loam",    i18nKey: "redSandyLoam" },
  { value: "Red Soil",          i18nKey: "redSoil" },
  { value: "Saline Soil",       i18nKey: "salineSoil" },
  { value: "Sandy Soil",        i18nKey: "sandySoil" },
  { value: "Silty Soil",        i18nKey: "siltySoil" },
];

// Default fallback values per soil type
const SOIL_FALLBACK: Record<string, { ph: string; n: string; p: string; k: string }> = {
  "Alluvial Soil":     { ph: "7.0", n: "85", p: "42", k: "48" },
  "Black Soil":        { ph: "7.5", n: "80", p: "38", k: "36" },
  "Black Cotton Soil": { ph: "7.5", n: "80", p: "38", k: "36" },
  "Clay Soil":         { ph: "6.8", n: "90", p: "42", k: "40" },
  "Coastal Sandy":     { ph: "6.0", n: "55", p: "28", k: "28" },
  "Deep Red Loam":     { ph: "6.5", n: "70", p: "35", k: "38" },
  "Laterite Soil":     { ph: "5.8", n: "60", p: "30", k: "30" },
  "Loamy Soil":        { ph: "6.5", n: "80", p: "40", k: "45" },
  "Peaty Forest Soil": { ph: "5.5", n: "65", p: "32", k: "33" },
  "Peaty Soil":        { ph: "5.8", n: "70", p: "35", k: "35" },
  "Red Calcareous":    { ph: "7.2", n: "65", p: "35", k: "35" },
  "Red Loam":          { ph: "6.5", n: "70", p: "35", k: "38" },
  "Red Sandy Loam":    { ph: "6.3", n: "65", p: "33", k: "35" },
  "Red Soil":          { ph: "6.4", n: "68", p: "34", k: "36" },
  "Saline Soil":       { ph: "7.4", n: "68", p: "32", k: "38" },
  "Sandy Soil":        { ph: "6.2", n: "60", p: "30", k: "30" },
  "Silty Soil":        { ph: "6.6", n: "72", p: "38", k: "40" },
};

type DetectedLocation = {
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

type LocalRecommendation = {
  crop: string;
  confidence: number;
  rank?: number;
  reasons?: string[];
};

type LocalResponse = {
  context?: Record<string, unknown>;
  recommendations?: LocalRecommendation[];
  profit_analysis?: unknown[];
};

// Map recenter helper
function ChangeMapCenter({ center }: { center: [number, number] }) {
  const map = useMap();
  useEffect(() => {
    map.setView(center, map.getZoom());
  }, [center, map]);
  return null;
}

// Map click event listener helper
function MapEvents({ onMapClick }: { onMapClick: (lat: number, lon: number) => void }) {
  useMapEvents({
    click(e) {
      onMapClick(e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

// Custom SVG Pin icon creator
const createMarkerIcon = (color: string) => {
  return L.divIcon({
    html: `<div style="position: relative; display: flex; align-items: center; justify-content: center; width: 38px; height: 38px;">
      <svg xmlns="http://www.w3.org/2000/svg" width="38" height="38" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0z" fill="${color}" stroke="#ffffff" />
        <circle cx="12" cy="10" r="3" fill="white" />
      </svg>
    </div>`,
    className: "custom-leaflet-marker",
    iconSize: [38, 38],
    iconAnchor: [19, 38],
  });
};

export default function CropRecommendation() {
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const routerLoc = useLocation();

  const routerState = routerLoc.state as {
    locationContext?: DetectedLocation | null;
    coords?: Geo | null;
    place?: string;
  } | null;

  const soilOptions = useMemo(() =>
    ALL_SOIL_TYPES.map((s) => ({ value: s.value, label: t(s.i18nKey as any) })),
    [t]
  );

  const unitOptions = useMemo(() => ([
    { value: "acre",    label: t("unitAcre") },
    { value: "cent",    label: t("unitCent") },
    { value: "hectare", label: t("unitHectare") },
  ]), [t]);

  const monthLabels = useMemo<Record<string, string>>(() => ({
    January: t("january"),   February: t("february"), March: t("march"),
    April: t("april"),       May: t("may"),            June: t("june"),
    July: t("july"),         August: t("august"),      September: t("september"),
    October: t("october"),   November: t("november"),  December: t("december"),
  }), [t]);

  const [soil, setSoil] = useState("Red Loam");
  const [land, setLand] = useState("2");
  const [unit, setUnit] = useState<"acre" | "cent" | "hectare">("acre");
  const [ph, setPh] = useState("");
  const [n, setN] = useState("");
  const [p, setP] = useState("");
  const [k, setK] = useState("");
  const [month, setMonth] = useState<(typeof MONTHS)[number]>(MONTHS[new Date().getMonth()]);
  const [useGps, setUseGps] = useState(true);
  const [loading, setLoading] = useState(false);
  const [loadingSoil, setLoadingSoil] = useState(false);
  const [coords, setCoords] = useState<Geo | null>(routerState?.coords ?? null);
  const [detectedLocation, setDetectedLocation] = useState<DetectedLocation | null>(routerState?.locationContext ?? null);
  const [fromLocation, setFromLocation] = useState(false);

  // New location states
  const [locationMode, setLocationMode] = useState<"gps" | "saved" | "custom">("gps");
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [searching, setSearching] = useState(false);

  // Cache original GPS context/coords from Home for quick restoration
  const originalGpsCoords = useMemo(() => routerState?.coords ?? null, [routerState]);
  const originalGpsContext = useMemo(() => routerState?.locationContext ?? null, [routerState]);

  // Fallback values when no location context
  const fallbackValues = SOIL_FALLBACK[soil] ?? SOIL_FALLBACK["Loamy Soil"];

  // Update location context API caller (declared first so useEffect can use it)
  const updateLocationContext = async (lat: number, lon: number, placeName?: string) => {
    setLoadingSoil(true);
    try {
      const params = new URLSearchParams({
        lat: String(lat),
        lon: String(lon),
      });
      if (placeName) {
        params.append("place", placeName);
      }
      
      const res = await fetch(`/location-context?${params.toString()}`);
      if (res.ok) {
        const data = await res.json() as DetectedLocation;
        setDetectedLocation(data);
        
        if (data.soil_type) {
          const matched = ALL_SOIL_TYPES.find(
            (s) => s.value.toLowerCase() === data.soil_type.toLowerCase()
          );
          setSoil(matched?.value ?? data.soil_type);
        }
        if (data.n !== undefined) setN(String(Math.round(data.n)));
        if (data.p !== undefined) setP(String(Math.round(data.p)));
        if (data.k !== undefined) setK(String(Math.round(data.k)));
        if (data.ph !== undefined) setPh(String(Number(data.ph).toFixed(1)));
        setFromLocation(true);
      } else {
        toast({ title: "Failed to fetch location context", variant: "destructive" });
      }
    } catch (err) {
      console.error(err);
      toast({ title: "Connection failed", variant: "destructive" });
    } finally {
      setLoadingSoil(false);
    }
  };

  // Initialize and load saved farm context or GPS context from Home
  useEffect(() => {
    // 1. Try saved farm location from localStorage
    const saved = localStorage.getItem("saved_farm_location");
    if (saved) {
      try {
        const parsed = JSON.parse(saved);
        if (parsed.lat && parsed.lon) {
          setCoords({
            lat: parsed.lat,
            lon: parsed.lon,
            place: parsed.place,
            district: parsed.district,
          });
          setLocationMode("saved");

          const savedLoc: DetectedLocation = {
            district: parsed.district || "",
            taluk: parsed.taluk || "",
            internal_tract: parsed.village || parsed.place || "",
            distance_km: 0,
            soil_type: parsed.soil_type || "",
            n: parsed.n || 0,
            p: parsed.p || 0,
            k: parsed.k || 0,
            ph: parsed.ph || 6.5,
          };
          setDetectedLocation(savedLoc);
          if (parsed.soil_type) {
            const matched = ALL_SOIL_TYPES.find(
              (s) => s.value.toLowerCase() === parsed.soil_type.toLowerCase()
            );
            setSoil(matched?.value ?? parsed.soil_type);
          }
          setN(String(Math.round(parsed.n || 0)));
          setP(String(Math.round(parsed.p || 0)));
          setK(String(Math.round(parsed.k || 0)));
          setPh(String(Number(parsed.ph || 6.5).toFixed(1)));
          setFromLocation(true);
          return;
        }
      } catch (e) {
        console.error("Failed to parse saved farm location:", e);
      }
    }

    // 2. Otherwise use location context passed from Home page
    const passedLoc = routerState?.locationContext;
    const passedGeo = routerState?.coords;

    if (passedLoc) {
      setDetectedLocation(passedLoc);
      setLocationMode("gps");
      if (passedLoc.soil_type) {
        const matched = ALL_SOIL_TYPES.find(
          (s) => s.value.toLowerCase() === passedLoc.soil_type.toLowerCase()
        );
        const soilVal = matched?.value ?? passedLoc.soil_type;
        setSoil(soilVal);
      }
      if (passedLoc.n !== undefined) setN(String(Math.round(passedLoc.n)));
      if (passedLoc.p !== undefined) setP(String(Math.round(passedLoc.p)));
      if (passedLoc.k !== undefined) setK(String(Math.round(passedLoc.k)));
      if (passedLoc.ph !== undefined) setPh(String(Number(passedLoc.ph).toFixed(1)));
      setFromLocation(true);
      if (passedGeo) {
        setCoords(passedGeo);
      }
    } else if (passedGeo) {
      // Coords passed but context was not loaded yet on Home page
      setCoords(passedGeo);
      setLocationMode("gps");
      updateLocationContext(passedGeo.lat, passedGeo.lon, passedGeo.place);
    } else {
      // No coords or context passed at all, fall back to default Coimbatore coords
      const defaultGeo = { lat: 11.0168, lon: 76.9558, place: "Coimbatore, Tamil Nadu" };
      setCoords(defaultGeo);
      setLocationMode("gps");
      updateLocationContext(defaultGeo.lat, defaultGeo.lon, defaultGeo.place);
    }

    // Restore session soil if present
    const device_id = getDeviceId();
    supabase.from("user_sessions").select("*").eq("device_id", device_id).maybeSingle().then(({ data: sess }) => {
      if (sess?.soil_type && !passedLoc && !saved) {
        const matched = ALL_SOIL_TYPES.find(
          (s) => s.value.toLowerCase() === (sess.soil_type as string).toLowerCase()
        );
        if (matched) setSoil(matched.value);
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lang]);

  // OpenStreetMap Nominatim search helper
  const handleSearch = async (query: string) => {
    if (!query.trim()) return;
    setSearching(true);
    try {
      const url = `https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(query)}&countrycodes=in&viewbox=75,8,80,14&bounded=1&limit=5&addressdetails=1`;
      const res = await fetch(url, {
        headers: {
          "Accept": "application/json",
          "User-Agent": "HarvestIQ/1.0",
        }
      });
      if (res.ok) {
        const data = await res.json();
        setSearchResults(data);
      }
    } catch (err) {
      console.error("Search failed:", err);
    } finally {
      setSearching(false);
    }
  };

  // Save current location details to localStorage
  const handleSaveFarmLocation = () => {
    if (!coords) {
      toast({ title: "No location coordinates to save", variant: "destructive" });
      return;
    }
    const dataToSave = {
      lat: coords.lat,
      lon: coords.lon,
      place: coords.place || detectedLocation?.internal_tract || "",
      district: detectedLocation?.district || coords.district || "",
      taluk: detectedLocation?.taluk || "",
      village: detectedLocation?.internal_tract || "",
      soil_type: soil,
      n: Number(n),
      p: Number(p),
      k: Number(k),
      ph: Number(ph),
    };
    localStorage.setItem("saved_farm_location", JSON.stringify(dataToSave));
    setLocationMode("saved");
    toast({ title: t("farmLocationSaved" as any) || "Farm location saved successfully! 💾" });
  };

  // Restore GPS coordinates from Home page
  const handleRestoreGps = () => {
    if (originalGpsCoords) {
      setCoords(originalGpsCoords);
      setLocationMode("gps");
      if (originalGpsContext) {
        setDetectedLocation(originalGpsContext);
        if (originalGpsContext.soil_type) {
          const matched = ALL_SOIL_TYPES.find(
            (s) => s.value.toLowerCase() === originalGpsContext.soil_type.toLowerCase()
          );
          setSoil(matched?.value ?? originalGpsContext.soil_type);
        }
        if (originalGpsContext.n !== undefined) setN(String(Math.round(originalGpsContext.n)));
        if (originalGpsContext.p !== undefined) setP(String(Math.round(originalGpsContext.p)));
        if (originalGpsContext.k !== undefined) setK(String(Math.round(originalGpsContext.k)));
        if (originalGpsContext.ph !== undefined) setPh(String(Number(originalGpsContext.ph).toFixed(1)));
        setFromLocation(true);
      }
      toast({ title: t("gpsRestored" as any) || "GPS location restored" });
    } else {
      toast({ title: "No GPS location received from Home page", variant: "destructive" });
    }
  };

  const mapCenter: [number, number] = useMemo(() => {
    return coords ? [coords.lat, coords.lon] : [11.0168, 76.9558];
  }, [coords]);

  const getBadge = () => {
    switch (locationMode) {
      case "gps":
        return <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400 border border-green-200 dark:border-green-800/30">🟢 {t("currentGps")}</span>;
      case "saved":
        return <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-400 border border-blue-200 dark:border-blue-800/30">🔵 {t("savedFarm")}</span>;
      case "custom":
        return <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium bg-orange-100 text-orange-800 dark:bg-orange-900/30 dark:text-orange-400 border border-orange-200 dark:border-orange-800/30">🟠 {t("customSelected")}</span>;
    }
  };

  // When user manually changes soil, query DB NPK for region or use fallback
  const handleSoilChange = async (newSoil: string) => {
    setSoil(newSoil);
    setFromLocation(false);
    setLoadingSoil(true);

    try {
      if (detectedLocation?.district) {
        const params = new URLSearchParams({
          district:       detectedLocation.district,
          taluk:          detectedLocation.taluk || "",
          internal_tract: detectedLocation.internal_tract || "",
          soil_type:      newSoil,
        });
        const res = await fetch(`${SOIL_NPK_URL}?${params.toString()}`);
        if (res.ok) {
          const data = await res.json();
          setN(String(Math.round(data.n)));
          setP(String(Math.round(data.p)));
          setK(String(Math.round(data.k)));
          setPh(String(Number(data.ph).toFixed(1)));
          return;
        }
      }
    } catch (err) {
      console.warn("DB NPK lookup failed:", err);
    } finally {
      setLoadingSoil(false);
    }

    const defaults = SOIL_FALLBACK[newSoil] ?? SOIL_FALLBACK["Loamy Soil"];
    setPh(defaults.ph);
    setN(defaults.n);
    setP(defaults.p);
    setK(defaults.k);
  };

  const toggleGps = () => {
    const next = !useGps;
    setUseGps(next);
    if (!next) {
      const defaults = SOIL_FALLBACK[soil] ?? SOIL_FALLBACK["Loamy Soil"];
      setPh(defaults.ph); setN(defaults.n); setP(defaults.p); setK(defaults.k);
      setFromLocation(false);
    }
  };

  const submit = async () => {
    setLoading(true);
    try {
      const payload = {
        N:           Number(n),
        P:           Number(p),
        K:           Number(k),
        temperature: null,
        humidity:    null,
        rainfall:    null,
        ph:          Number(ph),
        soil_type:   soil,
        month,
        lat:         useGps ? coords?.lat : null,
        lon:         useGps ? coords?.lon : null,
        district:    useGps ? (detectedLocation?.district ?? coords?.district ?? null) : null,
        village:     useGps ? (coords?.place ?? null) : null,
        acres:       unit === "acre"    ? Number(land) : null,
        cents:       unit === "cent"    ? Number(land) : null,
        hectares:    unit === "hectare" ? Number(land) : null,
      };

      const response = await fetch(API_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        toast({ title: t("apiError"), variant: "destructive" });
        return;
      }

      const data: LocalResponse = await response.json();

      // Rule 1 & Rule 3: Store context immediately on recommendation generation
      const recs = data.recommendations ?? [];
      const bestRec = recs[0];
      const bestProfit = (data.profit_analysis ?? []).find((p: any) => p.crop === bestRec?.crop);
      
      const currentFarmContext = {
        recommendedCrop: bestRec?.crop,
        topCrops: recs.slice(0, 3).map((r: any) => r.crop),
        confidence: bestRec?.confidence_band,
        income: bestProfit?.total_revenue ?? 0,
        cost: bestProfit?.total_cost ?? 0,
        profit: bestProfit?.total_profit ?? 0,
        soilType: data.context?.soil_type || soil,
        weather: {
          temperature: data.weather?.temperature,
          humidity: data.weather?.humidity,
          rainfall: data.weather?.rainfall ?? data.weather?.live_rainfall_mm ?? 0,
          status: data.weather?.status,
        },
        district: data.context?.district || detectedLocation?.district || coords?.district,
        taluk: data.context?.taluk || detectedLocation?.taluk,
        tract: data.context?.internal_tract || detectedLocation?.internal_tract,
        waterSource: data.detected_water?.primary_water_source || detectedLocation?.primary_water_source,
        farmSize: Number(land),
        farmUnit: unit,
        rawResult: data,
      };
      
      localStorage.setItem("current_farm_context", JSON.stringify(currentFarmContext));

      // Also save to Supabase crop_queries table for DB-level persistence
      try {
        const devId = getDeviceId();
        const cropQueriesResult = {
          best: bestRec ? {
            name: bestRec.crop,
            revenue: bestProfit?.total_revenue ?? 0,
            cost: bestProfit?.total_cost ?? 0,
            profit: bestProfit?.total_profit ?? 0,
          } : null,
          context: {
            district: currentFarmContext.district,
            taluk: currentFarmContext.taluk,
            soil_type: currentFarmContext.soilType,
            ph: data.context?.ph,
            n: data.context?.n,
            p: data.context?.p,
            k: data.context?.k,
          },
          recommendations: recs,
          weather: data.weather,
          profit_analysis: data.profit_analysis,
        };
        await supabase.from("crop_queries").insert({
          device_id: devId,
          inputs: payload,
          result: cropQueriesResult,
        });
      } catch (err) {
        console.error("Failed to persist crop query in Supabase:", err);
      }

      nav("/crop/result", {
        state: {
          data,
          inputs: {
            land: Number(land),
            unit,
            month,
            district: detectedLocation?.district ?? coords?.district ?? null,
            taluk:    detectedLocation?.taluk ?? null,
            tract:    detectedLocation?.internal_tract ?? null,
            soil,
          },
        },
      });
    } catch {
      toast({ title: t("connectionFailed"), variant: "destructive" });
    } finally {
      setLoading(false);
    }
  };

  return (
    <PhoneShell statusDark>
      <ScreenHeader title={t("cropRec")} />

      <div className="flex-1 screen-pad pt-5 pb-4 space-y-4 overflow-y-auto">

        {/* ── My Farm Location Interactive Map ── */}
        {useGps && (
          <div className="rounded-xl border border-border bg-card p-3 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold text-foreground flex items-center gap-1.5">
                <MapPin size={16} className="text-primary" />
                {t("myFarmLocation")}
              </span>
              {getBadge()}
            </div>

            {/* Map Options */}
            <div className="flex gap-2">
              <button
                onClick={handleRestoreGps}
                className={`flex-1 py-1.5 px-3 rounded-lg text-xs font-semibold flex items-center justify-center gap-1.5 transition-colors border ${
                  locationMode === "gps"
                    ? "bg-primary text-primary-foreground border-primary"
                    : "bg-background text-foreground border-border hover:bg-muted"
                }`}
              >
                📍 {t("useCurrentGps")}
              </button>
              <button
                onClick={() => setLocationMode(locationMode === "gps" || locationMode === "saved" ? "custom" : locationMode)}
                className={`flex-1 py-1.5 px-3 rounded-lg text-xs font-semibold flex items-center justify-center gap-1.5 transition-colors border ${
                  locationMode === "custom"
                    ? "bg-primary text-primary-foreground border-primary"
                    : "bg-background text-foreground border-border hover:bg-muted"
                }`}
              >
                🗺️ {t("changeLocation")}
              </button>
            </div>

            {/* Nominatim Search Box */}
            {locationMode === "custom" && (
              <div className="relative">
                <div className="flex gap-2">
                  <input
                    type="text"
                    placeholder={t("searchLocation")}
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        e.preventDefault();
                        handleSearch(searchQuery);
                      }
                    }}
                    className="field-input flex-1 h-8 text-xs py-1 px-3"
                  />
                  <button
                    onClick={() => handleSearch(searchQuery)}
                    disabled={searching}
                    className="px-3 bg-primary text-primary-foreground hover:bg-primary/95 rounded-lg text-xs font-semibold flex items-center justify-center min-w-[70px] h-8"
                  >
                    {searching ? <Loader2 className="animate-spin" size={12} /> : t("search")}
                  </button>
                </div>
                {searchResults.length > 0 && (
                  <div className="absolute z-[1000] left-0 right-0 top-full mt-1 bg-white dark:bg-zinc-950 border border-border rounded-lg shadow-lg max-h-48 overflow-y-auto divide-y divide-border">
                    {searchResults.map((item, index) => (
                      <button
                        key={index}
                        onClick={() => {
                          const lat = parseFloat(item.lat);
                          const lon = parseFloat(item.lon);
                          setCoords({ lat, lon, place: item.display_name });
                          setLocationMode("custom");
                          updateLocationContext(lat, lon, item.display_name);
                          setSearchResults([]);
                          setSearchQuery("");
                        }}
                        className="w-full text-left px-3 py-2 text-[11px] hover:bg-muted transition-colors flex flex-col"
                      >
                        <span className="font-medium text-foreground">{item.name || item.display_name.split(",")[0]}</span>
                        <span className="text-[10px] text-muted-foreground truncate">{item.display_name}</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Map View */}
            <div className="w-full h-48 rounded-xl border border-border overflow-hidden relative z-10">
              <MapContainer
                center={mapCenter}
                zoom={13}
                scrollWheelZoom={false}
                style={{ width: "100%", height: "100%" }}
              >
                <TileLayer
                  attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                />
                <Marker
                  position={mapCenter}
                  draggable={locationMode === "custom"}
                  icon={createMarkerIcon(
                    locationMode === "gps" ? "#22c55e" : locationMode === "saved" ? "#3b82f6" : "#f97316"
                  )}
                  eventHandlers={{
                    dragend: (e) => {
                      const marker = e.target;
                      const position = marker.getLatLng();
                      setCoords({ lat: position.lat, lon: position.lng });
                      setLocationMode("custom");
                      updateLocationContext(position.lat, position.lng);
                    },
                  }}
                />
                <ChangeMapCenter center={mapCenter} />
                <MapEvents onMapClick={(lat, lon) => {
                  if (locationMode === "custom") {
                    setCoords({ lat, lon });
                    updateLocationContext(lat, lon);
                  }
                }} />
              </MapContainer>
            </div>

            {/* Selected Farm Details */}
            <div className="bg-muted/40 rounded-lg border border-border p-3 text-[11px] space-y-1">
              <div className="font-semibold text-foreground flex items-center justify-between">
                <span>📍 {t("selectedFarm")}</span>
              </div>
              <div className="grid grid-cols-2 gap-x-4 gap-y-1 mt-1 text-muted-foreground">
                <div><span className="font-medium text-foreground">{t("village")}:</span> {localizePlace(detectedLocation?.internal_tract || "-", lang)}</div>
                <div><span className="font-medium text-foreground">{t("taluk")}:</span> {localizePlace(detectedLocation?.taluk || "-", lang)}</div>
                <div><span className="font-medium text-foreground">{t("district")}:</span> {localizePlace(detectedLocation?.district || "-", lang)}</div>
                <div><span className="font-medium text-foreground">{t("lat")}:</span> {coords?.lat?.toFixed(5) || "-"}</div>
                <div><span className="font-medium text-foreground">{t("lon")}:</span> {coords?.lon?.toFixed(5) || "-"}</div>
              </div>
              {detectedLocation?.location_warning && (
                <div className="mt-1.5 pt-1.5 border-t border-border/60 text-[10px] text-yellow-600 dark:text-yellow-400">
                  ⚠ {detectedLocation.location_warning}
                </div>
              )}
            </div>

            {/* Save Farm Button */}
            <button
              onClick={handleSaveFarmLocation}
              className="w-full flex items-center justify-center gap-1.5 bg-secondary text-secondary-foreground hover:bg-secondary/80 border border-border py-2 rounded-lg text-xs font-semibold transition-colors"
            >
              💾 {t("saveFarmLocation")}
            </button>
          </div>
        )}

        {/* ── Soil Type ── */}
        <div>
          <label className="field-label">{t("soilType")}</label>
          <div className="relative">
            <select
              value={soil}
              onChange={(e) => handleSoilChange(e.target.value)}
              className="field-input appearance-none pr-9"
            >
              {soilOptions.map((item) => (
                <option key={item.value} value={item.value}>{item.label}</option>
              ))}
            </select>
            <ChevronDown size={18} className="absolute right-3 top-1/2 -translate-y-1/2" />
          </div>
          <div className="mt-1 px-1 text-[11px] text-muted-foreground">
            {fromLocation
              ? `✓ ${t("autoFilledFromLocation")}`
              : t("autoFilledFromSoil")}
          </div>
        </div>

        {/* ── Land Area ── */}
        <div>
          <label className="field-label">{t("landArea")}</label>
          <div className="flex gap-2">
            <input
              value={land}
              onChange={(e) => setLand(e.target.value)}
              className="field-input flex-1"
              type="number"
              min="0"
            />
            <select
              value={unit}
              onChange={(e) => setUnit(e.target.value as "acre" | "cent" | "hectare")}
              className="field-input w-32"
            >
              {unitOptions.map((item) => (
                <option key={item.value} value={item.value}>{item.label}</option>
              ))}
            </select>
          </div>
        </div>

        {/* ── Month ── */}
        <div>
          <label className="field-label">{t("monthLabel")}</label>
          <div className="relative">
            <select
              value={month}
              onChange={(e) => setMonth(e.target.value as (typeof MONTHS)[number])}
              className="field-input appearance-none pr-9"
            >
              {MONTHS.map((item) => (
                <option key={item} value={item}>{monthLabels[item]}</option>
              ))}
            </select>
            <ChevronDown size={18} className="absolute right-3 top-1/2 -translate-y-1/2" />
          </div>
        </div>

        {/* ── pH Level ── */}
        <div>
          <label className="field-label">{t("phLevel")}</label>
          <input
            value={ph}
            onChange={(e) => { setPh(e.target.value); setFromLocation(false); }}
            className="field-input"
            type="number"
            step="0.1"
            min="0"
            max="14"
          />
        </div>

        {/* ── NPK Values ── */}
        <div>
          <label className="field-label">{t("npkValues")}</label>
          <div className="grid grid-cols-3 gap-3">
            {[
              { label: "N", value: n, setter: setN },
              { label: "P", value: p, setter: setP },
              { label: "K", value: k, setter: setK },
            ].map(({ label, value, setter }) => (
              <div key={label} className="relative">
                <input
                  value={value}
                  onChange={(e) => { setter(e.target.value); setFromLocation(false); }}
                  className="field-input text-center pr-6"
                  type="number"
                  min="0"
                  max="500"
                />
                <span className="absolute right-2 top-1/2 -translate-y-1/2 text-[11px] text-muted-foreground font-medium pointer-events-none">
                  {label}
                </span>
              </div>
            ))}
          </div>
          {!fromLocation && (
            <div className="mt-1 px-1 text-[11px] text-muted-foreground">
              {t("recommendedValues")}: pH {fallbackValues.ph} | N {fallbackValues.n} | P {fallbackValues.p} | K {fallbackValues.k}
            </div>
          )}
        </div>

        {/* ── Use Location Toggle ── */}
        <div className="flex justify-between items-center">
          <span className="text-sm">{t("useCurrentLocation")}</span>
          <button
            onClick={toggleGps}
            className={`px-4 py-1 rounded-full text-sm font-medium transition-colors ${
              useGps
                ? "bg-primary text-primary-foreground"
                : "bg-muted text-muted-foreground"
            }`}
          >
            {useGps ? "ON" : "OFF"}
          </button>
        </div>

        {/* ── Submit ── */}
        <button
          onClick={submit}
          disabled={loading}
          className="btn-primary flex items-center justify-center gap-2"
        >
          {loading && <Loader2 size={16} className="animate-spin" />}
          {loading ? t("processing") : t("getRecommendation")}
        </button>
      </div>

      <BottomNav />
    </PhoneShell>
  );
}