import os
from datetime import datetime
import pandas as pd
from app.models import db, Reception


COLONNES_ATTENDUES = {
    'Article': 'article',
    'Designation': 'designation',
    'Date_Reception': 'date_reception',
    'Qte_Recue': 'qte_recue',
    'Nbre_Etiq': 'nbre_etiq',
    'Emplacement': 'emplacement',
    'Lot': 'lot',
    'Unite': 'unite',
    'NoBR': 'no_br',
}


def _lire_fichier(filepath):
    extension = os.path.splitext(filepath)[1].lower()
    if extension == '.csv':
        # Détecte automatiquement le séparateur (virgule ou point-virgule)
        # et gère le BOM (encodage Excel français courant)
        return pd.read_csv(
            filepath,
            dtype=str,
            keep_default_na=False,
            sep=None,
            engine='python',
            encoding='utf-8-sig'
        )
    else:
        return pd.read_excel(filepath, dtype=str)


def importer_reception(filepath, utilisateur=None):
    erreurs = []
    ids_importes = []
    lignes_importees = 0

    try:
        df = _lire_fichier(filepath)
    except Exception as e:
        return {
            'erreurs': [f"Impossible de lire le fichier : {str(e)}"],
            'ids_importes': [],
            'lignes_importees': 0,
        }

    colonnes_manquantes = [c for c in COLONNES_ATTENDUES if c not in df.columns]
    if colonnes_manquantes:
        erreurs.append(
            f"Colonnes manquantes dans le fichier : {', '.join(colonnes_manquantes)}"
        )
        return {'erreurs': erreurs, 'ids_importes': [], 'lignes_importees': 0}

    maintenant = datetime.now()

    for index, ligne in df.iterrows():
        try:
            article = str(ligne.get('Article', '')).strip()
            if not article:
                erreurs.append(f"Ligne {index + 2} ignorée : article vide.")
                continue

            date_reception_brute = str(ligne.get('Date_Reception', '')).strip()
            date_reception = None
            if date_reception_brute:
                for fmt in ('%d/%m/%Y', '%Y-%m-%d', '%d-%m-%Y'):
                    try:
                        date_reception = datetime.strptime(date_reception_brute, fmt).date()
                        break
                    except ValueError:
                        continue

            qte_brute = str(ligne.get('Qte_Recue', '0')).replace(',', '.').strip()
            try:
                qte_recue = float(qte_brute) if qte_brute else 0
            except ValueError:
                qte_recue = 0

            nbre_etiq_brut = str(ligne.get('Nbre_Etiq', '1')).strip()
            try:
                nbre_etiq = int(float(nbre_etiq_brut)) if nbre_etiq_brut else 1
            except ValueError:
                nbre_etiq = 1
            if nbre_etiq < 1:
                nbre_etiq = 1

            reception = Reception(
                article=article,
                designation=str(ligne.get('Designation', '')).strip(),
                date_reception=date_reception,
                qte_recue=qte_recue,
                nbre_etiq=nbre_etiq,
                emplacement=str(ligne.get('Emplacement', '')).strip(),
                lot=str(ligne.get('Lot', '')).strip(),
                unite=str(ligne.get('Unite', '')).strip(),
                no_br=str(ligne.get('NoBR', '')).strip(),
                date_import=maintenant,
                importe_par=utilisateur,
            )
            db.session.add(reception)
            db.session.flush()
            ids_importes.append(reception.id)
            lignes_importees += 1

        except Exception as e:
            erreurs.append(f"Ligne {index + 2} : erreur - {str(e)}")

    db.session.commit()

    return {
        'erreurs': erreurs,
        'ids_importes': ids_importes,
        'lignes_importees': lignes_importees,
    }