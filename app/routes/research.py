from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.research import research
from app import db
from app.models import ResearchAchievement, User, Department
from app.utils import generate_research_id, generate_notification_id, calculate_advanced_plagiarism
from datetime import datetime, date


@research.route('/')
@research.route('/list')
@login_required
def list_achievements():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status', '')
    achievement_type = request.args.get('type', '')
    
    query = ResearchAchievement.query
    
    if status:
        query = query.filter_by(status=status)
    
    if achievement_type:
        query = query.filter_by(achievement_type=achievement_type)
    
    if not current_user.has_role('管理员') and not current_user.has_role('科教科'):
        query = query.filter_by(author_id=current_user.id)
    
    pagination = query.order_by(ResearchAchievement.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    statuses = ['草稿', '待审核', '审核中', '已通过', '已驳回']
    types = ['病例报告', '学术论文', '科研项目', '专利', '获奖成果', '其他']
    
    return render_template('research/list.html',
                          title='临床成果列表',
                          achievements=pagination.items,
                          pagination=pagination,
                          statuses=statuses,
                          types=types,
                          current_status=status,
                          current_type=achievement_type)


@research.route('/<int:achievement_id>')
@login_required
def view_achievement(achievement_id):
    achievement = ResearchAchievement.query.get_or_404(achievement_id)
    
    return render_template('research/view.html',
                          title='临床成果详情',
                          achievement=achievement)


@research.route('/add', methods=['GET', 'POST'])
@login_required
def add_achievement():
    if request.method == 'POST':
        achievement_number = generate_research_id()
        
        content = request.form.get('content', '')
        abstract = request.form.get('abstract', '')
        title = request.form.get('title', '')
        
        combined_text = title + ' ' + abstract + ' ' + content
        
        existing_achievements = ResearchAchievement.query.filter(
            ResearchAchievement.id != None
        ).all()
        
        existing_texts = []
        for ach in existing_achievements:
            ach_text = (ach.title or '') + ' ' + (ach.abstract or '') + ' ' + (ach.content or '')
            if len(ach_text.strip()) >= 50:
                existing_texts.append(ach_text)
        
        plagiarism_score = calculate_advanced_plagiarism(combined_text, existing_texts)
        
        high_plagiarism_warning = False
        if plagiarism_score >= 30:
            high_plagiarism_warning = True
        
        achievement = ResearchAchievement(
            achievement_number=achievement_number,
            title=title,
            achievement_type=request.form.get('achievement_type', '学术论文'),
            author_id=current_user.id,
            co_authors=request.form.get('co_authors'),
            department_id=current_user.department_id,
            abstract=abstract,
            keywords=request.form.get('keywords'),
            content=content,
            publication_date=datetime.strptime(request.form.get('publication_date'), '%Y-%m-%d').date() if request.form.get('publication_date') else None,
            publication_source=request.form.get('publication_source'),
            doi=request.form.get('doi'),
            status='待审核',
            plagiarism_check_status='已检查',
            plagiarism_score=plagiarism_score,
            submit_time=datetime.utcnow()
        )
        
        db.session.add(achievement)
        db.session.commit()
        
        from app.models import Notification, Role
        
        admin_edu_role = Role.query.filter_by(name='科教科').first()
        if admin_edu_role:
            admin_edu_users = User.query.filter_by(role_id=admin_edu_role.id).all()
            for admin_user in admin_edu_users:
                notification = Notification(
                    notification_number=generate_notification_id(),
                    notification_type='科研审核',
                    title=f'新临床成果待审核：{achievement.title}',
                    content=f'医生 {current_user.full_name} 提交了新的临床成果，请及时审核。标题：{achievement.title}，查重率：{plagiarism_score:.1f}%{"（高重复率，请重点审核）" if high_plagiarism_warning else ""}',
                    sender_id=current_user.id,
                    recipient_type='用户',
                    recipient_ids=str(admin_user.id),
                    send_via_app=True,
                    status='待发送',
                    related_type='research',
                    related_id=achievement.id,
                    priority=2 if high_plagiarism_warning else 1
                )
                db.session.add(notification)
        
        db.session.commit()
        
        if high_plagiarism_warning:
            flash(f'临床成果已提交，编号：{achievement_number}，查重率：{plagiarism_score:.1f}%（重复率较高，请注意）', 'warning')
        else:
            flash(f'临床成果已提交，编号：{achievement_number}，查重率：{plagiarism_score:.1f}%', 'success')
        
        return redirect(url_for('research.view_achievement', achievement_id=achievement.id))
    
    departments = Department.query.filter_by(is_active=True).all()
    types = ['病例报告', '学术论文', '科研项目', '专利', '获奖成果', '其他']
    
    return render_template('research/add.html',
                          title='提交临床成果',
                          departments=departments,
                          types=types)


@research.route('/<int:achievement_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_achievement(achievement_id):
    achievement = ResearchAchievement.query.get_or_404(achievement_id)
    
    if achievement.author_id != current_user.id and not current_user.has_role('管理员'):
        flash('您没有权限编辑此成果', 'danger')
        return redirect(url_for('research.view_achievement', achievement_id=achievement.id))
    
    if request.method == 'POST':
        achievement.title = request.form.get('title')
        achievement.achievement_type = request.form.get('achievement_type')
        achievement.co_authors = request.form.get('co_authors')
        achievement.abstract = request.form.get('abstract')
        achievement.keywords = request.form.get('keywords')
        achievement.content = request.form.get('content')
        achievement.publication_source = request.form.get('publication_source')
        achievement.doi = request.form.get('doi')
        
        if request.form.get('publication_date'):
            achievement.publication_date = datetime.strptime(request.form.get('publication_date'), '%Y-%m-%d').date()
        
        combined_text = (achievement.title or '') + ' ' + (request.form.get('abstract', '') or '') + ' ' + (request.form.get('content', '') or '')
        
        existing_achievements = ResearchAchievement.query.filter(
            ResearchAchievement.id != achievement.id
        ).all()
        
        existing_texts = []
        for ach in existing_achievements:
            ach_text = (ach.title or '') + ' ' + (ach.abstract or '') + ' ' + (ach.content or '')
            if len(ach_text.strip()) >= 50:
                existing_texts.append(ach_text)
        
        achievement.plagiarism_score = calculate_advanced_plagiarism(combined_text, existing_texts)
        achievement.plagiarism_check_status = '已检查'
        
        db.session.commit()
        
        flash(f'临床成果已更新，新查重率：{float(achievement.plagiarism_score):.1f}%', 'success')
        return redirect(url_for('research.view_achievement', achievement_id=achievement.id))
    
    departments = Department.query.filter_by(is_active=True).all()
    types = ['病例报告', '学术论文', '科研项目', '专利', '获奖成果', '其他']
    
    return render_template('research/edit.html',
                          title='编辑临床成果',
                          achievement=achievement,
                          departments=departments,
                          types=types)


@research.route('/<int:achievement_id>/review', methods=['GET', 'POST'])
@login_required
def review_achievement(achievement_id):
    if not current_user.has_role('科教科') and not current_user.has_role('管理员'):
        flash('您没有审核权限', 'danger')
        return redirect(url_for('research.list_achievements'))
    
    achievement = ResearchAchievement.query.get_or_404(achievement_id)
    
    if request.method == 'POST':
        action = request.form.get('action')
        review_comments = request.form.get('review_comments', '')
        
        achievement.reviewer_id = current_user.id
        achievement.review_comments = review_comments
        achievement.review_time = datetime.utcnow()
        
        if action == 'approve':
            achievement.status = '已通过'
            achievement.is_approved = True
            achievement.approval_time = datetime.utcnow()
            flash('临床成果已审核通过并入库', 'success')
        elif action == 'reject':
            achievement.status = '已驳回'
            achievement.is_approved = False
            flash('临床成果已驳回', 'warning')
        
        db.session.commit()
        
        from app.models import Notification
        
        notification = Notification(
            notification_number=generate_notification_id(),
            notification_type='科研审核结果',
            title=f'临床成果审核结果：{achievement.title}',
            content=f'您提交的临床成果《{achievement.title}》已审核{"通过" if achievement.is_approved else "驳回"}。审核意见：{review_comments or "无"}',
            recipient_type='用户',
            recipient_ids=str(achievement.author_id),
            send_via_app=True,
            status='待发送',
            related_type='research',
            related_id=achievement.id
        )
        db.session.add(notification)
        db.session.commit()
        
        return redirect(url_for('research.view_achievement', achievement_id=achievement.id))
    
    return render_template('research/review.html',
                          title='审核临床成果',
                          achievement=achievement)


@research.route('/my_achievements')
@login_required
def my_achievements():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    pagination = ResearchAchievement.query.filter_by(
        author_id=current_user.id
    ).order_by(ResearchAchievement.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('research/my_list.html',
                          title='我的成果',
                          achievements=pagination.items,
                          pagination=pagination)


@research.route('/check_plagiarism', methods=['POST'])
@login_required
def check_plagiarism_ajax():
    content = request.form.get('content', '')
    abstract = request.form.get('abstract', '')
    title = request.form.get('title', '')
    
    combined_text = title + ' ' + abstract + ' ' + content
    
    existing_achievements = ResearchAchievement.query.all()
    
    existing_texts = []
    for ach in existing_achievements:
        ach_text = (ach.title or '') + ' ' + (ach.abstract or '') + ' ' + (ach.content or '')
        if len(ach_text.strip()) >= 50:
            existing_texts.append(ach_text)
    
    plagiarism_score = calculate_advanced_plagiarism(combined_text, existing_texts)
    
    level = '低'
    level_class = 'success'
    if plagiarism_score >= 30:
        level = '高'
        level_class = 'danger'
    elif plagiarism_score >= 15:
        level = '中'
        level_class = 'warning'
    
    return {
        'score': round(plagiarism_score, 2),
        'level': level,
        'level_class': level_class,
        'message': f'查重率：{plagiarism_score:.1f}% ({level}重复)'
    }
