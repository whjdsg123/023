from flask import Blueprint

examination = Blueprint('examination', __name__)

from app.routes import examination
