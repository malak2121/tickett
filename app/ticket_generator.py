"""
Générateur de tickets CCA (format étiquette non pivotée) intégré à l'application Flask.
Utilise directement les objets Mouvement de la base de données.
Mise en page inspirée du modèle papier CCA (Article, N.Res, Désignation, Lot, Code-barres Article, Code-barres Lot, Date, Qté).
Deux codes-barres Code128 : un pour l'Article, un pour le LOT.
"""

import math
import os
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.graphics.barcode import code128

PAGE_W, PAGE_H = A4

# 2 colonnes x 4 lignes = 8 tickets par page, format "carte" non pivoté
COLS, ROWS = 2, 4
CELL_W = PAGE_W / COLS
CELL_H = PAGE_H / ROWS
MARGIN = 10

# --- Constante de conversion mm -> points ---
MM = 2.834645669  # 1 mm en points (unité ReportLab)

# --- Logo CCA ---
LOGO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo_cca.png")
LOGO_WIDTH = 48   # points (ajuste si besoin)
LOGO_HEIGHT = 24  # points (ratio ~2:1, garde la proportion de l'image)


def fmt_qte(value):
    if value is None:
        return ""
    if float(value).is_integer():
        return f"{int(value):,}".replace(",", " ")
    return f"{value:,.3f}".replace(",", " ")


def fmt_date(value):
    if value is None:
        return ""
    try:
        return value.strftime("%d/%m/%Y")
    except AttributeError:
        return str(value)


def fmt_int(value):
    if value is None or value == "":
        return "-"
    return str(value)


def valeur_lot_propre(mouvement):
    """Retourne le lot nettoyé, ou None si absent/invalide."""
    lot_str = fmt_int(mouvement.gestion_lots)
    if not lot_str or lot_str.strip() in ("", "0", "None", "-"):
        return None
    return lot_str.strip()


def draw_cca_logo(c: canvas.Canvas, x: float, y: float):
    """Dessine le logo CCA (image), (x, y) = coin bas-gauche du logo."""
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


def draw_code128_barcode(c: canvas.Canvas, code_value: str, center_x: float, y: float, max_width: float,
                          bar_height: float = 12, font_size: int = 6):
    """
    Dessine un code-barres au format CODE128, centré horizontalement sur center_x,
    avec le texte encodé affiché en dessous (humanReadable=True).
    Fonction générique réutilisée pour le code-barres ARTICLE et le code-barres LOT.
    """
    if not code_value:
        return

    c.saveState()
    try:
        barcode = code128.Code128(
            str(code_value),
            barHeight=bar_height,
            barWidth=0.65,
            humanReadable=True,
            fontSize=font_size,
        )

        # Réduit la largeur des barres si le code-barres dépasse la largeur disponible
        largeur_reelle = barcode.width
        if largeur_reelle > max_width:
            ratio = max_width / largeur_reelle
            barcode.barWidth = max(0.65 * ratio, 0.18)
            barcode = code128.Code128(
                str(code_value),
                barHeight=bar_height,
                barWidth=barcode.barWidth,
                humanReadable=True,
                fontSize=font_size,
            )
            largeur_reelle = barcode.width

        x = center_x - (largeur_reelle / 2)
        barcode.drawOn(c, x, y)
    except Exception:
        # Si l'encodage échoue (caractères non supportés par Code128), on ignore silencieusement
        pass
    c.restoreState()


def draw_ticket(c: canvas.Canvas, cell_x: float, cell_y: float, mouvement):
    """Dessine un ticket individuel, orientation normale (non pivotée)."""
    c.saveState()

    left = cell_x + MARGIN
    right = cell_x + CELL_W - MARGIN
    top = cell_y + CELL_H - MARGIN
    bottom = cell_y + MARGIN
    center_x = cell_x + CELL_W / 2

    largeur_dispo = CELL_W - (2 * MARGIN) - 10

    # Cadre du ticket
    c.setLineWidth(0.6)
    c.setStrokeColorRGB(0.55, 0.55, 0.55)
    c.rect(cell_x + 3, cell_y + 3, CELL_W - 6, CELL_H - 6)

    # --- Logo CCA (haut gauche) ---
    draw_cca_logo(c, left, top - 27)

    # --- N. Res (haut droite, au même niveau que le logo, gras, décalé de 3mm à gauche) ---
    c.setFont("Helvetica-Bold", 9)
    c.drawRightString(right - (3 * MM), top - 18, f"N. Res: {fmt_int(mouvement.reservation)}")

    # --- Article (centré, éloigné du logo) ---
    c.setFont("Helvetica-Bold", 13)
    c.setFillColorRGB(0, 0, 0)
    y_article = top - 36
    valeur_article = fmt_int(mouvement.article)
    c.drawCentredString(center_x, y_article, f" {valeur_article}")

    # --- CODE-BARRES ARTICLE (Code128, centré, sous le champ Article) ---
    y_barcode_article = y_article - 16
    draw_code128_barcode(c, valeur_article, center_x, y_barcode_article, max_width=largeur_dispo)

    # --- Ligne Des (centrée, en gras, sous le code-barres Article, descendue de 3mm supplémentaires) ---
    y_row_des = y_barcode_article - 14 - (3 * MM)
    designation = str(mouvement.designation_article or "")
    if len(designation) > 36:
        designation = designation[:35] + "…"
    c.setFont("Helvetica-Bold", 8)
    c.drawCentredString(center_x, y_row_des, f" {designation}")

    # --- LOT (centré, non gras, descendu de 5mm supplémentaires) ---
    lot_str = valeur_lot_propre(mouvement)
    y_lot = y_row_des - 40 - (5 * MM)
    c.setFont("Helvetica", 10)
    c.drawCentredString(center_x, y_lot, f"LOT: {lot_str if lot_str else '-'}")

    # --- CODE-BARRES LOT (Code128, centré, sous le champ LOT) ---
    y_barcode_lot = y_lot - 16
    draw_code128_barcode(c, lot_str, center_x, y_barcode_lot, max_width=largeur_dispo)

    # --- Ligne Date (gauche, décalée de 2mm à droite, gras) + QTE (droite, gras, décalée de 1mm à gauche) ---
    y_bottom_row = bottom + 20
    c.setFont("Helvetica-Bold", 9)
    c.drawString(left + (2 * MM), y_bottom_row, f"Date: {fmt_date(mouvement.date_besoin)}")

    unite = str(mouvement.unite_qte_base or "")
    c.setFont("Helvetica-Bold", 11)
    c.drawRightString(right - (1 * MM), y_bottom_row, f"QTE: {fmt_qte(mouvement.quantite_prelevee)} {unite}")

    c.restoreState()


def generer_tickets_pdf_multiple(mouvements, output_path):
    """Génère un PDF avec 8 tickets par page (format A4, orientation normale)."""
    c = canvas.Canvas(output_path, pagesize=A4)

    rows_per_page = COLS * ROWS
    n = len(mouvements)
    n_pages = math.ceil(n / rows_per_page) if n else 0

    for page in range(n_pages):
        page_items = mouvements[page * rows_per_page:(page + 1) * rows_per_page]
        for i, mouvement in enumerate(page_items):
            col = i % COLS
            row_idx = i // COLS
            cell_x = col * CELL_W
            cell_y = PAGE_H - (row_idx + 1) * CELL_H
            draw_ticket(c, cell_x, cell_y, mouvement)
        c.showPage()

    c.save()
    return output_path


def generer_ticket_pdf(mouvement, output_path):
    """Génère un PDF avec un seul ticket (réutilise la mise en page multi-tickets)."""
    return generer_tickets_pdf_multiple([mouvement], output_path)