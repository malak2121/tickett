from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class Mouvement(db.Model):
    __tablename__ = 'mouvements'

    id = db.Column(db.Integer, primary_key=True)
    code_mouvement = db.Column(db.String(50))
    date_besoin = db.Column(db.Date)
    reservation = db.Column(db.String(50))
    magasin = db.Column(db.String(50))
    magasin_prenant = db.Column(db.String(50))
    poste_reservation = db.Column(db.String(50))
    article = db.Column(db.String(50))
    designation_article = db.Column(db.String(200))
    utilisation_libre = db.Column(db.String(100))
    emplacement = db.Column(db.String(50))
    document_achat = db.Column(db.String(50))
    quantite_requise = db.Column(db.Float)
    quantite_prelevee = db.Column(db.Float)
    a_servir = db.Column(db.Float)
    unite_qte_base = db.Column(db.String(20))
    receptionnaire = db.Column(db.String(100))
    gestion_lots = db.Column(db.String(50))
    controle_qualite = db.Column(db.String(50))
    nb_pst = db.Column(db.Integer)

    date_import = db.Column(db.DateTime)
    ticket_genere = db.Column(db.Boolean, default=False)

    # Nom d'utilisateur de la personne qui a réalisé l'import
    importe_par = db.Column(db.String(80))

    # Date/heure à laquelle le ticket a été généré (impression)
    date_generation_ticket = db.Column(db.DateTime)

    def __repr__(self):
        return f"<Mouvement {self.article} - {self.reservation}>"
    ticket_imprime = db.Column(db.Boolean, default=False, nullable=False)
    date_impression = db.Column(db.DateTime, nullable=True)


class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, default=False)  # False = en attente de validation

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
class Reception(db.Model):
    __tablename__ = 'receptions'

    id = db.Column(db.Integer, primary_key=True)
    article = db.Column(db.String(100))
    designation = db.Column(db.String(255))
    date_reception = db.Column(db.Date)
    qte_recue = db.Column(db.Numeric(12, 2))
    nbre_etiq = db.Column(db.Integer, default=1)
    emplacement = db.Column(db.String(100))
    lot = db.Column(db.String(100))
    unite = db.Column(db.String(20))
    no_br = db.Column(db.String(100))
    date_import = db.Column(db.DateTime)
    importe_par = db.Column(db.String(150))
    ticket_genere = db.Column(db.Boolean, default=False, nullable=False)
    date_generation_ticket = db.Column(db.DateTime, nullable=True)
    ticket_imprime = db.Column(db.Boolean, default=False, nullable=False)
    date_impression = db.Column(db.DateTime, nullable=True)