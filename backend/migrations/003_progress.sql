-- Versioned BKT parameters and learner progress shared across sessions.
-- This migration intentionally depends only on objects from 001/002/003_curriculum_kb.
CREATE TABLE bkt_parameter_versions (
    parameter_version text NOT NULL,
    skill_id text NOT NULL,
    prior double precision NOT NULL CHECK (prior BETWEEN 0 AND 1),
    learn double precision NOT NULL CHECK (learn BETWEEN 0 AND 1),
    guess double precision NOT NULL CHECK (guess BETWEEN 0 AND 1),
    slip double precision NOT NULL CHECK (slip BETWEEN 0 AND 1),
    forget double precision NOT NULL DEFAULT 0 CHECK (forget BETWEEN 0 AND 1),
    source_type text NOT NULL CHECK (source_type IN ('bootstrap','assistments_mapped','default_pooled','vn_calibrated')),
    source_description text NOT NULL,
    limitations text NOT NULL DEFAULT '',
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (parameter_version, skill_id),
    CHECK (guess < 1 - slip)
);

CREATE TABLE student_skill_progress (
    student_id text NOT NULL REFERENCES profiles,
    skill_id text NOT NULL,
    mastery double precision CHECK (mastery BETWEEN 0 AND 1),
    independent_observations integer NOT NULL DEFAULT 0 CHECK (independent_observations >= 0),
    recent_independent boolean[] NOT NULL DEFAULT '{}'::boolean[] CHECK (cardinality(recent_independent) <= 5),
    assisted_correct integer NOT NULL DEFAULT 0 CHECK (assisted_correct >= 0),
    parameter_version text,
    last_observation_id uuid REFERENCES observations,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (student_id, skill_id)
);

CREATE TABLE student_hypotheses (
    student_id text NOT NULL REFERENCES profiles,
    hypothesis_id text NOT NULL,
    skill_id text NOT NULL,
    misconception_id text NOT NULL,
    status text NOT NULL CHECK (status IN ('suspected','supported','ruled_out')),
    evidence_ids jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(evidence_ids) = 'array'),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (student_id, skill_id, misconception_id)
);

CREATE INDEX student_hypotheses_owner_idx ON student_hypotheses(student_id, updated_at DESC);
