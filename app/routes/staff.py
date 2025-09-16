from datetime import datetime, timedelta, date
from flask import Blueprint, render_template, request, flash, redirect, url_for, jsonify
from flask_login import login_required, current_user
from sqlalchemy import func, or_, and_, case, distinct
from sqlalchemy.orm import joinedload
from sqlalchemy.sql.functions import current_date
from decimal import Decimal, InvalidOperation
import uuid, hashlib, hmac, json, requests

from app.extensions import db
from app.models.models import (
    User, UserProfile, PatientProfile, Appointment,
    MedicalRecord, Prescription, Medicine, PrescriptionDetail,
    Invoice, InvoiceDetail, ServiceType, DoctorClinic
)

staff_bp = Blueprint('staff', __name__, url_prefix='/staff')


# ------------------------------------------
# Helper Functions for Staff
# ------------------------------------------
def validate_staff_access():
    """Xác thực chỉ staff mới có quyền truy cập"""
    if current_user.role != 'staff':
        flash('Bạn không có quyền truy cập chức năng này', 'danger')
        return False
    return True


@staff_bp.route('/dashboard')
@staff_bp.route('/')
@login_required
def dashboard():
    if current_user.role != 'staff':
        flash('Bạn không có quyền truy cập', 'danger')
        return redirect(url_for('index.home'))

    today = datetime.now().date()
    today_str = today.strftime('%d/%m/%Y')
    today_iso = today.strftime('%Y-%m-%d')

    # Thống kê đơn giản
    pending_invoices = Invoice.query.filter_by(payment_status='pending').count()

    # Hóa đơn hôm nay (chỉ tính đã thanh toán)
    today_invoices = Invoice.query.filter(
        func.date(Invoice.created_at) == today,
        Invoice.payment_status == 'paid'  # Thêm điều kiện này
    ).count()

    # Bệnh nhân mới (ví dụ: trong 7 ngày)
    new_patients = PatientProfile.query.filter(
        PatientProfile.created_at >= today - timedelta(days=7)
    ).count()

    # Lịch hẹn hôm nay
    today_appointments = Appointment.query.filter(
        func.date(Appointment.start_time) == today
    ).options(
        joinedload(Appointment.patient),
        joinedload(Appointment.doctor).joinedload(User.profile)
    ).order_by(Appointment.start_time).all()

    # Doanh thu 7 ngày gần đây (chỉ tính đã thanh toán)
    revenue_data = []
    revenue_labels = []
    for i in range(6, -1, -1):
        date = today - timedelta(days=i)
        # Chỉ tính các hóa đơn đã thanh toán
        total = db.session.query(func.sum(Invoice.total_amount)).filter(
            func.date(Invoice.created_at) == date,
            Invoice.payment_status == 'paid'  # Thêm điều kiện này
        ).scalar() or 0
        revenue_data.append(float(total))
        revenue_labels.append(date.strftime('%d/%m'))

    # Doanh thu hôm nay (chỉ tính đã thanh toán)
    today_revenue = db.session.query(func.sum(Invoice.total_amount)).filter(
        func.date(Invoice.created_at) == today,
        Invoice.payment_status == 'paid'  # Thêm điều kiện này
    ).scalar() or 0

    return render_template('staff/dashboard.html',
                           pending_invoices=pending_invoices,
                           today_invoices=today_invoices,
                           new_patients=new_patients,
                           recent_invoices=Invoice.query.filter(
                               Invoice.payment_status == 'paid'  # Chỉ hiển thị đã thanh toán
                           ).order_by(Invoice.created_at.desc()).limit(5).all(),
                           today_appointments=today_appointments,
                           today_revenue=today_revenue,  # Sử dụng giá trị mới
                           today=today_str,
                           today_iso=today_iso,
                           revenue_labels=revenue_labels,
                           revenue_data=revenue_data)


def create_invoice_from_record(record_id):
    record = MedicalRecord.query.options(
        joinedload(MedicalRecord.appointment).joinedload(Appointment.clinic),
        joinedload(MedicalRecord.prescriptions).joinedload(Prescription.details).joinedload(PrescriptionDetail.medicine)
    ).get_or_404(record_id)

    if not record.patient:
        raise ValueError("Hồ sơ không có thông tin bệnh nhân")

    if record.invoice:
        return record.invoice

    try:
        # Tạo hóa đơn mới
        invoice = Invoice(
            code=f"INV-{datetime.now().strftime('%Y%m%d')}-{record.id:04d}",
            record_id=record.id,
            patient_id=record.patient.id,
            total_amount=0,
            discount=0,
            paid_amount=0,
            payment_status='pending',
            created_by=current_user.id
        )
        db.session.add(invoice)
        db.session.flush()

        # Thêm chi tiết hóa đơn
        total_amount = 0
        details = []

        # 1. Phí khám (nếu có)
        doctor_clinic = DoctorClinic.query.filter_by(
            doctor_id=record.doctor_id
        ).first()

        if doctor_clinic:
            service = ServiceType.query.filter_by(name='Phí khám bệnh').first()
            if not service:
                service = ServiceType(
                    name='Phí khám bệnh',
                    price=doctor_clinic.fee,
                    description='Phí khám theo quy định'
                )
                db.session.add(service)
                db.session.flush()

            details.append({
                'type': 'service',
                'service_id': service.id,
                'quantity': 1,
                'unit_price': doctor_clinic.fee,
                'note': 'Phí khám bệnh'
            })
            total_amount += doctor_clinic.fee


             

        # 2. Thuốc (nếu có)
        for prescription in record.prescriptions:
            for detail in prescription.details:
                item_total = detail.quantity * detail.medicine.price
                details.append({
                    'type': 'medicine',
                    'medicine_id': detail.medicine.id,
                    'quantity': detail.quantity,
                    'unit_price': detail.medicine.price,
                    'note': f"{detail.medicine.name} - {detail.morning_dose}/{detail.afternoon_dose}/{detail.evening_dose}/{detail.night_dose}"
                })
                total_amount += item_total

        # Lưu chi tiết hóa đơn
        for item in details:
            if item['type'] == 'service':
                db.session.add(InvoiceDetail(
                    invoice_id=invoice.id,
                    service_type_id=item['service_id'],
                    quantity=item['quantity'],
                    unit_price=item['unit_price'],
                    note=item['note']
                ))
            else:
                db.session.add(InvoiceDetail(
                    invoice_id=invoice.id,
                    medicine_id=item['medicine_id'],
                    quantity=item['quantity'],
                    unit_price=item['unit_price'],
                    note=item['note']
                ))

        # Cập nhật tổng tiền
        invoice.total_amount = total_amount
        db.session.commit()

        return invoice

    except Exception as e:
        db.session.rollback()
        raise e


@staff_bp.route('/medical-records/<int:record_id>/create-invoice', methods=['POST'])
@login_required
def manual_create_invoice(record_id):
    record = MedicalRecord.query.get_or_404(record_id)

    if record.invoice:
        flash('Hồ sơ đã có hóa đơn', 'warning')
    else:
        invoice = create_invoice_from_record(record.id)
        flash('Đã tạo hóa đơn thành công', 'success')

    return redirect(url_for('staff.medical_record_detail', record_id=record_id))


# ------------------------------------------
# Invoice & Payment Management
# ------------------------------------------
@staff_bp.route('/invoices')
@login_required
def invoices():
    if not validate_staff_access():
        return redirect(url_for('main.index'))

    # Lấy các tham số filter
    status = request.args.get('status', 'all')
    patient_name = request.args.get('patient_name', '').strip()
    doctor_name = request.args.get('doctor_name', '').strip()
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')
    page = request.args.get('page', 1, type=int)

    # Base query - sửa lại để trả về đối tượng Invoice thay vì Row
    query = Invoice.query.options(
        joinedload(Invoice.record).joinedload(MedicalRecord.patient),
        joinedload(Invoice.record).joinedload(MedicalRecord.doctor).joinedload(User.profile)
    )

    # Áp dụng các filter
    if status != 'all':
        query = query.filter(Invoice.payment_status == status)

    if patient_name:
        query = query.join(MedicalRecord).join(PatientProfile).filter(
            PatientProfile.full_name.ilike(f'%{patient_name}%')
        )

    if doctor_name:
        query = query.join(MedicalRecord).join(User).join(UserProfile).filter(
            UserProfile.full_name.ilike(f'%{doctor_name}%')
        )

    if date_from:
        query = query.filter(Invoice.created_at >= datetime.strptime(date_from, '%Y-%m-%d'))

    if date_to:
        query = query.filter(Invoice.created_at <= datetime.strptime(date_to + ' 23:59:59', '%Y-%m-%d %H:%M:%S'))

    # Sắp xếp và phân trang
    invoices = query.order_by(
        Invoice.created_at.desc()
    ).paginate(page=page, per_page=10)

    return render_template('staff/invoices/list.html',
                         invoices=invoices,
                         status=status,
                         patient_name=patient_name,
                         doctor_name=doctor_name,
                         date_from=date_from,
                         date_to=date_to)


@staff_bp.route('/invoices/<int:invoice_id>')
@login_required
def invoice_detail(invoice_id):
    if not validate_staff_access():
        return redirect(url_for('main.index'))

    invoice = Invoice.query.options(
        joinedload(Invoice.record).joinedload(MedicalRecord.patient),
        joinedload(Invoice.record).joinedload(MedicalRecord.doctor).joinedload(User.profile),
        joinedload(Invoice.details).joinedload(InvoiceDetail.service),
        joinedload(Invoice.details).joinedload(InvoiceDetail.medicine)
    ).get_or_404(invoice_id)

    # Tính số tiền còn lại phải thanh toán
    remaining_amount = invoice.total_amount - invoice.paid_amount - invoice.discount

    return render_template('staff/invoices/detail.html',
                           invoice=invoice,
                           remaining_amount=remaining_amount)





@staff_bp.route('/invoices/<int:invoice_id>/pay', methods=['POST'])
@login_required
def pay_invoice(invoice_id):
    if not validate_staff_access():
        return redirect(url_for('main.index'))

    invoice = Invoice.query.get_or_404(invoice_id)

    raw_amount = request.form.get('amount')
    payment_method = request.form.get('payment_method')
    note = request.form.get('note', '').strip()

    print(f"[PAY] Nhận request thanh toán cho Invoice #{invoice.id}")
    print(f"[PAY] raw_amount={raw_amount}, method={payment_method}, note={note}")

    # Chuyển đổi sang Decimal an toàn
    try:
        amount = Decimal(raw_amount)
        print(f"[PAY] Parse Decimal thành công: amount={amount}")
    except (InvalidOperation, TypeError):
        print(f"[PAY][ERROR] Không parse được số tiền: raw_amount={raw_amount}")
        flash('Số tiền thanh toán không hợp lệ', 'danger')
        return redirect(url_for('staff.invoice_detail', invoice_id=invoice_id))

    # Tính số tiền còn lại phải thanh toán
    remaining_amount = invoice.total_amount - invoice.paid_amount - invoice.discount

    # Kiểm tra số tiền thanh toán
    if amount <= 0:
        print(f"[PAY][ERROR] Số tiền <= 0: {amount}")
        flash('Số tiền thanh toán phải lớn hơn 0', 'danger')
        return redirect(url_for('staff.invoice_detail', invoice_id=invoice_id))

    if amount > remaining_amount:
        print(f"[PAY][ERROR] Số tiền vượt quá số tiền còn lại: {amount} > {remaining_amount}")
        flash(f'Số tiền thanh toán không được vượt quá số tiền còn lại ({remaining_amount:,.0f} VND)', 'danger')
        return redirect(url_for('staff.invoice_detail', invoice_id=invoice_id))

    try:
        before_paid = invoice.paid_amount or Decimal(0)
        invoice.paid_amount = before_paid + amount
        invoice.payment_method = payment_method

        print(f"[PAY] Trước thanh toán: paid_amount={before_paid}")
        print(f"[PAY] Sau thanh toán: paid_amount={invoice.paid_amount}")

        # Tính toán lại trạng thái
        total_paid = invoice.paid_amount
        total_due = (invoice.total_amount or Decimal(0)) - (invoice.discount or Decimal(0))

        print(f"[PAY] total_due={total_due}, total_paid={total_paid}")

        if total_paid >= total_due:
            invoice.payment_status = 'paid'
        elif total_paid > 0:
            invoice.payment_status = 'partial'
        else:
            invoice.payment_status = 'pending'

        print(f"[PAY] Trạng thái mới: {invoice.payment_status}")

        db.session.commit()
        print(f"[PAY] Commit DB thành công cho Invoice #{invoice.id}")

        flash(f'Đã thanh toán {amount:,.0f} VND thành công', 'success')
        return redirect(url_for('staff.print_invoice', invoice_id=invoice_id))

    except Exception as e:
        db.session.rollback()
        print(f"[PAY][ERROR] Lỗi khi commit DB: {str(e)}")
        flash(f'Lỗi khi thanh toán: {str(e)}', 'danger')
        return redirect(url_for('staff.invoice_detail', invoice_id=invoice_id))



@staff_bp.route('/invoices/<int:invoice_id>/print')
@login_required
def print_invoice(invoice_id):


    invoice = Invoice.query.options(
        joinedload(Invoice.record).joinedload(MedicalRecord.patient),
        joinedload(Invoice.record).joinedload(MedicalRecord.doctor).joinedload(User.profile),
        joinedload(Invoice.details).joinedload(InvoiceDetail.service),
        joinedload(Invoice.details).joinedload(InvoiceDetail.medicine)
    ).get_or_404(invoice_id)

    return render_template('staff/invoices/print.html',
                           invoice=invoice)


# ------------------------------------------
# Online Payment Integration
# ------------------------------------------
@staff_bp.route('/invoices/<int:invoice_id>/pay-online', methods=['POST'])
@login_required
def pay_online(invoice_id):
    if not validate_staff_access():
        return redirect(url_for('main.index'))

    invoice = Invoice.query.get_or_404(invoice_id)
    gateway = request.form.get('gateway')

    try:
        remaining_amount = invoice.total_amount - invoice.paid_amount - invoice.discount
        if remaining_amount <= 0:
            flash('Hóa đơn đã được thanh toán đủ', 'warning')
            return redirect(url_for('staff.invoice_detail', invoice_id=invoice_id))

        if gateway == 'vnpay':
            payment_url = create_vnpay_payment_url(invoice, remaining_amount)
            print(f"VNPay URL: {payment_url}")  # Debug log
            return redirect(payment_url)
        elif gateway == 'momo':
            payment_url = create_momo_payment_url(invoice, remaining_amount)
            print(f"MoMo URL: {payment_url}")  # Debug log
            if not payment_url:
                flash('Không thể tạo URL thanh toán MoMo', 'danger')
                return redirect(url_for('staff.invoice_detail', invoice_id=invoice_id))
            return redirect(payment_url)
        else:
            flash('Phương thức thanh toán không hợp lệ', 'danger')
            return redirect(url_for('staff.invoice_detail', invoice_id=invoice_id))

    except Exception as e:
        print(f"Error in pay_online: {str(e)}")  # Debug log
        flash(f'Lỗi khi khởi tạo thanh toán: {str(e)}', 'danger')
        return redirect(url_for('staff.invoice_detail', invoice_id=invoice_id))

@staff_bp.route('/payment/vnpay/return')
def vnpay_return():
    # Xử lý callback từ VNPay sau khi thanh toán
    try:
        # Lấy thông tin từ query parameters
        vnp_Amount = request.args.get('vnp_Amount', type=int) / 100  # Chuyển từ VND sang số
        vnp_TxnRef = request.args.get('vnp_TxnRef')  # Mã hóa đơn
        vnp_ResponseCode = request.args.get('vnp_ResponseCode')  # Mã phản hồi

        # Tìm hóa đơn
        invoice = Invoice.query.filter_by(code=vnp_TxnRef).first()
        if not invoice:
            flash('Không tìm thấy hóa đơn', 'danger')
            return redirect(url_for('staff.invoices'))

        # Kiểm tra mã phản hồi
        if vnp_ResponseCode == '00':  # Thành công
            # Cập nhật hóa đơn
            invoice.paid_amount += vnp_Amount
            total_paid = invoice.paid_amount
            total_due = invoice.total_amount - invoice.discount

            if total_paid >= total_due:
                invoice.payment_status = 'paid'
            elif total_paid > 0:
                invoice.payment_status = 'partial'

            invoice.payment_method = 'vnpay'
            db.session.commit()

            flash('Thanh toán qua VNPay thành công', 'success')
            return redirect(url_for('staff.print_invoice', invoice_id=invoice.id))
        else:
            flash('Thanh toán không thành công', 'danger')
            return redirect(url_for('staff.invoice_detail', invoice_id=invoice.id))

    except Exception as e:
        flash(f'Lỗi khi xử lý thanh toán: {str(e)}', 'danger')
        return redirect(url_for('staff.invoices'))


@staff_bp.route('/payment/momo/return')
def momo_return():
    """Xử lý callback từ MoMo sau khi thanh toán"""
    try:
        # Lấy thông tin từ query parameters
        partner_code = request.args.get('partnerCode')
        order_id = request.args.get('orderId')
        request_id = request.args.get('requestId')
        amount = Decimal(request.args.get('amount', 0))
        order_info = request.args.get('orderInfo')
        order_type = request.args.get('orderType')
        trans_id = request.args.get('transId')
        result_code = request.args.get('resultCode')
        message = request.args.get('message')
        pay_type = request.args.get('payType')
        response_time = request.args.get('responseTime')
        extra_data = request.args.get('extraData')
        signature = request.args.get('signature')

        # Kiểm tra signature (bỏ qua trong ví dụ này, nên triển khai trong production)

        # Tìm hóa đơn từ orderInfo (chứa mã hóa đơn)
        invoice_code = order_info.split()[-1]  # Lấy phần cuối của orderInfo
        invoice = Invoice.query.filter_by(code=invoice_code).first()

        if not invoice:
            flash('Không tìm thấy hóa đơn', 'danger')
            return redirect(url_for('staff.invoices'))

        # Kiểm tra mã phản hồi
        if result_code == '0':  # Thành công
            # Cập nhật hóa đơn
            invoice.paid_amount += amount
            total_paid = invoice.paid_amount
            total_due = invoice.total_amount - invoice.discount

            if total_paid >= total_due:
                invoice.payment_status = 'paid'
            elif total_paid > 0:
                invoice.payment_status = 'partial'

            invoice.payment_method = 'momo'
            db.session.commit()

            flash('Thanh toán qua MoMo thành công', 'success')
            return redirect(url_for('staff.print_invoice', invoice_id=invoice.id))
        else:
            flash(f'Thanh toán không thành công: {message}', 'danger')
            return redirect(url_for('staff.invoice_detail', invoice_id=invoice.id))

    except Exception as e:
        flash(f'Lỗi khi xử lý thanh toán: {str(e)}', 'danger')
        return redirect(url_for('staff.invoices'))

# ------------------------------------------
# Helper Functions for Payment Gateways
# ------------------------------------------
def create_vnpay_payment_url(invoice, amount):
    """Tạo URL thanh toán VNPay"""
    # Cấu hình từ hệ thống
    vnp_url = "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html"
    vnp_tmn_code = "YOUR_VNPAY_TMN_CODE"
    vnp_hash_secret = "YOUR_VNPAY_HASH_SECRET"
    vnp_return_url = url_for('staff.vnpay_return', _external=True)

    # Tạo các tham số
    vnp_params = {
        'vnp_Version': '2.1.0',
        'vnp_Command': 'pay',
        'vnp_TmnCode': vnp_tmn_code,
        'vnp_Amount': str(int(amount * 100)),  # VNPay yêu cầu số tiền nhân 100
        'vnp_CurrCode': 'VND',
        'vnp_TxnRef': invoice.code,
        'vnp_OrderInfo': f'Thanh toan hoa don {invoice.code}',
        'vnp_OrderType': 'billpayment',
        'vnp_Locale': 'vn',
        'vnp_ReturnUrl': vnp_return_url,
        'vnp_IpAddr': request.remote_addr,
        'vnp_CreateDate': datetime.now().strftime('%Y%m%d%H%M%S')
    }

    # Sắp xếp tham số theo thứ tự alphabet
    vnp_params_sorted = sorted(vnp_params.items(), key=lambda x: x[0])

    # Tạo chuỗi dữ liệu để hash
    query_string = '&'.join([f'{k}={v}' for k, v in vnp_params_sorted if v is not None and v != ''])

    # Tạo secure hash
    import hmac
    import hashlib
    secure_hash = hmac.new(
        vnp_hash_secret.encode('utf-8'),
        query_string.encode('utf-8'),
        hashlib.sha512
    ).hexdigest()

    # Tạo URL thanh toán hoàn chỉnh
    payment_url = f"{vnp_url}?{query_string}&vnp_SecureHash={secure_hash}"
    return payment_url


def create_momo_payment_url(invoice, amount):
    """Tạo URL thanh toán MoMo"""

    MOMO_API_ENDPOINT = "https://test-payment.momo.vn/v2/gateway/api/create"
    MOMO_PARTNER_CODE = "YOUR_MOMO_PARTNER_CODE"
    MOMO_ACCESS_KEY = "YOUR_MOMO_ACCESS_KEY"
    MOMO_SECRET_KEY = "YOUR_MOMO_SECRET_KEY"
    MOMO_RETURN_URL = url_for('staff.momo_return', _external=True)
    try:
        # Tạo requestId và orderId duy nhất
        request_id = str(uuid.uuid4())
        order_id = str(uuid.uuid4())

        # Tạo raw signature
        raw_signature = f"accessKey={MOMO_ACCESS_KEY}" \
                        f"&amount={int(amount)}" \
                        f"&extraData=" \
                        f"&ipnUrl={MOMO_RETURN_URL}" \
                        f"&orderId={order_id}" \
                        f"&orderInfo=Thanh toan hoa don {invoice.code}" \
                        f"&partnerCode={MOMO_PARTNER_CODE}" \
                        f"&redirectUrl={MOMO_RETURN_URL}" \
                        f"&requestId={request_id}" \
                        f"&requestType=captureWallet"

        # Tạo signature
        signature = hmac.new(
            MOMO_SECRET_KEY.encode('utf-8'),
            raw_signature.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

        # Tạo request body
        request_body = {
            "partnerCode": MOMO_PARTNER_CODE,
            "partnerName": "Your Clinic Name",
            "storeId": "YourStoreId",
            "requestId": request_id,
            "amount": str(int(amount)),
            "orderId": order_id,
            "orderInfo": f"Thanh toan hoa don {invoice.code}",
            "redirectUrl": MOMO_RETURN_URL,
            "ipnUrl": MOMO_RETURN_URL,
            "lang": "vi",
            "extraData": "",
            "requestType": "captureWallet",
            "signature": signature
        }

        print(f"Sending request to MoMo API: {json.dumps(request_body)}")

        # Gọi API MoMo
        response = requests.post(
            MOMO_API_ENDPOINT,
            json=request_body,
            headers={'Content-Type': 'application/json'}
        )

        print(f"MoMo API response: {response.status_code} - {response.text}")

        if response.status_code == 200:
            result = response.json()
            if result.get('resultCode') == 0:
                return result.get('payUrl')
            else:
                raise Exception(f"MoMo error: {result.get('message')}")
        else:
            raise Exception(f"MoMo API error: {response.text}")

    except Exception as e:
        print(f"Error creating MoMo URL: {str(e)}")
        raise e