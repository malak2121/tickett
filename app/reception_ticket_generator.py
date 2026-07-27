"""
Générateur de tickets de RÉCEPTION CCA, avec la même mise en page que les
tickets de servitude (A4, 2 colonnes x 4 lignes = 8 tickets par page).
"""

import math
import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.graphics.barcode import code128

PAGE_W, PAGE_H = A4

COLS, ROWS = 2, 4
CELL_W = PAGE_W / COLS
CELL_H = PAGE_H / ROWS
MARGIN = 10

# Décalage horizontal appliqué au logo CCA, à "Date Recp" et à "QTE"
DECALAGE_DROITE = 2 * mm

# --- Logo CCA ---
LOGO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo_cca.png")
LOGO_WIDTH = 48   # points (ajuste si besoin)
LOGO_HEIGHT = 24  # points (ratio ~2:1, garde la proportion de l'image)


def fmt_qte(value):
    if value is None:
        return ""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return str(value)
    if value.is_integer():
        return f"{int(value):,}".replace(",", " ")
    return f"{value:,.3f}".replace(",", " ")


def fmt_date(value):
    if value is None:
        return "-"
    try:
        return value.strftime("%d/%m/%Y")
    except AttributeError:
        return str(value)


def fmt_int(value):
    if value is None or value == "":
        return "-"
    return str(value)


def valeur_lot_propre(reception):
    lot_str = fmt_int(reception.lot)
    if not lot_str or lot_str.strip() in ("", "0", "None", "-"):
        return None
    return lot_str.strip()


def draw_cca_logo(c: canvas.Canvas, x: float, y: float):
    """Dessine le logo CCA (image) au lieu du texte, avec (x, y) = coin bas-gauche du logo."""
    c.saveState()
    if os.path.exists(LOGO_PATH):
        c.drawImage(
            LOGO_PATH,
            x,
            y,
            width=LOGO_WIDTH,
            height=LOGO_HEIGHT,
            mask="auto",
            preserveAspectRatio=True,
        )
    c.restoreState()


def draw_barcode_br(c: canvas.Canvas, center_x: float, y: float, valeur, hauteur=16, largeur_barre=0.9):
    """Dessine un code-barres Code128 centré horizontalement, encodant la valeur passée.
    Retourne la hauteur utilisée (0 si aucune valeur exploitable)."""
    valeur = str(valeur or "").strip()
    if not valeur or valeur == "-":
        return 0
    try:
        barcode = code128.Code128(valeur, barHeight=hauteur, barWidth=largeur_barre)
    except Exception:
        return 0
    x = center_x - barcode.width / 2
    barcode.drawOn(c, x, y)
    return hauteur


def draw_ticket_reception(c: canvas.Canvas, cell_x: float, cell_y: float, reception):
    """Dessine un ticket de réception individuel."""
    c.saveState()

    left = cell_x + MARGIN
    right = cell_x + CELL_W - MARGIN
    top = cell_y + CELL_H - MARGIN
    bottom = cell_y + MARGIN
    center_x = cell_x + CELL_W / 2

    # Cadre du ticket
    c.setLineWidth(0.6)
    c.setStrokeColorRGB(0.55, 0.55, 0.55)
    c.rect(cell_x + 3, cell_y + 3, CELL_W - 6, CELL_H - 6)

    # --- Logo CCA (haut gauche, décalé de 2mm vers la droite) ---
    draw_cca_logo(c, left + DECALAGE_DROITE, top - 27)

    # --- N° BR (haut droite, gras) ---
    c.setFont("Helvetica-Bold", 10)
    c.setFillColorRGB(0, 0, 0)
    c.drawRightString(right - 15, top - 10, f"BR: {fmt_int(reception.no_br)}")

    # --- Article (centré, gros, gras) ---
    c.setFont("Helvetica-Bold", 16)
    y_article = top - 40
    c.drawCentredString(center_x, y_article, fmt_int(reception.article))

    # --- Code-barres ARTICLE (centré, sous le champ Article) ---
    y_barcode_article = y_article - 20
    draw_barcode_br(c, center_x, y_barcode_article, reception.article)

    # --- Désignation (centrée, EN GRAS) ---
    y_row_des = y_barcode_article - 22
    designation = str(reception.designation or "")
    if len(designation) > 36:
        designation = designation[:35] + "…"
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(center_x, y_row_des, designation)

    # --- Date Recp (gauche, EN GRAS, décalée de 2mm vers la droite) ---
    y_date = y_row_des - 28
    c.setFont("Helvetica-Bold", 10)
    c.drawString(left + DECALAGE_DROITE, y_date, f"Date Recp: {fmt_date(reception.date_reception)}")

    # --- QTE (gauche, gros, gras, décalée de 2mm vers la droite) ---
    y_qte = y_date - 20
    unite = str(reception.unite or "")
    c.setFont("Helvetica-Bold", 14)
    c.drawString(left + DECALAGE_DROITE, y_qte, f"{fmt_qte(reception.qte_recue)} {unite}")

    # --- LOT (centré) ---
    lot_str = valeur_lot_propre(reception)
    y_lot = y_qte - 20
    c.setFont("Helvetica", 10)
    c.drawCentredString(center_x, y_lot, f"Lot: {lot_str if lot_str else 'ND'}")

    # --- Code-barres LOT (centré, sous le champ Lot) ---
    y_barcode_lot = y_lot - 18
    draw_barcode_br(c, center_x, y_barcode_lot, lot_str)

    # --- Emplacement (droite, bas, EN GRAS) ---
    c.setFont("Helvetica-Bold", 10)
    c.drawRightString(right - 15, bottom + 12, f"Empl: {fmt_int(reception.emplacement)}")

    c.restoreState()


def generer_tickets_reception_pdf_multiple(receptions_list, output_path):
    """Génère un PDF avec 8 tickets par page, en répétant chaque réception
    selon sa valeur nbre_etiq."""
    tickets_a_generer = []
    for reception in receptions_list:
        nb_copies = reception.nbre_etiq or 1
        tickets_a_generer.extend([reception] * nb_copies)

    c = canvas.Canvas(output_path, pagesize=A4)

    rows_per_page = COLS * ROWS
    n = len(tickets_a_generer)
    n_pages = math.ceil(n / rows_per_page) if n else 0

    for page in range(n_pages):
        page_items = tickets_a_generer[page * rows_per_page:(page + 1) * rows_per_page]
        for i, reception in enumerate(page_items):
            col = i % COLS
            row_idx = i // COLS
            cell_x = col * CELL_W
            cell_y = PAGE_H - (row_idx + 1) * CELL_H
            draw_ticket_reception(c, cell_x, cell_y, reception)
        c.showPage()

    c.save()
    return output_path


def generer_ticket_reception_pdf(reception, output_path):
    """Génère un PDF avec un seul ticket de réception (mais répété nbre_etiq fois)."""
    return generer_tickets_reception_pdf_multiple([reception], output_path)
