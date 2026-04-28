from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.consultation import consultation
from app import db
from app.models import Consultation, Registration, Patient, User, Prescription, Medicine, MedicalRecord, InsuranceBudget
from app.utils import generate_consultation_id, generate_prescription_id, generate_notification_id
from datetime import datetime, date


@consultation.route('/')
@consultation.route('/list')
@login_required
def list_consultations():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status', '')
    
    query = Consultation.query
    
    if status:
        query = query.filter_by(status=status)
    
    if current_user.has_role('医生'):
        query = query.filter_by(doctor_id=current_user.id)
    
    pagination = query.order_by(Consultation.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    statuses = ['进行中', '已完成', '已取消']
    
    return render_template('consultation/list.html',
                          title='就诊列表',
                          consultations=pagination.items,
                          pagination=pagination,
                          statuses=statuses,
                          current_status=status)


@consultation.route('/<int:consultation_id>')
@login_required
def view_consultation(consultation_id):
    consultation = Consultation.query.get_or_404(consultation_id)
    prescriptions = Prescription.query.filter_by(consultation_id=consultation_id).all()
    medical_record = MedicalRecord.query.filter_by(consultation_id=consultation_id).first()
    
    return render_template('consultation/view.html',
                          title='就诊详情',
                          consultation=consultation,
                          prescriptions=prescriptions,
                          medical_record=medical_record)


@consultation.route('/<int:consultation_id>/update', methods=['POST'])
@login_required
def update_consultation(consultation_id):
    consultation = Consultation.query.get_or_404(consultation_id)
    
    consultation.chief_complaint = request.form.get('chief_complaint')
    consultation.present_illness = request.form.get('present_illness')
    consultation.past_history = request.form.get('past_history')
    consultation.physical_examination = request.form.get('physical_examination')
    consultation.diagnosis = request.form.get('diagnosis')
    consultation.treatment_plan = request.form.get('treatment_plan')
    consultation.notes = request.form.get('notes')
    
    db.session.commit()
    
    flash('就诊记录已更新', 'success')
    return redirect(url_for('consultation.view_consultation', consultation_id=consultation.id))


@consultation.route('/<int:consultation_id>/complete', methods=['POST'])
@login_required
def complete_consultation(consultation_id):
    consultation = Consultation.query.get_or_404(consultation_id)
    
    if consultation.status != '进行中':
        flash('只有进行中的就诊可以完成', 'warning')
        return redirect(url_for('consultation.view_consultation', consultation_id=consultation.id))
    
    consultation.status = '已完成'
    consultation.end_time = datetime.utcnow()
    
    if consultation.registration:
        consultation.registration.status = '已完成'
    
    db.session.commit()
    
    from app.models import MedicalRecord
    from app.utils import generate_serial_number
    
    if not MedicalRecord.query.filter_by(consultation_id=consultation.id).first():
        medical_record = MedicalRecord(
            record_number=generate_serial_number('MR'),
            patient_id=consultation.patient_id,
            consultation_id=consultation.id,
            record_type='门诊病历',
            content=f"""主诉：{consultation.chief_complaint or ''}

现病史：{consultation.present_illness or ''}

既往史：{consultation.past_history or ''}

体格检查：{consultation.physical_examination or ''}

诊断：{consultation.diagnosis or ''}

治疗计划：{consultation.treatment_plan or ''}

备注：{consultation.notes or ''}""",
            summary=consultation.diagnosis
        )
        db.session.add(medical_record)
        db.session.commit()
    
    flash('就诊已完成，病历已归档', 'success')
    return redirect(url_for('consultation.view_consultation', consultation_id=consultation.id))


@consultation.route('/<int:consultation_id>/prescription/add', methods=['GET', 'POST'])
@login_required
def add_prescription(consultation_id):
    consultation = Consultation.query.get_or_404(consultation_id)
    
    if request.method == 'POST':
        prescription_number = generate_prescription_id()
        
        prescription = Prescription(
            prescription_number=prescription_number,
            consultation_id=consultation.id,
            patient_id=consultation.patient_id,
            doctor_id=current_user.id,
            prescription_type=request.form.get('prescription_type', '西药'),
            status='待审核',
            notes=request.form.get('notes')
        )
        
        db.session.add(prescription)
        db.session.commit()
        
        medicine_ids = request.form.getlist('medicine_id[]')
        dosages = request.form.getlist('dosage[]')
        frequencies = request.form.getlist('frequency[]')
        durations = request.form.getlist('duration[]')
        quantities = request.form.getlist('quantity[]')
        
        from app.models import PrescriptionItem
        
        total_amount = 0
        insurance_amount = 0
        
        for i in range(len(medicine_ids)):
            if medicine_ids[i]:
                medicine = Medicine.query.get(medicine_ids[i])
                if medicine:
                    quantity = int(quantities[i]) if quantities[i] else 1
                    total_price = float(medicine.unit_price) * quantity
                    
                    item = PrescriptionItem(
                        prescription_id=prescription.id,
                        medicine_id=medicine.id,
                        dosage=dosages[i],
                        frequency=frequencies[i],
                        duration=durations[i],
                        quantity=quantity,
                        unit=medicine.unit,
                        unit_price=medicine.unit_price,
                        total_price=total_price,
                        is_insurance=medicine.is_insurance,
                        insurance_ratio=medicine.insurance_ratio
                    )
                    
                    db.session.add(item)
                    total_amount += total_price
                    
                    if medicine.is_insurance:
                        insurance_amount += total_price * float(medicine.insurance_ratio)
        
        prescription.total_amount = total_amount
        prescription.insurance_amount = insurance_amount
        prescription.self_pay_amount = total_amount - insurance_amount
        
        db.session.commit()
        
        patient = consultation.patient
        if patient.insurance_type:
            active_budget = InsuranceBudget.query.filter_by(
                patient_id=patient.id,
                status='正常'
            ).first()
            
            if active_budget and insurance_amount > 0:
                available = float(active_budget.remaining_amount) - float(active_budget.frozen_amount)
                if available < insurance_amount:
                    flash(f'医保预算不足！剩余额度：{available:.2f}元，处方医保金额：{insurance_amount:.2f}元', 'danger')
                    return redirect(url_for('consultation.view_consultation', consultation_id=consultation.id))
        
        flash(f'处方 {prescription_number} 已创建', 'success')
        return redirect(url_for('consultation.view_consultation', consultation_id=consultation.id))
    
    medicines = Medicine.query.filter_by(is_active=True).all()
    
    return render_template('consultation/add_prescription.html',
                          title='开具处方',
                          consultation=consultation,
                          medicines=medicines)


@consultation.route('/prescription/<int:prescription_id>')
@login_required
def view_prescription(prescription_id):
    prescription = Prescription.query.get_or_404(prescription_id)
    
    return render_template('consultation/prescription_view.html',
                          title='处方详情',
                          prescription=prescription)
