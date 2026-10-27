-- EcoDialogue: initial schema for Supabase (Postgres).
-- Run in the Supabase SQL editor, or with the Supabase CLI: supabase db push.
-- NOT YET RUN: there is no Supabase project yet. database/README.md lists the checks to do after the first run.
--
-- Privacy rules built in: no names, emails or contact details are stored anywhere; answers are kept as
-- JSON; deleting a session deletes everything that belongs to it (ON DELETE CASCADE) so deletion on
-- request is one statement; row-level security is ON for every table and no policy lets the public
-- (anon or authenticated) read user data. The backend uses the service role key, which bypasses RLS and
-- must never be sent to the browser.

create extension if not exists pgcrypto;

-- A conversation. No personal identifiers.
create table if not exists sessions (
    id          uuid primary key default gen_random_uuid(),
    created_at  timestamptz not null default now(),
    region      text not null default 'uk' check (region in ('uk', 'us')),
    study_arm   text check (study_arm in ('constrained_llm', 'unconstrained_llm', 'form')),  -- for Study B / the pilot
    consented   boolean not null default false                                                -- pilot participants only
);

create table if not exists messages (
    id            bigint generated always as identity primary key,
    session_id    uuid not null references sessions(id) on delete cascade,
    role          text not null check (role in ('user', 'assistant', 'system')),
    content       text not null,
    llm_model     text,            -- model version reported by the API for this reply (logged on every LLM call)
    llm_ms        integer,
    created_at    timestamptz not null default now()
);
create index if not exists messages_session_idx on messages(session_id, created_at);

-- The confirmed answers (the schema in backend/app/schema.py), as JSON.
create table if not exists profiles (
    id            uuid primary key default gen_random_uuid(),
    session_id    uuid not null references sessions(id) on delete cascade,
    answers       jsonb not null,
    confirmed_at  timestamptz not null default now()
);
create index if not exists profiles_session_idx on profiles(session_id);

-- One analysis: the full verified result object plus the stage timings and model versions.
create table if not exists predictions (
    id                 uuid primary key default gen_random_uuid(),
    session_id         uuid not null references sessions(id) on delete cascade,
    profile_id         uuid not null references profiles(id) on delete cascade,
    region             text not null,
    kg_co2e_month      numeric(10, 2) not null,
    result             jsonb not null,   -- footprint, drivers, scenarios, assumptions, display numbers
    timings_ms         jsonb not null,
    model_versions     jsonb not null,   -- model names, factor set, UK calibration factors
    created_at         timestamptz not null default now()
);

create table if not exists scenarios (
    id                   bigint generated always as identity primary key,
    prediction_id        uuid not null references predictions(id) on delete cascade,
    scenario_id          text not null,
    method               text not null check (method in ('calculator', 'model rerun', 'assumption')),
    saving_kg_co2e_month numeric(10, 2) not null,
    ranked               boolean not null,
    details              jsonb
);
create index if not exists scenarios_prediction_idx on scenarios(prediction_id);

-- Every advice text and how it was produced: the data for Study C (first-reply failure rate, retries, fallbacks).
create table if not exists advice (
    id               bigint generated always as identity primary key,
    prediction_id    uuid not null references predictions(id) on delete cascade,
    text             text not null,
    source           text not null check (source in ('llm', 'template')),
    first_pass_ok    boolean,          -- null when no LLM was used
    llm_calls        integer not null default 0,
    attempts         jsonb not null,   -- per attempt: ok, unmatched numbers, number words, latencies
    created_at       timestamptz not null default now()
);

-- Reference data: loaded from backend/app/data/emission_factors.csv. Public, read-only.
create table if not exists emission_factors (
    key          text primary key,
    category     text not null,
    description  text not null,
    unit         text not null,
    value        numeric not null check (value >= 0),
    source       text not null,
    desnz_id     text
);

-- Evaluation results (Studies A, B, C, benchmarks). Not user data.
create table if not exists eval_runs (
    id          bigint generated always as identity primary key,
    study       text not null,          -- 'A', 'B', 'C', 'benchmark', 'uk_validation'
    name        text not null,
    metrics     jsonb not null,
    git_commit  text,
    created_at  timestamptz not null default now()
);

-- The vehicles table (dataset D2) is added in 0002 once D2 has been obtained and audited.

-- ---------------------------------------------------------------- row-level security
alter table sessions         enable row level security;
alter table messages         enable row level security;
alter table profiles         enable row level security;
alter table predictions      enable row level security;
alter table scenarios        enable row level security;
alter table advice           enable row level security;
alter table eval_runs        enable row level security;
alter table emission_factors enable row level security;

-- No policies on the user-data tables: with RLS on and no policy, anon and authenticated users get nothing.
-- Only the backend (service role, bypasses RLS) can read or write them.

-- Reference factors are public and read-only.
drop policy if exists emission_factors_public_read on emission_factors;
create policy emission_factors_public_read on emission_factors for select to anon, authenticated using (true);
