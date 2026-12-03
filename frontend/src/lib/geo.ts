import { getDeviceId } from "@/lib/device";
import { supabase } from "@/integrations/supabase/client";

export type Geo = {
  lat: number;
  lon: number;
  place?: string;
  district?: string;
  state?: string;
  accuracy?: number;
};

function normalizeDistrict(value?: string | null) {
  return value
    ?.replace(/\s+district$/i, "")
    ?.replace(/\s+taluk$/i, "")
    ?.replace(/\s+(north|south|east|west)$/i, "")
    ?.trim() || undefined;
}

function buildPlace(address: Record<string, string | undefined>) {
  const district = normalizeDistrict(
    address.state_district ||
    address.district ||
    address.county ||
    address.city_district
  );

  const locality =
    address.neighbourhood ||
    address.hamlet ||
    address.suburb ||
    address.village ||
    address.town ||
    address.city ||
    address.municipality ||
    address.road;

  const localityName = locality?.trim() || undefined;
  const state = address.state?.trim() || undefined;
  const parts = [localityName || district, district !== localityName ? district : undefined, state]
    .filter(Boolean) as string[];

  return {
    district,
    state,
    place: parts.join(", ") || undefined,
  };
}

export async function reverseGeocode(
  lat: number,
  lon: number,
  lang: string = "en"
): Promise<Pick<Geo, "place" | "district" | "state">> {
  try {
    const response = await fetch(
      `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${lat}&lon=${lon}&zoom=18&addressdetails=1&accept-language=${lang}`,
      {
        headers: {
          Accept: "application/json",
          "User-Agent": "HarvestIQ/1.0",
        },
      }
    );

    if (!response.ok) return {};

    const json = await response.json();
    return buildPlace((json?.address || {}) as Record<string, string | undefined>);
  } catch {
    return {};
  }
}

function toGeoError(error: GeolocationPositionError) {
  if (error.code === error.PERMISSION_DENIED) return new Error("LOCATION_PERMISSION_DENIED");
  if (error.code === error.POSITION_UNAVAILABLE) return new Error("LOCATION_UNAVAILABLE");
  if (error.code === error.TIMEOUT) return new Error("LOCATION_TIMEOUT");
  return new Error("LOCATION_ERROR");
}

export function getGps(lang: string = "en"): Promise<Geo> {
  return new Promise((resolve, reject) => {
    if (!("geolocation" in navigator)) {
      return reject(new Error("LOCATION_UNAVAILABLE"));
    }

    // First try: high accuracy (GPS chip if available), 20s timeout
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const { latitude: lat, longitude: lon, accuracy } = pos.coords;
        const [localizedGeo, englishGeo] = await Promise.all([
          reverseGeocode(lat, lon, lang),
          lang === "en" ? Promise.resolve({}) : reverseGeocode(lat, lon, "en"),
        ]);

        resolve({
          lat,
          lon,
          accuracy,
          place: localizedGeo.place || englishGeo.place,
          state: localizedGeo.state || englishGeo.state,
          district: englishGeo.district || localizedGeo.district,
        });
      },
      (error) => {
        // On timeout or position unavailable — retry with network-based (lower accuracy, faster)
        if (error.code === error.TIMEOUT || error.code === error.POSITION_UNAVAILABLE) {
          navigator.geolocation.getCurrentPosition(
            async (pos) => {
              const { latitude: lat, longitude: lon, accuracy } = pos.coords;
              const [localizedGeo, englishGeo] = await Promise.all([
                reverseGeocode(lat, lon, lang),
                lang === "en" ? Promise.resolve({}) : reverseGeocode(lat, lon, "en"),
              ]);
              resolve({
                lat,
                lon,
                accuracy,
                place: localizedGeo.place || englishGeo.place,
                state: localizedGeo.state || englishGeo.state,
                district: englishGeo.district || localizedGeo.district,
              });
            },
            (err2) => reject(toGeoError(err2)),
            { enableHighAccuracy: false, timeout: 20000, maximumAge: 60000 }
          );
        } else {
          reject(toGeoError(error));
        }
      },
      { enableHighAccuracy: true, timeout: 20000, maximumAge: 30000 }
    );
  });
}

export async function syncDeviceLocation(lang: string) {
  const geo = await getGps(lang);

  await supabase.from("user_sessions").upsert(
    {
      device_id: getDeviceId(),
      lang,
      lat: geo.lat,
      lon: geo.lon,
      place: geo.place ?? null,
    },
    { onConflict: "device_id" }
  );

  return geo;
}