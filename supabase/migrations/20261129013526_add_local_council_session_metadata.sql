CREATE TYPE public.council_session_type AS ENUM (
  'regular',
  'extraordinary'
);

ALTER TABLE public.diet_sessions
  ADD COLUMN session_type public.council_session_type,
  ADD COLUMN source_url text,
  ADD COLUMN is_sample boolean NOT NULL DEFAULT true;
