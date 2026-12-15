import json
import hashlib

from flask_sqlalchemy.model import Model
from sqlalchemy import func, and_

from SpaApp import db, app
from SpaApp.models import User, UserRole, Category, Service, Customer, Bill, Appointment, ServiceRecord, PaymentStatus


def auth_user(username, password):
    password = hashlib.md5(password.encode("utf-8")).hexdigest()
    return User.query.filter(User.username==username, User.password==password).first()

def add_user(fullname, username, password):
    password = hashlib.md5(password.encode("utf-8")).hexdigest()
    u = User(username=username, password=password, fullname=fullname, role = UserRole.CUSTOMER)
    db.session.add(u)
    db.session.flush()
    return u

def get_user_by_id(user_id):
    return User.query.get(user_id)

def load_categories():
    return Category.query

def load_services(q, cate_id=None,page=1):
    query = Service.query
    if q:
        query = query.filter(Service.name.contains(q))
    if cate_id:
        query = query.filter(Service.category_id.__eq__(int(cate_id)))
    return query.order_by(Service.id).paginate(page=page,per_page=12,error_out=False)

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
def get_user_by_username(username):
    return User.query.filter(User.username==username).first()

def stats_revenue_by_category(month, year):
    return db.session.query(
        Category.id.label('category_id'),
        Category.name.label('category_name'),
        func.coalesce(func.sum(Bill.total_amount), 0).label('revenue'),
    ).select_from(Category)\
        .outerjoin(Service, Service.category_id == Category.id)\
        .outerjoin(Appointment, Appointment.service_id == Service.id) \
        .outerjoin(ServiceRecord, ServiceRecord.appointment_id == Appointment.id)\
        .outerjoin(Bill, and_(
                Bill.service_record_id == ServiceRecord.id,
                Bill.payment_status == PaymentStatus.PAID,
                func.month(Bill.paid_at) == month,
                func.year(Bill.paid_at) == year))\
    .group_by(Category.id,Category.name)\
    .order_by(Category.id).all()

def stats_frequency_by_category(month, year):
    return db.session.query(
        Category.id.label('category_id'),
        Category.name.label('category_name'),
        func.count(ServiceRecord.id).label('frequency'),
    ).select_from(Category)\
        .outerjoin(Service, Service.category_id == Category.id) \
        .outerjoin(Appointment, Appointment.service_id == Service.id) \
        .outerjoin(ServiceRecord, and_(
            ServiceRecord.appointment_id == Appointment.id,
            func.month(ServiceRecord.created_at) == month,
            func.year(ServiceRecord.created_at) == year, )) \
    .group_by(Category.id, Category.name) \
    .order_by(Category.id).all()

def stats_appointment_by_channel(month, year):
    return db.session.query(
        Appointment.booking_channel.label('appointment_channel'),
        func.count(Appointment.id).label('frequency'),
    ).select_from(Appointment)\
    .filter(
        func.month(Appointment.start_time) == month,
        func.year(Appointment.start_time) == year,)\
    .group_by(Appointment.booking_channel).all()

def stats_frequency_by_technician(month, year):
    return db.session.query(
        User.id.label('technician_id'),
        User.fullname.label('technician'),
        User.username,
        func.count(ServiceRecord.id).label('frequency'),
    ).select_from(User) \
        .outerjoin(Appointment, Appointment.technician_id == User.id)\
        .outerjoin(ServiceRecord, and_(
            ServiceRecord.appointment_id == Appointment.id,
            func.month(ServiceRecord.created_at) == month,
            func.year(ServiceRecord.created_at) == year, )) \
    .filter(User.role == UserRole.TECHNICIAN) \
    .group_by(User.id, User.fullname, User.username) \
    .order_by(User.id).all()