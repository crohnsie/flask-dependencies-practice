from flask import jsonify


def bad_request(message):
    return jsonify(code="bad_request", message=message), 400
