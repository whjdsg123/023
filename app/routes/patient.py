from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.patient import patient
from app import db
from app.models import Patient, Registration, Consultation, MedicalRecord
from app.utils import generate_patient_id
from datetime import datetime, date


@patient.route('/')
@patient.route('/list')
@login_required
def list_patients():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    search = request.args.get('search', '')
    
    query = Patient.query.filter_by(is_active=True)
    
    if search:
        query = query.filter(
            Patient.name.contains(search) |
            Patient.medical_record_number.contains(search) |
            Patient.id_card_number.contains(search)
        )
    
    pagination = query.order_by(Patient.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('patient/list.html',
                          title='患者列表',
                          patients=pagination.items,
                          pagination=pagination,
                          search=search)


@patient.route('/<int:patient_id>')
@login_required
def view_patient(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    
    registrations = Registration.query.filter_by(patient_id=patient_id).order_by(
        Registration.created_at.desc()
    ).limit(10).all()
    
    consultations = Consultation.query.filter_by(patient_id=patient_id).order_by(
        Consultation.created_at.desc()
    ).limit(10).all()
    
    medical_records = MedicalRecord.query.filter_by(patient_id=patient_id).order_by(
        MedicalRecord.created_at.desc()
    ).limit(10).all()
    
    return render_template('patient/view.html',
                          title='患者详情',
                          patient=patient,
                          registrations=registrations,
                          consultations=consultations,
                          medical_records=medical_records)


@patient.route('/add', methods=['GET', 'POST'])
@login_required
def add_patient():
    if request.method == 'POST':
        medical_record_number = generate_patient_id()
        
        patient = Patient(
            medical_record_number=medical_record_number,
            id_card_number=request.form.get('id_card_number'),
            name=request.form.get('name'),
            gender=request.form.get('gender'),
            birth_date=datetime.strptime(request.form.get('birth_date'), '%Y-%m-%d').date() if request.form.get('birth_date') else None,
            phone=request.form.get('phone'),
            email=request.form.get('email'),
            address=request.form.get('address'),
            emergency_contact=request.form.get('emergency_contact'),
            emergency_phone=request.form.get('emergency_phone'),
            blood_type=request.form.get('blood_type'),
            allergies=request.form.get('allergies'),
            medical_history=request.form.get('medical_history'),
            insurance_type=request.form.get('insurance_type'),
            insurance_number=request.form.get('insurance_number'),
            patient_level=request.form.get('patient_level', '普通')
        )
        
        db.session.add(patient)
        db.session.commit()
        
        flash(f'患者 {patient.name} 添加成功，病历号：{patient.medical_record_number}', 'success')
        return redirect(url_for('patient.view_patient', patient_id=patient.id))
    
    return render_template('patient/add.html', title='添加患者')


@patient.route('/<int:patient_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_patient(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    
    if request.method == 'POST':
        patient.name = request.form.get('name')
        patient.gender = request.form.get('gender')
        if request.form.get('birth_date'):
            patient.birth_date = datetime.strptime(request.form.get('birth_date'), '%Y-%m-%d').date()
        patient.phone = request.form.get('phone')
        patient.email = request.form.get('email')
        patient.address = request.form.get('address')
        patient.emergency_contact = request.form.get('emergency_contact')
        patient.emergency_phone = request.form.get('emergency_phone')
        patient.blood_type = request.form.get('blood_type')
        patient.allergies = request.form.get('allergies')
        patient.medical_history = request.form.get('medical_history')
        patient.insurance_type = request.form.get('insurance_type')
        patient.insurance_number = request.form.get('insurance_number')
        patient.patient_level = request.form.get('patient_level', '普通')
        
        db.session.commit()
        
        flash('患者信息更新成功', 'success')
        return redirect(url_for('patient.view_patient', patient_id=patient.id))
    
    return render_template('patient/edit.html',
                          title='编辑患者',
                          patient=patient)


@patient.route('/<int:patient_id>/delete', methods=['POST'])
@login_required
def delete_patient(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    patient.is_active = False
    db.session.commit()
    
    flash(f'患者 {patient.name} 已删除', 'warning')
    return redirect(url_for('patient.list_patients'))


@patient.route('/search', methods=['GET', 'POST'])
@login_required
def search_patients():
    if request.method == 'POST':
        search = request.form.get('search', '')
        return redirect(url_for('patient.list_patients', search=search))
    
    return render_template('patient/search.html', title='搜索患者')
