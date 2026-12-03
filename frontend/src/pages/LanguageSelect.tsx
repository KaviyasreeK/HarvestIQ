import { useNavigate } from "react-router-dom";
import { Leaf } from "lucide-react";
import farmland from "@/assets/farmland.jpg";
import { PhoneShell } from "@/components/PhoneShell";
import { useI18n, type Lang } from "@/i18n/I18nContext";

export default function LanguageSelect() {
  const nav = useNavigate();
  const { t, setLang } = useI18n();

  const choose = (l: Lang) => {
    setLang(l);
    nav("/home");
  };

  return (
    <PhoneShell hideStatusIcons>
      <div className="flex-1 flex flex-col bg-gradient-to-b from-[hsl(122,45%,95%)] to-card">
        <div className="flex-1 flex flex-col items-center px-6 pt-10">
          <div className="relative">
            <Leaf size={56} className="text-primary" strokeWidth={2.2} />
            <span className="absolute -right-2 -top-1 h-3 w-3 rounded-full bg-[hsl(45,90%,55%)]" />
          </div>
          <h1 className="mt-3 text-[28px] font-bold text-primary leading-none">{t("appName")}</h1>
          <p className="mt-1 text-[14px] text-muted-foreground">{t("tagline")}</p>

          <div className="mt-10 text-center">
            <p className="text-[18px] font-semibold text-foreground">{t("selectLanguage")}</p>
            <p className="text-[14px] text-muted-foreground mt-1" style={{ fontFamily: "'Noto Sans Tamil', sans-serif" }}>
              {t("chooseLanguage")}
            </p>
          </div>

          <div className="w-full mt-6 space-y-3">
            <button onClick={() => choose("ta")} className="btn-primary" style={{ fontFamily: "'Noto Sans Tamil', sans-serif" }}>
              {t("tamil")}
            </button>
            <button onClick={() => choose("en")} className="btn-outline">
              {t("english")}
            </button>
          </div>
        </div>
        <img src={farmland} alt="Farmland landscape" className="w-full mt-auto" width={1024} height={512} />
      </div>
    </PhoneShell>
  );
}
