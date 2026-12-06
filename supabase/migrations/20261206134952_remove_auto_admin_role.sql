
DROP TRIGGER on_auth_user_created_set_admin_role
ON auth.users RESTRICT;

DROP FUNCTION
public.handle_google_workspace_admin_role()
RESTRICT;

DROP FUNCTION
public.apply_admin_role_if_eligible(uuid)
RESTRICT;
