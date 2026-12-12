from datetime import timezone

from email_validator import EmailNotValidError, validate_email
from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import BadRequest
from werkzeug.security import generate_password_hash

from .extensions import db
from .models import User


auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def normalize_and_validate_email(value):
    email = value.strip().lower()

    if not email:
        raise ValueError("Email is required")

    if len(email) > 255:
        raise ValueError("Email must be no more than 255 characters")

    try:
        result = validate_email(email, check_deliverability=False)
    except EmailNotValidError:
        raise ValueError("Email must be a valid email address") from None

    email = result.normalized.lower()

    if len(email) > 255:
        raise ValueError("Email must be no more than 255 characters")

    return email


def bad_request(message):
    return jsonify(code="bad_request", message=message), 400


def email_conflict():
    return jsonify(
        code="email_conflict",
        message="An account with that email already exists",
    ), 409


@auth_bp.post("/register")
def register():
    if not request.is_json:
        return bad_request("Content-Type must be application/json")

    try:
        data = request.get_json()
    except BadRequest:
        return bad_request("Request body must contain valid JSON")

    if not isinstance(data, dict):
        return bad_request("JSON body must be an object")

    unknown_fields = sorted(set(data) - {"email", "password"})

    if unknown_fields:
        return bad_request(f"Unknown field: {unknown_fields[0]}")

    for field in ("email", "password"):
        if field not in data:
            return bad_request(f"{field.capitalize()} is required")

        if not isinstance(data[field], str):
            return bad_request(f"{field.capitalize()} must be a string")

    try:
        email = normalize_and_validate_email(data["email"])
    except ValueError as exc:
        return bad_request(str(exc))

    password = data["password"]

    if not 15 <= len(password) <= 128:
        return bad_request("Password must be between 15 and 128 characters")

    existing_user = db.session.execute(
        db.select(User).where(User.email == email)
    ).scalar_one_or_none()

    if existing_user is not None:
        return email_conflict()

    user = User(
        email=email,
        password_hash=generate_password_hash(password),
    )

    db.session.add(user)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()

        existing_user = db.session.execute(
            db.select(User).where(User.email == email)
        ).scalar_one_or_none()

        if existing_user is not None:
            return email_conflict()

        raise

    created_at = user.created_at

    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    return jsonify(
        id=user.id,
        email=user.email,
        created_at=created_at.isoformat(),
    ), 201