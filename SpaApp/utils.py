from functools import wraps

from flask import abort, current_app
from flask_login import current_user, logout_user


def role_required(*allowed_roles):
    def decorator(view_func):
        @wraps(view_func)
        def wrapped_view(*args, **kwargs):
            if not current_user.is_authenticated:
                return current_app.login_manager.unauthorized()
            if not getattr(current_user, "is_active", False):
                logout_user()
                return current_app.login_manager.unauthorized()
            if allowed_roles and getattr(current_user, "role", None) not in allowed_roles:
                abort(403)
            return view_func(*args, **kwargs)
        return wrapped_view
    return decorator
