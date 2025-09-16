from flask import Flask
from app.routes.auth import auth_bp
from app.routes.profile import profile_bp
from app.routes.appointments import appointments_bp
from app.routes.admin import admin_bp
from app.routes.medical import medical_bp
from app.routes.blog import blog_bp
from app.routes.index import index_bp
from app.routes.doctor import doctor_bp
from app.routes.staff import staff_bp
from app.routes.test import test_bp


def register_routes(app: Flask):
    app.register_blueprint(auth_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(appointments_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(medical_bp)
    app.register_blueprint(staff_bp)
    app.register_blueprint(doctor_bp)
    app.register_blueprint(index_bp)
    app.register_blueprint(test_bp)