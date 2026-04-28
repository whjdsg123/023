from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.examination import examination
from app import db
from app.models import Examination, Patient, User, Department, ExaminationType, Equipment
from app.utils import generate_examination_id, generate_notification_id
from datetime import datetime, date, time


@examination.route('/')
@examination.route('/list')
@login_required
def list_examinations():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status', '')
    
    query = Examination.query
    
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(Examination.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    statuses = ['待检查', '检查中', '已完成', '已取消']
    
    return render_template('examination/list.html',
                          title='检查列表',
                          examinations=pagination.items,
                          pagination=pagination,
                          statuses=statuses,
                          current_status=status)


@examination.route('/<int:examination_id>')
@login_required
def view_examination(examination_id):
    examination = Examination.query.get_or_404(examination_id)
    
    return render_template('examination/view.html',
                          title='检查详情',
                          examination=examination)


@examination.route('/add', methods=['GET', 'POST'])
@login_required
def add_examination():
    if request.method == 'POST':
        examination_number = generate_examination_id()
        
        examination_type_id = request.form.get('examination_type_id')
        examination_type = ExaminationType.query.get(examination_type_id)
        
        amount = float(request.form.get('amount', examination_type.default_price if examination_type else 0))
        
        examination = Examination(
            examination_number=examination_number,
            consultation_id=request.form.get('consultation_id') or None,
            patient_id=request.form.get('patient_id'),
            department_id=request.form.get('department_id') or None,
            examination_type_id=examination_type_id,
            equipment_id=request.form.get('equipment_id') or None,
            clinical_indication=request.form.get('clinical_indication'),
            status='待检查',
            priority=int(request.form.get('priority', 0)),
            scheduled_time=datetime.strptime(request.form.get('scheduled_time'), '%Y-%m-%d %H:%M') if request.form.get('scheduled_time') else None,
            is_urgent=request.form.get('is_urgent') == 'on',
            amount=amount,
            insurance_amount=amount * 0.8 if examination_type and examination_type.is_insurance else 0
        )
        
        examination.self_pay_amount = amount - examination.insurance_amount
        
        db.session.add(examination)
        db.session.commit()
        
        flash(f'检查申请已创建，检查号：{examination_number}', 'success')
        return redirect(url_for('examination.view_examination', examination_id=examination.id))
    
    patients = Patient.query.filter_by(is_active=True).all()
    departments = Department.query.filter_by(is_active=True).all()
    examination_types = ExaminationType.query.filter_by(is_active=True).all()
    equipment = Equipment.query.filter_by(is_active=True).all()
    
    return render_template('examination/add.html',
                          title='申请检查',
                          patients=patients,
                          departments=departments,
                          examination_types=examination_types,
                          equipment=equipment)


@examination.route('/<int:examination_id>/start', methods=['POST'])
@login_required
def start_examination(examination_id):
    examination = Examination.query.get_or_404(examination_id)
    
    if examination.status != '待检查':
        flash('只有待检查状态的检查可以开始', 'warning')
        return redirect(url_for('examination.view_examination', examination_id=examination.id))
    
    examination.status = '检查中'
    examination.actual_start_time = datetime.utcnow()
    examination.operator_id = current_user.id
    
    db.session.commit()
    
    flash('检查已开始', 'success')
    return redirect(url_for('examination.view_examination', examination_id=examination.id))


@examination.route('/<int:examination_id>/complete', methods=['POST'])
@login_required
def complete_examination(examination_id):
    examination = Examination.query.get_or_404(examination_id)
    
    if examination.status != '检查中':
        flash('只有检查中状态的检查可以完成', 'warning')
        return redirect(url_for('examination.view_examination', examination_id=examination.id))
    
    examination.status = '已完成'
    examination.actual_end_time = datetime.utcnow()
    examination.reporter_id = current_user.id
    examination.reported_at = datetime.utcnow()
    examination.result = request.form.get('result')
    examination.conclusion = request.form.get('conclusion')
    
    if examination.actual_start_time:
        duration = (examination.actual_end_time - examination.actual_start_time).total_seconds() / 60
        examination.duration_minutes = int(duration)
    
    db.session.commit()
    
    from app.models import Notification
    
    notification = Notification(
        notification_number=generate_notification_id(),
        notification_type='检查报告',
        title=f'检查报告已出具：{examination.examination_number}',
        content=f'患者 {examination.patient.name} 的检查报告已出具，请及时查看。结论：{examination.conclusion or "无"}',
        patient_id=examination.patient_id,
        recipient_type='患者',
        send_via_app=True,
        status='待发送',
        related_type='examination',
        related_id=examination.id
    )
    db.session.add(notification)
    db.session.commit()
    
    flash('检查已完成，报告已出具', 'success')
    return redirect(url_for('examination.view_examination', examination_id=examination.id))


@examination.route('/<int:examination_id>/cancel', methods=['POST'])
@login_required
def cancel_examination(examination_id):
    examination = Examination.query.get_or_404(examination_id)
    
    if examination.status not in ['待检查']:
        flash('只有待检查状态的检查可以取消', 'warning')
        return redirect(url_for('examination.view_examination', examination_id=examination.id))
    
    examination.status = '已取消'
    db.session.commit()
    
    flash(f'检查 {examination.examination_number} 已取消', 'warning')
    return redirect(url_for('examination.list_examinations'))


@examination.route('/today')
@login_required
def today_examinations():
    today = date.today()
    start_time = datetime(today.year, today.month, today.day)
    end_time = datetime(today.year, today.month, today.day, 23, 59, 59)
    
    query = Examination.query.filter(
        Examination.scheduled_time >= start_time,
        Examination.scheduled_time <= end_time
    )
    
    examinations = query.order_by(Examination.scheduled_time).all()
    
    status_counts = {
        '待检查': query.filter_by(status='待检查').count(),
        '检查中': query.filter_by(status='检查中').count(),
        '已完成': query.filter_by(status='已完成').count(),
        '已取消': query.filter_by(status='已取消').count()
    }
    
    return render_template('examination/today.html',
                          title='今日检查',
                          examinations=examinations,
                          status_counts=status_counts)
