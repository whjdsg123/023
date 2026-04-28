from datetime import datetime
from flask import current_app
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
import json

scheduler = None


def init_scheduler(app):
    global scheduler
    
    scheduler = BackgroundScheduler(daemon=True)
    
    scheduler.add_job(
        execute_pending_tasks,
        trigger=IntervalTrigger(minutes=1),
        id='execute_pending_tasks',
        name='执行待处理定时任务',
        replace_existing=True
    )
    
    scheduler.add_job(
        check_follow_up_reminders,
        trigger=CronTrigger(hour=9, minute=0),
        id='check_follow_up_reminders',
        name='每日检查复诊提醒',
        replace_existing=True
    )
    
    scheduler.add_job(
        check_examination_results,
        trigger=IntervalTrigger(minutes=30),
        id='check_examination_results',
        name='检查检验结果并发送通知',
        replace_existing=True
    )
    
    scheduler.add_job(
        clean_completed_tasks,
        trigger=CronTrigger(day_of_week='sun', hour=2, minute=0),
        id='clean_completed_tasks',
        name='每周清理已完成的任务',
        replace_existing=True
    )
    
    with app.app_context():
        scheduler.start()
        app.logger.info('APScheduler started successfully')
    
    return scheduler


def shutdown_scheduler():
    global scheduler
    if scheduler and scheduler.running:
        scheduler.shutdown()


def execute_pending_tasks():
    with current_app.app_context():
        from app import db
        from app.models import ScheduledTask, Notification
        from app.utils import generate_notification_id
        
        now = datetime.utcnow()
        
        pending_tasks = ScheduledTask.query.filter(
            ScheduledTask.status == '待执行',
            ScheduledTask.scheduled_time <= now,
            db.or_(
                ScheduledTask.execute_after == None,
                ScheduledTask.execute_after <= now
            )
        ).order_by(ScheduledTask.priority.desc() if hasattr(ScheduledTask, 'priority') else ScheduledTask.scheduled_time.asc()).all()
        
        for task in pending_tasks:
            try:
                task.status = '执行中'
                db.session.commit()
                
                result = execute_task(task)
                
                task.status = '已完成'
                task.executed_at = datetime.utcnow()
                task.result = json.dumps(result, ensure_ascii=False) if result else None
                db.session.commit()
                
                current_app.logger.info(f'Task {task.task_code} executed successfully')
                
            except Exception as e:
                task.retry_count += 1
                task.error_message = str(e)
                
                if task.retry_count < task.max_retries:
                    task.status = '待执行'
                    delay_minutes = 10 * task.retry_count
                    task.scheduled_time = datetime.utcnow() + current_app.config.get('TASK_RETRY_INTERVAL', 60)
                    current_app.logger.warning(
                        f'Task {task.task_code} failed, retry {task.retry_count}/{task.max_retries} scheduled. Error: {str(e)}'
                    )
                else:
                    task.status = '已失败'
                    current_app.logger.error(
                        f'Task {task.task_code} failed permanently after {task.max_retries} retries. Error: {str(e)}'
                    )
                
                db.session.commit()


def execute_task(task):
    from app import db
    from app.models import Notification, SurgerySchedule, Patient
    from app.utils import generate_notification_id
    
    result = {}
    
    if task.task_type == 'notification':
        task_data = json.loads(task.task_data) if task.task_data else {}
        
        surgery_id = task_data.get('schedule_id')
        patient_id = task_data.get('patient_id')
        reminder_type = task_data.get('reminder_type', '手术提醒')
        surgery_name = task_data.get('surgery_name', '手术')
        scheduled_time = task_data.get('scheduled_time', '')
        
        patient = Patient.query.get(patient_id) if patient_id else None
        
        notification_content = ''
        if reminder_type == '手术前1天提醒':
            notification_content = f'温馨提醒：您的手术「{surgery_name}」将于明天{scheduled_time}进行。请按要求完成术前准备，包括：空腹、禁水等。如有疑问，请及时联系您的医生。'
        elif reminder_type == '手术前4小时提醒':
            notification_content = f'紧急提醒：您的手术「{surgery_name}」将于{scheduled_time}进行（约4小时后）。请严格遵守术前禁食禁水要求，提前到达医院。'
        elif reminder_type == '手术前1小时提醒':
            notification_content = f'重要提醒：您的手术「{surgery_name}」将于{scheduled_time}进行（约1小时后）。请立即前往指定手术室报到，准备手术。'
        else:
            notification_content = f'手术提醒：您的手术「{surgery_name}」将于{scheduled_time}进行。请提前做好准备。'
        
        notification = Notification(
            notification_number=generate_notification_id(),
            notification_type='手术提醒',
            title=f'{reminder_type}：{surgery_name}',
            content=notification_content,
            patient_id=patient_id,
            recipient_type='患者',
            send_via_app=True,
            send_via_sms=True,
            status='待发送',
            related_type='surgery_schedule',
            related_id=surgery_id,
            priority=2
        )
        db.session.add(notification)
        db.session.commit()
        
        result = {
            'success': True,
            'notification_id': notification.id,
            'message': f'已发送{reminder_type}给患者 {patient.name if patient else patient_id}'
        }
    
    elif task.task_type == 'examination_notification':
        task_data = json.loads(task.task_data) if task.task_data else {}
        
        examination_id = task_data.get('examination_id')
        patient_id = task_data.get('patient_id')
        patient_name = task_data.get('patient_name', '患者')
        examination_type = task_data.get('examination_type', '检查')
        
        notification = Notification(
            notification_number=generate_notification_id(),
            notification_type='检查报告',
            title=f'{examination_type}报告已出',
            content=f'{patient_name}您好：您的{examination_type}检查报告已出具，请及时查看。如有异常请咨询医生。',
            patient_id=patient_id,
            recipient_type='患者',
            send_via_app=True,
            status='待发送',
            related_type='examination',
            related_id=examination_id
        )
        db.session.add(notification)
        db.session.commit()
        
        result = {
            'success': True,
            'notification_id': notification.id,
            'message': f'已发送检查报告通知给 {patient_name}'
        }
    
    elif task.task_type == 'follow_up_reminder':
        task_data = json.loads(task.task_data) if task.task_data else {}
        
        patient_id = task_data.get('patient_id')
        patient_name = task_data.get('patient_name', '患者')
        follow_up_date = task_data.get('follow_up_date', '')
        doctor_name = task_data.get('doctor_name', '')
        department_name = task_data.get('department_name', '')
        
        notification = Notification(
            notification_number=generate_notification_id(),
            notification_type='复诊提醒',
            title='复诊提醒',
            content=f'{patient_name}您好：根据医嘱，您需要在{follow_up_date}进行复诊。请提前联系{doctor_name}医生（{department_name}）预约复诊时间。',
            patient_id=patient_id,
            recipient_type='患者',
            send_via_app=True,
            send_via_sms=True,
            status='待发送',
            related_type='follow_up',
            priority=1
        )
        db.session.add(notification)
        db.session.commit()
        
        result = {
            'success': True,
            'notification_id': notification.id,
            'message': f'已发送复诊提醒给 {patient_name}'
        }
    
    else:
        result = {
            'success': False,
            'message': f'未知的任务类型: {task.task_type}'
        }
    
    return result


def check_follow_up_reminders():
    with current_app.app_context():
        from app import db
        from app.models import Discharge, Patient, ScheduledTask, User, Department
        from app.utils import generate_task_id
        from datetime import timedelta
        
        today = datetime.utcnow().date()
        follow_up_check_day = today + timedelta(days=3)
        
        discharges = Discharge.query.filter(
            Discharge.next_appointment_date == follow_up_check_day,
            Discharge.is_settled == True
        ).all()
        
        for discharge in discharges:
            existing_task = ScheduledTask.query.filter(
                ScheduledTask.related_type == 'discharge',
                ScheduledTask.related_id == discharge.id,
                ScheduledTask.task_type == 'follow_up_reminder'
            ).first()
            
            if not existing_task:
                patient = Patient.query.get(discharge.patient_id)
                
                attending_doctor_name = ''
                department_name = ''
                
                if discharge.hospitalization:
                    if discharge.hospitalization.attending_doctor_id:
                        doctor = User.query.get(discharge.hospitalization.attending_doctor_id)
                        attending_doctor_name = doctor.full_name if doctor else ''
                    if discharge.hospitalization.department_id:
                        dept = Department.query.get(discharge.hospitalization.department_id)
                        department_name = dept.name if dept else ''
                
                task_data = {
                    'patient_id': discharge.patient_id,
                    'patient_name': patient.name if patient else '患者',
                    'follow_up_date': discharge.next_appointment_date.strftime('%Y-%m-%d') if discharge.next_appointment_date else '',
                    'doctor_name': attending_doctor_name,
                    'department_name': department_name,
                    'discharge_id': discharge.id
                }
                
                scheduled_time = datetime.combine(
                    discharge.next_appointment_date,
                    datetime.now().time()
                ) - timedelta(days=1)
                
                import json
                task = ScheduledTask(
                    task_code=generate_task_id(),
                    task_name=f'复诊提醒: {patient.name if patient else "患者"}',
                    task_type='follow_up_reminder',
                    related_type='discharge',
                    related_id=discharge.id,
                    scheduled_time=scheduled_time,
                    status='待执行',
                    task_data=json.dumps(task_data, ensure_ascii=False)
                )
                db.session.add(task)
                current_app.logger.info(f'Created follow-up reminder task for patient {patient.name if patient else discharge.patient_id}')
        
        db.session.commit()


def check_examination_results():
    with current_app.app_context():
        from app import db
        from app.models import Examination, Patient, ScheduledTask, ExaminationType
        from app.utils import generate_task_id
        from datetime import timedelta
        
        recently_reported = Examination.query.filter(
            Examination.status == '已完成',
            Examination.reported_at >= datetime.utcnow() - timedelta(hours=1),
            Examination.is_reported == False if hasattr(Examination, 'is_reported') else True
        ).all()
        
        for exam in recently_reported:
            existing_task = ScheduledTask.query.filter(
                ScheduledTask.related_type == 'examination',
                ScheduledTask.related_id == exam.id,
                ScheduledTask.task_type == 'examination_notification'
            ).first()
            
            if not existing_task:
                patient = Patient.query.get(exam.patient_id)
                exam_type = ExaminationType.query.get(exam.examination_type_id) if exam.examination_type_id else None
                
                task_data = {
                    'examination_id': exam.id,
                    'patient_id': exam.patient_id,
                    'patient_name': patient.name if patient else '患者',
                    'examination_type': exam_type.type_name if exam_type else '检查',
                    'reported_at': exam.reported_at.strftime('%Y-%m-%d %H:%M') if exam.reported_at else ''
                }
                
                import json
                task = ScheduledTask(
                    task_code=generate_task_id(),
                    task_name=f'检查报告通知: {exam.examination_number}',
                    task_type='examination_notification',
                    related_type='examination',
                    related_id=exam.id,
                    scheduled_time=datetime.utcnow(),
                    status='待执行',
                    task_data=json.dumps(task_data, ensure_ascii=False)
                )
                db.session.add(task)
                
                if hasattr(exam, 'is_reported'):
                    exam.is_reported = True
                
                current_app.logger.info(f'Created examination notification task for exam {exam.examination_number}')
        
        db.session.commit()


def clean_completed_tasks():
    with current_app.app_context():
        from app import db
        from app.models import ScheduledTask
        from datetime import timedelta
        
        cutoff_date = datetime.utcnow() - timedelta(days=30)
        
        deleted_count = ScheduledTask.query.filter(
            ScheduledTask.status.in_(['已完成', '已失败']),
            ScheduledTask.executed_at <= cutoff_date
        ).delete()
        
        db.session.commit()
        current_app.logger.info(f'Cleaned {deleted_count} old completed tasks')
