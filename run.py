from app import create_app
from app.models import db

app = create_app()

# AJOUTER CE BLOC POUR CRÉER AUTOMATIQUEMENT LES TABLES MANQUANTES
with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True, use_reloader=True)