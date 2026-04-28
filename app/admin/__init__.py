from flask import Blueprint

admin = Blueprint('admin', __name__)

from app.routes import admin
