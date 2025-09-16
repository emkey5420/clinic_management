from flask_wtf import FlaskForm
from wtforms import StringField, SelectField, DateField, TextAreaField
from wtforms.validators import DataRequired, Email, Optional

class ConfirmAppointmentForm(FlaskForm):
    full_name = StringField('Họ và Tên', validators=[DataRequired()])
    gender = SelectField('Giới Tính', choices=[('male', 'Nam'), ('female', 'Nữ'), ('other', 'Khác')], validators=[DataRequired()])
    phone = StringField('Số Điện Thoại', validators=[DataRequired()])
    email = StringField('Email', validators=[Optional(), Email()])
    dob = DateField('Ngày Sinh', validators=[DataRequired()], render_kw={'max': None})
    address = StringField('Địa Chỉ', validators=[DataRequired()])
    note = TextAreaField('Ghi Chú', validators=[Optional()])