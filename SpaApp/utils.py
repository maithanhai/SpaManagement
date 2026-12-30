from flask_login import current_user

from SpaApp.models import UserRole


def check_receptionist():
    return (
        current_user.is_authenticated
        and current_user.role == UserRole.RECEPTIONIST
    )


def check_cashier():
    return (
        current_user.is_authenticated
        and current_user.role == UserRole.CASHIER
    )


def check_customer():
    return (
        current_user.is_authenticated
        and current_user.role == UserRole.CUSTOMER
    )


def check_technician():
    return (
        current_user.is_authenticated
        and current_user.role == UserRole.TECHNICIAN
    )