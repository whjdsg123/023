from flask import Blueprint

insurance = Blueprint('insurance', __name__)

from app.routes import insurance
