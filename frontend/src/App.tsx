import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes, Navigate } from "react-router-dom";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { Toaster } from "@/components/ui/toaster";
import { TooltipProvider } from "@/components/ui/tooltip";
import { I18nProvider } from "@/i18n/I18nContext";
import LanguageSelect from "./pages/LanguageSelect";
import Home from "./pages/Home";
import CropRecommendation from "./pages/CropRecommendation";
import CropResult from "./pages/CropResult";
import DiseaseDetection from "./pages/DiseaseDetection";
import Chatbot from "./pages/Chatbot";
import Marketplace from "./pages/Marketplace";
import NotFound from "./pages/NotFound.tsx";

const queryClient = new QueryClient();

const App = () => (
  <QueryClientProvider client={queryClient}>
    <I18nProvider>
      <TooltipProvider>
        <Toaster />
        <Sonner />
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<LanguageSelect />} />
            <Route path="/home" element={<Home />} />
            <Route path="/crop" element={<CropRecommendation />} />
            <Route path="/crop/result" element={<CropResult />} />
            <Route path="/disease" element={<DiseaseDetection />} />
            <Route path="/chat" element={<Chatbot />} />
            <Route path="/market" element={<Marketplace />} />
            <Route path="/index" element={<Navigate to="/" replace />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </BrowserRouter>
      </TooltipProvider>
    </I18nProvider>
  </QueryClientProvider>
);

export default App;
