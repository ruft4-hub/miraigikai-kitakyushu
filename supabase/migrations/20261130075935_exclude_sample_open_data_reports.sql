-- Exclude sample bills from open data interview reports.
CREATE OR REPLACE FUNCTION public.find_open_data_interview_reports(p_min_public_reports integer, p_limit integer, p_cursor_created_at timestamp with time zone DEFAULT NULL::timestamp with time zone, p_cursor_id uuid DEFAULT NULL::uuid)
 RETURNS TABLE(report_id uuid, bill_id uuid, bill_name text, stance text, role text, role_title text, role_description text, summary text, opinions jsonb, interview_session_id uuid, created_at timestamp with time zone)
 LANGUAGE sql
 STABLE
 SET search_path TO 'public'
AS $function$
  WITH eligible_bills AS (
    SELECT c.bill_id
    FROM interview_report r
    JOIN interview_sessions s ON s.id = r.interview_session_id
    JOIN interview_configs c ON c.id = s.interview_config_id
    JOIN bills b ON b.id = c.bill_id
    WHERE r.is_public_by_admin
      AND r.is_public_by_user
      AND b.publish_status = 'published'
      AND b.is_sample = false
    GROUP BY c.bill_id
    HAVING COUNT(*) >= p_min_public_reports
  )
  SELECT
    r.id AS report_id,
    c.bill_id,
    b.name AS bill_name,
    r.stance::TEXT,
    r.role::TEXT,
    r.role_title,
    r.role_description,
    r.summary,
    r.opinions,
    r.interview_session_id,
    r.created_at
  FROM interview_report r
  JOIN interview_sessions s ON s.id = r.interview_session_id
  JOIN interview_configs c ON c.id = s.interview_config_id
  JOIN bills b ON b.id = c.bill_id
  WHERE c.bill_id IN (SELECT eligible_bills.bill_id FROM eligible_bills)
    AND r.is_public_by_admin
    AND r.is_public_by_user
    AND r.is_data_reuse_consented
    AND b.is_sample = false
    AND (
      p_cursor_created_at IS NULL
      OR (r.created_at, r.id) < (p_cursor_created_at, p_cursor_id)
    )
  ORDER BY r.created_at DESC, r.id DESC
  LIMIT p_limit;
$function$;
