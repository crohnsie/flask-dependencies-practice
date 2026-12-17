from datetime import timezone

from flask import Blueprint, abort, g, jsonify, make_response, request
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import BadRequest

from .auth import jwt_required
from .errors import bad_request
from .extensions import db
from .models import Goal, User


goals_bp = Blueprint("goals", __name__)


def goal_to_dict(goal):
    created_at = goal.created_at
    updated_at = goal.updated_at

    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    if updated_at.tzinfo is None:
        updated_at = updated_at.replace(tzinfo=timezone.utc)

    return {
        "id": goal.id,
        "user_id": goal.user_id,
        "title": goal.title,
        "description": goal.description,
        "game_name": goal.game_name,
        "is_completed": goal.is_completed,
        "created_at": created_at.isoformat(),
        "updated_at": updated_at.isoformat(),
    }


def get_owned_goal_or_404(goal_id):
    goal = db.session.get(Goal, goal_id)

    if goal is None or goal.user_id != g.current_user_id:
        abort(
            make_response(
                jsonify(code="not_found", message="Goal not found"),
                404,
            )
        )

    return goal


@goals_bp.post("/goals")
@jwt_required
def create_goal():
    user = db.session.get(User, g.current_user_id)

    if user is None:
        return jsonify(
            code="unauthorized",
            message="Invalid credentials",
        ), 401

    if not request.is_json:
        return bad_request("Content-Type must be application/json")

    try:
        data = request.get_json()
    except BadRequest:
        return bad_request("Request body must contain valid JSON")

    if not isinstance(data, dict):
        return bad_request("JSON body must be an object")

    allowed_fields = {
        "title",
        "game_name",
        "description",
        "is_completed",
    }
    unknown_fields = sorted(set(data) - allowed_fields)

    if unknown_fields:
        return bad_request(f"Unknown field: {unknown_fields[0]}")

    cleaned_strings = {}

    for field, max_length in (("title", 200), ("game_name", 100)):
        if field not in data:
            return bad_request(f"{field} is required")

        if not isinstance(data[field], str):
            return bad_request(f"{field} must be a string")

        value = data[field].strip()

        if not value:
            return bad_request(f"{field} must not be empty")

        if len(value) > max_length:
            return bad_request(
                f"{field} must be no more than {max_length} characters"
            )

        cleaned_strings[field] = value

    description = data.get("description")

    if description is not None and not isinstance(description, str):
        return bad_request("description must be a string or null")

    if "is_completed" in data and not isinstance(data["is_completed"], bool):
        return bad_request("is_completed must be a boolean")

    goal = Goal(
        user_id=g.current_user_id,
        title=cleaned_strings["title"],
        game_name=cleaned_strings["game_name"],
        description=description,
    )

    if "is_completed" in data:
        goal.is_completed = data["is_completed"]

    db.session.add(goal)

    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise

    return jsonify(goal_to_dict(goal)), 201


@goals_bp.get("/goals")
@jwt_required
def list_goals():
    try:
        page = int(request.args.get("page", "1"))
    except (TypeError, ValueError):
        return bad_request("page must be a positive integer")

    if page < 1:
        return bad_request("page must be a positive integer")

    try:
        per_page = int(request.args.get("per_page", "10"))
    except (TypeError, ValueError):
        return bad_request("per_page must be a positive integer")

    if per_page < 1:
        return bad_request("per_page must be a positive integer")

    per_page = min(per_page, 50)

    statement = (
        db.select(Goal)
        .where(Goal.user_id == g.current_user_id)
        .order_by(Goal.id.asc())
    )

    pagination = db.paginate(
        statement,
        page=page,
        per_page=per_page,
        max_per_page=50,
        error_out=False,
    )

    return jsonify(
        items=[goal_to_dict(goal) for goal in pagination.items],
        page=pagination.page,
        per_page=pagination.per_page,
        total=pagination.total,
        pages=pagination.pages,
    ), 200


@goals_bp.get("/goals/<int:goal_id>")
@jwt_required
def get_goal(goal_id):
    goal = get_owned_goal_or_404(goal_id)

    return jsonify(goal_to_dict(goal)), 200


@goals_bp.patch("/goals/<int:goal_id>")
@jwt_required
def update_goal(goal_id):
    goal = get_owned_goal_or_404(goal_id)

    if not request.is_json:
        return bad_request("Content-Type must be application/json")

    try:
        data = request.get_json()
    except BadRequest:
        return bad_request("Request body must contain valid JSON")

    if not isinstance(data, dict):
        return bad_request("JSON body must be an object")

    allowed_fields = {
        "title",
        "description",
        "game_name",
        "is_completed",
    }
    unknown_fields = sorted(set(data) - allowed_fields)

    if unknown_fields:
        return bad_request(f"Unknown field: {unknown_fields[0]}")

    if not data:
        return bad_request("Provide at least one field to update")

    updates = {}

    for field, max_length in (("title", 200), ("game_name", 100)):
        if field in data:
            if not isinstance(data[field], str):
                return bad_request(f"{field} must be a string")

            value = data[field].strip()

            if not value:
                return bad_request(f"{field} must not be empty")

            if len(value) > max_length:
                return bad_request(
                    f"{field} must be no more than {max_length} characters"
                )

            updates[field] = value

    if "description" in data:
        description = data["description"]

        if description is not None and not isinstance(description, str):
            return bad_request("description must be a string or null")

        updates["description"] = description

    if "is_completed" in data:
        if not isinstance(data["is_completed"], bool):
            return bad_request("is_completed must be a boolean")

        updates["is_completed"] = data["is_completed"]

    for field, value in updates.items():
        setattr(goal, field, value)

    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise

    return jsonify(goal_to_dict(goal)), 200


@goals_bp.delete("/goals/<int:goal_id>")
@jwt_required
def delete_goal(goal_id):
    goal = get_owned_goal_or_404(goal_id)

    try:
        db.session.delete(goal)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise

    return "", 204