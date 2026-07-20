import os
from datetime import datetime
from collections import defaultdict, Counter
from flask import Blueprint, render_template, request, flash, redirect, url_for, send_file, session, abort
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app.models import db, Reception, User
from app.reception_import import importer_reception
from app.reception_ticket_generator import generer_tickets_reception_pdf_multiple
from app.auth import is_admin

reception_bp = Blueprint('reception', __name__, url_prefix='/reception')

UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'csv', 'xlsx', 'xls'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def grouper_par_jour(liste):
    groupes = defaultdict(list)
    for r in liste:
        cle = r.date_import.date() if r.date_import else None
        groupes[cle].append(r)
    return sorted(groupes.items(), key=lambda x: (x[0] is None, x[0]), reverse=True)


def detecter_doublons_reception(liste):
    """Retourne l'ensemble des id en doublon (même article + même no_br)."""
    compteur = Counter((r.article, r.no_br) for r in liste)
    ids_doublons = set()
    for r in liste:
        if compteur[(r.article, r.no_br)] > 1:
            ids_doublons.add(r.id)
    return ids_doublons


def _stats_depuis_liste(liste):
    total_produits = len(liste)
    total_importes = sum(1 for r in liste if r.ticket_genere)
    total_imprimes = sum(1 for r in liste if r.ticket_imprime)

    imports_par_jour = defaultdict(int)
    for r in liste:
        if r.date_import:
            imports_par_jour[r.date_import.date()] += 1

    impressions_par_jour = defaultdict(int)
    for r in liste:
        if r.ticket_imprime and r.date_impression:
            impressions_par_jour[r.date_impression.date()] += 1

    jours_import = sorted(imports_par_jour.keys(), reverse=True)
    jours_impression = sorted(impressions_par_jour.keys(), reverse=True)

    return {
        'total_produits': total_produits,
        'total_importes': total_importes,
        'total_imprimes': total_imprimes,
        'imports_par_jour': [(j, imports_par_jour[j]) for j in jours_import],
        'impressions_par_jour': [(j, impressions_par_jour[j]) for j in jours_impression],
    }


def calculer_stats_utilisateur(username):
    liste = Reception.query.filter_by(importe_par=username).all()
    return _stats_depuis_liste(liste)


def calculer_stats_globales():
    liste = Reception.query.all()
    return _stats_depuis_liste(liste)


@reception_bp.route('/upload', methods=['GET', 'POST'])
@login_required
def upload_reception():
    if request.method == 'POST':
        if 'file' not in request.files:
            flash("Aucun fichier sélectionné", "danger")
            return redirect(request.url)

        fichier = request.files['file']

        if fichier.filename == '':
            flash("Aucun fichier sélectionné", "danger")
            return redirect(request.url)

        if fichier and allowed_file(fichier.filename):
            os.makedirs(UPLOAD_FOLDER, exist_ok=True)
            filename = secure_filename(fichier.filename)
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            fichier.save(filepath)

            resultat = importer_reception(filepath, utilisateur=current_user.username)
            ids_importes = resultat.get('ids_importes', [])
            session['dernier_import_reception_ids'] = ids_importes

            if resultat['erreurs']:
                for err in resultat['erreurs']:
                    flash(err, "danger")

            if not ids_importes:
                flash("Aucune ligne valide n'a été importée depuis ce fichier.", "danger")
                return redirect(request.url)

            receptions_a_generer = Reception.query.filter(Reception.id.in_(ids_importes)).all()

            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            tickets_folder = os.path.join(base_dir, 'tickets')
            os.makedirs(tickets_folder, exist_ok=True)

            nom_pdf_saisi = request.form.get('nom_pdf', '').strip()
            if not nom_pdf_saisi:
                nom_pdf_saisi = "tickets_reception"

            nom_pdf_secure = secure_filename(nom_pdf_saisi)
            if not nom_pdf_secure:
                nom_pdf_secure = "tickets_reception"

            ticket_filename = f"{nom_pdf_secure}.pdf"
            ticket_filepath = os.path.join(tickets_folder, ticket_filename)

            generer_tickets_reception_pdf_multiple(receptions_a_generer, ticket_filepath)

            maintenant = datetime.now()
            action = request.form.get('action', 'importer_seulement')

            if action == 'importer_imprimer':
                for r in receptions_a_generer:
                    r.ticket_genere = True
                    r.date_generation_ticket = maintenant
                    r.ticket_imprime = True
                    r.date_impression = maintenant
                db.session.commit()
                return redirect(url_for('reception.imprimer_reception', filename=ticket_filename))
            else:
                for r in receptions_a_generer:
                    r.ticket_genere = True
                    r.date_generation_ticket = maintenant
                db.session.commit()
                flash(f"{resultat['lignes_importees']} ligne(s) importée(s) avec succès.", "success")
                return send_file(ticket_filepath, as_attachment=True, download_name=ticket_filename)
        else:
            flash("Format de fichier non autorisé (.csv, .xlsx ou .xls uniquement)", "danger")

    return render_template('upload_reception.html')


@reception_bp.route('/tickets/imprimer/<filename>')
@login_required
def imprimer_reception(filename):
    return render_template('imprimer_reception.html', filename=secure_filename(filename))


@reception_bp.route('/tickets/fichier/<filename>')
@login_required
def fichier_reception_inline(filename):
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tickets_folder = os.path.join(base_dir, 'tickets')
    filepath = os.path.join(tickets_folder, secure_filename(filename))
    if not os.path.exists(filepath):
        abort(404)
    return send_file(filepath, mimetype='application/pdf', as_attachment=False)


@reception_bp.route('/tickets/fichier-telecharger/<filename>')
@login_required
def fichier_reception_telecharger(filename):
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tickets_folder = os.path.join(base_dir, 'tickets')
    filepath = os.path.join(tickets_folder, secure_filename(filename))
    if not os.path.exists(filepath):
        abort(404)
    return send_file(filepath, mimetype='application/pdf', as_attachment=True, download_name=secure_filename(filename))


@reception_bp.route('/liste')
@login_required
def mouvements_reception():
    recherche = request.args.get('recherche', '').strip()
    tri = request.args.get('tri', '')
    ordre = request.args.get('ordre', 'asc')

    query = Reception.query

    if not is_admin():
        query = query.filter(Reception.importe_par == current_user.username)

    if recherche:
        query = query.filter(Reception.article.ilike(f"%{recherche}%"))

    if tri == 'article':
        colonne = Reception.article
    elif tri == 'no_br':
        colonne = Reception.no_br
    else:
        colonne = Reception.date_import

    if tri and ordre == 'desc':
        query = query.order_by(colonne.desc())
    elif tri:
        query = query.order_by(colonne.asc())
    else:
        query = query.order_by(Reception.date_import.desc())

    toutes_les_receptions = query.all()
    dernier_import_ids = session.get('dernier_import_reception_ids', [])

    ids_doublons = detecter_doublons_reception(toutes_les_receptions)
    nb_doublons = len({(r.article, r.no_br) for r in toutes_les_receptions if r.id in ids_doublons})

    return render_template('mouvements_reception.html',
                           receptions=toutes_les_receptions,
                           dernier_import_ids=dernier_import_ids,
                           recherche=recherche,
                           tri=tri,
                           ordre=ordre,
                           ids_doublons=ids_doublons,
                           nb_doublons=nb_doublons)


@reception_bp.route('/supprimer/<int:id>', methods=['POST'])
@login_required
def supprimer_reception(id):
    reception = Reception.query.get_or_404(id)
    try:
        db.session.delete(reception)
        db.session.commit()
        flash("Réception supprimée avec succès.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Erreur lors de la suppression : {str(e)}", "danger")
    return redirect(url_for('reception.mouvements_reception'))


@reception_bp.route('/supprimer-tout', methods=['POST'])
@login_required
def supprimer_tout_reception():
    try:
        if is_admin():
            Reception.query.delete()
        else:
            Reception.query.filter_by(importe_par=current_user.username).delete()
        db.session.commit()
        flash("Toutes les réceptions ont été supprimées.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Erreur lors de la suppression : {str(e)}", "danger")
    return redirect(url_for('reception.mouvements_reception'))


@reception_bp.route('/tableau-de-bord')
@login_required
def tableau_bord_reception():
    stats = calculer_stats_utilisateur(current_user.username)
    return render_template('tableau_bord_reception.html',
                           username=current_user.username,
                           stats=stats,
                           vue_admin=False)


@reception_bp.route('/admin/tableau-de-bord')
@login_required
def admin_tableau_bord_reception():
    if not is_admin():
        abort(403)

    stats_globales = calculer_stats_globales()

    utilisateurs_actifs = User.query.filter_by(is_active=True).order_by(User.username).all()
    stats_par_utilisateur = []
    for u in utilisateurs_actifs:
        s = calculer_stats_utilisateur(u.username)
        stats_par_utilisateur.append({
            'username': u.username,
            'total_produits': s['total_produits'],
            'total_importes': s['total_importes'],
            'total_imprimes': s['total_imprimes'],
        })

    return render_template('admin_tableau_bord_reception.html',
                           stats_globales=stats_globales,
                           stats_par_utilisateur=stats_par_utilisateur)


@reception_bp.route('/admin/tableau-de-bord/<username>')
@login_required
def admin_tableau_bord_reception_utilisateur(username):
    if not is_admin():
        abort(403)
    stats = calculer_stats_utilisateur(username)
    return render_template('tableau_bord_reception.html',
                           username=username,
                           stats=stats,
                           vue_admin=True)