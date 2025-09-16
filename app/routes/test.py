from flask import Blueprint
from werkzeug.security import generate_password_hash
from app.extensions import db
from app.models.models import (
    User, UserProfile, PatientProfile,
    Specialty, DoctorSpecialty,
    Clinic, DoctorClinic, DoctorSchedule,
    Medicine, ServiceType
)
from datetime import date, datetime, timedelta

test_bp = Blueprint('test', __name__)

@test_bp.route('/add-sample-data')
def add_sample_data():
    # 1. Phòng khám duy nhất
    clinic = Clinic.query.first()
    if not clinic:
        clinic = Clinic(
            name="Phòng khám VJP123",
            address="123 Nguyễn Văn Cừ, Q.5, TP.HCM",
            phone="0123456789",
            working_hours={
                "mon": "08:00-17:00",
                "tue": "08:00-17:00",
                "wed": "08:00-17:00",
                "thu": "08:00-17:00",
                "fri": "08:00-17:00",
                "sat": "08:00-12:00",
                "sun": None
            }
        )
        db.session.add(clinic)
        db.session.commit()

    # 2. Chuyên khoa
    specialties_names = ['Nội tổng quát', 'Tai Mũi Họng', 'Tim mạch', 'Sản phụ khoa']
    sp_objs = []
    for name in specialties_names:
        sp = Specialty.query.filter_by(name=name).first()
        if not sp:
            sp = Specialty(name=name)
            db.session.add(sp)
            db.session.flush()
        sp_objs.append(sp)
    db.session.commit()

    # 3. Bác sĩ mẫu
    for i in range(4):
        username = f"doctor{i+1}"
        email = f"doctor{i+1}@clinic.com"
        phone = f"090000000{i+1}"
        doctor = User.query.filter_by(username=username).first()
        if not doctor:
            doctor = User(
                username=username,
                password=generate_password_hash("1"),
                email=email,
                phone=phone,
                role="doctor",
                is_active=True,
                last_login=datetime.utcnow()
            )
            db.session.add(doctor)
            db.session.flush()

            profile = UserProfile(
                user_id=doctor.id,
                full_name=f"Bác sĩ {i+1}",
                gender="male" if i % 2 == 0 else "female",
                dob=date(1980 + i, 1, 1),
                address="TP.HCM"
            )
            db.session.add(profile)

            sp = sp_objs[i % len(sp_objs)]
            db.session.add(DoctorSpecialty(doctor_id=doctor.id, specialty_id=sp.id))
            db.session.add(DoctorClinic(doctor_id=doctor.id, clinic_id=clinic.id, fee=200000))
            db.session.add(DoctorSchedule(
                doctor_id=doctor.id,
                working_hours={
                    'mon': '08:00-17:30',
                    'tue': '08:00-17:30',
                    'wed': '08:00-12:00',
                    'thu': '08:00-17:30',
                    'fri': '13:30-17:30',
                    'sat': '08:00-12:00',
                    'sun': None
                },
                days_off=[],
                special_days={},
                valid_from=date.today(),
                valid_to=date.today() + timedelta(days=365)
            ))
    db.session.commit()

    # 4. Bệnh nhân mẫu
    for i in range(3):
        username = f"patient{i+1}"
        email = f"patient{i+1}@mail.com"
        phone = f"091111111{i+1}"
        patient_user = User.query.filter_by(username=username).first()
        if not patient_user:
            patient_user = User(
                username=username,
                password=generate_password_hash("1"),
                email=email,
                phone=phone,
                role="patient",
                is_active=True,
                created_at=datetime.utcnow()
            )
            db.session.add(patient_user)
            db.session.flush()
            profile = PatientProfile(
                user_id=patient_user.id,
                full_name=f"Bệnh nhân {i+1}",
                gender="male" if i % 2 == 0 else "female",
                dob=date(1990 + i, 6, 15),
                phone=phone,
                address="TP.HCM",
                email=email
            )
            db.session.add(profile)
    db.session.commit()

    # 5. Thuốc mẫu
    medicines = [
        ("MED001", "Paracetamol 500mg", "Paracetamol", "viên", 5000),
        ("MED002", "Amoxicillin 500mg", "Amoxicillin", "viên", 7000),
        ("MED003", "Vitamin C 1000mg", "Vitamin C", "viên sủi", 8000)
    ]
    for code, name, ing, unit, price in medicines:
        if not Medicine.query.filter_by(code=code).first():
            db.session.add(Medicine(
                code=code, name=name, ingredient=ing,
                unit=unit, price=price, stock=100
            ))
    db.session.commit()

    # 6. Loại dịch vụ mẫu
    services = [
        ("Khám bệnh thường", 100000, "Khám tổng quát cơ bản"),
        ("Khám chuyên khoa", 200000, "Khám theo chuyên khoa"),
        ("Xét nghiệm máu", 150000, "Kiểm tra các chỉ số máu"),
        ("Siêu âm ổ bụng", 250000, "Chẩn đoán hình ảnh")
    ]
    for name, price, desc in services:
        if not ServiceType.query.filter_by(name=name).first():
            db.session.add(ServiceType(name=name, price=price, description=desc))
    db.session.commit()

    return "Đã thêm dữ liệu mẫu đầy đủ!"
