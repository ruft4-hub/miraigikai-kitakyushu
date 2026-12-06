
CREATE OR REPLACE FUNCTION public.is_admin()
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
BEGIN
  RETURN EXISTS (
    SELECT 1
    FROM auth.users AS u
    WHERE u.id = auth.uid()
      AND pg_catalog.jsonb_typeof(
        u.raw_app_meta_data->'roles'
      ) = 'array'
      AND (
        u.raw_app_meta_data->'roles'
      ) @> '["admin"]'::jsonb
  );
END;
$function$;
