from app import app, db
from sqlalchemy import text

with app.app_context():
    try:
        db.session.execute(text("ALTER TABLE cylinder ADD COLUMN team VARCHAR(50) DEFAULT '通用'"))
        db.session.commit()
        print("Column added successfully!")
    except Exception as e:
        print("Error adding column:", e)
