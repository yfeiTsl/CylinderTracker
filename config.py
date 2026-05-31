import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'default-cylinder-secret-key-2026')
    SQLALCHEMY_DATABASE_URI = os.environ.get('SQLALCHEMY_DATABASE_URI', 'sqlite:///cylinder_tracker.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    APP_HOST = os.environ.get('APP_HOST', '0.0.0.0')
    APP_PORT = int(os.environ.get('APP_PORT', 5001))
    APP_DEBUG = os.environ.get('APP_DEBUG', 'False').lower() in ('true', '1', 't')
    
    # Email configuration
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.office365.com')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USE_SSL = os.environ.get('MAIL_USE_SSL', 'False').lower() in ('true', '1', 't')
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'True').lower() in ('true', '1', 't')
    
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME', 'your-name@tesla.com')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD', 'your-app-password')
    
    ALERT_RECEIVER = os.environ.get('ALERT_RECEIVER', 'receiver@example.com')
    APP_BASE_URL = os.environ.get('APP_BASE_URL', 'http://127.0.0.1:5000')
    LEGACY_CHANGE_POINT_SYNC_ON_START = os.environ.get('LEGACY_CHANGE_POINT_SYNC_ON_START', 'False').lower() in ('true', '1', 't')

    RUN_SCHEDULER = os.environ.get('RUN_SCHEDULER', 'True').lower() in ('true', '1', 't')
    SCHEDULER_CRON_MINUTE = os.environ.get('SCHEDULER_CRON_MINUTE', '*')
    SCHEDULER_TIMEZONE = os.environ.get('SCHEDULER_TIMEZONE', 'Asia/Shanghai')
