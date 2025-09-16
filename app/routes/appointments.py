from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import current_user, login_required

from app.form import ConfirmAppointmentForm
from app.models.models import (
    User, UserProfile, PatientProfile, Specialty,
    DoctorSpecialty, Appointment, Clinic, DoctorSchedule
)
from app.extensions import db
from datetime import date, datetime, timedelta, time as time_obj
import random
import string

appointments_bp = Blueprint("appointments", __name__)

# Trang đặt lịch
@appointments_bp.route("/appointments", methods=["GET"])
@login_required
def book_appointment():
    specialties = Specialty.query.all()
    doctors = User.query.filter_by(role="doctor").all()
    return render_template("layout/appointment.html",
                         specialties=specialties,
                         doctors=doctors,
                         current_user=current_user)

# Trang lịch sử đặt lịch
@appointments_bp.route("/appointments/history", methods=["GET"])
@login_required
def history():
    return render_template("layout/appointment_history.html")

# API: bác sĩ theo chuyên khoa
@appointments_bp.route("/api/doctors/<int:specialty_id>")
def get_doctors_by_specialty(specialty_id):
    ds_list = DoctorSpecialty.query.filter_by(specialty_id=specialty_id).all()
    doctors = [{"id": ds.doctor.id, "name": ds.doctor.profile.full_name} for ds in ds_list]
    return jsonify(doctors)

# API: chuyên khoa của bác sĩ
@appointments_bp.route("/api/specialty/<int:doctor_id>")
def get_specialty_by_doctor(doctor_id):
    ds = DoctorSpecialty.query.filter_by(doctor_id=doctor_id).first()
    if ds:
        return jsonify({"id": ds.specialty.id, "name": ds.specialty.name})
    return jsonify({}), 404

# API: ngày còn trống
@appointments_bp.route("/api/available_dates/<int:doctor_id>")
def get_available_dates(doctor_id):
    try:
        today = date.today()
        schedule = DoctorSchedule.query.filter_by(doctor_id=doctor_id).first()
        if not schedule:
            return jsonify({"error": "Lịch làm việc không tồn tại cho bác sĩ này."}), 404

        days = [today + timedelta(days=i) for i in range(15)]
        available = []

        for d in days:
            date_str = d.strftime("%Y-%m-%d")
            if date_str in schedule.days_off:
                continue
            if date_str in schedule.special_days:
                appointments = Appointment.query.filter_by(doctor_id=doctor_id, clinic_id=1, date=d, status="pending").count()
                if appointments < 20:
                    available.append(date_str)
            else:
                day_str = d.strftime("%A").lower()[:3]
                if schedule.working_hours.get(day_str):
                    appointments = Appointment.query.filter_by(doctor_id=doctor_id, clinic_id=1, date=d, status="pending").count()
                    if appointments < 20:
                        available.append(date_str)

        return jsonify(available)
    except Exception as e:
        return jsonify({"error": str(e)}), 500





# API: giờ còn trống
@appointments_bp.route("/api/available_times/<int:doctor_id>/<string:day>")
def get_available_times(doctor_id, day):
    try:
        selected_date = datetime.strptime(day, "%Y-%m-%d").date()
        schedule = DoctorSchedule.query.filter_by(doctor_id=doctor_id).first()
        if not schedule:
            return jsonify({"error": "Lịch làm việc không tồn tại cho bác sĩ này."}), 404

        date_str = selected_date.strftime("%Y-%m-%d")
        if date_str in schedule.days_off:
            return jsonify({"available": [], "booked": [], "confirmed": []})

        if date_str in schedule.special_days:
            hours = schedule.special_days[date_str]
        else:
            day_str = selected_date.strftime("%A").lower()[:3]
            hours = schedule.working_hours.get(day_str)
            if not hours:
                return jsonify({"available": [], "booked": [], "confirmed": []})

        time_ranges = hours.split(", ")
        available = []
        booked = []
        confirmed = []
        delta = timedelta(minutes=15)
        now = datetime.now()
        is_today = selected_date == now.date()

        for time_range in time_ranges:
            try:
                start_str, end_str = time_range.split("-")
                start_time = datetime.strptime(start_str, "%H:%M").time()
                end_time = datetime.strptime(end_str, "%H:%M").time()

                current = datetime.combine(selected_date, start_time)
                end = datetime.combine(selected_date, end_time)

                while current < end:
                    t_str = current.strftime("%H:%M")
                    if not (is_today and current < now):
                        appointment = Appointment.query.filter_by(
                            doctor_id=doctor_id,
                            clinic_id=1,
                            date=selected_date,
                            start_time=datetime.strptime(t_str, "%H:%M").time()
                        ).first()
                        if appointment:
                            if appointment.status == "confirmed":
                                confirmed.append(t_str)
                            else:  # pending or other status
                                booked.append(t_str)
                        else:
                            available.append(t_str)
                    current += delta
            except ValueError as ve:
                print(f"Error parsing time range '{time_range}': {ve}")
                continue

        return jsonify({
            "available": available,
            "booked": booked,
            "confirmed": confirmed
        })
    except ValueError:
        return jsonify({"error": "Ngày không hợp lệ"}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# API: danh sách lịch khám
@appointments_bp.route("/api/appointments", methods=["GET"])
@login_required
def get_appointments():
    try:
        appointments = Appointment.query.filter_by(booked_by=current_user.id).all()
        return jsonify([
            {
                "id": appt.id,
                "specialty_name": Specialty.query.get(DoctorSpecialty.query.filter_by(doctor_id=appt.doctor_id).first().specialty_id).name,
                "doctor_name": User.query.get(appt.doctor_id).profile.full_name,
                "date": appt.date.strftime("%Y-%m-%d"),
                "time": appt.start_time.strftime("%H:%M"),
                "status": appt.status
            } for appt in appointments
        ])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# API: hủy lịch khám
@appointments_bp.route("/api/appointments/cancel/<int:appointment_id>", methods=["POST"])
@login_required
def cancel_appointment(appointment_id):
    try:
        appointment = Appointment.query.get_or_404(appointment_id)
        if appointment.booked_by != current_user.id:
            return jsonify({"error": "Không có quyền hủy lịch này"}), 403
        if appointment.status != "pending":
            return jsonify({"error": "Không thể hủy lịch đã hoàn thành hoặc đã hủy"}), 400
        appointment.status = "cancelled"
        db.session.commit()
        return jsonify({"message": "Hủy lịch khám thành công"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# POST: xác nhận bước đầu => sang trang nhập info bệnh nhân
@appointments_bp.route("/appointments/confirm", methods=["POST"])
@login_required
def confirm_appointment():
    try:
        specialty_id = request.form.get("specialty_id")
        doctor_id = request.form.get("doctor_id")
        date_str = request.form.get("selected_date")
        time_str = request.form.get("selected_time")

        # Debug log
        print(
            f"Received form data - specialty: {specialty_id}, doctor: {doctor_id}, date: {date_str}, time: {time_str}")

        if not all([specialty_id, doctor_id, date_str, time_str]):
            flash("Vui lòng chọn đầy đủ thông tin", "error")
            return redirect(url_for("appointments.book_appointment"))

        specialty = Specialty.query.get_or_404(specialty_id)
        doctor = User.query.get_or_404(doctor_id)
        clinic = Clinic.query.get_or_404(1)  # Sử dụng clinic_id=1 cố định

        # Kiểm tra lịch làm việc
        schedule = DoctorSchedule.query.filter_by(doctor_id=doctor_id).first()
        if not schedule:
            flash("Bác sĩ này chưa có lịch làm việc.", "error")
            return redirect(url_for("appointments.book_appointment"))

        date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
        day_str = date_obj.strftime("%A").lower()[:3]
        if date_str in schedule.days_off:
            flash("Bác sĩ không làm việc vào ngày này.", "error")
            return redirect(url_for("appointments.book_appointment"))

        hours = schedule.special_days.get(date_str) or schedule.working_hours.get(day_str)
        if not hours:
            flash("Bác sĩ không làm việc vào ngày này.", "error")
            return redirect(url_for("appointments.book_appointment"))

        start_hour, end_hour = hours.split("-")
        if not (start_hour <= time_str <= end_hour):
            flash("Khung giờ không hợp lệ theo lịch làm việc.", "error")
            return redirect(url_for("appointments.book_appointment"))

        existing_appointment = Appointment.query.filter_by(
            doctor_id=doctor_id,
            clinic_id=1,
            date=date_str,
            start_time=time_str,
            status="pending"
        ).first()
        if existing_appointment:
            flash("Khung giờ này đã được đặt. Vui lòng chọn khung giờ khác.", "error")
            return redirect(url_for("appointments.book_appointment"))

        form = ConfirmAppointmentForm()
        relatives = PatientProfile.query.filter_by(user_id=current_user.id).all()

        return render_template(
            "layout/appointment_confirm.html",
            specialty=specialty,
            doctor=doctor,
            clinic=clinic,
            selected_date=date_str,
            selected_time=time_str,
            form=form,
            relatives=relatives
        )
    except Exception as e:
        flash(f"Lỗi khi xác nhận lịch: {str(e)}", "error")
        return redirect(url_for("appointments.book_appointment"))

# POST: lưu thông tin bệnh nhân + tạo lịch
@appointments_bp.route("/submit_appointment", methods=["POST"])
@login_required
def submit_appointment():
    try:
        form = ConfirmAppointmentForm()
        if form.validate_on_submit():
            dob = form.dob.data
            today = date.today()
            if dob > today:
                flash("Ngày sinh không hợp lệ.", "error")
                doctor_id = request.form.get("doctor_id")
                specialty_id = DoctorSpecialty.query.filter_by(doctor_id=doctor_id).first().specialty_id
                specialty = Specialty.query.get(specialty_id)
                doctor = User.query.get(doctor_id)
                clinic = Clinic.query.get_or_404(1)  # Sử dụng clinic_id=1 cố định
                date_str = request.form.get("selected_date")
                time_str = request.form.get("selected_time")
                relatives = PatientProfile.query.filter_by(user_id=current_user.id).all()

                return render_template(
                    "layout/appointment_confirm.html",
                    specialty=specialty,
                    doctor=doctor,
                    clinic=clinic,
                    selected_date=date_str,
                    selected_time=time_str,
                    form=form,
                    relatives=relatives
                )

            full_name = form.full_name.data
            phone = form.phone.data
            email = form.email.data
            gender = form.gender.data
            address = form.address.data
            note = form.note.data

            patient = PatientProfile(
                user_id=current_user.id,
                full_name=full_name,
                phone=phone,
                email=email,
                dob=dob,
                gender=gender,
                address=address
            )
            db.session.add(patient)
            db.session.commit()

            doctor_id = request.form.get("doctor_id")
            date_str = request.form.get("selected_date")
            time_str = request.form.get("selected_time")

            # Kiểm tra lịch làm việc
            schedule = DoctorSchedule.query.filter_by(doctor_id=doctor_id).first()
            if not schedule:
                flash("Bác sĩ này chưa có lịch làm việc.", "error")
                return redirect(url_for("appointments.book_appointment"))

            date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
            day_str = date_obj.strftime("%A").lower()[:3]
            if date_str in schedule.days_off:
                flash("Bác sĩ không làm việc vào ngày này.", "error")
                return redirect(url_for("appointments.book_appointment"))

            hours = schedule.special_days.get(date_str) or schedule.working_hours.get(day_str)
            if not hours:
                flash("Bác sĩ không làm việc vào ngày này.", "error")
                return redirect(url_for("appointments.book_appointment"))

            start_hour, end_hour = hours.split("-")
            if not (start_hour <= time_str <= end_hour):
                flash("Khung giờ không hợp lệ theo lịch làm việc.", "error")
                return redirect(url_for("appointments.book_appointment"))

            existing_appointment = Appointment.query.filter_by(
                doctor_id=doctor_id,
                clinic_id=1,
                date=date_str,
                start_time=time_str,
                status="pending"
            ).first()
            if existing_appointment:
                flash("Khung giờ này đã được đặt. Vui lòng chọn khung giờ khác.", "error")
                return redirect(url_for("appointments.book_appointment"))

            date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
            start_time = datetime.strptime(time_str, "%H:%M").time()
            end_time = (datetime.combine(date_obj, start_time) + timedelta(minutes=15)).time()

            new_appointment = Appointment(
                code="APPT" + ''.join(random.choices(string.ascii_uppercase + string.digits, k=6)),
                booked_by=current_user.id,
                patient_profile_id=patient.id,
                doctor_id=doctor_id,
                clinic_id=1,  # Sử dụng clinic_id=1 cố định
                date=date_obj,
                start_time=start_time,
                end_time=end_time,
                status="pending",
                patient_note=note,
                created_by=current_user.id
            )
            db.session.add(new_appointment)
            db.session.commit()

            flash("Đặt lịch thành công!", "success")
            return redirect(url_for("appointments.history"))
        else:
            flash("Vui lòng kiểm tra lại thông tin.", "error")
            doctor_id = request.form.get("doctor_id")
            specialty_id = DoctorSpecialty.query.filter_by(doctor_id=doctor_id).first().specialty_id
            specialty = Specialty.query.get(specialty_id)
            doctor = User.query.get(doctor_id)
            clinic = Clinic.query.get_or_404(1)  # Sử dụng clinic_id=1 cố định
            date_str = request.form.get("selected_date")
            time_str = request.form.get("selected_time")
            relatives = PatientProfile.query.filter_by(user_id=current_user.id).all()

            return render_template(
                "layout/appointment_confirm.html",
                specialty=specialty,
                doctor=doctor,
                clinic=clinic,
                selected_date=date_str,
                selected_time=time_str,
                form=form,
                relatives=relatives
            )
    except Exception as e:
        flash(f"Lỗi khi đặt lịch: {str(e)}", "error")
        return redirect(url_for("appointments.book_appointment"))