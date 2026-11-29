"""Per-photo capabilities shared by gallery reads and direct mutations."""
from fastapi import HTTPException

MEMBERSHIP = """
    EXISTS (SELECT 1 FROM photo_tags t JOIN users u ON u.email=t.email
            WHERE t.photo_id=p.id AND u.id=:user_id) AS tagged,
    EXISTS (SELECT 1 FROM friend_uploads f WHERE f.photo_id=p.id AND f.friend_id=:user_id) AS attached
"""


def permissions(photo, person):
    owner = person["role"] == "owner"
    friends = photo["category"] == "friends"
    everything = photo["category"] == "everything"
    published = photo["status"] == "published"
    tagged_friend = person["role"] == "friend" and photo["tagged"]
    return {
        "canComment": bool(published and (
            (friends and (owner or tagged_friend)) or photo["category"] == "interactions"
            or (everything and photo["comments_enabled"])
        )),
        "canAttach": bool(published and friends and tagged_friend and not photo["attached"]),
        "canManageTags": owner and friends,
        "canToggleComments": owner and everything,
        "canReplaceImage": owner,
    }


def accessible_photo(conn, photo_id, person):
    photo = conn.exec_driver_sql(
        f"""SELECT p.category, p.comments_enabled, e.status, {MEMBERSHIP}
            FROM photos p JOIN editions e ON e.id=p.edition_id
            WHERE p.id=:photo_id AND (e.status='published' OR :role='owner')""",
        {**person, "photo_id": photo_id},
    ).mappings().first()
    if not photo:
        raise HTTPException(404, "Photo not found")
    return photo


def require_action(conn, photo_id, person, action):
    photo = accessible_photo(conn, photo_id, person)
    if permissions(photo, person)[action]:
        return
    if action == "canAttach" and photo["tagged"] and photo["attached"]:
        raise HTTPException(409, "You already attached a photograph")
    raise HTTPException(403, "This action is unavailable on this photograph")


def add_social_details(conn, records, person):
    # Public fields are projected explicitly. Only the owner needs tag IDs and emails.
    visibility = """ JOIN photos p ON p.id=s.photo_id JOIN editions e ON e.id=p.edition_id
                     WHERE e.status='published' OR :role='owner' ORDER BY s.id"""
    private_fields = ", s.id, s.email" if person["role"] == "owner" else ""
    tags = conn.exec_driver_sql("SELECT s.photo_id, s.name" + private_fields + " FROM photo_tags s" + visibility, person)
    for tag in tags.mappings():
        item = dict(tag)
        records[item.pop("photo_id")]["tags"].append(item)
    comments = conn.exec_driver_sql(
        "SELECT s.photo_id, s.id, s.name, s.message AS text, s.created_at AS at FROM comments s" + visibility, person,
    )
    for comment in comments.mappings():
        item = dict(comment)
        records[item.pop("photo_id")]["comments"].append(item)
    uploads = conn.exec_driver_sql("SELECT s.photo_id, s.name, s.media_key FROM friend_uploads s" + visibility, person)
    for photo_id, name, key in uploads:
        records[photo_id]["friendUploads"].append({
            "name": name, "src": f"/media/{key}/display", "thumb": f"/media/{key}/thumb",
        })
