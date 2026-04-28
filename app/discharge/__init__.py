from flask import Blueprint

discharge = Blueprint('discharge', __name__)

from app.routes import discharge
