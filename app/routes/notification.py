from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.notification import notification
from app import db
from app.models import Notification, Todo, User, Patient, Role
from app.utils import generate_notification_id, generate_todo_id
from datetime import datetime, date, timedelta


@notification.route('/')
@notification.route('/list')
@login_required
def list_notifications():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    is_read = request.args.get('is_read', '')
    notification_type = request.args.get('type', '')
    
    query = Notification.query.filter(
        Notification.recipient_type == '用户',
        Notification.recipient_ids.contains(str(current_user.id))
    )
    
    if is_read == 'true':
        query = query.filter_by(is_read=True)
    elif is_read == 'false':
        query = query.filter_by(is_read=False)
    
    if notification_type:
        query = query.filter_by(notification_type=notification_type)
    
    pagination = query.order_by(Notification.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    notification_types = db.session.query(Notification.notification_type).distinct().all()
    notification_types = [t[0] for t in notification_types if t[0]]
    
    unread_count = Notification.query.filter(
        Notification.recipient_type == '用户',
        Notification.recipient_ids.contains(str(current_user.id)),
        Notification.is_read == False
    ).count()
    
    return render_template('notification/list.html',
                          title='消息通知',
                          notifications=pagination.items,
                          pagination=pagination,
                          notification_types=notification_types,
                          current_type=notification_type,
                          unread_count=unread_count)


@notification.route('/<int:notification_id>')
@login_required
def view_notification(notification_id):
    notification = Notification.query.get_or_404(notification_id)
    
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = datetime.utcnow()
        db.session.commit()
    
    return render_template('notification/view.html',
                          title='消息详情',
                          notification=notification)


@notification.route('/mark_read/<int:notification_id>', methods=['POST'])
@login_required
def mark_read(notification_id):
    notification = Notification.query.get_or_404(notification_id)
    notification.is_read = True
    notification.read_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({'success': True, 'message': '已标记为已读'})


@notification.route('/mark_all_read', methods=['POST'])
@login_required
def mark_all_read():
    notifications = Notification.query.filter(
        Notification.recipient_type == '用户',
        Notification.recipient_ids.contains(str(current_user.id)),
        Notification.is_read == False
    ).all()
    
    for notification in notifications:
        notification.is_read = True
        notification.read_at = datetime.utcnow()
    
    db.session.commit()
    
    flash(f'已将 {len(notifications)} 条消息标记为已读', 'success')
    return redirect(url_for('notification.list_notifications'))


@notification.route('/send', methods=['GET', 'POST'])
@login_required
def send_notification():
    if request.method == 'POST':
        recipient_type = request.form.get('recipient_type', '用户')
        recipient_ids = request.form.get('recipient_ids', '')
        patient_id = request.form.get('patient_id') or None
        
        notification_number = generate_notification_id()
        
        notification = Notification(
            notification_number=notification_number,
            notification_type=request.form.get('notification_type', '系统通知'),
            title=request.form.get('title'),
            content=request.form.get('content'),
            sender_id=current_user.id,
            patient_id=patient_id,
            recipient_type=recipient_type,
            recipient_ids=recipient_ids,
            send_via_email=request.form.get('send_via_email') == 'on',
            send_via_sms=request.form.get('send_via_sms') == 'on',
            send_via_app=request.form.get('send_via_app') != 'off',
            status='待发送',
            scheduled_time=datetime.strptime(request.form.get('scheduled_time'), '%Y-%m-%d %H:%M') if request.form.get('scheduled_time') else None,
            priority=int(request.form.get('priority', 0))
        )
        
        db.session.add(notification)
        db.session.commit()
        
        flash(f'消息已创建，编号：{notification_number}', 'success')
        return redirect(url_for('notification.list_notifications'))
    
    users = User.query.filter_by(is_active=True).all()
    patients = Patient.query.filter_by(is_active=True).all()
    notification_types = ['系统通知', '挂号通知', '检查报告', '出院结算', '复诊提醒', '手术通知', '药品提醒', '科研审核', '科研审核结果', '设备预约', '待办提醒']
    
    return render_template('notification/send.html',
                          title='发送消息',
                          users=users,
                          patients=patients,
                          notification_types=notification_types)


@notification.route('/todos')
@login_required
def list_todos():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status', '')
    priority = request.args.get('priority', '')
    
    query = Todo.query.filter_by(user_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    if priority:
        query = query.filter_by(priority=priority)
    
    pagination = query.order_by(Todo.due_date.asc(), Todo.priority.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    statuses = ['待处理', '处理中', '已完成', '已取消']
    priorities = ['高', '普通', '低']
    
    pending_count = Todo.query.filter_by(
        user_id=current_user.id,
        status='待处理'
    ).count()
    
    today = date.today()
    overdue_count = Todo.query.filter(
        Todo.user_id == current_user.id,
        Todo.status.in_(['待处理', '处理中']),
        Todo.due_date < today
    ).count()
    
    return render_template('notification/todo_list.html',
                          title='待办事项',
                          todos=pagination.items,
                          pagination=pagination,
                          statuses=statuses,
                          priorities=priorities,
                          current_status=status,
                          current_priority=priority,
                          pending_count=pending_count,
                          overdue_count=overdue_count)


@notification.route('/todo/<int:todo_id>')
@login_required
def view_todo(todo_id):
    todo = Todo.query.get_or_404(todo_id)
    return render_template('notification/todo_view.html', title='待办详情', todo=todo)


@notification.route('/todo/add', methods=['GET', 'POST'])
@login_required
def add_todo():
    if request.method == 'POST':
        todo_number = generate_todo_id()
        
        due_date_str = request.form.get('due_date')
        due_time_str = request.form.get('due_time')
        
        todo = Todo(
            todo_number=todo_number,
            user_id=current_user.id,
            patient_id=request.form.get('patient_id') or None,
            title=request.form.get('title'),
            description=request.form.get('description'),
            todo_type=request.form.get('todo_type'),
            priority=request.form.get('priority', '普通'),
            status='待处理',
            due_date=datetime.strptime(due_date_str, '%Y-%m-%d').date() if due_date_str else None,
            due_time=datetime.strptime(due_time_str, '%H:%M').time() if due_time_str else None,
            notes=request.form.get('notes')
        )
        
        db.session.add(todo)
        db.session.commit()
        
        flash(f'待办事项已创建，编号：{todo_number}', 'success')
        return redirect(url_for('notification.list_todos'))
    
    patients = Patient.query.filter_by(is_active=True).all()
    todo_types = ['复诊提醒', '检查安排', '手术准备', '病历整理', '科研任务', '会议安排', '其他']
    priorities = ['高', '普通', '低']
    
    return render_template('notification/todo_add.html',
                          title='添加待办',
                          patients=patients,
                          todo_types=todo_types,
                          priorities=priorities)


@notification.route('/todo/<int:todo_id>/complete', methods=['POST'])
@login_required
def complete_todo(todo_id):
    todo = Todo.query.get_or_404(todo_id)
    todo.status = '已完成'
    todo.completed_at = datetime.utcnow()
    todo.completed_by = current_user.id
    db.session.commit()
    
    flash('待办事项已完成', 'success')
    return redirect(url_for('notification.list_todos'))


@notification.route('/generate_followup_reminder', methods=['POST'])
@login_required
def generate_followup_reminder():
    patient_id = request.form.get('patient_id')
    followup_date_str = request.form.get('followup_date')
    doctor_id = request.form.get('doctor_id') or current_user.id
    
    if not patient_id or not followup_date_str:
        return jsonify({'success': False, 'message': '请提供患者和复诊日期'})
    
    try:
        followup_date = datetime.strptime(followup_date_str, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'success': False, 'message': '日期格式错误'})
    
    patient = Patient.query.get(patient_id)
    if not patient:
        return jsonify({'success': False, 'message': '患者不存在'})
    
    reminder_date = followup_date - timedelta(days=3)
    
    todo_number = generate_todo_id()
    todo = Todo(
        todo_number=todo_number,
        user_id=doctor_id,
        patient_id=patient_id,
        title=f'复诊提醒：{patient.name}',
        description=f'患者 {patient.name} 将于 {followup_date} 复诊，请提前准备相关病历资料。',
        todo_type='复诊提醒',
        priority='高',
        status='待处理',
        due_date=reminder_date,
        due_time=datetime.strptime('09:00', '%H:%M').time()
    )
    db.session.add(todo)
    
    notification_number = generate_notification_id()
    notification = Notification(
        notification_number=notification_number,
        notification_type='复诊提醒',
        title=f'复诊提醒',
        content=f'尊敬的 {patient.name} 患者，您预约的复诊时间为 {followup_date}，请按时前往医院就诊。如有问题请提前联系您的医生。',
        patient_id=patient_id,
        recipient_type='患者',
        send_via_app=True,
        send_via_sms=True,
        status='待发送',
        scheduled_time=datetime.combine(reminder_date, datetime.strptime('09:00', '%H:%M').time()),
        priority=1
    )
    db.session.add(notification)
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '复诊提醒已创建',
        'todo_number': todo_number,
        'notification_number': notification_number
    })


@notification.route('/unread_count')
@login_required
def get_unread_count():
    unread_count = Notification.query.filter(
        Notification.recipient_type == '用户',
        Notification.recipient_ids.contains(str(current_user.id)),
        Notification.is_read == False
    ).count()
    
    pending_todo_count = Todo.query.filter_by(
        user_id=current_user.id,
        status='待处理'
    ).count()
    
    return jsonify({
        'unread_notifications': unread_count,
        'pending_todos': pending_todo_count
    })
