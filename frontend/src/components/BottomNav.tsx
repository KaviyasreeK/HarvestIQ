import { NavLink } from "react-router-dom";
import { Home, Leaf, Bug, MessageCircle } from "lucide-react";
import { useI18n } from "@/i18n/I18nContext";

export function BottomNav() {
  const { t } = useI18n();
  const items = [
    { to: "/home", icon: Home, label: t("home") },
    { to: "/crop", icon: Leaf, label: t("crop") },
    { to: "/disease", icon: Bug, label: t("disease") },
    { to: "/chat", icon: MessageCircle, label: t("chat") },
  ];
  return (
    <nav className="bottom-nav">
      {items.map(({ to, icon: Icon, label }) => (
        <NavLink key={to} to={to} className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
          <Icon size={22} />
          <span>{label}</span>
        </NavLink>
      ))}
    </nav>
  );
}
