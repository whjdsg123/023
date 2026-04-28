from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from flask import Blueprint
from app import db
from app.models import SurgerySchedule, Patient, User, Department, Notification, ScheduledTask
from app.utils import generate_surgery_id, generate_task_id, generate_notification_id
from datetime import datetime, date, time, timedelta
from collections import defaultdict

surgery = Blueprint('surgery', __name__)


@surgery.route('/')
@surgery.route('/list')
@login_required
def list_schedules():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status', '')
    date_filter = request.args.get('date', '')
    
    query = SurgerySchedule.query
    
    if status:
        query = query.filter_by(status=status)
    
    if date_filter:
        try:
            filter_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
            query = query.filter_by(scheduled_date=filter_date)
        except ValueError:
            pass
    
    patient_level_priority = {
        'VIP': 3,
        '急诊': 2,
        '普通': 1
    }
    
    query = query.order_by(
        SurgerySchedule.scheduled_date.asc(),
        db.case(
            (SurgerySchedule.patient_level == 'VIP', 3),
            (SurgerySchedule.patient_level == '急诊', 2),
            (SurgerySchedule.patient_level == '普通', 1),
            else_=1
        ).desc(),
        SurgerySchedule.start_time.asc()
    )
    
    pagination = query.paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    statuses = ['待确认', '已确认', '进行中', '已完成', '已取消']
    patient_levels = ['普通', '急诊', 'VIP']
    
    return render_template('surgery/list.html',
                          title='手术排班',
                          schedules=pagination.items,
                          pagination=pagination,
                          statuses=statuses,
                          patient_levels=patient_levels,
                          current_status=status,
                          current_date=date_filter)


@surgery.route('/<int:schedule_id>')
@login_required
def view_schedule(schedule_id):
    schedule = SurgerySchedule.query.get_or_404(schedule_id)
    
    return render_template('surgery/view.html',
                          title='手术详情',
                          schedule=schedule)


@surgery.route('/add', methods=['GET', 'POST'])
@login_required
def add_schedule():
    if request.method == 'POST':
        patient_id = request.form.get('patient_id')
        surgery_name = request.form.get('surgery_name')
        surgery_type = request.form.get('surgery_type')
        scheduled_date_str = request.form.get('scheduled_date')
        start_time_str = request.form.get('start_time')
        estimated_duration_minutes = int(request.form.get('estimated_duration_minutes', 60))
        operating_room = request.form.get('operating_room')
        surgeon_id = request.form.get('surgeon_id') or None
        anesthesiologist_id = request.form.get('anesthesiologist_id') or None
        emergency_level = request.form.get('emergency_level', '择期')
        diagnosis = request.form.get('diagnosis')
        indication = request.form.get('indication')
        pre_op_preparation = request.form.get('pre_op_preparation')
        special_requirements = request.form.get('special_requirements')
        anesthesia_type = request.form.get('anesthesia_type')
        blood_type_required = request.form.get('blood_type_required')
        blood_units_required = int(request.form.get('blood_units_required', 0))
        notes = request.form.get('notes')
        
        scheduled_date = datetime.strptime(scheduled_date_str, '%Y-%m-%d').date()
        start_time = datetime.strptime(start_time_str, '%H:%M').time()
        
        start_datetime = datetime.combine(scheduled_date, start_time)
        end_datetime = start_datetime + timedelta(minutes=estimated_duration_minutes)
        end_time = end_datetime.time()
        
        patient = Patient.query.get(patient_id)
        if not patient:
            flash('患者不存在', 'danger')
            return redirect(url_for('surgery.add_schedule'))
        
        patient_level_priority = {
            'VIP': 3,
            '急诊': 2,
            '普通': 1
        }
        
        new_priority = patient_level_priority.get(patient.patient_level, 1)
        if emergency_level == '急诊':
            new_priority = 4
        
        existing_conflicts = SurgerySchedule.query.filter(
            SurgerySchedule.operating_room == operating_room,
            SurgerySchedule.scheduled_date == scheduled_date,
            SurgerySchedule.status.in_(['待确认', '已确认', '进行中']),
            SurgerySchedule.start_time < end_time,
            SurgerySchedule.end_time > start_time
        ).all()
        
        if existing_conflicts:
            can_override = False
            for conflict in existing_conflicts:
                conflict_priority = patient_level_priority.get(conflict.patient_level, 1)
                if conflict.emergency_level == '急诊':
                    conflict_priority = 4
                if new_priority > conflict_priority:
                    can_override = True
                    break
            
            if not can_override:
                flash(f'手术室{operating_room}该时段已被占用，且冲突手术优先级不低于当前手术', 'warning')
                return redirect(url_for('surgery.add_schedule'))
            
            for conflict in existing_conflicts:
                alternative_slots = find_alternative_surgery_slots(
                    operating_room=operating_room,
                    scheduled_date=scheduled_date,
                    preferred_time=conflict.start_time,
                    duration_minutes=int(conflict.estimated_duration_minutes or 60),
                    exclude_ids=[conflict.id]
                )
                
                if alternative_slots:
                    new_slot = alternative_slots[0]
                    conflict.start_time = new_slot['start_time']
                    conflict.end_time = new_slot['end_time']
                    
                    notification = Notification(
                        notification_number=generate_notification_id(),
                        notification_type='手术排班调整',
                        title=f'手术时间已调整：{conflict.surgery_name}',
                        content=f'由于高优先级手术预约，您的手术时间已从{start_time_str}调整为{new_slot["start_time"].strftime("%H:%M")}。给您带来的不便，敬请谅解。',
                        patient_id=conflict.patient_id,
                        recipient_type='患者',
                        send_via_app=True,
                        send_via_sms=True,
                        status='待发送',
                        related_type='surgery_schedule',
                        related_id=conflict.id,
                        priority=2
                    )
                    db.session.add(notification)
                    
                    flash(f'已自动调整低优先级手术时间', 'info')
                else:
                    conflict.status = '已取消'
                    conflict.cancellation_reason = '高优先级手术占用'
                    conflict.cancelled_at = datetime.utcnow()
                    conflict.cancelled_by = current_user.id
                    
                    notification = Notification(
                        notification_number=generate_notification_id(),
                        notification_type='手术排班取消',
                        title=f'手术排班已取消：{conflict.surgery_name}',
                        content=f'由于高优先级紧急手术预约，您的手术已被取消。请联系医生重新安排。',
                        patient_id=conflict.patient_id,
                        recipient_type='患者',
                        send_via_app=True,
                        send_via_sms=True,
                        status='待发送',
                        related_type='surgery_schedule',
                        related_id=conflict.id,
                        priority=2
                    )
                    db.session.add(notification)
        
        schedule_number = generate_surgery_id()
        
        schedule = SurgerySchedule(
            schedule_number=schedule_number,
            patient_id=patient_id,
            surgery_name=surgery_name,
            surgery_type=surgery_type,
            department_id=patient.registrations[-1].department_id if patient.registrations.count() > 0 else None,
            operating_room=operating_room,
            surgeon_id=surgeon_id,
            anesthesiologist_id=anesthesiologist_id,
            scheduled_date=scheduled_date,
            start_time=start_time,
            end_time=end_time,
            estimated_duration_minutes=estimated_duration_minutes,
            patient_level=patient.patient_level or '普通',
            priority=new_priority,
            emergency_level=emergency_level,
            status='待确认',
            diagnosis=diagnosis,
            indication=indication,
            pre_op_preparation=pre_op_preparation,
            special_requirements=special_requirements,
            anesthesia_type=anesthesia_type,
            blood_type_required=blood_type_required,
            blood_units_required=blood_units_required,
            notes=notes
        )
        
        db.session.add(schedule)
        db.session.flush()
        
        notification = Notification(
            notification_number=generate_notification_id(),
            notification_type='手术排班',
            title=f'手术预约成功：{surgery_name}',
            content=f'您已成功预约手术。手术名称：{surgery_name}，时间：{scheduled_date_str} {start_time_str}，预计时长：{estimated_duration_minutes}分钟，手术室：{operating_room}。请提前完成术前准备。',
            patient_id=patient_id,
            recipient_type='患者',
            send_via_app=True,
            send_via_sms=True,
            status='待发送',
            related_type='surgery_schedule',
            related_id=schedule.id
        )
        db.session.add(notification)
        
        reminder_times = [
            (start_datetime - timedelta(days=1), '手术前1天提醒'),
            (start_datetime - timedelta(hours=4), '手术前4小时提醒'),
            (start_datetime - timedelta(hours=1), '手术前1小时提醒'),
        ]
        
        for reminder_time, reminder_name in reminder_times:
            task_data = {
                'schedule_id': schedule.id,
                'patient_id': patient_id,
                'reminder_type': reminder_name,
                'surgery_name': surgery_name,
                'scheduled_time': start_datetime.strftime('%Y-%m-%d %H:%M')
            }
            
            import json
            task = ScheduledTask(
                task_code=generate_task_id(),
                task_name=f'{reminder_name}: {surgery_name}',
                task_type='notification',
                related_type='surgery_schedule',
                related_id=schedule.id,
                scheduled_time=reminder_time,
                status='待执行',
                task_data=json.dumps(task_data, ensure_ascii=False)
            )
            db.session.add(task)
        
        db.session.commit()
        
        priority_msg = f"（{patient.patient_level}优先）" if patient.patient_level != '普通' else ""
        flash(f'手术排班成功{priority_msg}，排班号：{schedule_number}', 'success')
        return redirect(url_for('surgery.view_schedule', schedule_id=schedule.id))
    
    patients = Patient.query.filter_by(is_active=True).all()
    doctors = User.query.join(User.role).filter(User.is_active == True, Role.name == '医生').all()
    anesthesiologists = User.query.join(User.role).filter(User.is_active == True).all()
    departments = Department.query.filter_by(is_active=True).all()
    
    operating_rooms = ['手术室1', '手术室2', '手术室3', '手术室4', '手术室5', '急诊手术室', '日间手术室']
    surgery_types = ['择期手术', '急诊手术', '门诊手术', '日间手术', '微创手术', '腔镜手术', '开放手术']
    emergency_levels = ['择期', '急诊', '紧急']
    anesthesia_types = ['全身麻醉', '椎管内麻醉', '神经阻滞麻醉', '局部麻醉', '基础麻醉', '联合麻醉']
    
    return render_template('surgery/add.html',
                          title='新增手术排班',
                          patients=patients,
                          doctors=doctors,
                          anesthesiologists=anesthesiologists,
                          departments=departments,
                          operating_rooms=operating_rooms,
                          surgery_types=surgery_types,
                          emergency_levels=emergency_levels,
                          anesthesia_types=anesthesia_types)


@surgery.route('/<int:schedule_id>/confirm', methods=['POST'])
@login_required
def confirm_schedule(schedule_id):
    schedule = SurgerySchedule.query.get_or_404(schedule_id)
    
    if schedule.status != '待确认':
        flash('只有待确认状态的手术可以确认', 'warning')
        return redirect(url_for('surgery.view_schedule', schedule_id=schedule.id))
    
    schedule.status = '已确认'
    db.session.commit()
    
    notification = Notification(
        notification_number=generate_notification_id(),
        notification_type='手术确认',
        title=f'手术已确认：{schedule.surgery_name}',
        content=f'您的手术已确认。手术时间：{schedule.scheduled_date} {schedule.start_time.strftime("%H:%M")}，手术室：{schedule.operating_room}。请按要求完成术前准备。',
        patient_id=schedule.patient_id,
        recipient_type='患者',
        send_via_app=True,
        send_via_sms=True,
        status='待发送',
        related_type='surgery_schedule',
        related_id=schedule.id,
        priority=1
    )
    db.session.add(notification)
    db.session.commit()
    
    flash('手术已确认', 'success')
    return redirect(url_for('surgery.view_schedule', schedule_id=schedule.id))


@surgery.route('/<int:schedule_id>/start', methods=['POST'])
@login_required
def start_surgery(schedule_id):
    schedule = SurgerySchedule.query.get_or_404(schedule_id)
    
    if schedule.status != '已确认':
        flash('只有已确认状态的手术可以开始', 'warning')
        return redirect(url_for('surgery.view_schedule', schedule_id=schedule.id))
    
    schedule.status = '进行中'
    schedule.actual_start_time = datetime.utcnow()
    db.session.commit()
    
    flash('手术已开始', 'success')
    return redirect(url_for('surgery.view_schedule', schedule_id=schedule.id))


@surgery.route('/<int:schedule_id>/complete', methods=['POST'])
@login_required
def complete_surgery(schedule_id):
    schedule = SurgerySchedule.query.get_or_404(schedule_id)
    
    if schedule.status != '进行中':
        flash('只有进行中状态的手术可以完成', 'warning')
        return redirect(url_for('surgery.view_schedule', schedule_id=schedule.id))
    
    schedule.status = '已完成'
    schedule.actual_end_time = datetime.utcnow()
    schedule.completed_at = datetime.utcnow()
    db.session.commit()
    
    notification = Notification(
        notification_number=generate_notification_id(),
        title=f'手术已完成：{schedule.surgery_name}',
        notification_type='手术完成',
        content=f'您的手术已顺利完成。请遵医嘱进行术后恢复。如有不适，请及时联系医生。',
        patient_id=schedule.patient_id,
        recipient_type='患者',
        send_via_app=True,
        status='待发送',
        related_type='surgery_schedule',
        related_id=schedule.id
    )
    db.session.add(notification)
    db.session.commit()
    
    flash('手术已完成', 'success')
    return redirect(url_for('surgery.view_schedule', schedule_id=schedule.id))


@surgery.route('/<int:schedule_id>/cancel', methods=['POST'])
@login_required
def cancel_schedule(schedule_id):
    schedule = SurgerySchedule.query.get_or_404(schedule_id)
    
    if schedule.status in ['进行中', '已完成']:
        flash(f'当前状态({schedule.status})的手术无法取消', 'warning')
        return redirect(url_for('surgery.view_schedule', schedule_id=schedule.id))
    
    schedule.status = '已取消'
    schedule.cancellation_reason = request.form.get('reason', '')
    schedule.cancelled_at = datetime.utcnow()
    schedule.cancelled_by = current_user.id
    db.session.commit()
    
    notification = Notification(
        notification_number=generate_notification_id(),
        notification_type='手术取消',
        title=f'手术已取消：{schedule.surgery_name}',
        content=f'您的手术已取消。取消原因：{schedule.cancellation_reason or "无"}。如有疑问，请联系医生。',
        patient_id=schedule.patient_id,
        recipient_type='患者',
        send_via_app=True,
        send_via_sms=True,
        status='待发送',
        related_type='surgery_schedule',
        related_id=schedule.id,
        priority=2
    )
    db.session.add(notification)
    db.session.commit()
    
    flash(f'手术 {schedule.schedule_number} 已取消', 'warning')
    return redirect(url_for('surgery.list_schedules'))


@surgery.route('/calendar')
@login_required
def calendar_view():
    date_str = request.args.get('date', date.today().strftime('%Y-%m-%d'))
    try:
        view_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        view_date = date.today()
    
    schedules = SurgerySchedule.query.filter(
        SurgerySchedule.scheduled_date == view_date,
        SurgerySchedule.status.in_(['待确认', '已确认', '进行中'])
    ).order_by(
        db.case(
            (SurgerySchedule.patient_level == 'VIP', 3),
            (SurgerySchedule.patient_level == '急诊', 2),
            (SurgerySchedule.patient_level == '普通', 1),
            else_=1
        ).desc(),
        SurgerySchedule.start_time.asc()
    ).all()
    
    operating_rooms = ['手术室1', '手术室2', '手术室3', '手术室4', '手术室5', '急诊手术室', '日间手术室']
    
    room_schedules = defaultdict(list)
    for schedule in schedules:
        room_schedules[schedule.operating_room].append(schedule)
    
    time_slots = []
    current_time = time(8, 0)
    end_time = time(18, 0)
    
    while current_time <= end_time:
        time_slots.append(current_time.strftime('%H:%M'))
        next_hour = (current_time.hour + 1) % 24
        current_time = time(next_hour, 0)
    
    prev_date = view_date - timedelta(days=1)
    next_date = view_date + timedelta(days=1)
    
    return render_template('surgery/calendar.html',
                          title='手术日历',
                          view_date=view_date,
                          schedules=schedules,
                          room_schedules=room_schedules,
                          operating_rooms=operating_rooms,
                          time_slots=time_slots,
                          prev_date=prev_date.strftime('%Y-%m-%d'),
                          next_date=next_date.strftime('%Y-%m-%d'))


def find_alternative_surgery_slots(operating_room, scheduled_date, preferred_time, duration_minutes, exclude_ids=None):
    exclude_ids = exclude_ids or []
    
    work_start = time(8, 0)
    work_end = time(18, 0)
    
    preferred_datetime = datetime.combine(scheduled_date, preferred_time)
    
    alternative_slots = []
    
    for offset_minutes in range(30, 300, 30):
        for direction in [1, -1]:
            slot_start_datetime = preferred_datetime + timedelta(minutes=offset_minutes * direction)
            slot_start_time = slot_start_datetime.time()
            
            if work_start <= slot_start_time <= work_end:
                slot_end_datetime = slot_start_datetime + timedelta(minutes=duration_minutes)
                slot_end_time = slot_end_datetime.time()
                
                existing_conflict = SurgerySchedule.query.filter(
                    SurgerySchedule.operating_room == operating_room,
                    SurgerySchedule.scheduled_date == scheduled_date,
                    SurgerySchedule.status.in_(['待确认', '已确认', '进行中']),
                    SurgerySchedule.id.notin_(exclude_ids),
                    SurgerySchedule.start_time < slot_end_time,
                    SurgerySchedule.end_time > slot_start_time
                ).first()
                
                if not existing_conflict:
                    alternative_slots.append({
                        'start_time': slot_start_time,
                        'end_time': slot_end_time,
                        'offset_minutes': offset_minutes * direction
                    })
                    
                    if len(alternative_slots) >= 3:
                        return alternative_slots
    
    return sorted(alternative_slots, key=lambda x: abs(x['offset_minutes']))
