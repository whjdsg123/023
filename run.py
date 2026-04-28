import os
import sys

from app import create_app, db
from app.models import User, Role, Department, Medicine, Equipment, DiseaseCategory

app = create_app(os.getenv('FLASK_CONFIG') or 'default')

try:
    from app.scheduler import init_scheduler, shutdown_scheduler
    import atexit
    
    with app.app_context():
        scheduler = init_scheduler(app)
    
    @app.teardown_appcontext
    def shutdown_scheduler_on_exit(exception=None):
        pass
    
    atexit.register(shutdown_scheduler)
except ImportError:
    app.logger.warning('APScheduler not installed. Scheduler disabled.')
except Exception as e:
    app.logger.warning(f'Failed to start scheduler: {e}')


@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'User': User,
        'Role': Role,
        'Department': Department,
        'Medicine': Medicine,
        'Equipment': Equipment,
        'DiseaseCategory': DiseaseCategory
    }


@app.cli.command()
def initdb():
    """Initialize the database."""
    db.create_all()
    print('Database initialized.')


@app.cli.command()
def initdata():
    """Initialize basic data."""
    roles = [
        {'name': '管理员', 'description': '系统管理员，拥有所有权限'},
        {'name': '医生', 'description': '医生，可以进行问诊、开处方等'},
        {'name': '护士', 'description': '护士，可以执行医嘱、护理操作'},
        {'name': '药师', 'description': '药师，可以审核处方、发药'},
        {'name': '财务', 'description': '财务人员，可以进行结算操作'},
        {'name': '科教科', 'description': '科教科人员，可以审核科研成果'},
        {'name': '普通用户', 'description': '普通用户，基本访问权限'}
    ]
    
    for role_data in roles:
        if not Role.query.filter_by(name=role_data['name']).first():
            role = Role(
                name=role_data['name'],
                description=role_data['description']
            )
            db.session.add(role)
    
    departments = [
        {'code': '001', 'name': '内科', 'description': '内科门诊及病房'},
        {'code': '002', 'name': '外科', 'description': '外科门诊及病房'},
        {'code': '003', 'name': '儿科', 'description': '儿科门诊及病房'},
        {'code': '004', 'name': '妇产科', 'description': '妇产科门诊及病房'},
        {'code': '005', 'name': '眼科', 'description': '眼科门诊'},
        {'code': '006', 'name': '耳鼻喉科', 'description': '耳鼻喉科门诊'},
        {'code': '007', 'name': '放射科', 'description': 'CT、X光等放射检查'},
        {'code': '008', 'name': '检验科', 'description': '血液、生化等检验'},
        {'code': '009', 'name': '药剂科', 'description': '药品管理与发放'},
        {'code': '010', 'name': '行政科', 'description': '行政办公部门'}
    ]
    
    for dept_data in departments:
        if not Department.query.filter_by(code=dept_data['code']).first():
            dept = Department(
                code=dept_data['code'],
                name=dept_data['name'],
                description=dept_data['description'],
                is_active=True
            )
            db.session.add(dept)
    
    db.session.commit()
    
    admin_role = Role.query.filter_by(name='管理员').first()
    admin_dept = Department.query.filter_by(code='010').first()
    
    if not User.query.filter_by(username='admin').first():
        admin_user = User(
            username='admin',
            email='admin@hospital.com',
            full_name='系统管理员',
            role=admin_role,
            department=admin_dept,
            is_active=True
        )
        admin_user.set_password('admin123')
        db.session.add(admin_user)
        db.session.commit()
    
    print('Basic data initialized.')
    print('Default admin: username=admin, password=admin123')


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    
    print('=' * 50)
    print('医院临床管理系统')
    print('=' * 50)
    print('')
    print('请访问: http://127.0.0.1:5000')
    print('')
    print('首次使用请先初始化数据:')
    print('1. 访问: http://127.0.0.1:5000/admin/init_data')
    print('2. 或使用命令: flask initdata')
    print('')
    print('默认管理员账号: admin / admin123')
    print('=' * 50)
    
    app.run(debug=True, host='0.0.0.0', port=5000)
