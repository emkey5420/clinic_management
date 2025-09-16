from datetime import datetime, timedelta, date
from flask import Blueprint, render_template, request, flash, redirect, url_for, jsonify
from flask_login import login_required, current_user
from sqlalchemy import func, or_, and_, case, distinct
from sqlalchemy.orm import joinedload
from app.extensions import db
from app.models.models import (
    User, UserProfile, PatientProfile, Appointment,
    MedicalRecord, Prescription, Medicine, PrescriptionDetail,
    Notification, Specialty, DoctorSpecialty, Clinic, MedicalTest
)
from app.routes.staff import create_invoice_from_record

doctor_bp = Blueprint('doctor', __name__, url_prefix='/doctor')


# ------------------------------------------
# Helper Functions
# ------------------------------------------



def get_doctor_appointments(status=None, date_filter=None):
    """Lấy danh sách lịch hẹn theo bác sĩ"""
    query = Appointment.query.filter_by(doctor_id=current_user.id)

    if status and status != 'all':
        query = query.filter(Appointment.status == status)

    if date_filter:
        if date_filter == 'today':
            query = query.filter(Appointment.date == date.today())
        elif date_filter == 'upcoming':
            query = query.filter(Appointment.date >= date.today())

    return query.order_by(Appointment.date, Appointment.start_time)


def validate_doctor_access(appointment_id):
    """Xác thực bác sĩ có quyền truy cập lịch hẹn"""
    appointment = Appointment.query.get_or_404(appointment_id)
    if appointment.doctor_id != current_user.id:
        flash('Bạn không có quyền truy cập lịch hẹn này', 'danger')
        return None
    return appointment


# ------------------------------------------
# Dashboard & Overview
# ------------------------------------------
@doctor_bp.route('/dashboard')
@login_required
def dashboard():
    if current_user.role != 'doctor':
        flash('Bạn không có quyền truy cập', 'danger')
        return redirect(url_for('index.home'))
    # Thống kê nhanh
    stats = db.session.query(
        func.count(Appointment.id).label('total'),
        func.sum(case((Appointment.status == 'completed', 1), else_=0)).label('completed'),
        func.sum(case((Appointment.status == 'confirmed', 1), else_=0)).label('confirmed'),
        func.sum(case((Appointment.status == 'pending', 1), else_=0)).label('pending')
    ).filter(
        Appointment.doctor_id == current_user.id,
        Appointment.date == date.today()
    ).first()

    # Thống kê bệnh nhân và hồ sơ
    patient_stats = db.session.query(
        func.count(distinct(MedicalRecord.patient_id)).label('total_patients'),
        func.count(MedicalRecord.id).label('total_records')
    ).filter(
        MedicalRecord.doctor_id == current_user.id
    ).first()

    # Lịch hẹn hôm nay
    today_appointments = get_doctor_appointments(date_filter='today').limit(5).all()

    return render_template('doctor/dashboard.html',
                         stats=stats,
                         patient_stats=patient_stats,
                         today_appointments=today_appointments)


# ------------------------------------------
# Appointment Management
# ------------------------------------------
@doctor_bp.route('/appointments')
@login_required
def appointments():
    status = request.args.get('status', 'all')
    page = request.args.get('page', 1, type=int)

    appointments = get_doctor_appointments(status=status).paginate(page=page, per_page=10)

    return render_template('doctor/appointments/list.html',
                           appointments=appointments,
                           status=status)


@doctor_bp.route('/appointments/<int:appointment_id>')
@login_required
def appointment_detail(appointment_id):
    appointment = validate_doctor_access(appointment_id)
    if not appointment:
        return redirect(url_for('doctor.appointments'))

    return render_template('doctor/appointments/detail.html',
                           appointment=appointment)


@doctor_bp.route('/appointments/<int:appointment_id>/confirm', methods=['POST'])
@login_required
def confirm_appointment(appointment_id):
    appointment = validate_doctor_access(appointment_id)
    if not appointment:
        return redirect(url_for('doctor.appointments'))

    if appointment.status != 'pending':
        flash('Chỉ có thể xác nhận lịch hẹn đang chờ', 'warning')
        return redirect(url_for('doctor.appointment_detail', appointment_id=appointment_id))

    appointment.status = 'confirmed'
    db.session.commit()

    flash('Đã xác nhận lịch hẹn thành công', 'success')
    return redirect(url_for('doctor.appointment_detail', appointment_id=appointment_id))


@doctor_bp.route('/appointments/<int:appointment_id>/cancel', methods=['POST'])
@login_required
def cancel_appointment(appointment_id):
    appointment = validate_doctor_access(appointment_id)
    if not appointment:
        return redirect(url_for('doctor.appointments'))

    reason = request.form.get('reason', '').strip()
    if not reason:
        flash('Vui lòng nhập lý do hủy', 'danger')
        return redirect(url_for('doctor.appointment_detail', appointment_id=appointment_id))

    appointment.status = 'cancelled'
    appointment.cancel_reason = reason
    db.session.commit()

    flash('Đã hủy lịch hẹn thành công', 'success')
    return redirect(url_for('doctor.appointment_detail', appointment_id=appointment_id))


# ------------------------------------------
# Medical Records
# ------------------------------------------
@doctor_bp.route('/medical-records/create', methods=['GET', 'POST'])
@doctor_bp.route('/medical-records/create/<int:appointment_id>', methods=['GET', 'POST'])
@doctor_bp.route('/patients/<int:patient_id>/medical-records/create', methods=['GET', 'POST'])
@login_required
def create_medical_record(appointment_id=None, patient_id=None):
    appointment = None
    patient = None

    # Ưu tiên lấy appointment từ URL path
    if appointment_id:
        appointment = Appointment.query.filter_by(
            id=appointment_id,
            doctor_id=current_user.id
        ).first_or_404()
        patient = appointment.patient

    # Nếu không có appointment trong path, thử lấy từ query string
    elif request.args.get('appointment_id'):
        appointment_id = request.args.get('appointment_id', type=int)
        appointment = Appointment.query.filter_by(
            id=appointment_id,
            doctor_id=current_user.id
        ).first_or_404()
        patient = appointment.patient

    # Nếu chỉ truyền patient_id
    elif patient_id:
        patient = PatientProfile.query.get_or_404(patient_id)

    # Nếu patient_id có trong query string
    elif request.args.get('patient_id'):
        patient_id = request.args.get('patient_id', type=int)
        patient = PatientProfile.query.get_or_404(patient_id)


    if request.method == 'POST':
        try:
            # Xử lý patient_id - ưu tiên từ form trước
            patient_id = request.form.get('patient_id')
            existing_patient = request.form.get('existing_patient')

            # Nếu có chọn bệnh nhân từ dropdown
            if existing_patient and not patient_id:
                patient_id = existing_patient

            # Nếu là thêm bệnh nhân mới
            if not patient_id and request.form.get('patient_name'):
                # Tạo bệnh nhân mới
                new_patient = PatientProfile(
                    full_name=request.form.get('patient_name'),
                    gender=request.form.get('patient_gender'),
                    dob=datetime.strptime(request.form.get('patient_dob'), '%Y-%m-%d').date() if request.form.get(
                        'patient_dob') else None,
                    phone=request.form.get('patient_phone'),
                    email=request.form.get('patient_email'),
                    address=request.form.get('patient_address')
                )
                db.session.add(new_patient)
                db.session.flush()
                patient_id = new_patient.id

            if not patient_id:
                flash('Vui lòng chọn hoặc thêm bệnh nhân', 'danger')
                return redirect(request.url)

            current_patient = PatientProfile.query.get(patient_id)
            if not current_patient:
                flash('Bệnh nhân không tồn tại', 'danger')
                return redirect(request.url)

            # Cập nhật thông tin bệnh nhân nếu có thay đổi
            if request.form.get('full_name'):
                # Kiểm tra từng trường và chỉ cập nhật nếu có thay đổi
                if current_patient.full_name != request.form.get('full_name'):
                    current_patient.full_name = request.form.get('full_name')

                if current_patient.gender != request.form.get('gender'):
                    current_patient.gender = request.form.get('gender')

                form_dob = datetime.strptime(request.form.get('dob'), '%Y-%m-%d').date() if request.form.get(
                    'dob') else None
                if current_patient.dob != form_dob:
                    current_patient.dob = form_dob

                if current_patient.phone != request.form.get('phone'):
                    current_patient.phone = request.form.get('phone')

                if current_patient.email != request.form.get('email'):
                    current_patient.email = request.form.get('email')

                if current_patient.address != request.form.get('address'):
                    current_patient.address = request.form.get('address')

                db.session.add(current_patient)

            symptoms = request.form.get('symptoms', '').strip()
            diagnosis = request.form.get('diagnosis', '').strip()

            if not symptoms or not diagnosis:
                flash('Vui lòng nhập đầy đủ triệu chứng và chẩn đoán', 'danger')
                return redirect(request.url)

            record = MedicalRecord(
                appointment_id=appointment.id if appointment else None,
                patient_id=patient_id,
                doctor_id=current_user.id,
                symptoms=symptoms,
                diagnosis=diagnosis,
                treatment_plan=request.form.get('treatment_plan', ''),
                weight=request.form.get('weight', type=float),
                height=request.form.get('height', type=float),
                blood_pressure=request.form.get('blood_pressure', ''),
                temperature=request.form.get('temperature', type=float),
                pulse=request.form.get('pulse', type=int),
                notes=request.form.get('notes', ''),
                created_at=datetime.utcnow()
            )
            db.session.add(record)
            db.session.flush()
            print(f"Trạng thái lịch hẹn trước khi update: {appointment.status if appointment else 'Không có lịch hẹn'}")

            if request.form.get('has_prescription') == 'yes':
                prescription = Prescription(
                    record_id=record.id,
                    code=f"PRE-{datetime.now().strftime('%Y%m%d')}-{record.id:04d}",
                    days=request.form.get('prescription_days', 1, type=int),
                    note=request.form.get('prescription_note', ''),
                    created_at=datetime.utcnow()
                )


                db.session.add(prescription)
                db.session.flush()


                for key in request.form.keys():
                    if key.startswith('medicine_id_'):
                        idx = key.split('_')[-1]
                        medicine_id = request.form.get(f'medicine_id_{idx}')
                        if medicine_id:
                            detail = PrescriptionDetail(
                                prescription_id=prescription.id,
                                medicine_id=medicine_id,
                                quantity=request.form.get(f'quantity_{idx}', 1, type=int),
                                morning_dose=request.form.get(f'morning_dose_{idx}', ''),
                                afternoon_dose=request.form.get(f'afternoon_dose_{idx}', ''),
                                evening_dose=request.form.get(f'evening_dose_{idx}', ''),
                                night_dose=request.form.get(f'night_dose_{idx}', ''),
                                note=request.form.get(f'instructions_{idx}', '')
                            )
                            db.session.add(detail)


            if appointment:
                appointment.status = 'completed'
                db.session.add(appointment)
                print(f"Đã set trạng thái lịch hẹn thành: {appointment.status}")


            db.session.commit()


            if appointment:
                db.session.refresh(appointment)
                print(f"Trạng thái lịch hẹn sau commit: {appointment.status}")

            flash('Đã tạo hồ sơ bệnh án thành công', 'success')
            print(f"Đã tạo hồ sơ bệnh án thành công")
            if not record.invoice:
                invoice = create_invoice_from_record(record.id)
                print(f"Đã tạo hóa đơn nháp tự động")
                flash('Đã tạo hóa đơn tự động', 'success')
            return redirect(url_for('doctor.medical_record_detail', record_id=record.id))



        except Exception as e:
            print(f"Lỗi khi tạo hồ sơ: {str(e)}")
            db.session.rollback()
            flash(f'Lỗi khi tạo hồ sơ: {str(e)}', 'danger')
            return redirect(request.url)

    recent_patients = None
    if not appointment and not patient:
        recent_patients = PatientProfile.query.order_by(
            PatientProfile.created_at.desc()
        ).limit(10).all()

    medicines = Medicine.query.order_by(Medicine.name).all()

    return render_template('doctor/medical_records/create.html',
                           appointment=appointment,
                           patient=patient,
                           recent_patients=recent_patients,
                           medicines=medicines)


@doctor_bp.route('/api/patients/<int:patient_id>')
@login_required
def get_patient_info(patient_id):
    patient = PatientProfile.query.get_or_404(patient_id)
    return jsonify({
        'id': patient.id,
        'full_name': patient.full_name,
        'gender': patient.gender,
        'dob': patient.dob.strftime('%Y-%m-%d') if patient.dob else '',
        'phone': patient.phone,
        'email': patient.email or '',
        'address': patient.address or ''
    })

@doctor_bp.route('/medical-records/<int:record_id>')
@login_required
def medical_record_detail(record_id):
    record = MedicalRecord.query.options(
        joinedload(MedicalRecord.appointment),
        joinedload(MedicalRecord.patient),
        joinedload(MedicalRecord.prescriptions).joinedload(Prescription.details).joinedload(PrescriptionDetail.medicine)
    ).get_or_404(record_id)

    if record.doctor_id != current_user.id:
        flash('Bạn không có quyền xem hồ sơ này', 'danger')
        return redirect(url_for('doctor.dashboard'))

    return render_template('doctor/medical_records/detail.html',
                           record=record)

# ------------------------------------------
# Patient Management
# ------------------------------------------
@doctor_bp.route('/patients')
@login_required
def patients():
    search = request.args.get('search', '')
    page = request.args.get('page', 1, type=int)

    # Base query - sắp xếp theo thời gian tạo mới nhất trước
    query = db.session.query(
        PatientProfile,
        func.count(MedicalRecord.id).label('visit_count'),
        func.max(MedicalRecord.created_at).label('last_visit')
    ).select_from(PatientProfile).join(
        MedicalRecord,
        and_(
            MedicalRecord.patient_id == PatientProfile.id,
            MedicalRecord.doctor_id == current_user.id
        )
    ).group_by(PatientProfile.id).order_by(PatientProfile.created_at.desc())

    # Filter by search
    if search:
        query = query.filter(
            or_(
                PatientProfile.full_name.ilike(f'%{search}%'),
                PatientProfile.phone.ilike(f'%{search}%')
            )
        )

    patients = query.paginate(page=page, per_page=10)

    return render_template('doctor/patients/list.html',
                           patients=patients,
                           search=search)

@doctor_bp.route('/patients/<int:patient_id>')
@login_required
def patient_detail(patient_id):
    patient = PatientProfile.query.get_or_404(patient_id)

    # Kiểm tra bác sĩ đã từng khám cho bệnh nhân này
    has_history = MedicalRecord.query.filter_by(
        doctor_id=current_user.id,
        patient_id=patient_id
    ).first()

    if not has_history:
        flash('Bạn không có quyền xem hồ sơ bệnh nhân này', 'danger')
        return redirect(url_for('doctor.patients'))

    # Lịch sử khám
    medical_history = MedicalRecord.query.filter_by(
        patient_id=patient_id,
        doctor_id=current_user.id
    ).order_by(MedicalRecord.created_at.desc()).all()



    return render_template('doctor/patients/detail.html',
                           patient=patient,
                           medical_history=medical_history)

# ------------------------------------------
# Prescription Management
# ------------------------------------------
@doctor_bp.route('/prescriptions')
@login_required
def prescriptions():
    page = request.args.get('page', 1, type=int)

    prescriptions = Prescription.query.join(
        MedicalRecord
    ).filter(
        MedicalRecord.doctor_id == current_user.id
    ).order_by(Prescription.created_at.desc()).paginate(page=page, per_page=10)

    return render_template('doctor/prescriptions/list.html',
                           prescriptions=prescriptions)


@doctor_bp.route('/prescriptions/<int:prescription_id>')
@login_required
def prescription_detail(prescription_id):
    prescription = db.session.query(Prescription).options(
        joinedload(Prescription.record).joinedload(MedicalRecord.patient),
        joinedload(Prescription.details).joinedload(PrescriptionDetail.medicine)
    ).filter(
        Prescription.id == prescription_id,
        MedicalRecord.doctor_id == current_user.id
    ).first_or_404()

    # Tính tuổi
    if prescription.record.patient.dob:
        today = date.today()
        dob = prescription.record.patient.dob
        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
    else:
        age = "---"

    return render_template('doctor/prescriptions/detail.html',
                           prescription=prescription,
                           patient_age=age)

# ------------------------------------------
# API Endpoints
# ------------------------------------------
@doctor_bp.route('/api/medicines/search')
@login_required
def search_medicines():
    query = request.args.get('q', '')

    medicines = Medicine.query.filter(
        or_(
            Medicine.name.ilike(f'%{query}%'),
            Medicine.code.ilike(f'%{query}%')
        )
    ).limit(10).all()

    results = [{
        'id': m.id,
        'text': f"{m.name} ({m.code})",
        'name': m.name,
        'unit': m.unit
    } for m in medicines]

    return jsonify({'results': results})


# ------------------------------------------
# Profile & Settings
# ------------------------------------------
@doctor_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        try:
            # Cập nhật thông tin cá nhân
            current_user.profile.full_name = request.form.get('full_name')
            current_user.profile.gender = request.form.get('gender')
            current_user.profile.dob = datetime.strptime(
                request.form.get('dob'), '%Y-%m-%d'
            ).date()

            # Cập nhật chuyên khoa
            specialties = request.form.getlist('specialties')
            DoctorSpecialty.query.filter_by(doctor_id=current_user.id).delete()

            for spec_id in specialties:
                db.session.add(DoctorSpecialty(
                    doctor_id=current_user.id,
                    specialty_id=spec_id
                ))

            db.session.commit()
            flash('Cập nhật thông tin thành công', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'Lỗi khi cập nhật: {str(e)}', 'danger')

    specialties = Specialty.query.all()
    doctor_specialties = [ds.specialty_id for ds in current_user.doctor_specialties]

    return render_template('doctor/profile.html',
                           specialties=specialties,
                           doctor_specialties=doctor_specialties)



