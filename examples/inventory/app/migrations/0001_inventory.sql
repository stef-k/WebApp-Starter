CREATE TABLE equipment (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tag TEXT NOT NULL CHECK(length(trim(tag)) BETWEEN 1 AND 64),
    tag_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 160),
    location TEXT NOT NULL DEFAULT '' CHECK(length(location) <= 160),
    status TEXT NOT NULL CHECK(status IN ('available', 'in_use', 'retired')),
    revision INTEGER NOT NULL DEFAULT 1 CHECK(revision > 0)
);

