export type DietSession = {
  id: string;
  name: string;
  slug: string | null;
  shugiin_url: string | null;
  start_date: string;
  end_date: string;
  is_active: boolean;
  session_type: "regular" | "extraordinary" | null;
  source_url: string | null;
  is_sample: boolean;
  created_at: string;
  updated_at: string;
};

export type CreateDietSessionInput = {
  name: string;
  slug: string | null;
  shugiin_url: string | null;
  session_type: DietSession["session_type"];
  source_url: string | null;
  is_sample: boolean;
  start_date: string;
  end_date: string;
};

export type UpdateDietSessionInput = {
  id: string;
  name: string;
  slug: string | null;
  shugiin_url: string | null;
  session_type: DietSession["session_type"];
  source_url: string | null;
  is_sample: boolean;
  start_date: string;
  end_date: string;
};

export type DeleteDietSessionInput = {
  id: string;
};
