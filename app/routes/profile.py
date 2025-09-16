from datetime import datetime
from flask import Blueprint, request, jsonify, flash, redirect, url_for, render_template, current_app
from flask_login import login_required, current_user
from app.services.cloudinary_service import upload_image, delete_image
from app.models.models import User, UserProfile
from app.extensions import db

profile_bp = Blueprint('profile', __name__, url_prefix='/user')


# -------------------- PROFILE --------------------
@profile_bp.route('/profile', methods=['GET'])
@login_required
def user_profile():
    profile = UserProfile.query.filter_by(user_id=current_user.id).first_or_404()
    return render_template('profile/profile_view.html', profile=profile)


@profile_bp.route('/profile/edit', methods=['GET', 'POST'])
@login_required
def edit_profile():
    profile = UserProfile.query.filter_by(user_id=current_user.id).first()

    # Tạo profile nếu chưa tồn tại
    if not profile:
        profile = UserProfile(
            user_id=current_user.id,
            full_name=current_user.username,
            gender=None,
            dob=None,
            address=None,
            avatar=None,
            identity_card=None,
            insurance_number=None
        )
        db.session.add(profile)
        db.session.commit()

    if request.method == 'POST':
        try:
            # Cập nhật thông tin từ form
            profile.full_name = request.form.get('full_name', profile.full_name)
            profile.gender = request.form.get('gender', profile.gender)

            # Xử lý ngày sinh
            dob_str = request.form.get('dob')
            profile.dob = datetime.strptime(dob_str, '%Y-%m-%d').date() if dob_str else None

            profile.address = request.form.get('address', profile.address)
            profile.identity_card = request.form.get('identity_card', profile.identity_card)
            profile.insurance_number = request.form.get('insurance_number', profile.insurance_number)

            # Xử lý avatar upload
            if 'avatar' in request.files:
                avatar_file = request.files['avatar']
                if avatar_file.filename != '':
                    # Xóa avatar cũ nếu tồn tại
                    if profile.avatar:
                        delete_image(profile.avatar)

                    # Upload avatar mới
                    avatar_url = upload_image(
                        avatar_file,
                        folder_name="avatars",
                        public_id=f"user_{current_user.id}"
                    )
                    if avatar_url:
                        profile.avatar = avatar_url

            db.session.commit()
            flash('Cập nhật hồ sơ thành công!', 'success')
            return redirect(url_for('profile.user_profile'))

        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Lỗi cập nhật hồ sơ: {str(e)}", exc_info=True)
            flash('Có lỗi xảy ra khi cập nhật hồ sơ', 'danger')

    return render_template('profile/profile_edit.html', profile=profile, user=current_user)


@profile_bp.route('/profile/delete_avatar', methods=['POST'])
@login_required
def delete_avatar():
    try:
        profile = UserProfile.query.filter_by(user_id=current_user.id).first_or_404()

        if profile.avatar:
            delete_image(profile.avatar)
            profile.avatar = None
            db.session.commit()
            return jsonify({'success': True, 'message': 'Đã xóa ảnh đại diện'})

        return jsonify({'success': False, 'message': 'Không tìm thấy ảnh'}), 404

    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Lỗi xóa avatar: {str(e)}", exc_info=True)
        return jsonify({'success': False, 'message': str(e)}), 500


# -------------------- API PROFILE --------------------
@profile_bp.route('/api/profile', methods=['GET'])
@login_required
def get_profile_api():
    profile = UserProfile.query.filter_by(user_id=current_user.id).first_or_404()

    return jsonify({
        'user_id': current_user.id,
        'username': current_user.username,
        'email': current_user.email,
        'phone': current_user.phone,
        'profile': profile.to_dict()  # Thêm method to_dict() trong model
    })


@profile_bp.route('/api/profile', methods=['PUT'])
@login_required
def update_profile_api():
    profile = UserProfile.query.filter_by(user_id=current_user.id).first_or_404()
    data = request.get_json()

    try:
        # Cập nhật thông tin cơ bản
        profile.full_name = data.get('full_name', profile.full_name)
        profile.gender = data.get('gender', profile.gender)

        # Xử lý ngày sinh
        dob_str = data.get('dob')
        profile.dob = datetime.strptime(dob_str, '%Y-%m-%d').date() if dob_str else None

        profile.address = data.get('address', profile.address)
        profile.identity_card = data.get('identity_card', profile.identity_card)
        profile.insurance_number = data.get('insurance_number', profile.insurance_number)

        db.session.commit()
        return jsonify({
            'success': True,
            'message': 'Cập nhật hồ sơ thành công',
            'profile': profile.to_dict()
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'Lỗi khi cập nhật: {str(e)}'
        }), 500