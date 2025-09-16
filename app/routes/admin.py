from functools import wraps

from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for, current_app
from flask_login import login_required, current_user
from sqlalchemy import func, desc, or_, extract, case
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models.models import User, UserProfile, PatientProfile, Appointment, Invoice, MedicalRecord, Medicine, \
    Prescription, PrescriptionDetail, DoctorSpecialty, Specialty, DoctorSchedule

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Bạn không có quyền truy cập trang quản trị', 'danger')
            return redirect(url_for('index.home'))
        return f(*args, **kwargs)

    return decorated_function


@admin_bp.route('/')
@login_required
@admin_required
def dashboard():
    # Thống kê tổng quan
    today = datetime.now().date()

    total_stats = {
        'patients_today': PatientProfile.query.filter(
            func.date(PatientProfile.created_at) == today
        ).count(),
        'appointments_today': Appointment.query.filter(
            func.date(Appointment.date) == today
        ).count(),
        'revenue_today': db.session.query(func.sum(Invoice.paid_amount)).filter(
            func.date(Invoice.created_at) == today
        ).scalar() or 0,
        'low_stock_medicines': 12  # Giả định có 12 thuốc sắp hết
    }

    # Dữ liệu biểu đồ 7 ngày
    revenue_data = []
    appointment_data = []
    labels = []

    for i in range(6, -1, -1):
        date = datetime.today() - timedelta(days=i)
        date_str = date.strftime('%d/%m')
        labels.append(date_str)

        # Doanh thu
        revenue = db.session.query(func.sum(Invoice.paid_amount)).filter(
            func.date(Invoice.created_at) == date.date()
        ).scalar() or 0
        revenue_data.append(float(revenue))

        # Số cuộc hẹn
        appointments = Appointment.query.filter(
            func.date(Appointment.created_at) == date.date()
        ).count()
        appointment_data.append(appointments)

    # Lịch hẹn hôm nay
    today_appointments = Appointment.query.options(
        db.joinedload(Appointment.patient),
        db.joinedload(Appointment.doctor).joinedload(User.profile)
    ).filter(
        func.date(Appointment.date) == today
    ).order_by(Appointment.start_time).all()

    # Hoạt động gần đây
    recent_activities = get_recent_activities()

    return render_template('admin/dashboard.html',
                           total_stats=total_stats,
                           revenue_data=revenue_data,
                           appointment_data=appointment_data,
                           labels=labels,
                           today_appointments=today_appointments,
                           recent_activities=recent_activities)


def get_recent_activities():
    # Lấy các hoạt động gần đây (bệnh nhân mới, thanh toán, cảnh báo)
    activities = []

    # Bệnh nhân mới (2 giờ gần đây)
    recent_patients = PatientProfile.query.filter(
        PatientProfile.created_at >= datetime.now() - timedelta(hours=2)
    ).order_by(desc(PatientProfile.created_at)).limit(3).all()

    for patient in recent_patients:
        activities.append({
            'type': 'patient',
            'message': f'{patient.full_name} vừa đăng ký',
            'time': patient.created_at,
            'icon': 'user-plus',
            'color': 'blue'
        })

    # Thanh toán gần đây
    recent_payments = Invoice.query.filter(
        Invoice.created_at >= datetime.now() - timedelta(hours=6),
        Invoice.payment_status == 'paid'
    ).order_by(desc(Invoice.created_at)).limit(2).all()

    for invoice in recent_payments:
        activities.append({
            'type': 'payment',
            'message': f'Hóa đơn #{invoice.code} đã thanh toán {invoice.total_amount:,.0f}₫',
            'time': invoice.created_at,
            'icon': 'check-circle',
            'color': 'green'
        })

    # Sắp xếp theo thời gian
    activities.sort(key=lambda x: x['time'], reverse=True)
    return activities[:4]  # Chỉ lấy 4 hoạt động gần nhất


@admin_bp.route('/patients')
@login_required
@admin_required
def patient_management():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')

    query = PatientProfile.query

    if search:
        query = query.filter(
            or_(
                PatientProfile.full_name.ilike(f'%{search}%'),
                PatientProfile.phone.ilike(f'%{search}%'),
                PatientProfile.email.ilike(f'%{search}%')
            )
        )

    patients = query.order_by(desc(PatientProfile.created_at)).paginate(
        page=page, per_page=15, error_out=False
    )

    return render_template('admin/patients.html', patients=patients, search=search)


@admin_bp.route('/appointments')
@login_required
@admin_required
def appointment_management():
    status = request.args.get('status', 'all')
    page = request.args.get('page', 1, type=int)
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')

    query = Appointment.query.options(
        db.joinedload(Appointment.patient),
        db.joinedload(Appointment.doctor).joinedload(User.profile)
    )

    if status != 'all':
        query = query.filter_by(status=status)

    if date_from:
        query = query.filter(Appointment.date >= datetime.strptime(date_from, '%Y-%m-%d'))

    if date_to:
        query = query.filter(Appointment.date <= datetime.strptime(date_to, '%Y-%m-%d'))

    appointments = query.order_by(desc(Appointment.date)).paginate(
        page=page, per_page=15, error_out=False
    )

    return render_template('admin/appointments.html',
                           appointments=appointments,
                           status=status,
                           date_from=date_from,
                           date_to=date_to)


@admin_bp.route('/invoices')
@login_required
@admin_required
def invoice_management():
    status = request.args.get('status', 'all')
    page = request.args.get('page', 1, type=int)

    query = Invoice.query.options(
        db.joinedload(Invoice.record).joinedload(MedicalRecord.patient)
    )

    if status != 'all':
        query = query.filter_by(payment_status=status)

    invoices = query.order_by(desc(Invoice.created_at)).paginate(
        page=page, per_page=7, error_out=False
    )

    # Tổng doanh thu = tổng số tiền đã thanh toán (kể cả partial + paid)
    total_revenue = Invoice.query.with_entities(func.sum(Invoice.paid_amount)).scalar() or 0

    # Số tiền chờ thanh toán = tổng nợ còn lại (pending + partial)
    pending_amount = Invoice.query.with_entities(
        func.sum(Invoice.total_amount - Invoice.paid_amount)
    ).filter(Invoice.payment_status.in_(['pending', 'partial'])).scalar() or 0

    return render_template('admin/invoices.html',
                           invoices=invoices,
                           status=status,
                           total_revenue=total_revenue,
                           pending_amount=pending_amount)



@admin_bp.route('/api/appointments/today')
@login_required
@admin_required
def api_today_appointments():
    today = datetime.now().date()
    appointments = Appointment.query.options(
        db.joinedload(Appointment.patient),
        db.joinedload(Appointment.doctor).joinedload(User.profile)
    ).filter(
        func.date(Appointment.date) == today
    ).order_by(Appointment.start_time).all()

    result = []
    for appt in appointments:
        result.append({
            'patient_name': appt.patient.full_name,
            'patient_initials': ''.join([name[0] for name in appt.patient.full_name.split()[:2]]).upper(),
            'doctor_name': appt.doctor.profile.full_name,
            'time': appt.start_time.strftime('%H:%M'),
            'service': 'Khám tổng quát',  # Có thể thay đổi tùy theo dữ liệu thực tế
            'status': appt.status,
            'phone': appt.patient.phone
        })

    return jsonify(result)


@admin_bp.route('/api/stats/metrics')
@login_required
@admin_required
def api_stats_metrics():
    today = datetime.now().date()

    metrics = {
        'patients_today': PatientProfile.query.filter(
            func.date(PatientProfile.created_at) == today
        ).count(),
        'appointments_today': Appointment.query.filter(
            func.date(Appointment.date) == today
        ).count(),
        'revenue_today': db.session.query(func.sum(Invoice.paid_amount)).filter(
            func.date(Invoice.created_at) == today
        ).scalar() or 0,
        'low_stock_medicines': 12
    }

    return jsonify(metrics)


@admin_bp.route('/medicines')
@login_required
@admin_required
def medicine_management():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    low_stock = request.args.get('low_stock', False, type=bool)

    query = Medicine.query

    if search:
        query = query.filter(
            or_(
                Medicine.name.ilike(f'%{search}%'),
                Medicine.code.ilike(f'%{search}%'),
                Medicine.ingredient.ilike(f'%{search}%')
            )
        )

    if low_stock:
        query = query.filter(Medicine.stock <= Medicine.min_stock)

    medicines = query.order_by(Medicine.name).paginate(
        page=page, per_page=15, error_out=False
    )

    return render_template('admin/medicines.html',
                           medicines=medicines,
                           search=search,
                           low_stock=low_stock)


@admin_bp.route('/medicines/<int:medicine_id>', methods=['GET'])
@login_required
@admin_required
def medicine_detail(medicine_id):
    medicine = Medicine.query.get_or_404(medicine_id)
    return jsonify({
        'id': medicine.id,
        'code': medicine.code,
        'name': medicine.name,
        'ingredient': medicine.ingredient,
        'unit': medicine.unit,
        'price': float(medicine.price),
        'stock': medicine.stock,
        'min_stock': medicine.min_stock,
        'supplier': medicine.supplier,
        'note': medicine.note
    })


@admin_bp.route('/medicines', methods=['POST'])
@login_required
@admin_required
def add_medicine():
    try:
        data = request.get_json()

        medicine = Medicine(
            code=data['code'],
            name=data['name'],
            ingredient=data.get('ingredient', ''),
            unit=data['unit'],
            price=data['price'],
            stock=data.get('stock', 0),
            min_stock=data.get('min_stock', 10),
            supplier=data.get('supplier', ''),
            note=data.get('note', '')
        )

        db.session.add(medicine)
        db.session.commit()

        return jsonify({'success': True, 'message': 'Thêm thuốc thành công'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Lỗi: {str(e)}'}), 400


@admin_bp.route('/medicines/<int:medicine_id>', methods=['PUT'])
@login_required
@admin_required
def update_medicine(medicine_id):
    try:
        medicine = Medicine.query.get_or_404(medicine_id)
        data = request.get_json()

        medicine.code = data['code']
        medicine.name = data['name']
        medicine.ingredient = data.get('ingredient', '')
        medicine.unit = data['unit']
        medicine.price = data['price']
        medicine.stock = data.get('stock', 0)
        medicine.min_stock = data.get('min_stock', 10)
        medicine.supplier = data.get('supplier', '')
        medicine.note = data.get('note', '')

        db.session.commit()

        return jsonify({'success': True, 'message': 'Cập nhật thuốc thành công'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Lỗi: {str(e)}'}), 400


@admin_bp.route('/medicines/<int:medicine_id>', methods=['DELETE'])
@login_required
@admin_required
def delete_medicine(medicine_id):
    try:
        medicine = Medicine.query.get_or_404(medicine_id)

        # Kiểm tra xem thuốc có được sử dụng trong đơn thuốc không
        prescription_count = PrescriptionDetail.query.filter_by(medicine_id=medicine_id).count()
        if prescription_count > 0:
            return jsonify({
                'success': False,
                'message': 'Không thể xóa thuốc đã được sử dụng trong đơn thuốc'
            }), 400

        db.session.delete(medicine)
        db.session.commit()

        return jsonify({'success': True, 'message': 'Xóa thuốc thành công'})

    except Exception as e:
        db.session.rollback()
        # Ghi log lỗi chi tiết
        app.logger.error(f"Lỗi khi xóa thuốc {medicine_id}: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Lỗi server khi xóa thuốc: {str(e)}'
        }), 500


@admin_bp.route('/users')
@login_required
@admin_required
def user_management():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    role = request.args.get('role', '')

    query = User.query

    if search:
        query = query.join(UserProfile).filter(
            or_(
                User.username.ilike(f'%{search}%'),
                User.email.ilike(f'%{search}%'),
                User.phone.ilike(f'%{search}%'),
                UserProfile.full_name.ilike(f'%{search}%')
            )
        )
    else:
        query = query.options(db.joinedload(User.profile))

    if role:
        query = query.filter(User.role == role)

    users = query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=15, error_out=False
    )

    return render_template('admin/user/users.html',
                           users=users,
                           search=search,
                           role=role)


@admin_bp.route('/users/<int:user_id>/toggle-status', methods=['POST'])
@login_required
@admin_required
def toggle_user_status(user_id):
    try:
        user = User.query.get_or_404(user_id)

        # Không cho phép vô hiệu hóa chính mình
        if user.id == current_user.id:
            return jsonify({
                'success': False,
                'message': 'Bạn không thể vô hiệu hóa tài khoản của chính mình'
            }), 400

        user.is_active = not user.is_active
        db.session.commit()

        action = "kích hoạt" if user.is_active else "vô hiệu hóa"
        return jsonify({
            'success': True,
            'message': f'{action} người dùng thành công',
            'is_active': user.is_active
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Lỗi: {str(e)}'}), 400


@admin_bp.route('/users/add', methods=['GET', 'POST'])
@login_required
def add_user():
    if request.method == 'POST':
        try:
            data = request.form

            # 1. Tạo User
            user = User(
                username=data['username'],
                email=data['email'],
                phone=data.get('phone'),
                password=generate_password_hash(data['password']),
                role=data['role'],
                is_active=True
            )

            db.session.add(user)
            db.session.flush()  # để có user.id

            # 2. Tạo UserProfile
            profile = UserProfile(
                user_id=user.id,
                full_name=data['full_name'],
                gender=data.get('gender', 'other'),
                dob=datetime.strptime(data['date_of_birth'], '%Y-%m-%d') if data.get('date_of_birth') else None,
                address=data.get('address', '')
            )
            db.session.add(profile)

            # 3. Nếu là bác sĩ → xử lý chuyên khoa
            if user.role == 'doctor' and data.get('specialization'):
                specialization_name = data['specialization'].strip()
                if specialization_name:
                    specialty = Specialty.query.filter_by(name=specialization_name).first()
                    if not specialty:
                        specialty = Specialty(name=specialization_name)
                        db.session.add(specialty)
                        db.session.flush()

                    doctor_specialty = DoctorSpecialty(
                        doctor_id=user.id,
                        specialty_id=specialty.id
                    )
                    db.session.add(doctor_specialty)

            db.session.commit()
            flash('Người dùng mới đã được thêm thành công.', 'success')
            return redirect(url_for('admin.user_management'))

        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Lỗi khi thêm người dùng: {e}")
            flash('Có lỗi xảy ra khi thêm người dùng.', 'danger')

    return render_template('admin/user/add_user.html')



@admin_bp.route('/doctors')
@login_required
@admin_required
def doctor_management():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')

    query = User.query.join(UserProfile).filter(User.role == 'doctor')

    if search:
        query = query.filter(
            or_(
                UserProfile.full_name.ilike(f'%{search}%'),
                User.username.ilike(f'%{search}%'),
                User.email.ilike(f'%{search}%'),
                Specialty.name.ilike(f'%{search}%')
            )
        )

    doctors = query.options(
        db.joinedload(User.profile),
        db.joinedload(User.doctor_specialties).joinedload(DoctorSpecialty.specialty)
    ).order_by(User.created_at.desc()).paginate(
        page=page, per_page=15, error_out=False
    )

    # Lấy số cuộc hẹn cho mỗi bác sĩ
    doctor_appointment_counts = {}
    for doctor in doctors.items:
        count = Appointment.query.filter_by(doctor_id=doctor.id).count()
        doctor_appointment_counts[doctor.id] = count

    return render_template('admin/doctor/doctors.html',
                           doctors=doctors,
                           search=search,
                           doctor_appointment_counts=doctor_appointment_counts)

@admin_bp.route('/doctors/<int:doctor_id>')
@login_required
@admin_required
def doctor_detail(doctor_id):
    doctor = User.query.options(
        db.joinedload(User.profile),
        db.joinedload(User.doctor_specialties).joinedload(DoctorSpecialty.specialty),
        db.joinedload(User.schedules)
    ).filter(
        User.id == doctor_id,
        User.role == 'doctor'
    ).first_or_404()

    # Thống kê về bác sĩ
    appointment_stats = db.session.query(
        func.count(Appointment.id).label('total_appointments'),
        func.sum(case((Appointment.status == 'completed', 1), else_=0)).label('completed_appointments')
    ).filter(Appointment.doctor_id == doctor_id).first()

    # Lấy lịch làm việc hiện tại
    current_schedule = DoctorSchedule.query.filter(
        DoctorSchedule.doctor_id == doctor_id,
        DoctorSchedule.valid_from <= datetime.now().date(),
        or_(
            DoctorSchedule.valid_to == None,
            DoctorSchedule.valid_to >= datetime.now().date()
        )
    ).order_by(desc(DoctorSchedule.valid_from)).first()

    # Nếu không có lịch, tạo lịch mặc định
    if not current_schedule:
        current_schedule = DoctorSchedule(
            working_hours={
                'mon': '08:00-17:00',
                'tue': '08:00-17:00',
                'wed': '08:00-17:00',
                'thu': '08:00-17:00',
                'fri': '08:00-17:00',
                'sat': '08:00-12:00',
                'sun': None
            }
        )

    return render_template('admin/doctor/doctor_detail.html',
                         doctor=doctor,
                         appointment_stats=appointment_stats,
                         current_schedule=current_schedule)


@admin_bp.route('/doctors/<int:doctor_id>/schedule', methods=['POST'])
@login_required
@admin_required
def update_doctor_schedule(doctor_id):
    try:
        data = request.get_json()
        working_hours = data.get('working_hours', {})

        # Tìm lịch hiện tại hoặc tạo mới
        current_schedule = DoctorSchedule.query.filter(
            DoctorSchedule.doctor_id == doctor_id,
            DoctorSchedule.valid_from <= datetime.now().date(),
            or_(
                DoctorSchedule.valid_to == None,
                DoctorSchedule.valid_to >= datetime.now().date()
            )
        ).first()

        if current_schedule:
            # Cập nhật lịch hiện tại
            current_schedule.working_hours = working_hours
        else:
            # Tạo lịch mới
            new_schedule = DoctorSchedule(
                doctor_id=doctor_id,
                working_hours=working_hours,
                valid_from=datetime.now().date()
            )
            db.session.add(new_schedule)

        db.session.commit()
        return jsonify({'success': True, 'message': 'Cập nhật lịch làm việc thành công'})

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Lỗi: {str(e)}'}), 400


@admin_bp.route('/doctors/<int:doctor_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_doctor(doctor_id):
    doctor = User.query.options(
        db.joinedload(User.profile),
        db.joinedload(User.doctor_specialties).joinedload(DoctorSpecialty.specialty)
    ).filter(
        User.id == doctor_id,
        User.role == 'doctor'
    ).first_or_404()

    if request.method == 'POST':
        try:
            data = request.form

            # Cập nhật thông tin user
            doctor.email = data['email']
            doctor.phone = data['phone']

            # Cập nhật profile
            if doctor.profile:
                doctor.profile.full_name = data['full_name']
                doctor.profile.gender = data['gender']
                doctor.profile.dob = datetime.strptime(data['dob'], '%Y-%m-%d') if data.get('dob') else None
                doctor.profile.address = data.get('address', '')

            # Cập nhật chuyên khoa
            if data.get('specialization'):
                # Xóa chuyên khoa cũ
                DoctorSpecialty.query.filter_by(doctor_id=doctor_id).delete()

                # Thêm chuyên khoa mới
                specialty_names = [s.strip() for s in data['specialization'].split(',') if s.strip()]
                for name in specialty_names:
                    specialty = Specialty.query.filter_by(name=name).first()
                    if not specialty:
                        specialty = Specialty(name=name)
                        db.session.add(specialty)
                        db.session.flush()

                    doctor_specialty = DoctorSpecialty(
                        doctor_id=doctor_id,
                        specialty_id=specialty.id
                    )
                    db.session.add(doctor_specialty)

            db.session.commit()
            flash('Cập nhật thông tin bác sĩ thành công', 'success')
            return redirect(url_for('admin.doctor_detail', doctor_id=doctor_id))

        except Exception as e:
            db.session.rollback()
            flash(f'Lỗi khi cập nhật: {str(e)}', 'danger')

    # Lấy danh sách chuyên khoa hiện tại
    current_specialties = ', '.join([ds.specialty.name for ds in doctor.doctor_specialties])

    return render_template('admin/edit_doctor.html',
                           doctor=doctor,
                           current_specialties=current_specialties)

@admin_bp.route('/reports')
@login_required
@admin_required
def report_management():
    current_year = datetime.now().year
    return render_template('admin/reports.html', current_year=current_year)


@admin_bp.route('/api/reports/revenue')
@login_required
@admin_required
def api_revenue_report():
    period = request.args.get('period', 'month')  # month, quarter, year
    year = request.args.get('year', datetime.now().year, type=int)

    revenue_data = []
    labels = []

    if period == 'month':
        # Báo cáo doanh thu theo tháng
        for month in range(1, 13):
            total_revenue = db.session.query(func.sum(Invoice.paid_amount)).filter(
                extract('year', Invoice.created_at) == year,
                extract('month', Invoice.created_at) == month
            ).scalar() or 0

            revenue_data.append(float(total_revenue))
            labels.append(f'Tháng {month}')

    elif period == 'quarter':
        # Báo cáo doanh thu theo quý
        for quarter in range(1, 5):
            start_month = (quarter - 1) * 3 + 1
            end_month = quarter * 3

            total_revenue = db.session.query(func.sum(Invoice.paid_amount)).filter(
                extract('year', Invoice.created_at) == year,
                extract('month', Invoice.created_at) >= start_month,
                extract('month', Invoice.created_at) <= end_month
            ).scalar() or 0

            revenue_data.append(float(total_revenue))
            labels.append(f'Quý {quarter}')

    else:  # year
        # Báo cáo doanh thu theo năm (5 năm gần nhất)
        current_year = datetime.now().year
        for y in range(current_year - 4, current_year + 1):
            total_revenue = db.session.query(func.sum(Invoice.paid_amount)).filter(
                extract('year', Invoice.created_at) == y
            ).scalar() or 0

            revenue_data.append(float(total_revenue))
            labels.append(str(y))

    return jsonify({
        'revenue': revenue_data,
        'labels': labels,
        'period': period,
        'year': year
    })


@admin_bp.route('/api/reports/appointments')
@login_required
@admin_required
def api_appointment_report():
    period = request.args.get('period', 'month')
    year = request.args.get('year', datetime.now().year, type=int)

    appointment_data = []
    labels = []

    if period == 'month':
        for month in range(1, 13):
            count = Appointment.query.filter(
                extract('year', Appointment.created_at) == year,
                extract('month', Appointment.created_at) == month
            ).count()

            appointment_data.append(count)
            labels.append(f'Tháng {month}')

    elif period == 'quarter':
        for quarter in range(1, 5):
            start_month = (quarter - 1) * 3 + 1
            end_month = quarter * 3

            count = Appointment.query.filter(
                extract('year', Appointment.created_at) == year,
                extract('month', Appointment.created_at) >= start_month,
                extract('month', Appointment.created_at) <= end_month
            ).count()

            appointment_data.append(count)
            labels.append(f'Quý {quarter}')

    return jsonify({
        'appointments': appointment_data,
        'labels': labels,
        'period': period,
        'year': year
    })


@admin_bp.route('/api/reports/top-doctors')
@login_required
@admin_required
def api_top_doctors_report():
    limit = request.args.get('limit', 5, type=int)

    top_doctors = db.session.query(
        User,
        UserProfile.full_name,
        func.count(Appointment.id).label('appointment_count'),
        func.sum(case((Appointment.status == 'completed', 1), else_=0)).label('completed_count')
    ).join(UserProfile) \
        .join(Appointment, User.id == Appointment.doctor_id) \
        .filter(User.role == 'doctor') \
        .group_by(User.id, UserProfile.full_name) \
        .order_by(desc('appointment_count')) \
        .limit(limit) \
        .all()

    result = []
    for doctor, full_name, total, completed in top_doctors:
        specialties = [ds.specialty.name for ds in doctor.doctor_specialties]
        completion_rate = round((completed / total) * 100, 1) if total > 0 else 0

        result.append({
            'doctor_name': full_name,
            'appointment_count': total,
            'completion_rate': completion_rate,
            'specialties': specialties
        })

    return jsonify(result)



@admin_bp.route('/api/reports/medicine-usage')
@login_required
@admin_required
def api_medicine_usage_report():
    limit = request.args.get('limit', 10, type=int)

    # Lấy top thuốc được sử dụng nhiều nhất
    top_medicines = db.session.query(
        Medicine.name,
        func.sum(PrescriptionDetail.quantity).label('total_quantity')
    ).join(PrescriptionDetail) \
        .group_by(Medicine.id, Medicine.name) \
        .order_by(desc('total_quantity')) \
        .limit(limit) \
        .all()

    result = []
    for name, quantity in top_medicines:
        result.append({
            'medicine_name': name,
            'total_quantity': quantity or 0
        })

    return jsonify(result)


@admin_bp.route('/api/reports/summary')
@login_required
@admin_required
def api_summary_report():
    try:
        year = request.args.get('year', datetime.now().year, type=int)

        # Doanh thu năm - chỉ tính paid_amount
        revenue = db.session.query(func.sum(Invoice.paid_amount)).filter(
            extract('year', Invoice.created_at) == year
        ).scalar() or 0

        # Tổng cuộc hẹn năm
        appointments = Appointment.query.filter(
            extract('year', Appointment.created_at) == year
        ).count()

        # Tổng bác sĩ hoạt động
        active_doctors = User.query.filter(
            User.role == 'doctor',
            User.is_active == True
        ).count()

        # Tổng thuốc đã dùng - SỬA Ở ĐÂY
        # Sử dụng Prescription.created_at thay vì PrescriptionDetail.created_at
        medicines_used = db.session.query(func.sum(PrescriptionDetail.quantity)).join(
            Prescription, PrescriptionDetail.prescription_id == Prescription.id
        ).filter(
            extract('year', Prescription.created_at) == year
        ).scalar() or 0

        return jsonify({
            'success': True,
            'total_revenue': float(revenue),
            'total_appointments': appointments,
            'active_doctors': active_doctors,
            'total_medicines': medicines_used
        })

    except Exception as e:
        current_app.logger.error(f"Error in api_summary_report: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Lỗi server khi lấy dữ liệu tổng quan: {str(e)}'
        }), 500