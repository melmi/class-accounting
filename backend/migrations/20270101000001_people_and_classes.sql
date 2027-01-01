-- migrate:up
set local lock_timeout = '2s';
set local statement_timeout = '30s';

create table person (
    id uuid primary key,
    name text not null check (name = btrim(name) and name <> ''),
    -- Sign-in works only for an email the accountant has registered.
    email text check (email = lower(btrim(email)) and email <> ''),
    -- Google's permanent id for the account, stored at the first sign-in.
    google_subject text,
    created_at timestamptz not null default now(),
    constraint person_email_unique unique (email),
    constraint person_google_subject_unique unique (google_subject),
    constraint person_google_subject_needs_email check (google_subject is null or email is not null)
);

create table person_role (
    person_id uuid not null references person (id) on delete cascade,
    role text not null check (role in ('accountant', 'teacher', 'student')),
    primary key (person_id, role)
);

create table user_session (
    -- Only a hash is stored, so a leaked table cannot be used to sign in.
    token_hash bytea primary key,
    person_id uuid not null references person (id) on delete cascade,
    expires_at timestamptz not null,
    created_at timestamptz not null default now()
);

create index user_session_person_id on user_session (person_id);

create table course (
    id uuid primary key,
    name text not null check (name = btrim(name) and name <> ''),
    first_session_on date not null,
    first_session_number integer not null check (first_session_number >= 1),
    -- Null means the class is open-ended.
    planned_sessions integer check (planned_sessions >= 1),
    created_at timestamptz not null default now()
);

create unique index course_name_unique on course (lower(name));

-- migrate:down
drop table course;
drop table user_session;
drop table person_role;
drop table person;
