from flask import Blueprint

notification = Blueprint('notification', __name__)

from app.routes import notification
