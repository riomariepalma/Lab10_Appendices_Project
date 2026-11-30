import os, uuid
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from PIL import Image, UnidentifiedImageError

app = Flask(__name__)
os.makedirs(app.instance_path, exist_ok=True)
os.makedirs(os.path.join(app.static_folder, "uploads"), exist_ok=True)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-development-secret")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(app.instance_path, "app.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
ALLOWED = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG"}

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="viewer")
    display_name = db.Column(db.String(100), nullable=False)
    image_filename = db.Column(db.String(255))
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=False)

@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None

def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if current_user.role != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped

def save_profile_image(upload):
    if not upload or not upload.filename:
        return None
    safe_name = secure_filename(upload.filename)
    if "." not in safe_name:
        raise ValueError("Choose a JPG, JPEG, or PNG image.")
    ext = safe_name.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED:
        raise ValueError("Only JPG, JPEG, and PNG images are allowed.")
    try:
        upload.stream.seek(0)
        image = Image.open(upload.stream)
        if image.format != ALLOWED[ext]:
            raise ValueError("The image content does not match its extension.")
        image.verify()
        upload.stream.seek(0)
        image = Image.open(upload.stream)
        image.load()
        filename = secure_filename(f"{uuid.uuid4().hex}.{ext}")
        image.save(os.path.join(app.static_folder, "uploads", filename))
        return filename
    except (UnidentifiedImageError, OSError):
        raise ValueError("The uploaded file is not a valid image.")

@app.route("/")
def home():
    return redirect(url_for("dashboard" if current_user.is_authenticated else "login"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = request.form.get("display_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or not password:
            flash("Please complete all fields.", "danger")
        elif len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("That email is already registered.", "danger")
        else:
            user = User(display_name=name, email=email, role="viewer")
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash("Registration successful. You can now log in.", "success")
            return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            flash("Login successful.", "success")
            next_page = request.args.get("next", "")
            if next_page.startswith("/") and not next_page.startswith("//"):
                return redirect(next_page)
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have logged out.", "success")
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    students = Student.query.order_by(Student.id).all()
    return render_template("dashboard.html", students=students)

@app.route("/add_student", methods=["POST"])
@admin_required
def add_student():
    name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    if not name or not email:
        flash("Please complete both student fields.", "danger")
    else:
        db.session.add(Student(full_name=name, email=email))
        db.session.commit()
        flash("Student added successfully.", "success")
    return redirect(url_for("dashboard"))

@app.route("/delete_student/<int:student_id>", methods=["POST"])
@admin_required
def delete_student(student_id):
    student = db.get_or_404(Student, student_id)
    db.session.delete(student)
    db.session.commit()
    flash("Student deleted successfully.", "success")
    return redirect(url_for("dashboard"))

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        name = request.form.get("display_name", "").strip()
        upload = request.files.get("profile_image")
        if not name:
            flash("Display name cannot be empty.", "danger")
            return redirect(url_for("profile"))
        new_file = None
        if upload and upload.filename:
            try:
                new_file = save_profile_image(upload)
            except ValueError as error:
                flash(str(error), "danger")
                return redirect(url_for("profile"))
        old_file = current_user.image_filename
        current_user.display_name = name
        if new_file:
            current_user.image_filename = new_file
        db.session.commit()
        if new_file and old_file:
            old_path = os.path.join(app.static_folder, "uploads", old_file)
            if os.path.isfile(old_path):
                os.remove(old_path)
        flash("Profile updated successfully.", "success")
        return redirect(url_for("profile"))
    return render_template("profile.html")

@app.errorhandler(403)
def forbidden(error):
    return render_template("error.html", code=403,
        message="Access denied. Administrator permission is required."), 403

@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404,
        message="The requested page was not found."), 404

@app.errorhandler(413)
def too_large(error):
    flash("Image must not exceed 2 MB.", "danger")
    return redirect(url_for("profile"))

@app.cli.command("create-admin")
def create_admin():
    import click
    email = click.prompt("Admin email").strip().lower()
    password = click.prompt("Admin password", hide_input=True, confirmation_prompt=True)
    if len(password) < 8:
        click.echo("Password must contain at least 8 characters.")
        return
    if User.query.filter_by(email=email).first():
        click.echo("This email is already registered.")
        return
    admin = User(display_name="Administrator", email=email, role="admin")
    admin.set_password(password)
    db.session.add(admin)
    db.session.commit()
    click.echo("Admin account created successfully.")

with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)
