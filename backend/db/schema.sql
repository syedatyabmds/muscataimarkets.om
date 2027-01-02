-- The forms schema in postgresdb. Run as the database administrator, not as forms_api.

CREATE SCHEMA forms;

CREATE TABLE forms.business_enquiry (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at         timestamptz NOT NULL DEFAULT now(),
    full_name          text NOT NULL,
    organization_name  text NOT NULL,
    job_title          text,
    work_email         text NOT NULL,
    contact_number     text,
    enquiry_type       text NOT NULL,
    message            text NOT NULL,
    consent            boolean NOT NULL CHECK (consent),
    submission_key     text NOT NULL UNIQUE
);

CREATE TABLE forms.project_consultation (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at         timestamptz NOT NULL DEFAULT now(),
    full_name          text NOT NULL,
    organization_name  text NOT NULL,
    job_title          text NOT NULL,
    work_email         text NOT NULL,
    contact_number     text,
    industry           text NOT NULL,
    services           text[] NOT NULL,
    requirements       text NOT NULL,
    project_stage      text,
    expected_timeline  text,
    estimated_budget   text,
    consent            boolean NOT NULL CHECK (consent),
    submission_key     text NOT NULL UNIQUE
);

CREATE TABLE forms.ai_solutions_enquiry (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at         timestamptz NOT NULL DEFAULT now(),
    full_name          text NOT NULL,
    organization_name  text NOT NULL,
    job_title          text,
    work_email         text NOT NULL,
    contact_number     text,
    ai_solutions       text[] NOT NULL,
    business_challenge text NOT NULL,
    ai_adoption        text,
    existing_systems   text,
    expected_timeline  text,
    consent            boolean NOT NULL CHECK (consent),
    submission_key     text NOT NULL UNIQUE
);

-- The API can add entries, but cannot read, change or delete them.
GRANT USAGE ON SCHEMA forms TO forms_api;
GRANT INSERT ON forms.business_enquiry, forms.project_consultation, forms.ai_solutions_enquiry TO forms_api;
