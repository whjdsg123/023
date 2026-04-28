from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.registration import registration
from app import db
from app.models import Registration, Patient, Department, User
from app.utils import generate_registration_id
from datetime import datetime, date


@registration.route('/')
@registration.route('/list')
@login_required
def list_registrations():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status', '')
    search = request.args.get('search', '')
    
    query = Registration.query
    
    if status:
        query = query.filter_by(status=status)
    
    if search:
        query = query.join(Patient).filter(
            Patient.name.contains(search) |
            Patient.medical_record_number.contains(search)
        )
    
    pagination = query.order_by(Registration.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    departments = Department.query.filter_by(is_active=True).all()
    statuses = ['待诊', '就诊中', '已完成', '已取消']
    
    return render_template('registration/list.html',
                          title='挂号列表',
                          registrations=pagination.items,
                          pagination=pagination,
                          departments=departments,
                          statuses=statuses,
                          current_status=status,
                          search=search)


@registration.route('/<int:registration_id>')
@login_required
def view_registration(registration_id):
    registration = Registration.query.get_or_404(registration_id)
    
    return render_template('registration/view.html',
                          title='挂号详情',
                          registration=registration)


@registration.route('/add', methods=['GET', 'POST'])
@login_required
def add_registration():
    if request.method == 'POST':
        patient_id = request.form.get('patient_id')
        
        if not patient_id:
            flash('请选择患者', 'warning')
            return redirect(url_for('registration.add_registration'))
        
        patient = Patient.query.get(patient_id)
        if not patient:
            flash('患者不存在', 'danger')
            return redirect(url_for('registration.add_registration'))
        
        today = date.today()
        existing_registration = Registration.query.filter(
            Registration.patient_id == patient_id,
            Registration.status.in_(['待诊', '就诊中']),
            Registration.created_at >= datetime(today.year, today.month, today.day)
        ).first()
        
        if existing_registration:
            flash(f'患者 {patient.name} 今日已挂号：{existing_registration.registration_number}', 'warning')
            return redirect(url_for('registration.view_registration', registration_id=existing_registration.id))
        
        registration_number = generate_registration_id()
        
        max_queue = db.session.query(db.func.max(Registration.queue_number)).filter(
            Registration.department_id == request.form.get('department_id'),
            Registration.created_at >= datetime(today.year, today.month, today.day)
        ).scalar() or 0
        
        registration = Registration(
            registration_number=registration_number,
            patient_id=patient_id,
            department_id=request.form.get('department_id'),
            doctor_id=request.form.get('doctor_id') or None,
            registration_type=request.form.get('registration_type', '普通号'),
            appointment_time=datetime.strptime(request.form.get('appointment_time'), '%Y-%m-%d %H:%M') if request.form.get('appointment_time') else None,
            queue_number=max_queue + 1,
            symptoms=request.form.get('symptoms')
        )
        
        db.session.add(registration)
        db.session.commit()
        
        from app.models import Notification
        from app.utils import generate_notification_id
        
        notification = Notification(
            notification_number=generate_notification_id(),
            notification_type='挂号通知',
            title=f'新挂号：{patient.name}',
            content=f'患者 {patient.name} 已在您的科室挂号，排队号：{registration.queue_number}',
            recipient_type='用户',
            recipient_ids=str(request.form.get('doctor_id')) if request.form.get('doctor_id') else None,
            related_type='registration',
            related_id=registration.id
        )
        db.session.add(notification)
        db.session.commit()
        
        flash(f'挂号成功，挂号单号：{registration.registration_number}，排队号：{registration.queue_number}', 'success')
        return redirect(url_for('registration.view_registration', registration_id=registration.id))
    
    departments = Department.query.filter_by(is_active=True).all()
    doctors = User.query.join(User.role).filter(
        User.is_active == True,
        User.department_id != None
    ).all()
    
    return render_template('registration/add.html',
                          title='新增挂号',
                          departments=departments,
                          doctors=doctors)


@registration.route('/<int:registration_id>/cancel', methods=['POST'])
@login_required
def cancel_registration(registration_id):
    registration = Registration.query.get_or_404(registration_id)
    
    if registration.status not in ['待诊']:
        flash('只有待诊状态的挂号可以取消', 'warning')
        return redirect(url_for('registration.view_registration', registration_id=registration.id))
    
    registration.status = '已取消'
    db.session.commit()
    
    flash(f'挂号 {registration.registration_number} 已取消', 'warning')
    return redirect(url_for('registration.list_registrations'))


@registration.route('/<int:registration_id>/start', methods=['POST'])
@login_required
def start_consultation(registration_id):
    registration = Registration.query.get_or_404(registration_id)
    
    if registration.status != '待诊':
        flash('只有待诊状态的挂号可以开始就诊', 'warning')
        return redirect(url_for('registration.view_registration', registration_id=registration.id))
    
    registration.status = '就诊中'
    db.session.commit()
    
    from app.models import Consultation
    from app.utils import generate_consultation_id
    
    consultation = Consultation(
        consultation_number=generate_consultation_id(),
        registration_id=registration.id,
        patient_id=registration.patient_id,
        doctor_id=current_user.id if current_user.has_role('医生') else registration.doctor_id,
        status='进行中'
    )
    db.session.add(consultation)
    db.session.commit()
    
    flash('就诊已开始', 'success')
    return redirect(url_for('consultation.view_consultation', consultation_id=consultation.id))


@registration.route('/today')
@login_required
def today_registrations():
    today = date.today()
    start_time = datetime(today.year, today.month, today.day)
    
    query = Registration.query.filter(Registration.created_at >= start_time)
    
    if current_user.has_role('医生'):
        query = query.filter_by(doctor_id=current_user.id)
    
    registrations = query.order_by(Registration.queue_number).all()
    
    status_counts = {
        '待诊': query.filter_by(status='待诊').count(),
        '就诊中': query.filter_by(status='就诊中').count(),
        '已完成': query.filter_by(status='已完成').count(),
        '已取消': query.filter_by(status='已取消').count()
    }
    
    return render_template('registration/today.html',
                          title='今日挂号',
                          registrations=registrations,
                          status_counts=status_counts)
