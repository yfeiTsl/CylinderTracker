import sqlite3

DB_PATH = 'instance/cylinder_tracker.db'
KEEP_DATE = '2026-05-17'

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()
cur.execute("SELECT COUNT(*) FROM change_point WHERE substr(event_time,1,10) <> ?", (KEEP_DATE,))
before = cur.fetchone()[0]
cur.execute("DELETE FROM change_point WHERE substr(event_time,1,10) <> ?", (KEEP_DATE,))
deleted = cur.rowcount
conn.commit()
cur.execute("SELECT COUNT(*) FROM change_point WHERE substr(event_time,1,10) <> ?", (KEEP_DATE,))
after = cur.fetchone()[0]
cur.execute("SELECT COUNT(*) FROM change_point")
total = cur.fetchone()[0]
conn.close()
print('before_non0517:', before)
print('deleted:', deleted)
print('after_non0517:', after)
print('total_after:', total)
