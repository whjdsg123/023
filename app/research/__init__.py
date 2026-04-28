from flask import Blueprint

research = Blueprint('research', __name__)

from app.routes import research
