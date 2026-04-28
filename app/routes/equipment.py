from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.equipment import equipment
from app import db
from app.models import Equipment, EquipmentAppointment, Patient, ExaminationType, User
from app.utils import generate_equipment_appointment_id, generate_notification_id
from datetime import datetime, date, time, timedelta
from collections import defaultdict


@equipment.route('/')
@equipment.route('/list')
@login_required
def list_equipment():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    equipment_type = request.args.get('type', '')
    status = request.args.get('status', '')
    
    query = Equipment.query
    
    if equipment_type:
        query = query.filter_by(equipment_type=equipment_type)
    
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(Equipment.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    equipment_types = db.session.query(Equipment.equipment_type).distinct().all()
    equipment_types = [t[0] for t in equipment_types if t[0]]
    statuses = ['可用', '使用中', '维护中', '不可用']
    
    return render_template('equipment/list.html',
                          title='设备列表',
                          equipment=pagination.items,
                          pagination=pagination,
                          equipment_types=equipment_types,
                          statuses=statuses,
                          current_type=equipment_type,
                          current_status=status)


@equipment.route('/<int:equipment_id>')
@login_required
def view_equipment(equipment_id):
    equipment = Equipment.query.get_or_404(equipment_id)
    
    today = date.today()
    start_time = datetime(today.year, today.month, today.day)
    end_time = datetime(today.year, today.month, today.day, 23, 59, 59)
    
    today_appointments = EquipmentAppointment.query.filter(
        EquipmentAppointment.equipment_id == equipment_id,
        EquipmentAppointment.appointment_date >= start_time.date(),
        EquipmentAppointment.status.in_(['已预约', '进行中'])
    ).order_by(EquipmentAppointment.start_time).all()
    
    return render_template('equipment/view.html',
                          title='设备详情',
                          equipment=equipment,
                          today_appointments=today_appointments)


@equipment.route('/appointments')
@login_required
def list_appointments():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status', '')
    appointment_date = request.args.get('date', '')
    
    query = EquipmentAppointment.query
    
    if status:
        query = query.filter_by(status=status)
    
    if appointment_date:
        try:
            query_date = datetime.strptime(appointment_date, '%Y-%m-%d').date()
            query = query.filter_by(appointment_date=query_date)
        except ValueError:
            pass
    
    if current_user.has_role('医生'):
        pass
    elif not current_user.has_role('管理员'):
        pass
    
    pagination = query.order_by(EquipmentAppointment.appointment_date.desc(), 
                                 EquipmentAppointment.start_time.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    statuses = ['已预约', '进行中', '已完成', '已取消']
    
    return render_template('equipment/appointment_list.html',
                          title='设备预约列表',
                          appointments=pagination.items,
                          pagination=pagination,
                          statuses=statuses,
                          current_status=status,
                          current_date=appointment_date)


@equipment.route('/appointment/<int:appointment_id>')
@login_required
def view_appointment(appointment_id):
    appointment = EquipmentAppointment.query.get_or_404(appointment_id)
    
    return render_template('equipment/appointment_view.html',
                          title='预约详情',
                          appointment=appointment)


@equipment.route('/appointment/add', methods=['GET', 'POST'])
@login_required
def add_appointment():
    if request.method == 'POST':
        patient_id = request.form.get('patient_id')
        equipment_id = request.form.get('equipment_id')
        appointment_date_str = request.form.get('appointment_date')
        start_time_str = request.form.get('start_time')
        duration_minutes = int(request.form.get('duration_minutes', 30))
        
        appointment_date = datetime.strptime(appointment_date_str, '%Y-%m-%d').date()
        start_time = datetime.strptime(start_time_str, '%H:%M').time()
        
        start_datetime = datetime.combine(appointment_date, start_time)
        end_datetime = start_datetime + timedelta(minutes=duration_minutes)
        end_time = end_datetime.time()
        
        equipment = Equipment.query.get(equipment_id)
        patient = Patient.query.get(patient_id)
        
        existing_appointments = EquipmentAppointment.query.filter(
            EquipmentAppointment.equipment_id == equipment_id,
            EquipmentAppointment.appointment_date == appointment_date,
            EquipmentAppointment.status.in_(['已预约', '进行中']),
            EquipmentAppointment.start_time < end_time,
            EquipmentAppointment.end_time > start_time
        ).all()
        
        if existing_appointments:
            flash('该时间段设备已被预约', 'warning')
            return redirect(url_for('equipment.add_appointment'))
        
        patient_level_priority = {
            'VIP': 3,
            '急诊': 2,
            '普通': 1
        }
        
        appointment_number = generate_equipment_appointment_id()
        
        appointment = EquipmentAppointment(
            appointment_number=appointment_number,
            patient_id=patient_id,
            equipment_id=equipment_id,
            examination_type_id=request.form.get('examination_type_id') or None,
            appointment_date=appointment_date,
            start_time=start_time,
            end_time=end_time,
            duration_minutes=duration_minutes,
            patient_level=patient.patient_level if patient else '普通',
            priority=patient_level_priority.get(patient.patient_level, 1) if patient else 1,
            status='已预约',
            clinical_indication=request.form.get('clinical_indication'),
            is_urgent=request.form.get('is_urgent') == 'on',
            qr_code=f'EA-{appointment_number}'
        )
        
        db.session.add(appointment)
        db.session.commit()
        
        from app.models import Notification
        
        notification = Notification(
            notification_number=generate_notification_id(),
            notification_type='设备预约',
            title=f'设备预约成功：{equipment.equipment_name}',
            content=f'您已成功预约 {equipment.equipment_name}，预约时间：{appointment_date} {start_time_str}，时长：{duration_minutes}分钟。请在检查前15分钟到达。',
            patient_id=patient_id,
            recipient_type='患者',
            send_via_app=True,
            status='待发送',
            related_type='equipment_appointment',
            related_id=appointment.id
        )
        db.session.add(notification)
        db.session.commit()
        
        flash(f'设备预约成功，预约号：{appointment_number}', 'success')
        return redirect(url_for('equipment.view_appointment', appointment_id=appointment.id))
    
    patients = Patient.query.filter_by(is_active=True).all()
    equipment_list = Equipment.query.filter_by(is_active=True, status='可用').all()
    examination_types = ExaminationType.query.filter_by(is_active=True).all()
    
    return render_template('equipment/add_appointment.html',
                          title='设备预约',
                          patients=patients,
                          equipment_list=equipment_list,
                          examination_types=examination_types)


@equipment.route('/appointment/<int:appointment_id>/checkin', methods=['POST'])
@login_required
def checkin_appointment(appointment_id):
    appointment = EquipmentAppointment.query.get_or_404(appointment_id)
    
    if appointment.status != '已预约':
        flash('只有已预约状态的预约可以签到', 'warning')
        return redirect(url_for('equipment.view_appointment', appointment_id=appointment.id))
    
    appointment.status = '进行中'
    appointment.check_in_time = datetime.utcnow()
    appointment.operator_id = current_user.id
    
    if appointment.equipment:
        appointment.equipment.status = '使用中'
    
    db.session.commit()
    
    flash('患者已签到，检查开始', 'success')
    return redirect(url_for('equipment.view_appointment', appointment_id=appointment.id))


@equipment.route('/appointment/<int:appointment_id>/checkout', methods=['POST'])
@login_required
def checkout_appointment(appointment_id):
    appointment = EquipmentAppointment.query.get_or_404(appointment_id)
    
    if appointment.status != '进行中':
        flash('只有进行中状态的预约可以结束', 'warning')
        return redirect(url_for('equipment.view_appointment', appointment_id=appointment.id))
    
    appointment.status = '已完成'
    appointment.check_out_time = datetime.utcnow()
    
    if appointment.check_in_time:
        actual_duration = (appointment.check_out_time - appointment.check_in_time).total_seconds() / 60
        appointment.actual_duration_minutes = int(actual_duration)
    
    if appointment.equipment:
        appointment.equipment.status = '可用'
    
    db.session.commit()
    
    flash('检查已完成，设备已释放', 'success')
    return redirect(url_for('equipment.view_appointment', appointment_id=appointment.id))


@equipment.route('/appointment/<int:appointment_id>/cancel', methods=['POST'])
@login_required
def cancel_appointment(appointment_id):
    appointment = EquipmentAppointment.query.get_or_404(appointment_id)
    
    if appointment.status not in ['已预约']:
        flash('只有已预约状态的预约可以取消', 'warning')
        return redirect(url_for('equipment.view_appointment', appointment_id=appointment.id))
    
    appointment.status = '已取消'
    appointment.cancellation_reason = request.form.get('reason', '')
    appointment.cancelled_at = datetime.utcnow()
    appointment.cancelled_by = current_user.id
    
    db.session.commit()
    
    flash(f'预约 {appointment.appointment_number} 已取消', 'warning')
    return redirect(url_for('equipment.list_appointments'))


@equipment.route('/schedule/<int:equipment_id>')
@login_required
def get_equipment_schedule(equipment_id):
    equipment = Equipment.query.get_or_404(equipment_id)
    
    date_str = request.args.get('date', date.today().strftime('%Y-%m-%d'))
    try:
        schedule_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        schedule_date = date.today()
    
    appointments = EquipmentAppointment.query.filter(
        EquipmentAppointment.equipment_id == equipment_id,
        EquipmentAppointment.appointment_date == schedule_date,
        EquipmentAppointment.status.in_(['已预约', '进行中'])
    ).order_by(EquipmentAppointment.start_time).all()
    
    schedule = []
    current_time = time(8, 0)
    end_work_time = time(17, 30)
    
    appointment_index = 0
    while current_time <= end_work_time and appointment_index < len(appointments):
        appt = appointments[appointment_index]
        
        if current_time < appt.start_time:
            schedule.append({
                'start_time': current_time.strftime('%H:%M'),
                'end_time': appt.start_time.strftime('%H:%M'),
                'status': 'available',
                'patient': None
            })
            current_time = appt.start_time
        else:
            schedule.append({
                'start_time': appt.start_time.strftime('%H:%M'),
                'end_time': appt.end_time.strftime('%H:%M'),
                'status': 'booked',
                'patient': appt.patient.name if appt.patient else None,
                'patient_level': appt.patient_level,
                'is_urgent': appt.is_urgent
            })
            current_time = appt.end_time
            appointment_index += 1
    
    if current_time <= end_work_time:
        schedule.append({
            'start_time': current_time.strftime('%H:%M'),
            'end_time': end_work_time.strftime('%H:%M'),
            'status': 'available',
            'patient': None
        })
    
    return render_template('equipment/schedule.html',
                          title='设备排班',
                          equipment=equipment,
                          schedule=schedule,
                          schedule_date=schedule_date)


@equipment.route('/scan_qr', methods=['POST'])
@login_required
def scan_qr():
    qr_code = request.form.get('qr_code', '')
    
    if not qr_code:
        return jsonify({'success': False, 'message': '请提供二维码'})
    
    appointment = EquipmentAppointment.query.filter_by(qr_code=qr_code).first()
    
    if not appointment:
        return jsonify({'success': False, 'message': '未找到对应的预约'})
    
    if appointment.status == '已预约':
        appointment.status = '进行中'
        appointment.check_in_time = datetime.utcnow()
        appointment.operator_id = current_user.id
        
        if appointment.equipment:
            appointment.equipment.status = '使用中'
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '签到成功',
            'appointment': {
                'id': appointment.id,
                'number': appointment.appointment_number,
                'patient': appointment.patient.name if appointment.patient else None,
                'equipment': appointment.equipment.equipment_name if appointment.equipment else None
            }
        })
    elif appointment.status == '进行中':
        return jsonify({
            'success': True,
            'message': '检查进行中',
            'appointment': {
                'id': appointment.id,
                'number': appointment.appointment_number,
                'check_in_time': appointment.check_in_time.strftime('%Y-%m-%d %H:%M') if appointment.check_in_time else None
            }
        })
    else:
        return jsonify({'success': False, 'message': f'预约状态为{appointment.status}，无法签到'})
