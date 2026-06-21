from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from . import auth_bp
from ...extensions import db
from ...models import User
from ...services.email_service import send_registration_email
from ...validation import ValidationError, validate_email, validate_password, validate_required_text, validate_username


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        try:
            username = validate_username(request.form.get("username"))
            password = validate_required_text(request.form.get("password"), "Пароль", min_len=1, max_len=255)
        except ValidationError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("auth.login"))

        user = User.query.filter_by(username=username).first()
        if not user or not user.check_password(password):
            flash("Неверный логин или пароль.", "danger")
            current_app.logger.warning('Неуспешная попытка входа для логина %s', username)
            return redirect(url_for("auth.login"))

        login_user(user)
        current_app.logger.info('Пользователь %s успешно вошёл в систему.', user.username)
        return redirect(url_for("main.index"))

    return render_template("auth_login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        try:
            username = validate_username(request.form.get("username"))
            email = validate_email(request.form.get('email'), required=False)
            password = validate_password(request.form.get("password"))
        except ValidationError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("auth.register"))

        if User.query.filter_by(username=username).first():
            flash("Пользователь с таким логином уже существует.", "warning")
            current_app.logger.warning('Попытка регистрации с уже занятым логином %s', username)
            return redirect(url_for("auth.register"))

        if email and User.query.filter_by(email=email).first():
            flash('Пользователь с таким email уже существует.', 'warning')
            current_app.logger.warning('Попытка регистрации с уже занятым email %s', email)
            return redirect(url_for('auth.register'))

        user = User(username=username, email=email, is_admin=False, role="user")
        user.set_password(password)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Не удалось создать пользователя: логин или email уже заняты.", "warning")
            return redirect(url_for("auth.register"))

        current_app.logger.info('Зарегистрирован новый пользователь %s', username)
        send_registration_email(user)
        flash("Регистрация успешна. Войдите.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth_register.html")


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    from flask_login import current_user
    username = getattr(current_user, 'username', 'unknown')
    logout_user()
    current_app.logger.info('Пользователь %s вышел из системы.', username)
    flash("Вы вышли из аккаунта.", "success")
    return redirect(url_for("main.index"))
