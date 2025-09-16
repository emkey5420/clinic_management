from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager





db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()

# Cấu hình bảo mật cho LoginManager
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Vui lòng đăng nhập để truy cập trang này'
login_manager.login_message_category = 'warning'

# Thêm user_loader vào đây
@login_manager.user_loader
def load_user(user_id):
    from app.models.models import User  # Import trong hàm để tránh circular import
    return User.query.get(int(user_id))