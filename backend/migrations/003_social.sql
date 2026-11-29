CREATE TABLE photo_tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    photo_id TEXT NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    UNIQUE (photo_id, email)
);
CREATE TABLE comments (
    id INTEGER PRIMARY KEY,
    photo_id TEXT NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES users(id),
    name TEXT NOT NULL,
    message TEXT NOT NULL CHECK (length(message) BETWEEN 1 AND 1000),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX comments_by_photo ON comments(photo_id, id);
CREATE TABLE friend_uploads (
    id INTEGER PRIMARY KEY,
    photo_id TEXT NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    friend_id INTEGER NOT NULL REFERENCES users(id),
    name TEXT NOT NULL,
    media_key TEXT NOT NULL UNIQUE CHECK (length(media_key) = 32 AND media_key NOT GLOB '*[^0-9a-f]*'),
    UNIQUE (photo_id, friend_id)
);
CREATE VIEW photo_media AS
    SELECT id AS photo_id, media_key FROM photos
    UNION ALL SELECT photo_id, media_key FROM friend_uploads;
