import sqlite3
try:
    conn = sqlite3.connect('instance/project.db') # Flask-SQLAlchemy default path relative to instance folder, actually wait let me check the config.py
    # or just run it via SQLAlchemy
except Exception as e:
    print(e)