from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from app.models import db, User

login_manager = LoginManager()
login_manager.login_view = 'auth.login'


class AdminUser(UserMixin):
    def get_id(self):
        return "admin"

    @property
    def username(self):
        return "admin"


class RegularUser(UserMixin):
    def __init__(self, user):
        self.user = user

    def get_id(self):
        return f"user-{self.user.id}"

    @property
    def username(self):
        return self.user.username


@login_manager.user_loader
def load_user(user_id):
    if user_id == "admin":
        return AdminUser()

    if user_id.startswith("user-"):
        db_id = int(user_id.replace("user-", ""))
        user = User.query.get(db_id)
        if user:
            return RegularUser(user)

    return None


def is_admin():
    return current_user.is_authenticated and current_user.get_id() == "admin"


auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        if username == current_app.config['ADMIN_USERNAME'] and password == current_app.config['ADMIN_PASSWORD']:
            login_user(AdminUser())
            return redirect(url_for('routes.accueil'))

        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password):
            if not user.is_active:
                flash("Votre compte est en attente de validation par l'administrateur.")
                return redirect(url_for('auth.login'))

            login_user(RegularUser(user))
            return redirect(url_for('routes.accueil'))

        flash("Nom d'utilisateur ou mot de passe incorrect")

    return render_template('login.html')


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        if not username or not password:
            flash("Merci de remplir tous les champs")
            return redirect(url_for('auth.register'))

        if User.query.filter_by(username=username).first():
            flash("Ce nom d'utilisateur est déjà pris")
            return redirect(url_for('auth.register'))

        nouvel_utilisateur = User(username=username, is_active=False)
        nouvel_utilisateur.set_password(password)
        db.session.add(nouvel_utilisateur)
        db.session.commit()

        flash("Compte créé avec succès. Il doit être validé par l'administrateur avant de pouvoir vous connecter.")
        return redirect(url_for('auth.login'))

    return render_template('register.html')


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth.login'))
