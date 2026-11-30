-- Restrict public report counts to published real bills.

CREATE OR REPLACE FUNCTION public.count_public_reports_by_bill_ids(p_bill_ids uuid[])
 RETURNS TABLE(bill_id uuid, report_count bigint)
 LANGUAGE sql
 STABLE
 SET search_path TO 'public'
AS $function$
  select
    c.bill_id,
    count(*) as report_count
  from interview_report r
  join interview_sessions s on s.id = r.interview_session_id
  join interview_configs c on c.id = s.interview_config_id
  where c.bill_id = any(p_bill_ids)
    and r.is_public_by_admin
    and r.is_public_by_user
    and exists (
      select 1 from public.bills b
      where b.id = c.bill_id
        and b.publish_status = 'published'
        and b.is_sample = false
    )
  group by c.bill_id;
$function$;

REVOKE EXECUTE ON FUNCTION
  public.count_public_reports_by_bill_ids(uuid[])
  FROM PUBLIC, anon, authenticated;

GRANT EXECUTE ON FUNCTION
  public.count_public_reports_by_bill_ids(uuid[])
  TO service_role;
