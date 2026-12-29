"""Optional examples for an empty installation. Independent of brand settings."""
from .db import now


def seed(conn):
    titles = [
        ("IELTS Writing Mastery", "design"),
        ("The Art of Vocabulary", "done"),
        ("IELTS Speaking Practice", "draft"),
        ("Grammar Essentials", "design"),
        ("Reading Explorer", "done"),
        ("Listening Strategies", "draft"),
    ]
    for index, (title, status) in reversed(list(enumerate(titles, 1))):
        stamp = now()
        conn.execute(
            "INSERT INTO projects(title,author,description,status,sample,created,updated) "
            "VALUES(?,?,?,?,?,?,?)",
            (title, "", "Dự án minh họa. Bạn có thể thử chỉnh sửa bìa này.", status, index, stamp, stamp),
        )
