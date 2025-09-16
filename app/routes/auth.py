import os
from datetime import datetime
from urllib.parse import urlparse, urljoin

from flask import Blueprint, request, jsonify, session, flash, redirect, url_for, render_template, current_app
from flask_login import login_required, current_user, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash
from app.models.models import User, UserProfile, PatientProfile
from app.extensions import db
import re

auth_bp = Blueprint('auth', __name__)



# -------------------- LOGIN --------------------
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':
        # Xử lý đăng nhập
        user = User.query.filter_by(username=request.form['username']).first()
        if user and check_password_hash(user.password, request.form['password']):
            login_user(user)

        else:
            flash('Tài khoản hoặc mật khẩu không chính xác.', 'error')
            return redirect(url_for('auth.login'))

        if user.role=='doctor':
            return redirect(url_for('doctor.dashboard'))

        if user.role=='staff':
            return redirect(url_for('staff.dashboard'))

        if user.role=='admin':
            return redirect(url_for('admin.dashboard'))

        return redirect('/')

    return render_template('layout/login.html')



# -------------------- REGISTER --------------------
@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        phone = request.form.get('phone')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        # Validate required fields
        if not all([username, email, phone, password, confirm_password]):
            flash('Vui lòng điền đầy đủ thông tin.', 'error')
            return redirect(url_for('auth.register'))

        # Validate email format
        if not re.match(r'^[^\s@]+@[^\s@]+\.[^\s@]+$', email):
            flash('Email không đúng định dạng.', 'error')
            return redirect(url_for('auth.register'))

        # Validate phone format (10 digits)
        if not re.match(r'^\d{10}$', phone):
            flash('Số điện thoại phải có đúng 10 số.', 'error')
            return redirect(url_for('auth.register'))

        # Validate password match
        if password != confirm_password:
            flash('Mật khẩu không khớp.', 'error')
            return redirect(url_for('auth.register'))

        # Check for existing username/email/phone
        existing_user = User.query.filter(
            (User.username == username) |
            (User.email == email) |
            (User.phone == phone)
        ).first()

        if existing_user:
            flash('Tên đăng nhập, email hoặc số điện thoại đã tồn tại.', 'error')
            return redirect(url_for('auth.register'))

        # Create new user with profile
        hashed_password = generate_password_hash(password)
        new_user = User(
            username=username,
            email=email,
            phone=phone,
            password=hashed_password,
            role='patient'
        )
        db.session.add(new_user)
        db.session.flush()  # Get the new user ID

        # Create user profile
        new_profile = UserProfile(
            user_id=new_user.id,
            full_name=username,
        )
        db.session.add(new_profile)
        db.session.commit()

        flash('Đăng ký thành công! Vui lòng đăng nhập.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('layout/register.html')


# -------------------- LOGOUT --------------------
@auth_bp.route('/logout')
@login_required  # Decorator từ Flask-Login
def logout():
    logout_user()  # Sử dụng hàm từ Flask-Login
    flash('Đã đăng xuất', 'success')
    return redirect(url_for('index.home'))

# -------------------- CHANGE PASSWORD --------------------
@auth_bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')

        if not all([current_password, new_password, confirm_password]):
            flash('Vui lòng điền đầy đủ thông tin', 'error')
            return redirect(url_for('auth.change_password'))

        if not check_password_hash(current_user.password, current_password):
            flash('Mật khẩu hiện tại không đúng', 'error')
            return redirect(url_for('auth.change_password'))

        if new_password != confirm_password:
            flash('Mật khẩu mới không khớp', 'error')
            return redirect(url_for('auth.change_password'))

        current_user.password = generate_password_hash(new_password)
        db.session.commit()
        flash('Đổi mật khẩu thành công', 'success')
        return redirect(url_for('profile.user_profile'))

    return render_template('profile/change_password.html')
