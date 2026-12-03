import { ChevronLeft, MapPin } from "lucide-react";
import { ReactNode } from "react";
import { useNavigate } from "react-router-dom";

export function ScreenHeader({
  title,
  showLocation = false,
  children,
}: {
  title: string;
  showLocation?: boolean;
  children?: ReactNode;
}) {
  const nav = useNavigate();
  return (
    <header className="app-header">
      <button onClick={() => nav(-1)} aria-label="Back" className="p-1 -ml-1">
        <ChevronLeft size={24} />
      </button>
      <h1 className="text-[16px] font-semibold">{title}</h1>
      <div className="ml-auto flex items-center gap-2">
        {showLocation && <MapPin size={20} />}
        {children}
      </div>
    </header>
  );
}
