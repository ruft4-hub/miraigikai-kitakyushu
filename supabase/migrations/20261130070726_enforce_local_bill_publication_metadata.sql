-- Validate metadata for real bills before public display.
ALTER TABLE public.bills
  ADD CONSTRAINT chk_local_bill_publication_metadata
  CHECK (
    is_sample
    OR publish_status = 'draft'
    OR (
      bill_number IS NOT NULL
      AND bill_number ~ '[^[:space:]]'
      AND proposer IS NOT NULL
      AND proposer ~ '[^[:space:]]'
      AND source_url IS NOT NULL
      AND source_url ~* '^https?://[^[:space:]/?#]+'
      AND diet_session_id IS NOT NULL
    )
  );

-- Enforce the local council model for real public bills.
ALTER TABLE public.bills
  ADD CONSTRAINT chk_local_bill_council_structure
  CHECK (
    is_sample
    OR publish_status = 'draft'
    OR (
      originating_house IS NULL
      AND status IN (
        'preparing',
        'introduced',
        'deliberating',
        'decided'
      )
      AND (
        proposal_type IS NULL
        OR proposal_type IN ('mayor', 'member', 'committee')
      )
    )
  );

-- Require documented decision information for decided bills.
ALTER TABLE public.bills
  ADD CONSTRAINT chk_local_bill_decision_metadata
  CHECK (
    is_sample
    OR publish_status = 'draft'
    OR status <> 'decided'
    OR (
      decision_date IS NOT NULL
      AND decision_result IS NOT NULL
      AND decision_result ~ '[^[:space:]]'
      AND result_source_url IS NOT NULL
      AND result_source_url ~* '^https?://[^[:space:]/?#]+'
    )
  );

-- Ensure real public bills reference real council sessions.
ALTER TABLE public.diet_sessions
  ADD CONSTRAINT uq_diet_sessions_id_is_sample
  UNIQUE (id, is_sample);

ALTER TABLE public.bills
  ADD COLUMN required_session_is_sample boolean
  GENERATED ALWAYS AS (
    CASE
      WHEN NOT is_sample AND publish_status <> 'draft'
      THEN false
      ELSE NULL
    END
  ) STORED;

ALTER TABLE public.bills
  ADD CONSTRAINT fk_local_bill_publication_session
  FOREIGN KEY (diet_session_id, required_session_is_sample)
  REFERENCES public.diet_sessions (id, is_sample);
