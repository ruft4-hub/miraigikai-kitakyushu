-- Restrict public reports to published real bills.

CREATE OR REPLACE FUNCTION public.count_public_reports_by_stance(p_bill_id uuid)
 RETURNS TABLE(stance text, count bigint)
 LANGUAGE plpgsql
 STABLE
AS $function$
BEGIN
  RETURN QUERY
  SELECT
    ir.stance::TEXT AS stance,
    COUNT(*) AS count
  FROM interview_report ir
  INNER JOIN interview_sessions s ON s.id = ir.interview_session_id
  INNER JOIN interview_configs c ON c.id = s.interview_config_id
  WHERE ir.is_public_by_admin = TRUE
    AND ir.is_public_by_user = TRUE
    AND c.bill_id = p_bill_id
    AND EXISTS (
      SELECT 1 FROM public.bills b
      WHERE b.id = c.bill_id
        AND b.publish_status = 'published'
        AND b.is_sample = false
    )
  GROUP BY ir.stance;
END;
$function$;

CREATE OR REPLACE FUNCTION public.find_public_reports_by_bill_id_ordered_by_reactions(p_bill_id uuid, p_limit integer DEFAULT 1000, p_offset integer DEFAULT 0, p_stance text DEFAULT NULL::text, p_sort_order text DEFAULT 'recommended'::text)
 RETURNS TABLE(id uuid, stance stance_type_enum, role interview_report_role_enum, role_title text, summary text, total_content_richness integer, created_at timestamp with time zone)
 LANGUAGE plpgsql
 STABLE
AS $function$
BEGIN
  RETURN QUERY
  SELECT
    ir.id,
    ir.stance,
    ir.role,
    ir.role_title,
    ir.summary,
    ir.total_content_richness,
    ir.created_at
  FROM interview_report ir
  INNER JOIN interview_sessions s ON s.id = ir.interview_session_id
  INNER JOIN interview_configs c ON c.id = s.interview_config_id
  LEFT JOIN (
    SELECT rr.interview_report_id, COUNT(*) AS helpful_count
    FROM report_reactions rr
    WHERE rr.reaction_type = 'helpful'
    GROUP BY rr.interview_report_id
  ) rc ON rc.interview_report_id = ir.id
  WHERE ir.is_public_by_admin = TRUE
    AND ir.is_public_by_user = TRUE
    AND c.bill_id = p_bill_id
    AND EXISTS (
      SELECT 1 FROM public.bills b
      WHERE b.id = c.bill_id
        AND b.publish_status = 'published'
        AND b.is_sample = false
    )
    AND (p_stance IS NULL OR ir.stance::TEXT = p_stance)
  ORDER BY
    CASE WHEN p_sort_order = 'newest' THEN NULL
         ELSE (COALESCE(rc.helpful_count, 0) + COALESCE(ir.total_content_richness, 0))
    END DESC NULLS LAST,
    ir.created_at DESC,
    ir.id DESC
  LIMIT p_limit
  OFFSET p_offset;
END;
$function$;
