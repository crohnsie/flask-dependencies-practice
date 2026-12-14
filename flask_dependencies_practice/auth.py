from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from email_validator import EmailNotValidError, validate_email
from flask import Blueprint, current_app, g, jsonify, request
from jwt import ExpiredSignatureError, InvalidTokenError
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import BadRequest
from werkzeug.security import check_password_hash, generate_password_hash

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


@auth_bp.post("/login")
def login():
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
    except ValueError:
        return jsonify(
            code="unauthorized",
            message="Invalid credentials",
        ), 401

    user = db.session.execute(
        db.select(User).where(User.email == email)
    ).scalar_one_or_none()

    if user is None:
        return jsonify(
            code="unauthorized",
            message="Invalid credentials",
        ), 401

    if not check_password_hash(user.password_hash, data["password"]):
        return jsonify(
            code="unauthorized",
            message="Invalid credentials",
        ), 401

    secret = current_app.config["JWT_SECRET"]
    lifetime = current_app.config["JWT_ACCESS_TOKEN_TTL_SECONDS"]

    if not isinstance(secret, str) or not secret.strip():
        raise RuntimeError("JWT_SECRET must be configured")

    if type(lifetime) is not int or lifetime <= 0:
        raise RuntimeError(
            "JWT_ACCESS_TOKEN_TTL_SECONDS must be a positive integer"
        )

    payload = {
        "sub": str(user.id),
        "role": user.role,
        "exp": datetime.now(timezone.utc) + timedelta(seconds=lifetime),
    }

    token = jwt.encode(payload, secret, algorithm="HS256")

    return jsonify(access_token=token), 200


def jwt_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        authorization = request.headers.get("Authorization", "")

        if not authorization.startswith("Bearer "):
            return jsonify(
                code="unauthorized",
                message="Invalid credentials",
            ), 401

        token = authorization[len("Bearer ") :].strip()

        if not token:
            return jsonify(
                code="unauthorized",
                message="Invalid credentials",
            ), 401

        secret = current_app.config["JWT_SECRET"]

        try:
            payload = jwt.decode(
                token,
                secret,
                algorithms=["HS256"],
                options={"require": ["exp", "sub"]},
            )
        except ExpiredSignatureError:
            return jsonify(
                code="unauthorized",
                message="Token has expired",
            ), 401
        except InvalidTokenError:
            return jsonify(
                code="unauthorized",
                message="Invalid credentials",
            ), 401

        sub = payload.get("sub")

        if not isinstance(sub, str):
            return jsonify(
                code="unauthorized",
                message="Invalid credentials",
            ), 401

        try:
            user_id = int(sub)
        except (TypeError, ValueError):
            return jsonify(
                code="unauthorized",
                message="Invalid credentials",
            ), 401

        g.current_user_id = user_id

        return view(*args, **kwargs)

    return wrapped


@auth_bp.get("/me")
@jwt_required
def me():
    current_user_id = g.get("current_user_id")

    if current_user_id is None:
        return jsonify(
            code="internal_server_error",
            message="An unexpected error occurred",
        ), 500

    return jsonify(
        message="You are authenticated",
        user_id=current_user_id,
    ), 200


@auth_bp.get("/profile")
@jwt_required
def profile():
    user = db.session.execute(
        db.select(User).where(User.id == g.current_user_id)
    ).scalar_one_or_none()

    if user is None:
        return jsonify(
            code="not_found",
            message="User not found",
        ), 404

    created_at = user.created_at

    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    return jsonify(
        id=user.id,
        email=user.email,
        created_at=created_at.isoformat(),
        name=user.name,
        bio=user.bio,
    ), 200


@auth_bp.patch("/profile")
@jwt_required
def update_profile():
    user = db.session.execute(
        db.select(User).where(User.id == g.current_user_id)
    ).scalar_one_or_none()

    if user is None:
        return jsonify(
            code="not_found",
            message="User not found",
        ), 404

    if not request.is_json:
        return bad_request("Content-Type must be application/json")

    try:
        data = request.get_json()
    except BadRequest:
        return bad_request("Request body must contain valid JSON")

    if not isinstance(data, dict):
        return bad_request("JSON body must be an object")

    allowed_fields = {"name", "bio"}
    unknown_fields = sorted(set(data) - allowed_fields)

    if unknown_fields:
        return bad_request(f"Unknown field: {unknown_fields[0]}")

    if not data:
        return bad_request("Provide at least one of: name, bio")

    for field in ("name", "bio"):
        if field in data:
            value = data[field]

            if value is not None and not isinstance(value, str):
                return bad_request(
                    f"{field.capitalize()} must be a string or null"
                )

    if isinstance(data.get("name"), str) and len(data["name"]) > 100:
        return bad_request("Name must be no more than 100 characters")

    if "name" in data:
        user.name = data["name"]

    if "bio" in data:
        user.bio = data["bio"]

    db.session.commit()

    created_at = user.created_at

    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    return jsonify(
        id=user.id,
        email=user.email,
        created_at=created_at.isoformat(),
        name=user.name,
        bio=user.bio,
    ), 200


@auth_bp.get("/admin-test")
@jwt_required
def admin_test():
    user = db.session.execute(
        db.select(User).where(User.id == g.current_user_id)
    ).scalar_one_or_none()

    if user is None:
        return jsonify(
            code="unauthorized",
            message="Invalid credentials",
        ), 401

    if user.role != "admin":
        return jsonify(
            code="forbidden",
            message="Access denied",
        ), 403

    return jsonify(status="ok", role=user.role), 200