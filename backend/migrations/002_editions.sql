CREATE TABLE editions (
    id TEXT PRIMARY KEY NOT NULL DEFAULT (lower(hex(randomblob(16)))),
    edition_date TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'published'))
);
CREATE UNIQUE INDEX single_draft ON editions(status) WHERE status = 'draft';
CREATE TABLE photos (
    id TEXT PRIMARY KEY NOT NULL DEFAULT (lower(hex(randomblob(16)))),
    edition_id TEXT NOT NULL REFERENCES editions(id) ON DELETE CASCADE,
    category TEXT NOT NULL REFERENCES categories(key),
    slot INTEGER NOT NULL CHECK (typeof(slot) = 'integer' AND slot >= 1 AND
        slot <= CASE category WHEN 'friends' THEN 10 ELSE 5 END),
    media_key TEXT NOT NULL UNIQUE CHECK (length(media_key) = 32 AND media_key NOT GLOB '*[^0-9a-f]*'),
    display_sha256 BLOB NOT NULL CHECK (length(display_sha256) = 32),
    thumb_sha256 BLOB NOT NULL CHECK (length(thumb_sha256) = 32),
    comments_enabled INTEGER NOT NULL DEFAULT 1 CHECK (comments_enabled IN (0,1)),
    UNIQUE (edition_id, category, slot)
);
