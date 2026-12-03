-- Anonymous user sessions (device-based, no auth)
CREATE TABLE public.user_sessions (
  id UUID NOT NULL DEFAULT gen_random_uuid() PRIMARY KEY,
  device_id TEXT NOT NULL UNIQUE,
  lang TEXT NOT NULL DEFAULT 'en',
  lat DOUBLE PRECISION,
  lon DOUBLE PRECISION,
  place TEXT,
  soil_type TEXT,
  land_area NUMERIC,
  land_unit TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE public.crop_queries (
  id UUID NOT NULL DEFAULT gen_random_uuid() PRIMARY KEY,
  device_id TEXT NOT NULL,
  inputs JSONB NOT NULL,
  result JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_crop_queries_device ON public.crop_queries(device_id, created_at DESC);

CREATE TABLE public.disease_queries (
  id UUID NOT NULL DEFAULT gen_random_uuid() PRIMARY KEY,
  device_id TEXT NOT NULL,
  disease TEXT,
  confidence INT,
  solutions JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_disease_queries_device ON public.disease_queries(device_id, created_at DESC);

CREATE TABLE public.chat_messages (
  id UUID NOT NULL DEFAULT gen_random_uuid() PRIMARY KEY,
  device_id TEXT NOT NULL,
  role TEXT NOT NULL,
  content TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_chat_messages_device ON public.chat_messages(device_id, created_at);

-- Enable RLS
ALTER TABLE public.user_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.crop_queries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.disease_queries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chat_messages ENABLE ROW LEVEL SECURITY;

-- Public, anonymous-friendly policies (no auth in this app)
CREATE POLICY "public read sessions" ON public.user_sessions FOR SELECT USING (true);
CREATE POLICY "public write sessions" ON public.user_sessions FOR INSERT WITH CHECK (true);
CREATE POLICY "public update sessions" ON public.user_sessions FOR UPDATE USING (true);

CREATE POLICY "public read crop" ON public.crop_queries FOR SELECT USING (true);
CREATE POLICY "public write crop" ON public.crop_queries FOR INSERT WITH CHECK (true);

CREATE POLICY "public read disease" ON public.disease_queries FOR SELECT USING (true);
CREATE POLICY "public write disease" ON public.disease_queries FOR INSERT WITH CHECK (true);

CREATE POLICY "public read chat" ON public.chat_messages FOR SELECT USING (true);
CREATE POLICY "public write chat" ON public.chat_messages FOR INSERT WITH CHECK (true);

-- updated_at trigger
CREATE OR REPLACE FUNCTION public.touch_updated_at()
RETURNS TRIGGER AS $$
BEGIN NEW.updated_at = now(); RETURN NEW; END;
$$ LANGUAGE plpgsql SET search_path = public;

CREATE TRIGGER trg_user_sessions_updated
BEFORE UPDATE ON public.user_sessions
FOR EACH ROW EXECUTE FUNCTION public.touch_updated_at();