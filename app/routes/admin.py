from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.admin import admin
from app import db
from app.models import User, Role, Department, Medicine, DiseaseCategory, Equipment, Ward, Bed
from app.utils import generate_serial_number
from datetime import datetime


@admin.route('/')
@login_required
def index():
    if not current_user.has_role('管理员'):
        flash('您没有管理员权限', 'danger')
        return redirect(url_for('main.index'))
    
    user_count = User.query.count()
    patient_count = db.session.execute(db.text("SELECT COUNT(*) FROM patients WHERE is_active = 1")).scalar()
    department_count = Department.query.filter_by(is_active=True).count()
    
    return render_template('admin/index.html',
                          title='管理后台',
                          user_count=user_count,
                          patient_count=patient_count,
                          department_count=department_count)


@admin.route('/users')
@login_required
def list_users():
    if not current_user.has_role('管理员'):
        flash('您没有管理员权限', 'danger')
        return redirect(url_for('main.index'))
    
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    pagination = User.query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('admin/users.html',
                          title='用户管理',
                          users=pagination.items,
                          pagination=pagination)


@admin.route('/users/add', methods=['GET', 'POST'])
@login_required
def add_user():
    if not current_user.has_role('管理员'):
        flash('您没有管理员权限', 'danger')
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'warning')
            return redirect(url_for('admin.add_user'))
        
        if User.query.filter_by(email=email).first():
            flash('邮箱已被注册', 'warning')
            return redirect(url_for('admin.add_user'))
        
        user = User(
            username=username,
            email=email,
            full_name=request.form.get('full_name'),
            role_id=request.form.get('role_id'),
            department_id=request.form.get('department_id') or None,
            is_active=request.form.get('is_active') == 'on'
        )
        user.set_password(request.form.get('password', '123456'))
        
        db.session.add(user)
        db.session.commit()
        
        flash(f'用户 {user.full_name} 创建成功', 'success')
        return redirect(url_for('admin.list_users'))
    
    roles = Role.query.all()
    departments = Department.query.filter_by(is_active=True).all()
    
    return render_template('admin/user_add.html',
                          title='添加用户',
                          roles=roles,
                          departments=departments)


@admin.route('/users/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_user(user_id):
    if not current_user.has_role('管理员'):
        flash('您没有管理员权限', 'danger')
        return redirect(url_for('main.index'))
    
    user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        user.full_name = request.form.get('full_name')
        user.email = request.form.get('email')
        user.role_id = request.form.get('role_id')
        user.department_id = request.form.get('department_id') or None
        user.is_active = request.form.get('is_active') == 'on'
        
        new_password = request.form.get('password')
        if new_password:
            user.set_password(new_password)
        
        db.session.commit()
        
        flash(f'用户 {user.full_name} 信息已更新', 'success')
        return redirect(url_for('admin.list_users'))
    
    roles = Role.query.all()
    departments = Department.query.filter_by(is_active=True).all()
    
    return render_template('admin/user_edit.html',
                          title='编辑用户',
                          user=user,
                          roles=roles,
                          departments=departments)


@admin.route('/departments')
@login_required
def list_departments():
    if not current_user.has_role('管理员'):
        flash('您没有管理员权限', 'danger')
        return redirect(url_for('main.index'))
    
    departments = Department.query.order_by(Department.code).all()
    
    return render_template('admin/departments.html',
                          title='科室管理',
                          departments=departments)


@admin.route('/departments/add', methods=['GET', 'POST'])
@login_required
def add_department():
    if not current_user.has_role('管理员'):
        flash('您没有管理员权限', 'danger')
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        code = request.form.get('code')
        
        if Department.query.filter_by(code=code).first():
            flash('科室代码已存在', 'warning')
            return redirect(url_for('admin.add_department'))
        
        department = Department(
            name=request.form.get('name'),
            code=code,
            description=request.form.get('description'),
            parent_id=request.form.get('parent_id') or None,
            is_active=request.form.get('is_active') == 'on'
        )
        
        db.session.add(department)
        db.session.commit()
        
        flash(f'科室 {department.name} 创建成功', 'success')
        return redirect(url_for('admin.list_departments'))
    
    departments = Department.query.filter_by(is_active=True).all()
    
    return render_template('admin/department_add.html',
                          title='添加科室',
                          departments=departments)


@admin.route('/medicines')
@login_required
def list_medicines():
    if not current_user.has_role('管理员') and not current_user.has_role('药师'):
        flash('您没有权限', 'danger')
        return redirect(url_for('main.index'))
    
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    pagination = Medicine.query.filter_by(is_active=True).order_by(Medicine.medicine_code).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('admin/medicines.html',
                          title='药品管理',
                          medicines=pagination.items,
                          pagination=pagination)


@admin.route('/medicines/add', methods=['GET', 'POST'])
@login_required
def add_medicine():
    if not current_user.has_role('管理员') and not current_user.has_role('药师'):
        flash('您没有权限', 'danger')
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        medicine_code = request.form.get('medicine_code')
        
        if Medicine.query.filter_by(medicine_code=medicine_code).first():
            flash('药品编码已存在', 'warning')
            return redirect(url_for('admin.add_medicine'))
        
        medicine = Medicine(
            medicine_code=medicine_code,
            generic_name=request.form.get('generic_name'),
            brand_name=request.form.get('brand_name'),
            specification=request.form.get('specification'),
            dosage_form=request.form.get('dosage_form'),
            manufacturer=request.form.get('manufacturer'),
            unit=request.form.get('unit', '片'),
            unit_price=float(request.form.get('unit_price', 0)),
            is_insurance=request.form.get('is_insurance') == 'on',
            insurance_category=request.form.get('insurance_category'),
            insurance_ratio=float(request.form.get('insurance_ratio', 0)),
            category=request.form.get('category'),
            description=request.form.get('description'),
            contraindications=request.form.get('contraindications'),
            stock_quantity=int(request.form.get('stock_quantity', 0)),
            is_active=True
        )
        
        db.session.add(medicine)
        db.session.commit()
        
        flash(f'药品 {medicine.generic_name} 添加成功', 'success')
        return redirect(url_for('admin.list_medicines'))
    
    return render_template('admin/medicine_add.html', title='添加药品')


@admin.route('/disease_categories')
@login_required
def list_disease_categories():
    if not current_user.has_role('管理员'):
        flash('您没有管理员权限', 'danger')
        return redirect(url_for('main.index'))
    
    categories = DiseaseCategory.query.filter_by(is_active=True).all()
    
    return render_template('admin/disease_categories.html',
                          title='病种分类',
                          categories=categories)


@admin.route('/disease_categories/add', methods=['GET', 'POST'])
@login_required
def add_disease_category():
    if not current_user.has_role('管理员'):
        flash('您没有管理员权限', 'danger')
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        category_code = request.form.get('category_code')
        
        if DiseaseCategory.query.filter_by(category_code=category_code).first():
            flash('病种编码已存在', 'warning')
            return redirect(url_for('admin.add_disease_category'))
        
        category = DiseaseCategory(
            category_code=category_code,
            category_name=request.form.get('category_name'),
            icd_code=request.form.get('icd_code'),
            description=request.form.get('description'),
            default_insurance_budget=float(request.form.get('default_insurance_budget', 0)),
            average_hospital_stay=int(request.form.get('average_hospital_stay', 7)),
            is_active=True
        )
        
        db.session.add(category)
        db.session.commit()
        
        flash(f'病种分类 {category.category_name} 添加成功', 'success')
        return redirect(url_for('admin.list_disease_categories'))
    
    return render_template('admin/disease_category_add.html', title='添加病种分类')


@admin.route('/equipment')
@login_required
def list_all_equipment():
    if not current_user.has_role('管理员'):
        flash('您没有管理员权限', 'danger')
        return redirect(url_for('main.index'))
    
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    pagination = Equipment.query.order_by(Equipment.equipment_code).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('admin/equipment.html',
                          title='设备管理',
                          equipment=pagination.items,
                          pagination=pagination)


@admin.route('/equipment/add', methods=['GET', 'POST'])
@login_required
def add_equipment():
    if not current_user.has_role('管理员'):
        flash('您没有管理员权限', 'danger')
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        equipment_code = request.form.get('equipment_code')
        
        if Equipment.query.filter_by(equipment_code=equipment_code).first():
            flash('设备编码已存在', 'warning')
            return redirect(url_for('admin.add_equipment'))
        
        equipment = Equipment(
            equipment_code=equipment_code,
            equipment_name=request.form.get('equipment_name'),
            equipment_type=request.form.get('equipment_type'),
            model=request.form.get('model'),
            serial_number=request.form.get('serial_number'),
            manufacturer=request.form.get('manufacturer'),
            purchase_date=datetime.strptime(request.form.get('purchase_date'), '%Y-%m-%d').date() if request.form.get('purchase_date') else None,
            department_id=request.form.get('department_id') or None,
            location=request.form.get('location'),
            default_duration=int(request.form.get('default_duration', 30)),
            price_per_session=float(request.form.get('price_per_session', 0)),
            status=request.form.get('status', '可用'),
            maintenance_cycle_days=int(request.form.get('maintenance_cycle_days', 0)) if request.form.get('maintenance_cycle_days') else None,
            last_maintenance_date=datetime.strptime(request.form.get('last_maintenance_date'), '%Y-%m-%d').date() if request.form.get('last_maintenance_date') else None,
            description=request.form.get('description'),
            is_active=True
        )
        
        db.session.add(equipment)
        db.session.commit()
        
        flash(f'设备 {equipment.equipment_name} 添加成功', 'success')
        return redirect(url_for('admin.list_all_equipment'))
    
    departments = Department.query.filter_by(is_active=True).all()
    
    return render_template('admin/equipment_add.html',
                          title='添加设备',
                          departments=departments)


@admin.route('/init_data', methods=['GET', 'POST'])
@login_required
def init_data():
    if not current_user.has_role('管理员'):
        flash('您没有管理员权限', 'danger')
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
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
        
        medicines = [
            {'code': 'MED001', 'generic': '阿莫西林胶囊', 'spec': '0.25g*24粒', 'form': '胶囊剂', 'unit': '盒', 'price': 15.8, 'insurance': True, 'ratio': 0.9, 'category': '抗生素'},
            {'code': 'MED002', 'generic': '布洛芬缓释胶囊', 'spec': '0.3g*20粒', 'form': '胶囊剂', 'unit': '盒', 'price': 12.5, 'insurance': True, 'ratio': 0.9, 'category': '解热镇痛'},
            {'code': 'MED003', 'generic': '奥美拉唑肠溶胶囊', 'spec': '20mg*14粒', 'form': '胶囊剂', 'unit': '盒', 'price': 28.0, 'insurance': True, 'ratio': 0.9, 'category': '消化系统'},
            {'code': 'MED004', 'generic': '氨氯地平片', 'spec': '5mg*28片', 'form': '片剂', 'unit': '盒', 'price': 45.0, 'insurance': True, 'ratio': 0.85, 'category': '心血管'},
            {'code': 'MED005', 'generic': '二甲双胍片', 'spec': '0.5g*30片', 'form': '片剂', 'unit': '盒', 'price': 18.0, 'insurance': True, 'ratio': 0.9, 'category': '糖尿病用药'}
        ]
        
        for med_data in medicines:
            if not Medicine.query.filter_by(medicine_code=med_data['code']).first():
                med = Medicine(
                    medicine_code=med_data['code'],
                    generic_name=med_data['generic'],
                    specification=med_data['spec'],
                    dosage_form=med_data['form'],
                    unit=med_data['unit'],
                    unit_price=med_data['price'],
                    is_insurance=med_data['insurance'],
                    insurance_ratio=med_data['ratio'],
                    category=med_data['category'],
                    stock_quantity=100,
                    is_active=True
                )
                db.session.add(med)
        
        equipment_list = [
            {'code': 'CT001', 'name': 'CT扫描仪', 'type': 'CT', 'model': '64排螺旋CT', 'duration': 30, 'price': 500},
            {'code': 'CT002', 'name': 'CT扫描仪', 'type': 'CT', 'model': '128排螺旋CT', 'duration': 25, 'price': 800},
            {'code': 'MRI001', 'name': '核磁共振', 'type': 'MRI', 'model': '3.0T超导MRI', 'duration': 45, 'price': 1200},
            {'code': 'MRI002', 'name': '核磁共振', 'type': 'MRI', 'model': '1.5T超导MRI', 'duration': 40, 'price': 800},
            {'code': 'XRAY001', 'name': 'X光机', 'type': 'X光', 'model': '数字化X光机', 'duration': 10, 'price': 80},
            {'code': 'US001', 'name': '超声诊断仪', 'type': '超声', 'model': '彩色多普勒', 'duration': 20, 'price': 150}
        ]
        
        for eq_data in equipment_list:
            if not Equipment.query.filter_by(equipment_code=eq_data['code']).first():
                eq = Equipment(
                    equipment_code=eq_data['code'],
                    equipment_name=eq_data['name'],
                    equipment_type=eq_data['type'],
                    model=eq_data['model'],
                    default_duration=eq_data['duration'],
                    price_per_session=eq_data['price'],
                    status='可用',
                    is_active=True
                )
                db.session.add(eq)
        
        diseases = [
            {'code': 'ICD10', 'name': '上呼吸道感染', 'icd': 'J06.9', 'budget': 500, 'stay': 3},
            {'code': 'ICD11', 'name': '肺炎', 'icd': 'J18.9', 'budget': 3000, 'stay': 7},
            {'code': 'ICD12', 'name': '高血压', 'icd': 'I10', 'budget': 1500, 'stay': 5},
            {'code': 'ICD13', 'name': '糖尿病', 'icd': 'E11.9', 'budget': 2000, 'stay': 5},
            {'code': 'ICD14', 'name': '急性阑尾炎', 'icd': 'K35.9', 'budget': 5000, 'stay': 7},
            {'code': 'ICD15', 'name': '胆囊结石', 'icd': 'K80.2', 'budget': 8000, 'stay': 8}
        ]
        
        for dis_data in diseases:
            if not DiseaseCategory.query.filter_by(category_code=dis_data['code']).first():
                dis = DiseaseCategory(
                    category_code=dis_data['code'],
                    category_name=dis_data['name'],
                    icd_code=dis_data['icd'],
                    default_insurance_budget=dis_data['budget'],
                    average_hospital_stay=dis_data['stay'],
                    is_active=True
                )
                db.session.add(dis)
        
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
        
        flash('基础数据初始化完成！默认管理员账号：admin，密码：admin123', 'success')
        return redirect(url_for('admin.index'))
    
    return render_template('admin/init_data.html', title='初始化数据')
