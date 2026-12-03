import { ReactNode } from "react";
import { useI18n } from "@/i18n/I18nContext";

export function PhoneShell({
  children,
  statusDark = false,
  hideStatusIcons = false,
}: {
  children: ReactNode;
  statusDark?: boolean;
  hideStatusIcons?: boolean;
}) {
  const { lang, setLang } = useI18n();

  const toggleLang = () => {
    setLang(lang === "en" ? "ta" : "en");
  };

  return (
    <div className="min-h-screen bg-muted flex justify-center">
      <div className="phone-shell relative">
        {/* Language toggle — top-right corner, no status bar */}
        <div className="absolute top-2 right-3 z-[9999]">
          <button
            onClick={toggleLang}
            className={`relative flex items-center h-[28px] w-[68px] rounded-full p-[3px] cursor-pointer transition-all duration-200 shrink-0 ${
              statusDark
                ? "bg-white/15 ring-2 ring-white/60 shadow-[0_0_8px_rgba(255,255,255,0.4)] hover:ring-white/80"
                : "bg-primary/10 ring-2 ring-primary/70 shadow-[0_0_8px_rgba(46,125,50,0.35)] hover:ring-primary"
            }`}
            aria-label="Toggle language"
          >
            {/* Sliding knob */}
            <div
              className="absolute top-[3px] h-[22px] w-[32px] rounded-full bg-primary shadow-md transition-all duration-200 flex items-center justify-center font-bold text-white"
              style={{
                left: lang === "en" ? "3px" : "33px",
                fontSize: "10px",
                letterSpacing: "0.02em",
              }}
            >
              {lang === "en" ? "EN" : "த"}
            </div>
            {/* Inactive side label */}
            <span
              className={`absolute font-semibold select-none transition-opacity duration-150 text-[10px] ${
                statusDark ? "text-white/70" : "text-primary/70"
              } ${lang === "en" ? "opacity-100 right-[8px]" : "opacity-100 left-[10px]"}`}
              style={lang === "ta" ? { fontFamily: "'Noto Sans Tamil', sans-serif" } : {}}
            >
              {lang === "en" ? "த" : "EN"}
            </span>
          </button>
        </div>
        <div className="flex-1 flex flex-col">{children}</div>
      </div>
    </div>
  );
}