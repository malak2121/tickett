import os
from datetime import datetime
from collections import defaultdict
from flask import Blueprint, render_template, request, flash, redirect, url_for, send_file, session, abort
from flask_login import login_required, current_user, logout_user
from werkzeug.utils import secure_filename
from app.excel_import import importer_excel
from app.models import db, Mouvement, User
from app.ticket_generator import generer_ticket_pdf, generer_tickets_pdf_multiple
from app.auth import is_admin

routes_bp = Blueprint('routes', __name__)

UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'xlsx', 'xls', 'xlt'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


# ---------------------------------------------------------
# HELPERS - Calcul des statistiques du tableau de bord
# ---------------------------------------------------------

def _stats_depuis_liste(mouvements_list):
    total_produits = len(mouvements_list)
    total_importes = sum(1 for m in mouvements_list if m.ticket_genere)
    total_imprimes = sum(1 for m in mouvements_list if m.ticket_imprime)

    imports_par_jour = defaultdict(int)
    for m in mouvements_list:
        if m.date_import:
            imports_par_jour[m.date_import.date()] += 1

    impressions_par_jour = defaultdict(int)
    for m in mouvements_list:
        if m.ticket_imprime and m.date_impression:
            impressions_par_jour[m.date_impression.date()] += 1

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
    mouvements_list = Mouvement.query.filter_by(importe_par=username).all()
    return _stats_depuis_liste(mouvements_list)


def calculer_stats_globales():
    mouvements_list = Mouvement.query.all()
    return _stats_depuis_liste(mouvements_list)


@routes_bp.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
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

            resultat = importer_excel(filepath, utilisateur=current_user.username)
            ids_importes = resultat.get('ids_importes', [])
            session['dernier_import_ids'] = ids_importes

            if resultat['erreurs']:
                for err in resultat['erreurs']:
                    flash(err, "danger")

            if not ids_importes:
                flash("Aucune ligne valide n'a été importée depuis ce fichier.", "danger")
                return redirect(request.url)

            mouvements_a_generer = Mouvement.query.filter(Mouvement.id.in_(ids_importes)).all()

            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            tickets_folder = os.path.join(base_dir, 'tickets')
            os.makedirs(tickets_folder, exist_ok=True)

            nom_pdf_saisi = request.form.get('nom_pdf', '').strip()
            if not nom_pdf_saisi:
                nom_pdf_saisi = "tickets_import"

            nom_pdf_secure = secure_filename(nom_pdf_saisi)
            if not nom_pdf_secure:
                nom_pdf_secure = "tickets_import"

            ticket_filename = f"{nom_pdf_secure}.pdf"
            ticket_filepath = os.path.join(tickets_folder, ticket_filename)

            generer_tickets_pdf_multiple(mouvements_a_generer, ticket_filepath)

            maintenant = datetime.now()
            action = request.form.get('action', 'importer_seulement')

            if action == 'importer_imprimer':
                # Marque comme importé ET imprimé
                for m in mouvements_a_generer:
                    m.ticket_genere = True
                    m.date_generation_ticket = maintenant
                    m.ticket_imprime = True
                    m.date_impression = maintenant
                db.session.commit()
                return redirect(url_for('routes.imprimer_tickets', filename=ticket_filename))
            else:
                # Marque uniquement comme importé (pas imprimé)
                for m in mouvements_a_generer:
                    m.ticket_genere = True
                    m.date_generation_ticket = maintenant
                db.session.commit()
                flash(f"{resultat['lignes_importees']} ligne(s) importée(s) avec succès.", "success")
                return send_file(ticket_filepath, as_attachment=True, download_name=ticket_filename)
        else:
            flash("Format de fichier non autorisé (.xlsx, .xls ou .xlt uniquement)", "danger")

    return render_template('upload.html')


@routes_bp.route('/tickets/imprimer/<filename>')
@login_required
def imprimer_tickets(filename):
    return render_template('imprimer.html', filename=secure_filename(filename))


@routes_bp.route('/tickets/fichier/<filename>')
@login_required
def fichier_ticket_inline(filename):
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tickets_folder = os.path.join(base_dir, 'tickets')
    filepath = os.path.join(tickets_folder, secure_filename(filename))

    if not os.path.exists(filepath):
        abort(404)

    return send_file(filepath, mimetype='application/pdf', as_attachment=False)


@routes_bp.route('/tickets/fichier-telecharger/<filename>')
@login_required
def fichier_ticket_telecharger(filename):
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tickets_folder = os.path.join(base_dir, 'tickets')
    filepath = os.path.join(tickets_folder, secure_filename(filename))

    if not os.path.exists(filepath):
        abort(404)

    return send_file(filepath, mimetype='application/pdf', as_attachment=True, download_name=secure_filename(filename))


@routes_bp.route('/mouvements')
@login_required
def mouvements():
    recherche = request.args.get('recherche', '').strip()
    type_recherche = request.args.get('type_recherche', 'article')
    tri = request.args.get('tri', '')
    ordre = request.args.get('ordre', 'asc')

    query = Mouvement.query

    # Un utilisateur normal ne voit que ses propres mouvements.
    # L'admin voit tout.
    if not is_admin():
        query = query.filter(Mouvement.importe_par == current_user.username)

    if recherche:
        if type_recherche == 'reservation':
            query = query.filter(Mouvement.reservation.ilike(f"%{recherche}%"))
        else:
            query = query.filter(Mouvement.article.ilike(f"%{recherche}%"))

    if tri == 'article':
        colonne = Mouvement.article
    elif tri == 'reservation':
        colonne = Mouvement.reservation
    else:
        colonne = Mouvement.date_import

    if tri and ordre == 'desc':
        query = query.order_by(colonne.desc())
    elif tri:
        query = query.order_by(colonne.asc())
    else:
        query = query.order_by(Mouvement.date_import.desc())

    tous_les_mouvements = query.all()
    dernier_import_ids = session.get('dernier_import_ids', [])

    # Détection des vrais doublons : même Article + même Réservation ensemble
    compteur_combos = {}
    for m in tous_les_mouvements:
        cle = (m.article, m.reservation)
        compteur_combos[cle] = compteur_combos.get(cle, 0) + 1

    combos_dupliquees = {cle for cle, count in compteur_combos.items() if count > 1}

    return render_template('mouvements.html',
                           mouvements=tous_les_mouvements,
                           dernier_import_ids=dernier_import_ids,
                           recherche=recherche,
                           type_recherche=type_recherche,
                           tri=tri,
                           ordre=ordre,
                           combos_dupliquees=combos_dupliquees)


@routes_bp.route('/ticket/<int:id>')
@login_required
def generer_ticket(id):
    mouvement = Mouvement.query.get_or_404(id)

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tickets_folder = os.path.join(base_dir, 'tickets')
    os.makedirs(tickets_folder, exist_ok=True)

    filename = f"ticket_{mouvement.id}.pdf"
    filepath = os.path.join(tickets_folder, filename)

    generer_ticket_pdf(mouvement, filepath)

    mouvement.ticket_genere = True
    mouvement.date_generation_ticket = datetime.now()
    db.session.commit()

    return send_file(filepath, as_attachment=True, download_name=filename)


@routes_bp.route('/tickets/telecharger-tous')
@login_required
def telecharger_tous_tickets():
    ids = session.get('dernier_import_ids', [])

    if not ids:
        flash("Aucun import récent trouvé. Importez un fichier d'abord.", "danger")
        return redirect(url_for('routes.mouvements'))

    mouvements_a_generer = Mouvement.query.filter(Mouvement.id.in_(ids)).all()

    if not mouvements_a_generer:
        flash("Les mouvements de ce lot n'existent plus.", "danger")
        return redirect(url_for('routes.mouvements'))

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tickets_folder = os.path.join(base_dir, 'tickets')
    os.makedirs(tickets_folder, exist_ok=True)

    filename = "tickets_import_complet.pdf"
    filepath = os.path.join(tickets_folder, filename)

    generer_tickets_pdf_multiple(mouvements_a_generer, filepath)

    maintenant = datetime.now()
    for m in mouvements_a_generer:
        m.ticket_genere = True
        m.date_generation_ticket = maintenant
    db.session.commit()

    return send_file(filepath, as_attachment=True, download_name=filename)


@routes_bp.route('/mouvement/supprimer/<int:id>', methods=['POST'])
@login_required
def supprimer_mouvement(id):
    mouvement = Mouvement.query.get_or_404(id)
    try:
        db.session.delete(mouvement)
        db.session.commit()
        flash("Mouvement supprimé avec succès.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Erreur lors de la suppression : {str(e)}", "danger")
    return redirect(url_for('routes.mouvements'))


@routes_bp.route('/admin/users')
@login_required
def gestion_users():
    if not is_admin():
        abort(403)

    utilisateurs_en_attente = User.query.filter_by(is_active=False).all()
    utilisateurs_actifs = User.query.filter_by(is_active=True).all()

    return render_template('gestion_users.html',
                           en_attente=utilisateurs_en_attente,
                           actifs=utilisateurs_actifs)


@routes_bp.route('/admin/user/accepter/<int:user_id>', methods=['POST'])
@login_required
def accepter_user(user_id):
    if not is_admin():
        abort(403)

    user = User.query.get_or_404(user_id)
    user.is_active = True
    db.session.commit()
    flash(f"Le compte de {user.username} a été validé.", "success")
    return redirect(url_for('routes.gestion_users'))


@routes_bp.route('/admin/user/refuser/<int:user_id>', methods=['POST'])
@login_required
def refuser_user(user_id):
    if not is_admin():
        abort(403)

    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    flash("Le compte a été refusé et supprimé.", "success")
    return redirect(url_for('routes.gestion_users'))


@routes_bp.route('/compte/supprimer', methods=['POST'])
@login_required
def supprimer_mon_compte():
    if is_admin():
        flash("Le compte administrateur principal ne peut pas être supprimé.", "danger")
        return redirect(url_for('routes.mouvements'))

    user_id = current_user.user.id
    try:
        logout_user()
        user = User.query.get(user_id)
        if user:
            db.session.delete(user)
            db.session.commit()
        flash("Votre compte a été supprimé définitivement.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Erreur lors de la suppression de votre compte : {str(e)}", "danger")
        return redirect(url_for('routes.mouvements'))

    return redirect(url_for('auth.login'))


# ---------------------------------------------------------
# SUIVI PAR UTILISATEUR (admin uniquement)
# ---------------------------------------------------------

@routes_bp.route('/admin/suivi-utilisateurs')
@login_required
def suivi_utilisateurs():
    if not is_admin():
        abort(403)

    utilisateurs_actifs = User.query.filter_by(is_active=True).order_by(User.username).all()

    stats = {}
    for u in utilisateurs_actifs:
        stats[u.username] = Mouvement.query.filter_by(importe_par=u.username).count()

    return render_template('suivi_utilisateurs.html',
                           utilisateurs=utilisateurs_actifs,
                           stats=stats)


@routes_bp.route('/admin/suivi-utilisateurs/<username>')
@login_required
def suivi_utilisateur_detail(username):
    if not is_admin():
        abort(403)

    mouvements_utilisateur = Mouvement.query.filter_by(importe_par=username) \
        .order_by(Mouvement.date_import.desc()).all()

    groupes = defaultdict(list)
    for m in mouvements_utilisateur:
        cle_jour = m.date_import.date() if m.date_import else None
        groupes[cle_jour].append(m)

    jours_tries = sorted(groupes.keys(), key=lambda d: (d is None, d), reverse=True)
    jours = [(jour, groupes[jour]) for jour in jours_tries]

    return render_template('suivi_utilisateur_detail.html',
                           username=username,
                           jours=jours,
                           total=len(mouvements_utilisateur))


# ---------------------------------------------------------
# TABLEAU DE BORD (personnel et admin)
# ---------------------------------------------------------

@routes_bp.route('/tableau-de-bord')
@login_required
def tableau_bord():
    stats = calculer_stats_utilisateur(current_user.username)
    return render_template('tableau_bord.html',
                           username=current_user.username,
                           stats=stats,
                           vue_admin=False)


@routes_bp.route('/admin/tableau-de-bord')
@login_required
def admin_tableau_bord():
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

    return render_template('admin_tableau_bord.html',
                           stats_globales=stats_globales,
                           stats_par_utilisateur=stats_par_utilisateur)


@routes_bp.route('/admin/tableau-de-bord/<username>')
@login_required
def admin_tableau_bord_utilisateur(username):
    if not is_admin():
        abort(403)

    stats = calculer_stats_utilisateur(username)
    return render_template('tableau_bord.html',
                           username=username,
                           stats=stats,
                           vue_admin=True)


# ---------------------------------------------------------
# PAGE D'ACCUEIL (choix entre Servitude et Réception)
# ---------------------------------------------------------

@routes_bp.route('/accueil')
@login_required
def accueil():
    return render_template('home.html')


@routes_bp.route('/')
def index():
    return redirect(url_for('routes.accueil'))
@routes_bp.route('/mouvements/supprimer-tout', methods=['POST'])
@login_required
def supprimer_tout_mouvements():
    try:
        if is_admin():
            Mouvement.query.delete()
        else:
            Mouvement.query.filter_by(utilisateur=current_user.username).delete()
        db.session.commit()
        flash("Tous les mouvements ont été supprimés.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Erreur lors de la suppression : {str(e)}", "danger")
    return redirect(url_for('routes.mouvements'))