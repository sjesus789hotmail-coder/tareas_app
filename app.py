# app.py
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from db import get_db, close_db

app = Flask(__name__)
app.secret_key = "super_secreto_016"  # cámbiala en producción

# Cerrar DB al fin de cada request
@app.teardown_appcontext
def teardown_db(exception):
    close_db()

# ============ Helpers ============

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Debes iniciar sesión para acceder.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper

@app.before_request
def load_logged_in_user():
    user_id = session.get("user_id")
    if user_id is None:
        g.user = None
    else:
        db = get_db()
        g.user = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()

# ============ Rutas públicas ============

@app.route("/")
def index():
    """Página principal: muestra tareas de todos (o podrías limitarlo)."""
    db = get_db()
    tasks = db.execute("""
        SELECT t.*, u.username
        FROM tasks t
        JOIN users u ON t.user_id = u.id
        ORDER BY t.created_at DESC
    """).fetchall()
    return render_template("index.html", tasks=tasks)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        # Validación básica
        if not username or not password:
            flash("Usuario y contraseña son obligatorios.", "danger")
            return render_template("register.html")

        db = get_db()

        # ¿Existe?
        exists = db.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
        if exists:
            flash("El nombre de usuario ya existe.", "danger")
            return render_template("register.html")

        password_hash = generate_password_hash(password)
        db.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)", (username, password_hash))
        db.commit()
        flash("Registro exitoso. Ahora inicia sesión.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        if not username or not password:
            flash("Usuario y contraseña son obligatorios.", "danger")
            return render_template("login.html")

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash("¡Bienvenido!", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Credenciales inválidas.", "danger")
            return render_template("login.html")

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Sesión finalizada.", "info")
    return redirect(url_for("index"))

# ============ Rutas de tareas (protegidas) ============

@app.route("/dashboard")
@login_required
def dashboard():
    """Tareas del usuario logueado."""
    db = get_db()
    tasks = db.execute("""
        SELECT * FROM tasks
        WHERE user_id=?
        ORDER BY created_at DESC
    """, (g.user["id"],)).fetchall()
    return render_template("dashboard.html", tasks=tasks)

@app.route("/tasks/create", methods=["GET", "POST"])
@login_required
def task_create():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()

        if not title:
            flash("El título es obligatorio.", "danger")
            return render_template("task_form.html", task=None)

        db = get_db()
        db.execute("INSERT INTO tasks (title, description, user_id) VALUES (?, ?, ?)",
                   (title, description, g.user["id"]))
        db.commit()
        flash("Tarea creada.", "success")
        return redirect(url_for("dashboard"))

    return render_template("task_form.html", task=None)

@app.route("/tasks/edit/<int:task_id>", methods=["GET", "POST"])
@login_required
def task_edit(task_id):
    db = get_db()
    task = db.execute("SELECT * FROM tasks WHERE id=? AND user_id=?", (task_id, g.user["id"])).fetchone()

    if not task:
        flash("Tarea no encontrada.", "warning")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()

        if not title:
            flash("El título es obligatorio.", "danger")
            return render_template("task_form.html", task=task)

        db.execute("UPDATE tasks SET title=?, description=? WHERE id=?",
                   (title, description, task_id))
        db.commit()
        flash("Tarea actualizada.", "info")
        return redirect(url_for("dashboard"))

    return render_template("task_form.html", task=task)

@app.route("/tasks/delete/<int:task_id>")
@login_required
def task_delete(task_id):
    db = get_db()
    db.execute("DELETE FROM tasks WHERE id=? AND user_id=?", (task_id, g.user["id"]))
    db.commit()
    flash("Tarea eliminada.", "warning")
    return redirect(url_for("dashboard"))

@app.route("/tasks/toggle/<int:task_id>")
@login_required
def task_toggle(task_id):
    db = get_db()
    task = db.execute("SELECT * FROM tasks WHERE id=? AND user_id=?", (task_id, g.user["id"])).fetchone()
    if not task:
        flash("Tarea no encontrada.", "warning")
        return redirect(url_for("dashboard"))

    new_val = 0 if task["completed"] else 1
    db.execute("UPDATE tasks SET completed=? WHERE id=?", (new_val, task_id))
    db.commit()
    flash("Estado actualizado.", "success")
    return redirect(url_for("dashboard"))

if __name__ == "__main__":
    app.run(debug=True)
