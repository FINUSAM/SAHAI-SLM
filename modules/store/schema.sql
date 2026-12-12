-- Sahai capture engine: the one SQLite file. Schema version 1 (M0).
-- Changing this file after M0 needs the owner's approval (see CLAUDE.md).
--
-- Dates the user means (due, remind_at, ...) are local ISO text, exactly as in the contract:
-- "2026-12-14" or "2026-12-14T09:00". Bookkeeping times (created_at, ...) are UTC ISO text.
-- Lists (aliases) and whole objects (hints, proposals) are stored as JSON text.

create table meta (
    key   text primary key,   -- schema_version, tz, next_id:<prefix>
    value text not null
);

create table people (
    id        text primary key,
    name      text not null,
    aliases   text not null default '[]',
    domain_id text references nodes (id) deferrable initially deferred  -- people load before nodes
);

create table contexts (
    name    text primary key,             -- short lowercase name, for example "calls"
    aliases text not null default '[]'    -- trigger words and phrases
);

create table nodes (
    id           text primary key,
    type         text not null check (type in ('domain', 'project', 'stream', 'task', 'subtask', 'inbox')),
    parent_id    text references nodes (id),
    title        text not null,
    status       text not null default 'open' check (status in ('open', 'done', 'dropped')),
    path         text not null,           -- "Domain > Project > Task", ends with this node's title
    created_at   text not null,
    updated_at   text not null,
    aliases      text not null default '[]',
    outcome      text,
    notes        text,
    gtd_bucket   text check (gtd_bucket in ('next_action', 'project', 'waiting_for', 'calendar',
                                            'someday_maybe', 'reference', 'inbox')),
    context      text references contexts (name),
    due          text,
    remind_at    text,
    starts_at    text,
    follow_up_at text,
    defer_until  text,
    waiting_on   text references people (id),
    blocked_by   text references nodes (id),
    repeat       text,                    -- iCalendar RRULE text
    repeat_from  text check (repeat_from in ('due', 'completion')),
    completed_at text
);

create index nodes_parent on nodes (parent_id);
create index nodes_status on nodes (status);

-- One row each time a repeating task is done.
create table completions (
    id           integer primary key,
    node_id      text not null references nodes (id),
    completed_at text not null
);

-- One row per capture: what came in, what the model said, what the user kept. Never leaves the device.
create table capture_log (
    id            text primary key,
    raw_text      text not null,
    now           text not null,          -- when the user spoke, ISO 8601 with offset
    tz            text not null,
    rules_hints   text not null,
    candidates    text not null,
    examples_used text not null default '[]',
    model_output  text,
    answers       text,
    final_output  text,
    embedding     blob,                   -- float32 values, same model as node_vec
    model_version text,
    created_at    text not null
);

-- One row per change to an existing node, with its state before and after, so it can be undone.
create table edit_log (
    id         integer primary key,
    capture_id text references capture_log (id),   -- null for a manual edit
    node_id    text not null,                      -- no foreign key: the node may be deleted later
    action     text not null,                      -- create, update, drop, delete, complete, ...
    source     text not null check (source in ('manual', 'capture')),
    before     text,                               -- the node as JSON; null when it was created
    after      text,                               -- the node as JSON; null when it was deleted
    created_at text not null,
    undone_at  text
);

create index edit_log_node on edit_log (node_id);

-- Keyword search. Kept in step with nodes on every write.
create virtual table node_fts using fts5 (
    node_id unindexed, title, aliases, path, notes,
    tokenize = 'unicode61'
);

-- Vector search (sqlite-vec). Empty until M1 adds the embedding model.
create virtual table node_vec using vec0 (
    node_id text primary key,
    embedding float[384] distance_metric=cosine,
    +embedding_model_version text
);
