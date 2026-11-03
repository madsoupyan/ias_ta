"""User management endpoints (administrator only)."""

from flask import Blueprint, current_app, g, jsonify, request

from middleware.auth import require_admin
from services import user_service

bp = Blueprint("users", __name__, url_prefix="/api/users")


def _validation_error(error):
    response = jsonify({"code": error.code, "message": error.message})
    response.status_code = error.status
    return response


@bp.get("")
@require_admin
def list_users():
    return jsonify({"users": [user.to_dict() for user in user_service.list_users()]})


@bp.post("")
@require_admin
def create_user():
    data = request.get_json(silent=True) or {}
    try:
        user = user_service.create_user(
            username=data.get("username"),
            password=data.get("password"),
            role=data.get("role"),
            display_name=data.get("display_name"),
        )
    except user_service.UserValidationError as error:
        return _validation_error(error)

    current_app.logger.info(
        "audit: user '%s' (role=%s) created by '%s' (ip=%s)",
        user.username,
        user.role,
        g.current_user.username,
        request.remote_addr,
    )
    return jsonify({"user": user.to_dict()}), 201


@bp.patch("/<int:user_id>")
@require_admin
def update_user(user_id):
    data = request.get_json(silent=True) or {}
    user = user_service.get_user(user_id)
    try:
        user = user_service.update_user(user, data, acting_user=g.current_user)
    except user_service.UserValidationError as error:
        return _validation_error(error)

    current_app.logger.info(
        "audit: user '%s' updated by '%s' (fields=%s, ip=%s)",
        user.username,
        g.current_user.username,
        ",".join(sorted(data.keys())) or "none",
        request.remote_addr,
    )
    return jsonify({"user": user.to_dict()})


@bp.delete("/<int:user_id>")
@require_admin
def delete_user(user_id):
    user = user_service.get_user(user_id)
    username = user.username if user is not None else user_id
    try:
        user_service.delete_user(user, acting_user=g.current_user)
    except user_service.UserValidationError as error:
        return _validation_error(error)

    current_app.logger.info(
        "audit: user '%s' deleted by '%s' (ip=%s)",
        username,
        g.current_user.username,
        request.remote_addr,
    )
    return jsonify({"deleted": True})
