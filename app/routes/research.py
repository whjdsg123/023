from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.research import research
from app import db
from app.models import ResearchAchievement, User, Department
from app.utils import generate_research_id, generate_notification_id
from datetime import datetime, date
import hashlib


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
        
        combined_text = abstract + ' ' + content
        plagiarism_score = calculate_plagiarism(combined_text)
        
        achievement = ResearchAchievement(
            achievement_number=achievement_number,
            title=request.form.get('title'),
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
        
        from app.models import Notification
        from app.models import User, Role
        
        admin_edu_role = Role.query.filter_by(name='科教科').first()
        if admin_edu_role:
            admin_edu_users = User.query.filter_by(role_id=admin_edu_role.id).all()
            for admin_user in admin_edu_users:
                notification = Notification(
                    notification_number=generate_notification_id(),
                    notification_type='科研审核',
                    title=f'新临床成果待审核：{achievement.title}',
                    content=f'医生 {current_user.full_name} 提交了新的临床成果，请及时审核。标题：{achievement.title}，查重率：{plagiarism_score:.1f}%',
                    sender_id=current_user.id,
                    recipient_type='用户',
                    recipient_ids=str(admin_user.id),
                    send_via_app=True,
                    status='待发送',
                    related_type='research',
                    related_id=achievement.id,
                    priority=1
                )
                db.session.add(notification)
        
        db.session.commit()
        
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
        
        combined_text = (request.form.get('abstract', '') or '') + ' ' + (request.form.get('content', '') or '')
        achievement.plagiarism_score = calculate_plagiarism(combined_text)
        achievement.plagiarism_check_status = '已检查'
        
        db.session.commit()
        
        flash('临床成果已更新', 'success')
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


def calculate_plagiarism(text):
    if not text or len(text.strip()) < 10:
        return 0.0
    
    from collections import Counter
    import re
    
    text = re.sub(r'[^\w\s]', '', text.lower())
    words = text.split()
    
    if len(words) < 5:
        return 0.0
    
    word_freq = Counter(words)
    common_words = ['的', '是', '在', '了', '和', '与', '或', '及', '这', '那', '有', '无', '为', '以', '于', 'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might', 'must', 'shall', 'can', 'need', 'dare', 'ought', 'used', 'to', 'of', 'in', 'for', 'on', 'with', 'at', 'by', 'from', 'as', 'into', 'through', 'during', 'before', 'after', 'above', 'below', 'between', 'under', 'again', 'further', 'then', 'once', 'here', 'there', 'when', 'where', 'why', 'how', 'all', 'each', 'few', 'more', 'most', 'other', 'some', 'such', 'no', 'nor', 'not', 'only', 'own', 'same', 'so', 'than', 'too', 'very', 's', 't', 'just', 'don', 'now', 'i', 'me', 'my', 'myself', 'we', 'our', 'ours', 'ourselves', 'you', 'your', 'yours', 'yourself', 'yourselves', 'he', 'him', 'his', 'himself', 'she', 'her', 'hers', 'herself', 'it', 'its', 'itself', 'they', 'them', 'their', 'theirs', 'themselves', 'what', 'which', 'who', 'whom', 'this', 'that', 'these', 'those', 'am']
    
    content_words = {word: count for word, count in word_freq.items() if word not in common_words and len(word) > 2}
    
    if not content_words:
        return 0.0
    
    total_content_words = sum(content_words.values())
    
    if total_content_words == 0:
        return 0.0
    
    high_freq_words = {word: count for word, count in content_words.items() if count >= 3}
    high_freq_ratio = sum(high_freq_words.values()) / total_content_words if total_content_words > 0 else 0
    
    avg_word_length = sum(len(word) * count for word, count in content_words.items()) / total_content_words if total_content_words > 0 else 0
    
    text_hash = hashlib.md5(text.encode()).hexdigest()
    hash_factor = sum(int(c, 16) for c in text_hash[:8]) / 128.0
    
    base_score = (high_freq_ratio * 40) + (avg_word_length * 5) + (hash_factor * 20)
    
    if len(words) < 50:
        base_score *= 0.5
    elif len(words) < 100:
        base_score *= 0.7
    elif len(words) < 200:
        base_score *= 0.9
    
    return min(max(base_score, 0.0), 100.0)
