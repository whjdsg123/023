from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db, login_manager


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, index=True, nullable=False)
    email = db.Column(db.String(120), unique=True, index=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    full_name = db.Column(db.String(64), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'))
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    role = db.relationship('Role', back_populates='users')
    department = db.relationship('Department', back_populates='users')
    registrations = db.relationship('Registration', back_populates='doctor', lazy='dynamic')
    consultations = db.relationship('Consultation', back_populates='doctor', lazy='dynamic')
    prescriptions = db.relationship('Prescription', back_populates='doctor', lazy='dynamic')
    research_achievements = db.relationship('ResearchAchievement', back_populates='author', lazy='dynamic')
    sent_notifications = db.relationship('Notification', back_populates='sender', lazy='dynamic')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def has_role(self, role_name):
        return self.role.name == role_name if self.role else False
    
    def __repr__(self):
        return f'<User {self.username}>'


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


class Role(db.Model):
    __tablename__ = 'roles'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True, nullable=False)
    description = db.Column(db.String(256))
    permissions = db.Column(db.Integer, default=0)
    
    users = db.relationship('User', back_populates='role', lazy='dynamic')
    
    def __repr__(self):
        return f'<Role {self.name}>'


class Department(db.Model):
    __tablename__ = 'departments'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), unique=True, nullable=False)
    code = db.Column(db.String(32), unique=True, nullable=False)
    description = db.Column(db.Text)
    parent_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    is_active = db.Column(db.Boolean, default=True)
    
    parent = db.relationship('Department', remote_side=[id], backref='children')
    users = db.relationship('User', back_populates='department', lazy='dynamic')
    registrations = db.relationship('Registration', back_populates='department', lazy='dynamic')
    examinations = db.relationship('Examination', back_populates='department', lazy='dynamic')
    
    def __repr__(self):
        return f'<Department {self.name}>'


class Patient(db.Model):
    __tablename__ = 'patients'
    
    id = db.Column(db.Integer, primary_key=True)
    medical_record_number = db.Column(db.String(32), unique=True, index=True, nullable=False)
    id_card_number = db.Column(db.String(18), unique=True, index=True)
    name = db.Column(db.String(64), nullable=False)
    gender = db.Column(db.String(10), nullable=False)
    birth_date = db.Column(db.Date, nullable=False)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    address = db.Column(db.String(256))
    emergency_contact = db.Column(db.String(64))
    emergency_phone = db.Column(db.String(20))
    blood_type = db.Column(db.String(10))
    allergies = db.Column(db.Text)
    medical_history = db.Column(db.Text)
    insurance_type = db.Column(db.String(32))
    insurance_number = db.Column(db.String(64))
    patient_level = db.Column(db.String(20), default='普通')
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    registrations = db.relationship('Registration', back_populates='patient', lazy='dynamic')
    medical_records = db.relationship('MedicalRecord', back_populates='patient', lazy='dynamic')
    consultations = db.relationship('Consultation', back_populates='patient', lazy='dynamic')
    prescriptions = db.relationship('Prescription', back_populates='patient', lazy='dynamic')
    examinations = db.relationship('Examination', back_populates='patient', lazy='dynamic')
    hospitalizations = db.relationship('Hospitalization', back_populates='patient', lazy='dynamic')
    insurance_budgets = db.relationship('InsuranceBudget', back_populates='patient', lazy='dynamic')
    equipment_appointments = db.relationship('EquipmentAppointment', back_populates='patient', lazy='dynamic')
    notifications = db.relationship('Notification', back_populates='patient', lazy='dynamic')
    
    def calculate_age(self):
        today = datetime.today().date()
        age = today.year - self.birth_date.year
        if today.month < self.birth_date.month or \
           (today.month == self.birth_date.month and today.day < self.birth_date.day):
            age -= 1
        return age
    
    def __repr__(self):
        return f'<Patient {self.name} ({self.medical_record_number})>'


class Registration(db.Model):
    __tablename__ = 'registrations'
    
    id = db.Column(db.Integer, primary_key=True)
    registration_number = db.Column(db.String(32), unique=True, index=True, nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    registration_type = db.Column(db.String(32), nullable=False)
    visit_number = db.Column(db.Integer, default=1)
    appointment_time = db.Column(db.DateTime)
    status = db.Column(db.String(20), default='待诊')
    priority = db.Column(db.Integer, default=0)
    queue_number = db.Column(db.Integer)
    symptoms = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    patient = db.relationship('Patient', back_populates='registrations')
    department = db.relationship('Department', back_populates='registrations')
    doctor = db.relationship('User', back_populates='registrations')
    consultation = db.relationship('Consultation', back_populates='registration', uselist=False)
    
    def __repr__(self):
        return f'<Registration {self.registration_number}>'


class Consultation(db.Model):
    __tablename__ = 'consultations'
    
    id = db.Column(db.Integer, primary_key=True)
    consultation_number = db.Column(db.String(32), unique=True, index=True, nullable=False)
    registration_id = db.Column(db.Integer, db.ForeignKey('registrations.id'), nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    chief_complaint = db.Column(db.Text)
    present_illness = db.Column(db.Text)
    past_history = db.Column(db.Text)
    physical_examination = db.Column(db.Text)
    diagnosis = db.Column(db.Text)
    treatment_plan = db.Column(db.Text)
    notes = db.Column(db.Text)
    status = db.Column(db.String(20), default='进行中')
    start_time = db.Column(db.DateTime, default=datetime.utcnow)
    end_time = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    registration = db.relationship('Registration', back_populates='consultation')
    patient = db.relationship('Patient', back_populates='consultations')
    doctor = db.relationship('User', back_populates='consultations')
    medical_record = db.relationship('MedicalRecord', back_populates='consultation', uselist=False)
    prescriptions = db.relationship('Prescription', back_populates='consultation', lazy='dynamic')
    examinations = db.relationship('Examination', back_populates='consultation', lazy='dynamic')
    
    def __repr__(self):
        return f'<Consultation {self.consultation_number}>'


class MedicalRecord(db.Model):
    __tablename__ = 'medical_records'
    
    id = db.Column(db.Integer, primary_key=True)
    record_number = db.Column(db.String(32), unique=True, index=True, nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    consultation_id = db.Column(db.Integer, db.ForeignKey('consultations.id'))
    hospitalization_id = db.Column(db.Integer, db.ForeignKey('hospitalizations.id'))
    record_type = db.Column(db.String(32), nullable=False)
    content = db.Column(db.Text)
    summary = db.Column(db.Text)
    is_archived = db.Column(db.Boolean, default=False)
    archived_at = db.Column(db.DateTime)
    archived_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    patient = db.relationship('Patient', back_populates='medical_records')
    consultation = db.relationship('Consultation', back_populates='medical_record')
    hospitalization = db.relationship('Hospitalization', back_populates='medical_records')
    
    def __repr__(self):
        return f'<MedicalRecord {self.record_number}>'


class Prescription(db.Model):
    __tablename__ = 'prescriptions'
    
    id = db.Column(db.Integer, primary_key=True)
    prescription_number = db.Column(db.String(32), unique=True, index=True, nullable=False)
    consultation_id = db.Column(db.Integer, db.ForeignKey('consultations.id'), nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    prescription_type = db.Column(db.String(20), default='西药')
    status = db.Column(db.String(20), default='待审核')
    total_amount = db.Column(db.Numeric(10, 2), default=0)
    insurance_amount = db.Column(db.Numeric(10, 2), default=0)
    self_pay_amount = db.Column(db.Numeric(10, 2), default=0)
    notes = db.Column(db.Text)
    is_checked = db.Column(db.Boolean, default=False)
    checked_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    checked_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    consultation = db.relationship('Consultation', back_populates='prescriptions')
    patient = db.relationship('Patient', back_populates='prescriptions')
    doctor = db.relationship('User', back_populates='prescriptions')
    items = db.relationship('PrescriptionItem', back_populates='prescription', lazy='dynamic',
                            cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Prescription {self.prescription_number}>'


class PrescriptionItem(db.Model):
    __tablename__ = 'prescription_items'
    
    id = db.Column(db.Integer, primary_key=True)
    prescription_id = db.Column(db.Integer, db.ForeignKey('prescriptions.id'), nullable=False)
    medicine_id = db.Column(db.Integer, db.ForeignKey('medicines.id'), nullable=False)
    dosage = db.Column(db.String(128))
    frequency = db.Column(db.String(128))
    duration = db.Column(db.String(64))
    quantity = db.Column(db.Integer, nullable=False)
    unit = db.Column(db.String(32))
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    total_price = db.Column(db.Numeric(10, 2), nullable=False)
    is_insurance = db.Column(db.Boolean, default=False)
    insurance_ratio = db.Column(db.Numeric(5, 2), default=0)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    prescription = db.relationship('Prescription', back_populates='items')
    medicine = db.relationship('Medicine', back_populates='prescription_items')
    
    def __repr__(self):
        return f'<PrescriptionItem {self.id}>'


class Medicine(db.Model):
    __tablename__ = 'medicines'
    
    id = db.Column(db.Integer, primary_key=True)
    medicine_code = db.Column(db.String(32), unique=True, index=True, nullable=False)
    generic_name = db.Column(db.String(128), nullable=False)
    brand_name = db.Column(db.String(128))
    specification = db.Column(db.String(128))
    dosage_form = db.Column(db.String(64))
    manufacturer = db.Column(db.String(256))
    unit = db.Column(db.String(32))
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    is_insurance = db.Column(db.Boolean, default=False)
    insurance_category = db.Column(db.String(32))
    insurance_ratio = db.Column(db.Numeric(5, 2), default=0)
    category = db.Column(db.String(64))
    description = db.Column(db.Text)
    contraindications = db.Column(db.Text)
    stock_quantity = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    prescription_items = db.relationship('PrescriptionItem', back_populates='medicine', lazy='dynamic')
    
    def __repr__(self):
        return f'<Medicine {self.generic_name}>'


class Examination(db.Model):
    __tablename__ = 'examinations'
    
    id = db.Column(db.Integer, primary_key=True)
    examination_number = db.Column(db.String(32), unique=True, index=True, nullable=False)
    consultation_id = db.Column(db.Integer, db.ForeignKey('consultations.id'))
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    examination_type_id = db.Column(db.Integer, db.ForeignKey('examination_types.id'), nullable=False)
    equipment_id = db.Column(db.Integer, db.ForeignKey('equipment.id'))
    clinical_indication = db.Column(db.Text)
    status = db.Column(db.String(20), default='待检查')
    priority = db.Column(db.Integer, default=0)
    scheduled_time = db.Column(db.DateTime)
    actual_start_time = db.Column(db.DateTime)
    actual_end_time = db.Column(db.DateTime)
    duration_minutes = db.Column(db.Integer)
    result = db.Column(db.Text)
    conclusion = db.Column(db.Text)
    operator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    reporter_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    reported_at = db.Column(db.DateTime)
    is_urgent = db.Column(db.Boolean, default=False)
    amount = db.Column(db.Numeric(10, 2), default=0)
    insurance_amount = db.Column(db.Numeric(10, 2), default=0)
    self_pay_amount = db.Column(db.Numeric(10, 2), default=0)
    qr_code = db.Column(db.String(256))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    consultation = db.relationship('Consultation', back_populates='examinations')
    patient = db.relationship('Patient', back_populates='examinations')
    department = db.relationship('Department', back_populates='examinations')
    examination_type = db.relationship('ExaminationType', back_populates='examinations')
    equipment = db.relationship('Equipment', back_populates='examinations')
    
    def __repr__(self):
        return f'<Examination {self.examination_number}>'


class ExaminationType(db.Model):
    __tablename__ = 'examination_types'
    
    id = db.Column(db.Integer, primary_key=True)
    type_code = db.Column(db.String(32), unique=True, index=True, nullable=False)
    type_name = db.Column(db.String(128), nullable=False)
    category = db.Column(db.String(64))
    description = db.Column(db.Text)
    default_duration = db.Column(db.Integer, default=30)
    default_price = db.Column(db.Numeric(10, 2), default=0)
    is_insurance = db.Column(db.Boolean, default=False)
    insurance_ratio = db.Column(db.Numeric(5, 2), default=0)
    requires_preparation = db.Column(db.Boolean, default=False)
    preparation_instructions = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    examinations = db.relationship('Examination', back_populates='examination_type', lazy='dynamic')
    equipment_appointments = db.relationship('EquipmentAppointment', back_populates='examination_type', lazy='dynamic')
    
    def __repr__(self):
        return f'<ExaminationType {self.type_name}>'


class Hospitalization(db.Model):
    __tablename__ = 'hospitalizations'
    
    id = db.Column(db.Integer, primary_key=True)
    admission_number = db.Column(db.String(32), unique=True, index=True, nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    ward_id = db.Column(db.Integer, db.ForeignKey('wards.id'))
    bed_id = db.Column(db.Integer, db.ForeignKey('beds.id'))
    admitting_doctor_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    attending_doctor_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    admission_diagnosis = db.Column(db.Text)
    admission_reason = db.Column(db.Text)
    admission_time = db.Column(db.DateTime, default=datetime.utcnow)
    discharge_time = db.Column(db.DateTime)
    discharge_diagnosis = db.Column(db.Text)
    discharge_summary = db.Column(db.Text)
    discharge_instructions = db.Column(db.Text)
    status = db.Column(db.String(20), default='住院中')
    total_amount = db.Column(db.Numeric(10, 2), default=0)
    insurance_amount = db.Column(db.Numeric(10, 2), default=0)
    self_pay_amount = db.Column(db.Numeric(10, 2), default=0)
    is_settled = db.Column(db.Boolean, default=False)
    settled_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    patient = db.relationship('Patient', back_populates='hospitalizations')
    medical_records = db.relationship('MedicalRecord', back_populates='hospitalization', lazy='dynamic')
    discharge = db.relationship('Discharge', back_populates='hospitalization', uselist=False)
    
    def __repr__(self):
        return f'<Hospitalization {self.admission_number}>'


class Ward(db.Model):
    __tablename__ = 'wards'
    
    id = db.Column(db.Integer, primary_key=True)
    ward_code = db.Column(db.String(32), unique=True, index=True, nullable=False)
    ward_name = db.Column(db.String(128), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    total_beds = db.Column(db.Integer, default=0)
    available_beds = db.Column(db.Integer, default=0)
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    beds = db.relationship('Bed', back_populates='ward', lazy='dynamic')
    
    def __repr__(self):
        return f'<Ward {self.ward_name}>'


class Bed(db.Model):
    __tablename__ = 'beds'
    
    id = db.Column(db.Integer, primary_key=True)
    bed_number = db.Column(db.String(32), unique=True, index=True, nullable=False)
    ward_id = db.Column(db.Integer, db.ForeignKey('wards.id'), nullable=False)
    bed_type = db.Column(db.String(32), default='普通')
    daily_rate = db.Column(db.Numeric(10, 2), default=0)
    status = db.Column(db.String(20), default='可用')
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    ward = db.relationship('Ward', back_populates='beds')
    
    def __repr__(self):
        return f'<Bed {self.bed_number}>'


class Discharge(db.Model):
    __tablename__ = 'discharges'
    
    id = db.Column(db.Integer, primary_key=True)
    discharge_number = db.Column(db.String(32), unique=True, index=True, nullable=False)
    hospitalization_id = db.Column(db.Integer, db.ForeignKey('hospitalizations.id'), nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    discharge_type = db.Column(db.String(32), default='正常出院')
    discharge_reason = db.Column(db.Text)
    discharge_time = db.Column(db.DateTime, default=datetime.utcnow)
    discharge_diagnosis = db.Column(db.Text)
    discharge_summary = db.Column(db.Text)
    follow_up_instructions = db.Column(db.Text)
    next_appointment_date = db.Column(db.Date)
    status = db.Column(db.String(20), default='待结算')
    total_amount = db.Column(db.Numeric(10, 2), default=0)
    insurance_amount = db.Column(db.Numeric(10, 2), default=0)
    self_pay_amount = db.Column(db.Numeric(10, 2), default=0)
    discount_amount = db.Column(db.Numeric(10, 2), default=0)
    actual_paid = db.Column(db.Numeric(10, 2), default=0)
    is_settled = db.Column(db.Boolean, default=False)
    settled_at = db.Column(db.DateTime)
    settled_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    hospitalization = db.relationship('Hospitalization', back_populates='discharge')
    
    def __repr__(self):
        return f'<Discharge {self.discharge_number}>'


class DiseaseCategory(db.Model):
    __tablename__ = 'disease_categories'
    
    id = db.Column(db.Integer, primary_key=True)
    category_code = db.Column(db.String(32), unique=True, index=True, nullable=False)
    category_name = db.Column(db.String(128), nullable=False)
    icd_code = db.Column(db.String(32))
    description = db.Column(db.Text)
    default_insurance_budget = db.Column(db.Numeric(10, 2), default=0)
    average_hospital_stay = db.Column(db.Integer, default=7)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    insurance_budgets = db.relationship('InsuranceBudget', back_populates='disease_category', lazy='dynamic')
    
    def __repr__(self):
        return f'<DiseaseCategory {self.category_name}>'


class InsuranceBudget(db.Model):
    __tablename__ = 'insurance_budgets'
    
    id = db.Column(db.Integer, primary_key=True)
    budget_number = db.Column(db.String(32), unique=True, index=True, nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    disease_category_id = db.Column(db.Integer, db.ForeignKey('disease_categories.id'))
    hospitalization_id = db.Column(db.Integer, db.ForeignKey('hospitalizations.id'))
    total_budget = db.Column(db.Numeric(10, 2), nullable=False)
    used_amount = db.Column(db.Numeric(10, 2), default=0)
    frozen_amount = db.Column(db.Numeric(10, 2), default=0)
    remaining_amount = db.Column(db.Numeric(10, 2), nullable=False)
    status = db.Column(db.String(20), default='正常')
    is_frozen = db.Column(db.Boolean, default=False)
    frozen_at = db.Column(db.DateTime)
    frozen_reason = db.Column(db.String(256))
    start_date = db.Column(db.Date, default=datetime.utcnow().date)
    end_date = db.Column(db.Date)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    patient = db.relationship('Patient', back_populates='insurance_budgets')
    disease_category = db.relationship('DiseaseCategory', back_populates='insurance_budgets')
    transactions = db.relationship('InsuranceTransaction', back_populates='budget', lazy='dynamic')
    
    def check_available_budget(self, amount):
        available = self.remaining_amount - self.frozen_amount
        return available >= amount
    
    def freeze_budget(self, amount, reason=''):
        if self.check_available_budget(amount):
            self.frozen_amount += amount
            self.is_frozen = True
            self.frozen_at = datetime.utcnow()
            self.frozen_reason = reason
            return True
        return False
    
    def unfreeze_budget(self, amount):
        if self.frozen_amount >= amount:
            self.frozen_amount -= amount
            if self.frozen_amount == 0:
                self.is_frozen = False
            return True
        return False
    
    def use_budget(self, amount):
        if self.remaining_amount >= amount:
            self.used_amount += amount
            self.remaining_amount -= amount
            return True
        return False
    
    def __repr__(self):
        return f'<InsuranceBudget {self.budget_number}>'


class InsuranceTransaction(db.Model):
    __tablename__ = 'insurance_transactions'
    
    id = db.Column(db.Integer, primary_key=True)
    transaction_number = db.Column(db.String(32), unique=True, index=True, nullable=False)
    budget_id = db.Column(db.Integer, db.ForeignKey('insurance_budgets.id'), nullable=False)
    transaction_type = db.Column(db.String(32), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    balance_before = db.Column(db.Numeric(10, 2))
    balance_after = db.Column(db.Numeric(10, 2))
    related_type = db.Column(db.String(32))
    related_id = db.Column(db.Integer)
    description = db.Column(db.String(256))
    operator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    budget = db.relationship('InsuranceBudget', back_populates='transactions')
    
    def __repr__(self):
        return f'<InsuranceTransaction {self.transaction_number}>'


class ResearchAchievement(db.Model):
    __tablename__ = 'research_achievements'
    
    id = db.Column(db.Integer, primary_key=True)
    achievement_number = db.Column(db.String(32), unique=True, index=True, nullable=False)
    title = db.Column(db.String(512), nullable=False)
    achievement_type = db.Column(db.String(32), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    co_authors = db.Column(db.Text)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    abstract = db.Column(db.Text)
    keywords = db.Column(db.String(512))
    content = db.Column(db.Text)
    file_path = db.Column(db.String(512))
    publication_date = db.Column(db.Date)
    publication_source = db.Column(db.String(256))
    doi = db.Column(db.String(128))
    status = db.Column(db.String(20), default='待审核')
    plagiarism_check_status = db.Column(db.String(20), default='未检查')
    plagiarism_score = db.Column(db.Numeric(5, 2))
    plagiarism_report_path = db.Column(db.String(512))
    submit_time = db.Column(db.DateTime, default=datetime.utcnow)
    reviewer_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    review_comments = db.Column(db.Text)
    review_time = db.Column(db.DateTime)
    is_approved = db.Column(db.Boolean, default=False)
    approval_time = db.Column(db.DateTime)
    is_public = db.Column(db.Boolean, default=False)
    view_count = db.Column(db.Integer, default=0)
    citation_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    author = db.relationship('User', back_populates='research_achievements')
    
    def __repr__(self):
        return f'<ResearchAchievement {self.title}>'


class Equipment(db.Model):
    __tablename__ = 'equipment'
    
    id = db.Column(db.Integer, primary_key=True)
    equipment_code = db.Column(db.String(32), unique=True, index=True, nullable=False)
    equipment_name = db.Column(db.String(128), nullable=False)
    equipment_type = db.Column(db.String(64))
    model = db.Column(db.String(64))
    serial_number = db.Column(db.String(128))
    manufacturer = db.Column(db.String(256))
    purchase_date = db.Column(db.Date)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    location = db.Column(db.String(256))
    default_duration = db.Column(db.Integer, default=30)
    price_per_session = db.Column(db.Numeric(10, 2), default=0)
    status = db.Column(db.String(20), default='可用')
    maintenance_cycle_days = db.Column(db.Integer)
    last_maintenance_date = db.Column(db.Date)
    next_maintenance_date = db.Column(db.Date)
    description = db.Column(db.Text)
    qr_code = db.Column(db.String(256))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    appointments = db.relationship('EquipmentAppointment', back_populates='equipment', lazy='dynamic')
    examinations = db.relationship('Examination', back_populates='equipment', lazy='dynamic')
    
    def __repr__(self):
        return f'<Equipment {self.equipment_name}>'


class EquipmentAppointment(db.Model):
    __tablename__ = 'equipment_appointments'
    
    id = db.Column(db.Integer, primary_key=True)
    appointment_number = db.Column(db.String(32), unique=True, index=True, nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    equipment_id = db.Column(db.Integer, db.ForeignKey('equipment.id'), nullable=False)
    examination_type_id = db.Column(db.Integer, db.ForeignKey('examination_types.id'))
    appointment_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    duration_minutes = db.Column(db.Integer, default=30)
    patient_level = db.Column(db.String(20), default='普通')
    priority = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default='已预约')
    clinical_indication = db.Column(db.Text)
    is_urgent = db.Column(db.Boolean, default=False)
    qr_code = db.Column(db.String(256))
    check_in_time = db.Column(db.DateTime)
    check_out_time = db.Column(db.DateTime)
    actual_duration_minutes = db.Column(db.Integer)
    operator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    notes = db.Column(db.Text)
    cancellation_reason = db.Column(db.Text)
    cancelled_at = db.Column(db.DateTime)
    cancelled_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    patient = db.relationship('Patient', back_populates='equipment_appointments')
    equipment = db.relationship('Equipment', back_populates='appointments')
    examination_type = db.relationship('ExaminationType', back_populates='equipment_appointments')
    
    def __repr__(self):
        return f'<EquipmentAppointment {self.appointment_number}>'


class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    notification_number = db.Column(db.String(32), unique=True, index=True, nullable=False)
    notification_type = db.Column(db.String(32), nullable=False)
    title = db.Column(db.String(256), nullable=False)
    content = db.Column(db.Text)
    sender_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'))
    recipient_type = db.Column(db.String(20), default='用户')
    recipient_ids = db.Column(db.Text)
    send_via_email = db.Column(db.Boolean, default=False)
    send_via_sms = db.Column(db.Boolean, default=False)
    send_via_app = db.Column(db.Boolean, default=True)
    status = db.Column(db.String(20), default='待发送')
    scheduled_time = db.Column(db.DateTime)
    sent_at = db.Column(db.DateTime)
    read_at = db.Column(db.DateTime)
    is_read = db.Column(db.Boolean, default=False)
    is_archived = db.Column(db.Boolean, default=False)
    related_type = db.Column(db.String(32))
    related_id = db.Column(db.Integer)
    action_url = db.Column(db.String(512))
    priority = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    sender = db.relationship('User', back_populates='sent_notifications')
    patient = db.relationship('Patient', back_populates='notifications')
    
    def __repr__(self):
        return f'<Notification {self.title}>'


class SurgerySchedule(db.Model):
    __tablename__ = 'surgery_schedules'
    
    id = db.Column(db.Integer, primary_key=True)
    schedule_number = db.Column(db.String(32), unique=True, index=True, nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    surgery_name = db.Column(db.String(256), nullable=False)
    surgery_type = db.Column(db.String(64))
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    operating_room = db.Column(db.String(64))
    surgeon_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    anesthesiologist_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    assistant_surgeon_ids = db.Column(db.Text)
    scheduled_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time)
    estimated_duration_minutes = db.Column(db.Integer, default=60)
    patient_level = db.Column(db.String(20), default='普通')
    priority = db.Column(db.Integer, default=0)
    emergency_level = db.Column(db.String(20), default='择期')
    status = db.Column(db.String(20), default='待确认')
    diagnosis = db.Column(db.Text)
    indication = db.Column(db.Text)
    pre_op_preparation = db.Column(db.Text)
    special_requirements = db.Column(db.Text)
    anesthesia_type = db.Column(db.String(64))
    blood_type_required = db.Column(db.String(10))
    blood_units_required = db.Column(db.Integer, default=0)
    notes = db.Column(db.Text)
    actual_start_time = db.Column(db.DateTime)
    actual_end_time = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    cancellation_reason = db.Column(db.Text)
    cancelled_at = db.Column(db.DateTime)
    cancelled_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    patient = db.relationship('Patient', backref='surgery_schedules')
    
    def __repr__(self):
        return f'<SurgerySchedule {self.schedule_number}>'


class ScheduledTask(db.Model):
    __tablename__ = 'scheduled_tasks'
    
    id = db.Column(db.Integer, primary_key=True)
    task_code = db.Column(db.String(64), unique=True, index=True, nullable=False)
    task_name = db.Column(db.String(128), nullable=False)
    task_type = db.Column(db.String(32), nullable=False)
    related_type = db.Column(db.String(32))
    related_id = db.Column(db.Integer)
    scheduled_time = db.Column(db.DateTime, nullable=False)
    execute_after = db.Column(db.DateTime)
    status = db.Column(db.String(20), default='待执行')
    executed_at = db.Column(db.DateTime)
    result = db.Column(db.Text)
    error_message = db.Column(db.Text)
    retry_count = db.Column(db.Integer, default=0)
    max_retries = db.Column(db.Integer, default=3)
    task_data = db.Column(db.Text)
    recipient_ids = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<ScheduledTask {self.task_code}>'


class Todo(db.Model):
    __tablename__ = 'todos'
    
    id = db.Column(db.Integer, primary_key=True)
    todo_number = db.Column(db.String(32), unique=True, index=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'))
    title = db.Column(db.String(512), nullable=False)
    description = db.Column(db.Text)
    todo_type = db.Column(db.String(32))
    priority = db.Column(db.String(20), default='普通')
    status = db.Column(db.String(20), default='待处理')
    due_date = db.Column(db.Date)
    due_time = db.Column(db.Time)
    completed_at = db.Column(db.DateTime)
    completed_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    related_type = db.Column(db.String(32))
    related_id = db.Column(db.Integer)
    action_url = db.Column(db.String(512))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<Todo {self.title}>'
