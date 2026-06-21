from decimal import Decimal

from flask import render_template, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user

from . import account_bp
from ...extensions import db
from ...models import Order, Notification
from ...validation import (
    ValidationError,
    validate_address,
    validate_email,
    validate_optional_text,
    validate_password,
    validate_person_name,
    validate_phone,
)


@account_bp.route("/account")
@login_required
def dashboard():
    recent_orders = (
        Order.query
        .filter_by(user_id=current_user.id)
        .order_by(Order.id.desc())
        .limit(5)
        .all()
    )

    unread_count = (
        Notification.query
        .filter_by(user_id=current_user.id, is_read=False)
        .count()
    )

    all_orders = Order.query.filter_by(user_id=current_user.id).all()
    total_orders = len(all_orders)
    active_orders = sum(1 for order in all_orders if order.normalized_status not in {'done', 'canceled'})
    total_spent = sum((order.total_amount() for order in all_orders if order.normalized_status == 'done'), Decimal('0.00'))

    return render_template(
        "account_dashboard.html",
        recent_orders=recent_orders,
        unread_count=unread_count,
        total_orders=total_orders,
        active_orders=active_orders,
        total_spent=total_spent,
    )


@account_bp.route("/account/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        try:
            raw_full_name = validate_optional_text(request.form.get("full_name"), max_len=200)
            full_name = validate_person_name(raw_full_name, 'ФИО') if raw_full_name else None
            email = validate_email(request.form.get('email'), required=False)
            raw_phone = validate_optional_text(request.form.get("phone"), max_len=50)
            phone = validate_phone(raw_phone) if raw_phone else None
            raw_address = validate_optional_text(request.form.get("default_address"), max_len=1000)
            default_address = validate_address(raw_address, 'Адрес по умолчанию') if raw_address else None
        except ValidationError as exc:
            flash(str(exc), "warning")
            return render_template("account_profile.html")

        existing = None
        if email:
            from ...models import User
            existing = User.query.filter(User.email == email, User.id != current_user.id).first()
        if existing:
            flash('Этот email уже используется другим пользователем.', 'warning')
            return render_template('account_profile.html')

        current_user.full_name = full_name
        current_user.email = email
        current_user.phone = phone
        current_user.default_address = default_address
        db.session.commit()
        current_app.logger.info('Пользователь %s обновил профиль.', current_user.username)
        flash("Профиль обновлён.", "success")
        return redirect(url_for("account.profile"))

    return render_template("account_profile.html")


@account_bp.route("/account/password", methods=["GET", "POST"])
@login_required
def password():
    if request.method == "POST":
        old = request.form.get("old_password", "")
        new1 = request.form.get("new_password", "")
        new2 = request.form.get("new_password2", "")

        if not current_user.check_password(old.strip()):
            flash("Текущий пароль неверный.", "danger")
            return redirect(url_for("account.password"))

        try:
            validate_password(new1, field_name="Новый пароль")
        except ValidationError as exc:
            flash(str(exc), "warning")
            return redirect(url_for("account.password"))

        if new1 != new2:
            flash("Новые пароли не совпадают.", "warning")
            return redirect(url_for("account.password"))

        current_user.set_password(new1)
        db.session.commit()
        current_app.logger.info('Пользователь %s обновил пароль.', current_user.username)
        flash("Пароль обновлён.", "success")
        return redirect(url_for("account.dashboard"))

    return render_template("account_password.html")
