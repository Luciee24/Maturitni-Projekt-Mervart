from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3

# DATABÁZE

spojeni = sqlite3.connect('databaze.db')
kurzor = spojeni.cursor()

kurzor.execute('''
    CREATE TABLE IF NOT EXISTS prispevky (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        jazyk TEXT,
        text TEXT,
        autor TEXT,
        rodic_id INTEGER
    )
''')

kurzor.execute('''
    CREATE TABLE IF NOT EXISTS uzivatele (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    )
''')


spojeni.commit()
spojeni.close()

app = Flask(__name__)
app.config['SECRET_KEY'] = '123'


def get_db_connection():
    conn = sqlite3.connect('databaze.db')
    conn.row_factory = sqlite3.Row  
    return conn

#prispevky = {} # <----- Udělala jsem z toho slovník protože se mi příspěvky ukazovali ve všech jazycích

# SEZNAM JAZYKŮ

@app.route("/home")
def home():

    temata = ["Python", "Java Script", "Type Script", "C#", "C++" ""]

    return render_template("index.html", temata=temata)

# ODESLÁNÍ/SMAZÁNÍ PŘÍSPĚVKU

@app.route("/tema/<jazyk>", methods=["GET", "POST"])
def ukaz_tema(jazyk):
    conn = get_db_connection()

    if request.method == "POST":
        napsany_text = request.form.get("prispevek")
        smazat_id = request.form.get("smazani_id")
        komentovat = request.form.get("komentar_id")

        autor = session.get('username', 'Anonym')

        if napsany_text:
            conn.execute('INSERT INTO prispevky (jazyk, text, autor) VALUES (?, ?, ?)', (jazyk, napsany_text, autor))
            conn.commit()
            print(f"Uživatel uložil do DB pro {jazyk}: {napsany_text}")

        elif smazat_id:
            conn.execute('DELETE FROM prispevky WHERE id = ?', (smazat_id,))
            conn.commit()

        elif komentovat:
            conn.execute('INSERT INTO PRISPEVKY (jazyk, text, autor) VALUES (?, ?, ?)', (jazyk, komentovat, autor))
            conn.commit()

    nactene_prispevky = conn.execute(
        'SELECT * FROM prispevky WHERE jazyk = ? AND rodic_id IS NULL',
        (jazyk,)
    ).fetchall()

    return render_template("post.html", nazev=jazyk, prispevky=nactene_prispevky)

# REGISTRACE

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if not username or not password:
            return render_template("register.html", error="Vyplň jméno i heslo >:((")

        conn = get_db_connection()

        existujici = conn.execute('SELECT * FROM uzivatele WHERE username = ?', (username,)).fetchone()

        if existujici:
            conn.close()
            return render_template("register.html", error="To je už zabraný O.O")

        hashed_password = generate_password_hash(password)

        conn.execute('INSERT INTO uzivatele (username, password) VALUES (?, ?)', (username, hashed_password))
        conn.commit()
        conn.close()

        return redirect(url_for("login"))

    return render_template("register.html")


# LOGIN

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":    
        username = request.form.get("username")
        password = request.form.get("password")

        conn = get_db_connection()
        uzivatel = conn.execute('SELECT * FROM uzivatele WHERE username = ?', (username,)).fetchone()
        conn.close()

        if uzivatel and check_password_hash(uzivatel['password'], password):
            session['username'] = uzivatel['username']
            return redirect(url_for("home"))
        else:
            return render_template("login.html", error="Špatné jméno nebo heslo!")

    return render_template("login.html")

# LOGOUT

@app.route("/logout")
def logout():
    session.pop('username', None)
    return redirect('/home')

# OMEZENÍ MAZÁNÍ JEN PRO AUTORA

@app.route("/smazat/<int:id>", methods=["POST"])
def smazat_prispevek(id):
    conn = sqlite3.connect('databaze.db')
    conn.row_factory = sqlite3.Row

    prispevek = conn.execute('SELECT * FROM prispevky WHERE id = ?', (id,)).fetchone()

    if prispevek and prispevek['autor'] == session.get('username'):
        conn.execute('DELETE FROM prispevky WHERE id = ?', (id,))
        conn.commit()
        
    jazyk_prispevku = prispevek['jazyk'] if prispevek else 'home'
    conn.close()
    
    return redirect(url_for('ukaz_tema', jazyk=jazyk_prispevku))

# JEDNOTLIVÉ PŘÍSPĚVKY
        
@app.route("/prispevek/<int:id>", methods=["GET", "POST"])
def detail_prispevku(id):
    conn = get_db_connection()
    prispevek = conn.execute('SELECT * FROM prispevky WHERE id = ?', (id,)).fetchone()

    if not prispevek:
        conn.close()
        return redirect(url_for('home'))
    
    if request.method == "POST":
        text_komentare = request.form.get("text_komentare", "").strip()
        autor = session.get('username', 'Anonym')

        if text_komentare:
            conn.execute(
                'INSERT INTO prispevky (jazyk, text, autor, rodic_id) VALUES (?, ?, ?, ?)',
                (prispevek['jazyk'], text_komentare, autor, id)
            )
            conn.commit()

    komentare = conn.execute('SELECT * FROM prispevky WHERE rodic_id = ?', (id,)).fetchall()
    conn.close()

    return render_template("prispevek.html", prispevek=prispevek, komentare=komentare)

@app.route("/smazat_komentar/<int:komentar_id>", methods=["POST"])
def smazat_komentar(komentar_id):
    conn = get_db_connection()
    komentar = conn.execute(
        'SELECT * FROM prispevky WHERE id = ? AND rodic_id IS NOT NULL',
        (komentar_id,)
    ).fetchone()

    if not komentar:
        conn.close()
        return redirect(url_for('home'))

    rodic_id = komentar['rodic_id']

    if komentar['autor'] == session.get('username'):
        conn.execute('DELETE FROM prispevky WHERE id = ?', (komentar_id,))
        conn.commit()

    conn.close()
    return redirect(url_for('detail_prispevku', id=rodic_id))

if __name__ == "__main__":
    app.run(debug=True)

