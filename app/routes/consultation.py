from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.consultation import consultation
from app import db
from app.models import Consultation, Registration, Patient, User, Prescription, Medicine, MedicalRecord, InsuranceBudget, InsuranceTransaction, DiseaseCategory
from app.utils import generate_consultation_id, generate_prescription_id, generate_notification_id, generate_insurance_transaction_id
from app.utils import check_insurance_budget_for_prescription, auto_freeze_insurance_budget, get_disease_category_by_diagnosis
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
    
    old_diagnosis = consultation.diagnosis
    
    consultation.chief_complaint = request.form.get('chief_complaint')
    consultation.present_illness = request.form.get('present_illness')
    consultation.past_history = request.form.get('past_history')
    consultation.physical_examination = request.form.get('physical_examination')
    consultation.diagnosis = request.form.get('diagnosis')
    consultation.treatment_plan = request.form.get('treatment_plan')
    consultation.notes = request.form.get('notes')
    
    db.session.commit()
    
    new_diagnosis = consultation.diagnosis
    if new_diagnosis and (not old_diagnosis or old_diagnosis != new_diagnosis):
        patient = consultation.patient
        if patient and patient.insurance_type:
            disease_category = get_disease_category_by_diagnosis(new_diagnosis)
            if disease_category:
                budget, message = auto_freeze_insurance_budget(
                    patient_id=patient.id,
                    disease_category_id=disease_category.id
                )
                if budget:
                    flash(message, 'info')
    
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
        medicine_ids = request.form.getlist('medicine_id[]')
        dosages = request.form.getlist('dosage[]')
        frequencies = request.form.getlist('frequency[]')
        durations = request.form.getlist('duration[]')
        quantities = request.form.getlist('quantity[]')
        
        total_amount = 0
        insurance_amount = 0
        prescription_items = []
        
        for i in range(len(medicine_ids)):
            if medicine_ids[i]:
                medicine = Medicine.query.get(medicine_ids[i])
                if medicine:
                    quantity = int(quantities[i]) if quantities[i] else 1
                    total_price = float(medicine.unit_price) * quantity
                    
                    item_insurance = 0
                    if medicine.is_insurance:
                        item_insurance = total_price * float(medicine.insurance_ratio)
                    
                    prescription_items.append({
                        'medicine': medicine,
                        'dosage': dosages[i],
                        'frequency': frequencies[i],
                        'duration': durations[i],
                        'quantity': quantity,
                        'total_price': total_price,
                        'insurance': item_insurance
                    })
                    
                    total_amount += total_price
                    insurance_amount += item_insurance
        
        patient = consultation.patient
        insurance_check_passed = True
        insurance_message = ''
        
        if patient and patient.insurance_type and insurance_amount > 0:
            budget_check = check_insurance_budget_for_prescription(
                patient_id=patient.id,
                insurance_amount=insurance_amount
            )
            
            if not budget_check['available']:
                insurance_check_passed = False
                insurance_message = budget_check['message']
                
                flash(f'医保预算校验失败！{insurance_message}', 'danger')
                
                return render_template('consultation/add_prescription.html',
                                      title='开具处方',
                                      consultation=consultation,
                                      medicines=Medicine.query.filter_by(is_active=True).all(),
                                      budget_check=budget_check,
                                      preview_items=prescription_items,
                                      preview_total=total_amount,
                                      preview_insurance=insurance_amount)
        
        prescription_number = generate_prescription_id()
        
        prescription = Prescription(
            prescription_number=prescription_number,
            consultation_id=consultation.id,
            patient_id=consultation.patient_id,
            doctor_id=current_user.id,
            prescription_type=request.form.get('prescription_type', '西药'),
            status='待审核',
            total_amount=total_amount,
            insurance_amount=insurance_amount,
            self_pay_amount=total_amount - insurance_amount,
            notes=request.form.get('notes')
        )
        
        db.session.add(prescription)
        db.session.flush()
        
        from app.models import PrescriptionItem
        
        for item_data in prescription_items:
            item = PrescriptionItem(
                prescription_id=prescription.id,
                medicine_id=item_data['medicine'].id,
                dosage=item_data['dosage'],
                frequency=item_data['frequency'],
                duration=item_data['duration'],
                quantity=item_data['quantity'],
                unit=item_data['medicine'].unit,
                unit_price=item_data['medicine'].unit_price,
                total_price=item_data['total_price'],
                is_insurance=item_data['medicine'].is_insurance,
                insurance_ratio=item_data['medicine'].insurance_ratio
            )
            db.session.add(item)
        
        db.session.commit()
        
        if patient and patient.insurance_type and insurance_amount > 0:
            active_budgets = InsuranceBudget.query.filter_by(
                patient_id=patient.id,
                status='正常'
            ).all()
            
            remaining_to_deduct = insurance_amount
            
            for budget in active_budgets:
                if remaining_to_deduct <= 0:
                    break
                
                available = float(budget.remaining_amount) - float(budget.frozen_amount)
                if available <= 0:
                    continue
                
                deduct_amount = min(remaining_to_deduct, available)
                
                if budget.is_frozen and float(budget.frozen_amount) >= deduct_amount:
                    budget.unfreeze_budget(deduct_amount)
                
                budget.use_budget(deduct_amount)
                
                transaction = InsuranceTransaction(
                    transaction_number=generate_insurance_transaction_id(),
                    budget_id=budget.id,
                    transaction_type='处方扣费',
                    amount=deduct_amount,
                    balance_before=float(budget.remaining_amount) + deduct_amount,
                    balance_after=float(budget.remaining_amount),
                    related_type='prescription',
                    related_id=prescription.id,
                    description=f'处方 {prescription_number} 扣费',
                    operator_id=current_user.id
                )
                db.session.add(transaction)
                
                remaining_to_deduct -= deduct_amount
            
            db.session.commit()
        
        flash(f'处方 {prescription_number} 已创建，医保扣费：{insurance_amount:.2f}元', 'success')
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
