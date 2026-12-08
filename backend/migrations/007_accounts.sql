CREATE TABLE accounts (
    account_id uuid PRIMARY KEY,
    username text NOT NULL UNIQUE CHECK (username ~ '^[a-z0-9][a-z0-9._-]{2,39}$'),
    password_hash text NOT NULL,
    role text NOT NULL CHECK (role IN ('student','teacher')),
    display_name text NOT NULL CHECK (length(display_name) BETWEEN 1 AND 100),
    student_id text UNIQUE REFERENCES profiles,
    must_change_password boolean NOT NULL DEFAULT true,
    disabled boolean NOT NULL DEFAULT false,
    failed_logins integer NOT NULL DEFAULT 0 CHECK (failed_logins >= 0),
    locked_until timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK ((role = 'student') = (student_id IS NOT NULL))
);

CREATE TABLE teacher_students (
    teacher_id uuid NOT NULL REFERENCES accounts,
    student_account_id uuid NOT NULL UNIQUE REFERENCES accounts,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (teacher_id, student_account_id)
);

CREATE TABLE auth_tokens (
    token_hash text PRIMARY KEY,
    account_id uuid NOT NULL REFERENCES accounts,
    expires_at timestamptz NOT NULL
);

CREATE INDEX auth_tokens_account_idx ON auth_tokens(account_id);
