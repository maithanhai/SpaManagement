import json
import hashlib

from flask_sqlalchemy.model import Model

from SpaApp import db, app
from SpaApp.models import User, UserRole, Category, Service, Customer


def auth_user(username, password):
    if not username or not password:
        return None
    password = hashlib.md5(password.encode("utf-8")).hexdigest()
    return User.query.filter(User.username == username, User.password == password).first()

def add_user(fullname, username, password, email=None):
    password = hashlib.md5(password.encode("utf-8")).hexdigest()
    u = User(username=username, password=password, fullname=fullname, email=email, role=UserRole.CUSTOMER)
    db.session.add(u)
    db.session.flush()
    return u

def register_customer(fullname, phone, email, username, password):
    try:
        u = add_user(fullname=fullname, username=username, password=password, email=email)
        cus = Customer(fullname=fullname, phone=phone, user_id=u.id)
        db.session.add(cus)
        db.session.commit()
        return u, cus
    except Exception:
        db.session.rollback()
        raise

def get_user_by_id(user_id):
    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return None
    return User.query.get(uid)

def load_categories():
    return Category.query

def load_services(q, cate_id=None, page=1):
    query = Service.query
    if q:
        query = query.filter(Service.name.contains(q))
    if cate_id:
        query = query.filter(Service.category_id.__eq__(int(cate_id)))
    return query.order_by(Service.id).paginate(page=page, per_page=12, error_out=False)

def get_service_by_id(service_id):
    return Service.query.get(service_id)

def update_user(user_id, fullname, email):
    u = User.query.get(user_id)
    u.fullname = fullname
    u.email = email


def update_customer(user_id, fullname, phone):
    cus = Customer.query.filter(Customer.user_id.__eq__(user_id)).first()
    cus.fullname = fullname
    cus.phone = phone

def change_password(user_id,old_password ,new_password):
    u = User.query.get(user_id)
    old_hash = hashlib.md5(old_password.encode("utf-8")).hexdigest()
    if u.password.__ne__(old_hash):
        raise ValueError("Mật khẩu cũ không chính xác!")
    u.password = hashlib.md5(new_password.encode("utf-8")).hexdigest()
    db.session.commit()
def get_customer_by_user_id(user_id):
    return Customer.query.filter_by(user_id=user_id).first()

def get_customer_by_phone(phone):
    return Customer.query.filter(Customer.phone == phone).first()

def get_user_by_username(username):
    return User.query.filter(User.username==username).first()
