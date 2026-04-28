from flask import Blueprint

patient = Blueprint('patient', __name__)

from app.routes import patient
