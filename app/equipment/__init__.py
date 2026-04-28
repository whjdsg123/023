from flask import Blueprint

equipment = Blueprint('equipment', __name__)

from app.routes import equipment
