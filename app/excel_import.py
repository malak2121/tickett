import pandas as pd
from datetime import datetime
from app.models import db, Mouvement


def nettoyer_valeur(val, type_cible='str'):
    if pd.isna(val):
        return None

    if type_cible == 'str':
        if isinstance(val, float) and val.is_integer():
            return str(int(val))
        return str(val).strip()

    if type_cible == 'float':
        try:
            return float(val)
        except (ValueError, TypeError):
            return None

    if type_cible == 'int':
        try:
            return int(val)
        except (ValueError, TypeError):
            return None

    if type_cible == 'date':
        if isinstance(val, datetime):
            return val.date()
        try:
            return pd.to_datetime(val).date()
        except Exception:
            return None

    return val


def importer_excel(filepath, utilisateur=None):
    df = pd.read_excel(filepath, sheet_name=0)

    lignes_importees = 0
    lignes_ignorees = 0
    erreurs = []
    ids_importes = []

    for index, row in df.iterrows():
        if pd.isna(row.get('Code mouvement')):
            lignes_ignorees += 1
            continue

        try:
            mouvement = Mouvement(
                code_mouvement=nettoyer_valeur(row.get('Code mouvement'), 'str'),
                date_besoin=nettoyer_valeur(row.get('Date du besoin'), 'date'),
                reservation=nettoyer_valeur(row.get('Réservation'), 'str'),
                magasin=nettoyer_valeur(row.get('Magasin'), 'str'),
                magasin_prenant=nettoyer_valeur(row.get('Magasin prenant'), 'str'),
                poste_reservation=nettoyer_valeur(row.get('N° poste réservation trsf.'), 'str'),
                article=nettoyer_valeur(row.get('Article'), 'str'),
                designation_article=nettoyer_valeur(row.get('Désignation article'), 'str'),
                utilisation_libre=nettoyer_valeur(row.get('A utilisation libre'), 'str'),
                emplacement=nettoyer_valeur(row.get('Emplacement'), 'str'),
                document_achat=nettoyer_valeur(row.get("Document d'achat"), 'str'),
                quantite_requise=nettoyer_valeur(row.get('Quantité requise'), 'float'),
                quantite_prelevee=nettoyer_valeur(row.get('Quantité prélevée'), 'float'),
                a_servir=nettoyer_valeur(row.get('A Servir'), 'float'),
                unite_qte_base=nettoyer_valeur(row.get('Unité de qté base'), 'str'),
                receptionnaire=nettoyer_valeur(row.get('Réceptionnaire'), 'str'),
                gestion_lots=nettoyer_valeur(row.get('Gestion par lots'), 'str'),
                controle_qualite=nettoyer_valeur(row.get('En contrôle qualité'), 'str'),
                nb_pst=nettoyer_valeur(row.get('Nb.Pst'), 'int'),
                date_import=datetime.now(),
                ticket_genere=False,
                importe_par=utilisateur
            )
            db.session.add(mouvement)
            db.session.flush()
            ids_importes.append(mouvement.id)
            lignes_importees += 1

        except Exception as e:
            erreurs.append(f"Ligne {index + 2}: {str(e)}")

    db.session.commit()

    return {
        'lignes_importees': lignes_importees,
        'lignes_ignorees': lignes_ignorees,
        'erreurs': erreurs,
        'ids_importes': ids_importes
    }