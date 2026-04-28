from datetime import datetime
from functools import wraps
from flask import abort
from flask_login import current_user


def generate_serial_number(prefix=''):
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    import random
    suffix = ''.join(random.choices('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ', k=6))
    return f"{prefix}{timestamp}{suffix}"


def generate_patient_id():
    return generate_serial_number('P')


def generate_registration_id():
    return generate_serial_number('R')


def generate_consultation_id():
    return generate_serial_number('C')


def generate_prescription_id():
    return generate_serial_number('RX')


def generate_examination_id():
    return generate_serial_number('E')


def generate_hospitalization_id():
    return generate_serial_number('H')


def generate_discharge_id():
    return generate_serial_number('D')


def generate_insurance_budget_id():
    return generate_serial_number('IB')


def generate_insurance_transaction_id():
    return generate_serial_number('IT')


def generate_research_id():
    return generate_serial_number('RS')


def generate_equipment_appointment_id():
    return generate_serial_number('EA')


def generate_notification_id():
    return generate_serial_number('N')


def generate_todo_id():
    return generate_serial_number('T')


def permission_required(permission):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                abort(401)
            if not current_user.has_role(permission):
                abort(403)
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def admin_required(f):
    return permission_required('管理员')(f)


def doctor_required(f):
    return permission_required('医生')(f)


def nurse_required(f):
    return permission_required('护士')(f)


def pharmacist_required(f):
    return permission_required('药师')(f)


def finance_required(f):
    return permission_required('财务')(f)


def admin_education_required(f):
    return permission_required('科教科')(f)
