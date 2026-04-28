from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.discharge import discharge
from app import db
from app.models import Discharge, Hospitalization, Patient, User, InsuranceBudget, MedicalRecord
from app.utils import generate_discharge_id, generate_notification_id, generate_serial_number
from datetime import datetime, date


@discharge.route('/')
@discharge.route('/list')
@login_required
def list_discharges():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status', '')
    
    query = Discharge.query
    
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(Discharge.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    statuses = ['待结算', '结算中', '已结算', '已取消']
    
    return render_template('discharge/list.html',
                          title='出院列表',
                          discharges=pagination.items,
                          pagination=pagination,
                          statuses=statuses,
                          current_status=status)


@discharge.route('/<int:discharge_id>')
@login_required
def view_discharge(discharge_id):
    discharge = Discharge.query.get_or_404(discharge_id)
    
    return render_template('discharge/view.html',
                          title='出院详情',
                          discharge=discharge)


@discharge.route('/add', methods=['GET', 'POST'])
@login_required
def add_discharge():
    if request.method == 'POST':
        hospitalization_id = request.form.get('hospitalization_id')
        hospitalization = Hospitalization.query.get(hospitalization_id)
        
        if not hospitalization:
            flash('住院记录不存在', 'danger')
            return redirect(url_for('discharge.add_discharge'))
        
        discharge_number = generate_discharge_id()
        
        total_amount = float(request.form.get('total_amount', hospitalization.total_amount or 0))
        insurance_amount = float(request.form.get('insurance_amount', hospitalization.insurance_amount or 0))
        discount_amount = float(request.form.get('discount_amount', 0))
        
        self_pay_amount = total_amount - insurance_amount - discount_amount
        
        discharge = Discharge(
            discharge_number=discharge_number,
            hospitalization_id=hospitalization_id,
            patient_id=hospitalization.patient_id,
            discharge_type=request.form.get('discharge_type', '正常出院'),
            discharge_reason=request.form.get('discharge_reason'),
            discharge_diagnosis=request.form.get('discharge_diagnosis'),
            discharge_summary=request.form.get('discharge_summary'),
            follow_up_instructions=request.form.get('follow_up_instructions'),
            next_appointment_date=datetime.strptime(request.form.get('next_appointment_date'), '%Y-%m-%d').date() if request.form.get('next_appointment_date') else None,
            status='待结算',
            total_amount=total_amount,
            insurance_amount=insurance_amount,
            self_pay_amount=self_pay_amount,
            discount_amount=discount_amount,
            discharge_time=datetime.utcnow()
        )
        
        db.session.add(discharge)
        db.session.commit()
        
        hospitalization.status = '已出院'
        hospitalization.discharge_time = datetime.utcnow()
        hospitalization.discharge_diagnosis = request.form.get('discharge_diagnosis')
        hospitalization.discharge_summary = request.form.get('discharge_summary')
        
        db.session.commit()
        
        if discharge.insurance_amount > 0:
            active_budget = InsuranceBudget.query.filter_by(
                patient_id=hospitalization.patient_id,
                status='正常'
            ).first()
            
            if active_budget:
                available = float(active_budget.remaining_amount) - float(active_budget.frozen_amount)
                if available < discharge.insurance_amount:
                    flash(f'医保预算不足！剩余额度：{available:.2f}元，出院医保金额：{discharge.insurance_amount:.2f}元', 'warning')
                else:
                    active_budget.use_budget(discharge.insurance_amount)
                    
                    from app.models import InsuranceTransaction
                    from app.utils import generate_insurance_transaction_id
                    
                    transaction = InsuranceTransaction(
                        transaction_number=generate_insurance_transaction_id(),
                        budget_id=active_budget.id,
                        transaction_type='出院结算',
                        amount=discharge.insurance_amount,
                        balance_before=active_budget.remaining_amount + discharge.insurance_amount,
                        balance_after=active_budget.remaining_amount,
                        related_type='discharge',
                        related_id=discharge.id,
                        description=f'出院结算扣费：{discharge_number}',
                        operator_id=current_user.id
                    )
                    db.session.add(transaction)
                    db.session.commit()
        
        medical_record = MedicalRecord(
            record_number=generate_serial_number('MR'),
            patient_id=hospitalization.patient_id,
            hospitalization_id=hospitalization.id,
            record_type='住院病历',
            content=f"""出院诊断：{discharge.discharge_diagnosis or ''}

出院小结：{discharge.discharge_summary or ''}

随访医嘱：{discharge.follow_up_instructions or ''}

下次复诊日期：{discharge.next_appointment_date or '无'}""",
            summary=discharge.discharge_diagnosis
        )
        db.session.add(medical_record)
        db.session.commit()
        
        flash(f'出院登记成功，出院单号：{discharge_number}', 'success')
        return redirect(url_for('discharge.view_discharge', discharge_id=discharge.id))
    
    hospitalizations = Hospitalization.query.filter_by(status='住院中').all()
    
    return render_template('discharge/add.html',
                          title='出院登记',
                          hospitalizations=hospitalizations)


@discharge.route('/<int:discharge_id>/settle', methods=['POST'])
@login_required
def settle_discharge(discharge_id):
    discharge = Discharge.query.get_or_404(discharge_id)
    
    if discharge.status not in ['待结算', '结算中']:
        flash('只有待结算或结算中状态的出院可以结算', 'warning')
        return redirect(url_for('discharge.view_discharge', discharge_id=discharge.id))
    
    actual_paid = float(request.form.get('actual_paid', discharge.self_pay_amount))
    
    discharge.status = '已结算'
    discharge.is_settled = True
    discharge.settled_at = datetime.utcnow()
    discharge.settled_by = current_user.id
    discharge.actual_paid = actual_paid
    
    db.session.commit()
    
    from app.models import Notification
    
    notification = Notification(
        notification_number=generate_notification_id(),
        notification_type='出院结算',
        title=f'出院结算完成：{discharge.discharge_number}',
        content=f'您的出院结算已完成。总金额：{discharge.total_amount:.2f}元，医保报销：{discharge.insurance_amount:.2f}元，自付金额：{discharge.actual_paid:.2f}元。',
        patient_id=discharge.patient_id,
        recipient_type='患者',
        send_via_app=True,
        status='待发送',
        related_type='discharge',
        related_id=discharge.id
    )
    db.session.add(notification)
    db.session.commit()
    
    flash('出院结算已完成', 'success')
    return redirect(url_for('discharge.view_discharge', discharge_id=discharge.id))


@discharge.route('/hospitalization/<int:hospitalization_id>')
@login_required
def view_hospitalization(hospitalization_id):
    hospitalization = Hospitalization.query.get_or_404(hospitalization_id)
    
    return render_template('discharge/hospitalization_view.html',
                          title='住院详情',
                          hospitalization=hospitalization)
