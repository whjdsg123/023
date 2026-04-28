from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_migrate import Migrate
from config import config

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = '请先登录以访问此页面。'
login_manager.login_message_category = 'warning'

migrate = Migrate()

def create_app(config_name='default'):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)
    
    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    
    from app.routes.main import main as main_blueprint
    app.register_blueprint(main_blueprint)
    
    from app.routes.auth import auth as auth_blueprint
    app.register_blueprint(auth_blueprint, url_prefix='/auth')
    
    from app.routes.patient import patient as patient_blueprint
    app.register_blueprint(patient_blueprint, url_prefix='/patient')
    
    from app.routes.registration import registration as registration_blueprint
    app.register_blueprint(registration_blueprint, url_prefix='/registration')
    
    from app.routes.consultation import consultation as consultation_blueprint
    app.register_blueprint(consultation_blueprint, url_prefix='/consultation')
    
    from app.routes.examination import examination as examination_blueprint
    app.register_blueprint(examination_blueprint, url_prefix='/examination')
    
    from app.routes.discharge import discharge as discharge_blueprint
    app.register_blueprint(discharge_blueprint, url_prefix='/discharge')
    
    from app.routes.insurance import insurance as insurance_blueprint
    app.register_blueprint(insurance_blueprint, url_prefix='/insurance')
    
    from app.routes.research import research as research_blueprint
    app.register_blueprint(research_blueprint, url_prefix='/research')
    
    from app.routes.equipment import equipment as equipment_blueprint
    app.register_blueprint(equipment_blueprint, url_prefix='/equipment')
    
    from app.routes.notification import notification as notification_blueprint
    app.register_blueprint(notification_blueprint, url_prefix='/notification')
    
    from app.routes.admin import admin as admin_blueprint
    app.register_blueprint(admin_blueprint, url_prefix='/admin')
    
    from app.routes.surgery import surgery as surgery_blueprint
    app.register_blueprint(surgery_blueprint, url_prefix='/surgery')
    
    return app

from app import models
