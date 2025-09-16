from datetime import datetime
from flask import Flask
from flask_login import current_user
from flask_wtf import CSRFProtect

from app.models import Notification
from app.routes import register_routes

from config import Config
from app.extensions import db, migrate, login_manager
import os
from dotenv import load_dotenv


def create_app(config_class=Config):
    app = Flask(__name__)

    # Load config
    app.config.from_object(config_class)
    load_dotenv()

    # Khởi tạo extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)  # Quan trọng!
    Config.init_cloudinary()
    # Đăng ký blueprints
    register_routes(app)

    csrf = CSRFProtect(app)



    with app.app_context():
        # Thêm vào file chính (app.py hoặc __init__.py)
        @app.template_filter('format_date')
        def format_date_filter(date_str, format='%d/%m/%Y'):
            date = datetime.strptime(date_str, '%Y-%m-%d')
            return date.strftime(format)

        @app.template_filter('format_time')
        def format_time_filter(time_str, format='%H:%M'):
            time = datetime.strptime(time_str, '%H:%M:%S')  # Giả sử time_str có dạng HH:MM:SS
            return time.strftime(format)

        @app.context_processor
        def inject_user():
            return dict(current_user=current_user)

        @app.context_processor
        def inject_now():
            return {'now': datetime.now()}

        @app.context_processor
        def inject_unread_notifications():
            if current_user.is_authenticated:
                unread_count = Notification.query.filter(
                    Notification.user_id == current_user.id,
                    Notification.is_read == False
                ).count()
                return {'unread_notifications': unread_count}
            return {'unread_notifications': 0}

    return app