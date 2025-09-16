from datetime import datetime, date, time
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import (
    Column, Integer, String, Boolean, Date, DateTime, Text, Enum,
    ForeignKey, Float, DECIMAL, Time, JSON, UniqueConstraint, or_, and_
)
from sqlalchemy.orm import relationship, backref
from flask_login import UserMixin
from app.extensions import db


# ----------- User & Profile Models -------------
class UserProfile(db.Model):
    __tablename__ = 'user_profiles'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), unique=True, nullable=False)
    full_name = Column(String(100))
    gender = Column(Enum('male', 'female', 'other'))
    dob = Column(Date)
    address = Column(Text)
    avatar = Column(String(255))
    identity_card = Column(String(20))
    insurance_number = Column(String(20))

    # Relationships
    user = relationship("User", back_populates="profile")

    def to_dict(self):
        return {
            'full_name': self.full_name,
            'gender': self.gender,
            'dob': self.dob.isoformat() if self.dob else None,
            'address': self.address,
            'avatar': self.avatar,
            'identity_card': self.identity_card,
            'insurance_number': self.insurance_number
        }


class PatientProfile(db.Model):
    __tablename__ = 'patient_profiles'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), )
    full_name = Column(String(100), nullable=False)
    gender = Column(Enum('male', 'female', 'other'))
    dob = Column(Date)
    phone = Column(String(15))
    address = Column(Text)
    email = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="patient_profiles")
    appointments = relationship("Appointment", back_populates="patient")
    invoices = relationship("Invoice", backref="patient_profile")


class User(db.Model, UserMixin):
    __tablename__ = 'users'

    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    password = Column(String(255), nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    phone = Column(String(15), unique=True, nullable=False)
    role = Column(Enum('admin', 'doctor', 'staff', 'patient'), nullable=False)
    is_active = Column(Boolean, default=True)
    last_login = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    profile = relationship("UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    patient_profiles = relationship("PatientProfile", back_populates="user")
    doctor_specialties = relationship("DoctorSpecialty", back_populates="doctor")
    doctor_clinics = relationship("DoctorClinic", back_populates="doctor")
    schedules = relationship("DoctorSchedule", back_populates="doctor")
    doctor_appointments = relationship("Appointment", foreign_keys="Appointment.doctor_id", back_populates="doctor")
    booked_appointments = relationship("Appointment", foreign_keys="Appointment.booked_by", back_populates="booker")
    medical_records = relationship("MedicalRecord", back_populates="doctor")
    notifications = relationship("Notification", back_populates="user")

    def __repr__(self):
        return f"<User {self.username}>"


# ----------- Specialty Models -------------
class Specialty(db.Model):
    __tablename__ = 'specialties'

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False, unique=True)

    # Relationships
    doctor_specialties = relationship("DoctorSpecialty", back_populates="specialty")


class DoctorSpecialty(db.Model):
    __tablename__ = 'doctor_specialties'
    __table_args__ = (UniqueConstraint('doctor_id', 'specialty_id'),)

    id = Column(Integer, primary_key=True)
    doctor_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    specialty_id = Column(Integer, ForeignKey('specialties.id'), nullable=False)

    # Relationships
    doctor = relationship("User", back_populates="doctor_specialties")
    specialty = relationship("Specialty", back_populates="doctor_specialties")


# ----------- Clinic Models -------------
class Clinic(db.Model):
    __tablename__ = 'clinics'

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    address = Column(Text, nullable=False)
    phone = Column(String(15), nullable=False)
    working_hours = Column(JSON, nullable=False)

    # Relationships
    doctor_clinics = relationship("DoctorClinic", back_populates="clinic")
    appointments = relationship("Appointment", back_populates="clinic")


class DoctorClinic(db.Model):
    __tablename__ = 'doctor_clinics'
    __table_args__ = (UniqueConstraint('doctor_id', 'clinic_id'),)

    id = Column(Integer, primary_key=True)
    doctor_id = Column(Integer, ForeignKey('users.id'))
    clinic_id = Column(Integer, ForeignKey('clinics.id'))
    fee = Column(DECIMAL(12, 2), nullable=False)
    special_note = Column(Text)

    # Relationships
    doctor = relationship("User", back_populates="doctor_clinics")
    clinic = relationship("Clinic", back_populates="doctor_clinics")


class DoctorSchedule(db.Model):
    __tablename__ = 'doctor_schedules'
    __table_args__ = (UniqueConstraint('doctor_id', 'valid_from', name='_doctor_valid_from_uc'),)

    id = Column(Integer, primary_key=True)
    doctor_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    working_hours = Column(JSON, nullable=False, default={
        'mon': '08:00-17:00',
        'tue': '08:00-17:00',
        'wed': '08:00-17:00',
        'thu': '08:00-17:00',
        'fri': '08:00-17:00',
        'sat': '08:00-12:00',
        'sun': None
    })
    days_off = Column(JSON, default=[])
    special_days = Column(JSON, default={})
    valid_from = Column(Date, nullable=False)
    valid_to = Column(Date)

    # Relationships
    doctor = relationship("User", back_populates="schedules")


# ----------- Appointment & Medical Models -------------
class Appointment(db.Model):
    __tablename__ = 'appointments'

    id = Column(Integer, primary_key=True)
    code = Column(String(20), unique=True, nullable=False)
    booked_by = Column(Integer, ForeignKey('users.id'), nullable=False)
    patient_profile_id = Column(Integer, ForeignKey('patient_profiles.id'), nullable=False)
    doctor_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    clinic_id = Column(Integer, ForeignKey('clinics.id'), nullable=False)
    date = Column(Date, nullable=False)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    status = Column(Enum('pending', 'confirmed', 'completed', 'cancelled', 'no_show','progress'), default='pending')
    symptoms = Column(Text)
    patient_note = Column(Text)
    cancel_reason = Column(Text)
    created_by = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    booker = relationship("User", foreign_keys=[booked_by], back_populates="booked_appointments")
    patient = relationship("PatientProfile", back_populates="appointments")
    doctor = relationship("User", foreign_keys=[doctor_id], back_populates="doctor_appointments")
    clinic = relationship("Clinic", back_populates="appointments")
    medical_record = relationship("MedicalRecord", back_populates="appointment", uselist=False)



class MedicalRecord(db.Model):
    __tablename__ = 'medical_records'

    id = Column(Integer, primary_key=True)
    appointment_id = Column(Integer, ForeignKey('appointments.id'), unique=True)
    patient_id = Column(Integer, ForeignKey('patient_profiles.id'), nullable=False)
    doctor_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    symptoms = Column(Text)
    diagnosis = Column(Text)
    treatment_plan = Column(Text)
    follow_up_date = Column(Date)
    weight = Column(Float)
    height = Column(Float)
    blood_pressure = Column(String(10))
    temperature = Column(Float)
    pulse = Column(Integer)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    appointment = relationship("Appointment", back_populates="medical_record")
    doctor = relationship("User", back_populates="medical_records")
    patient = relationship("PatientProfile", backref="medical_records")
    medical_tests = relationship("MedicalTest", back_populates="record", cascade="all, delete-orphan")
    prescriptions = relationship("Prescription", back_populates="record", cascade="all, delete-orphan")


class MedicalTest(db.Model):
    __tablename__ = 'medical_tests'

    id = Column(Integer, primary_key=True)
    record_id = Column(Integer, ForeignKey('medical_records.id'), nullable=False)
    test_type = Column(String(100), nullable=False)
    test_result = Column(Text)
    test_files = Column(JSON)
    performed_by = Column(Integer)
    performed_at = Column(DateTime)

    # Relationships
    record = relationship("MedicalRecord", back_populates="medical_tests")


# ----------- Medicine & Prescription Models -------------
class Medicine(db.Model):
    __tablename__ = 'medicines'

    id = Column(Integer, primary_key=True)
    code = Column(String(20), unique=True, nullable=False)
    name = Column(String(100), nullable=False)
    ingredient = Column(Text)
    unit = Column(String(20), nullable=False)
    price = Column(DECIMAL(12, 2), nullable=False)
    stock = Column(Integer, default=0)
    min_stock = Column(Integer, default=10)
    supplier = Column(String(100))
    note = Column(Text)

    # Relationships
    prescription_details = relationship("PrescriptionDetail", back_populates="medicine")


class Prescription(db.Model):
    __tablename__ = 'prescriptions'

    id = Column(Integer, primary_key=True)
    record_id = Column(Integer, ForeignKey('medical_records.id'), nullable=False)
    code = Column(String(20), unique=True, nullable=False)
    days = Column(Integer, nullable=False)
    note = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    record = relationship("MedicalRecord", back_populates="prescriptions")
    details = relationship("PrescriptionDetail", back_populates="prescription", cascade="all, delete-orphan")


class PrescriptionDetail(db.Model):
    __tablename__ = 'prescription_details'

    id = Column(Integer, primary_key=True)
    prescription_id = Column(Integer, ForeignKey('prescriptions.id', ondelete='CASCADE'), nullable=False)
    medicine_id = Column(Integer, ForeignKey('medicines.id'), nullable=False)
    quantity = Column(Integer, nullable=False)
    morning_dose = Column(String(20))  # Liều sáng, ví dụ: "1 viên"
    afternoon_dose = Column(String(20))  # Liều trưa
    evening_dose = Column(String(20))  # Liều chiều
    night_dose = Column(String(20))  # Liều tối
    note = Column(Text)

    # Relationships
    prescription = relationship("Prescription", back_populates="details")
    medicine = relationship("Medicine", back_populates="prescription_details")

# ----------- Invoice & Payment Models -------------
class ServiceType(db.Model):
    __tablename__ = 'service_types'

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    price = Column(DECIMAL(12, 2), nullable=False)
    description = Column(Text)

    # Relationships
    invoice_details = relationship("InvoiceDetail", back_populates="service")


class Invoice(db.Model):
    __tablename__ = 'invoices'

    id = Column(Integer, primary_key=True)
    code = Column(String(20), unique=True, nullable=False)
    record_id = Column(Integer, ForeignKey('medical_records.id'), unique=True)
    patient_id = Column(Integer, ForeignKey('patient_profiles.id'), nullable=False)
    total_amount = Column(DECIMAL(12, 2), nullable=False, default=0)
    discount = Column(DECIMAL(12, 2), default=0)
    paid_amount = Column(DECIMAL(12, 2), nullable=False, default=0)
    payment_method = Column(Enum('cash', 'card', 'bank_transfer', 'momo', 'vnpay'), nullable=True)
    payment_status = Column(Enum('pending', 'paid', 'partial', 'cancelled'), default='pending')
    created_by = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    record = relationship("MedicalRecord", backref="invoice", uselist=False)
    patient = relationship("PatientProfile", back_populates="invoices")
    details = relationship("InvoiceDetail", back_populates="invoice", cascade="all, delete-orphan")


class InvoiceDetail(db.Model):
    __tablename__ = 'invoice_details'

    id = Column(Integer, primary_key=True)
    invoice_id = Column(Integer, ForeignKey('invoices.id', ondelete='CASCADE'), nullable=False)
    service_type_id = Column(Integer, ForeignKey('service_types.id'), nullable=True)
    medicine_id = Column(Integer, ForeignKey('medicines.id'), nullable=True)
    quantity = Column(Integer, default=1)
    unit_price = Column(DECIMAL(12, 2), nullable=False)
    note = Column(Text)

    # Relationships
    invoice = relationship("Invoice", back_populates="details")
    service = relationship("ServiceType", back_populates="invoice_details")
    medicine = relationship("Medicine")




# ----------- Notification & System Models -------------
class Notification(db.Model):
    __tablename__ = 'notifications'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    title = Column(String(100), nullable=False)
    content = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="notifications")


class SystemSetting(db.Model):
    __tablename__ = 'system_settings'

    id = Column(Integer, primary_key=True)
    key = Column(String(50), unique=True, nullable=False)
    value = Column(Text, nullable=False)
    note = Column(Text)



