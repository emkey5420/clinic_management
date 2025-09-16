from flask import Blueprint, render_template
from app.models import Clinic
index_bp = Blueprint('index', __name__, url_prefix='/')





@index_bp.route('/')
def home():
    clinics = Clinic.query.filter_by(id=1)
    return render_template('index.html',clinics = clinics)

@index_bp.route('/templateadmin')
def template_admin_test():

    return render_template('admin.html')