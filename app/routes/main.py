from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.main import main


@main.route('/')
@main.route('/index')
@login_required
def index():
    from app.models import Registration, Consultation, Patient, Notification, Todo
    from datetime import datetime, date
    
    today = date.today()
    
    today_registrations = Registration.query.filter(
        Registration.created_at >= datetime(today.year, today.month, today.day)
    ).count()
    
    pending_consultations = Consultation.query.filter_by(
        status='进行中'
    ).count()
    
    total_patients = Patient.query.filter_by(is_active=True).count()
    
    notifications = Notification.query.filter_by(
        recipient_type='用户'
    ).limit(10).all()
    
    todos = Todo.query.filter_by(
        status='待处理'
    ).limit(10).all()
    
    return render_template('index.html',
                          title='首页',
                          today_registrations=today_registrations,
                          pending_consultations=pending_consultations,
                          total_patients=total_patients,
                          notifications=notifications,
                          todos=todos)


@main.route('/dashboard')
@login_required
def dashboard():
    return redirect(url_for('main.index'))


@main.route('/profile')
@login_required
def profile():
    return render_template('profile.html', title='个人信息')
