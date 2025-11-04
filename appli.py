from flask import Flask, request, render_template, redirect, url_for, flash, send_file
import sqlite3
from PIL import Image, ImageDraw
import qrcode
import os
import random
import string

app = Flask(__name__)
app.secret_key = "secret_key"  # Pour gérer les messages flash

# Chemin pour le fichier de sauvegarde des codes
CODES_FILE = "codes_validation.txt"

# Initialiser la base de données SQLite
def init_db():
    conn = sqlite3.connect("tickets.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT,
            email TEXT,
            numero_ticket TEXT UNIQUE,
            code_validation TEXT UNIQUE,
            attribue INTEGER DEFAULT 0 -- 0 : non attribué, 1 : attribué
        )
    """)
    conn.commit()
    conn.close()


# Générer les codes de validation si la base est vide
def generate_validation_codes():
    conn = sqlite3.connect("tickets.db")
    cursor = conn.cursor()

    # Vérifier si des codes existent déjà
    cursor.execute("SELECT COUNT(*) FROM tickets")
    count = cursor.fetchone()[0]

    if count >= 500:
        print(f"Il y a déjà {count} codes dans la base de données. Aucun nouveau code ne sera généré.")
        conn.close()
        return

    print(f"Seulement {count} codes trouvés. Génération des codes manquants pour atteindre 500...")

    generated_tickets = set()
    generated_codes = set()


    # Charger les tickets déjà générés
    cursor.execute("SELECT numero_ticket, code_validation FROM tickets")
    for numero_ticket, code_validation in cursor.fetchall():
        generated_tickets.add(numero_ticket)
        generated_codes.add(code_validation)

    with open(CODES_FILE, "a", encoding="utf-8") as file:
        for _ in range(500 - count):
            while True:
                numero_ticket = ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))
                code_validation = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
                
                if numero_ticket not in generated_tickets and code_validation not in generated_codes:
                    generated_tickets.add(numero_ticket)
                    generated_codes.add(code_validation)
                    break

            # Insérer dans la base de données
            cursor.execute("""
                INSERT INTO tickets (numero_ticket, code_validation)
                VALUES (?, ?)
            """, (numero_ticket, code_validation))

            # Écrire dans le fichier texte
            file.write(f"Ticket: {numero_ticket}, Code: {code_validation}\n")

    conn.commit()
    conn.close()
    print("Codes manquants générés et sauvegardés avec succès.")

# Assigner un ticket à un utilisateur
def assign_ticket(nom, email, code_validation):
    conn = sqlite3.connect("tickets.db")
    cursor = conn.cursor()

    cursor.execute("""
        SELECT numero_ticket FROM tickets WHERE code_validation = ? AND attribue = 0
    """, (code_validation,))
    result = cursor.fetchone()

    if result:
        numero_ticket = result[0]
        cursor.execute("""
            UPDATE tickets SET nom = ?, email = ?, attribue = 1
            WHERE code_validation = ?
        """, (nom, email, code_validation))
        conn.commit()
        conn.close()
        return numero_ticket
    else:
        conn.close()
        return None

# Générer un ticket personnalisé avec QR Code
def generate_ticket_with_qr(nom, email, numero_ticket, code_validation):
    ticket_template = Image.new("RGB", (800, 400), "white")
    draw = ImageDraw.Draw(ticket_template)

    draw.text((50, 50), f"Nom : {nom}", fill="black")
    draw.text((50, 100), f"Email : {email}", fill="black")
    draw.text((50, 150), f"Numéro du ticket : {numero_ticket}", fill="black",)
    draw.text((50, 200), f"Code de validation : {code_validation}", fill="black")

    qr_data = f"Ticket N°: {numero_ticket}, Code: {code_validation}"
    qr = qrcode.QRCode(box_size=10, border=2)
    qr.add_data(qr_data)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")

    qr_img = qr_img.resize((200, 200))
    ticket_template.paste(qr_img, (400, 50))

    if not os.path.exists("generated_tickets"):
        os.makedirs("generated_tickets")

    file_name = f"ticket_{nom.replace(' ', '_')}.png"
    file_path = os.path.join("generated_tickets", file_name)
    ticket_template.save(file_path)
    return file_path

@app.route("/", methods=["GET", "POST"])
def formulaire():
    if request.method == "POST":
        nom = request.form.get("nom")
        email = request.form.get("email")
        code_validation = request.form.get("code_validation")

        if nom and email and code_validation:
            numero_ticket = assign_ticket(nom, email, code_validation)
            if numero_ticket:
                ticket_path = generate_ticket_with_qr(nom, email, numero_ticket, code_validation)
                flash(f"Votre ticket a été généré avec succès ! <a href='{url_for('download_ticket', filename=os.path.basename(ticket_path))}'>Télécharger ici</a>", "success")
                return redirect(url_for("formulaire"))
            else:
                flash("Code de validation invalide ou déjà utilisé.", "danger")
        else:
            flash("Veuillez remplir tous les champs.", "danger")

    return render_template("formulaire.html")

@app.route("/download/<filename>")
def download_ticket(filename):
    return send_file(os.path.join("generated_tickets", filename), as_attachment=True)




if __name__ == "__main__":
    init_db()
    generate_validation_codes()
    app.run(debug=True)
