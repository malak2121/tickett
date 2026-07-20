from flask import Flask, app
from config import Config
from app.models import db
from app.auth import login_manager, auth_bp, is_admin
from app.routes import routes_bp
from app.reception_routes import reception_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)
    app.register_blueprint(auth_bp)
    app.register_blueprint(routes_bp)
    app.register_blueprint(reception_bp)

    # Rend is_admin() disponible dans TOUS les templates automatiquement
    @app.context_processor
    def inject_is_admin():
        return dict(is_admin=is_admin)

    with app.app_context():
        db.create_all()

    return app