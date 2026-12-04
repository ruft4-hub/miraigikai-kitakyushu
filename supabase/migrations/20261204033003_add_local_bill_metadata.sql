CREATE TABLE public.local_bill_metadata (
    bill_id uuid PRIMARY KEY
        REFERENCES public.bills(id) ON DELETE CASCADE,

    source_section text NOT NULL,
    source_number integer NOT NULL
        CHECK (source_number > 0),

    source_kind text NOT NULL CHECK (
        source_kind IN (
            'body',
            'html_body',
            'minutes_explanation',
            'minutes_result',
            'table_of_contents',
            'results_only'
        )
    ),

    bill_title text,
    result_title text NOT NULL,

    vote_symbols jsonb NOT NULL CHECK (
        jsonb_typeof(vote_symbols) = 'object'
    ),

    created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.local_bill_metadata
    ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.local_bill_metadata
    FROM PUBLIC, anon, authenticated;
