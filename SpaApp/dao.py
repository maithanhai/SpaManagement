import json
import hashlib

from flask_sqlalchemy.model import Model

from SpaApp import db, app
from SpaApp.models import ( User, UserRole, Category, Service, Customer,
 Appointment, AppointmentStatus, BookingChannel, ServiceRecord, Bill,
 PaymentMethod, PaymentStatus, SystemConfig )
from datetime import datetime, timedelta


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


# RECEPTIONIST

def get_all_appointments():
    return Appointment.query.order_by(
        Appointment.start_time.desc()
    ).all()


def get_appointment_by_id(appointment_id):
    return Appointment.query.get(appointment_id)


def update_appointment_status(appointment_id, status):
    appointment = Appointment.query.get(appointment_id)

    if not appointment:
        raise ValueError("Không tìm thấy lịch hẹn!")

    appointment.status = status
    db.session.commit()


def create_walkin_appointment(fullname, phone, service_id, start_time):
    if not fullname or not phone:
        raise ValueError("Vui lòng nhập tên và số điện thoại!")

    service = Service.query.get(service_id)

    if not service:
        raise ValueError("Dịch vụ không tồn tại!")

    # Tìm khách hàng theo số điện thoại
    customer = Customer.query.filter_by(phone=phone).first()

    # Nếu chưa có thì tạo khách hàng mới
    if not customer:
        customer = Customer(
            fullname=fullname,
            phone=phone,
            user_id=None
        )
        db.session.add(customer)
        db.session.flush()

    end_time = start_time + timedelta(
        minutes=service.duration_minutes
    )

    appointment = Appointment(
        customer_id=customer.id,
        service_id=service.id,
        technician_id=None,
        start_time=start_time,
        end_time=end_time,
        booking_channel=BookingChannel.WALK_IN,
        status=AppointmentStatus.CONFIRMED
    )

    db.session.add(appointment)
    db.session.commit()

    return appointment



# CASHIER


def get_unbilled_service_records():
    return (
        db.session.query(ServiceRecord, Appointment, Customer, Service)
        .join(Appointment,
              ServiceRecord.appointment_id == Appointment.id)
        .join(Customer,
              Appointment.customer_id == Customer.id)
        .join(Service,
              Appointment.service_id == Service.id)
        .outerjoin(Bill,
                   Bill.service_record_id == ServiceRecord.id)
        .filter(Bill.id.is_(None))
        .order_by(ServiceRecord.created_at.desc())
        .all()
    )


def get_all_bills():
    return Bill.query.order_by(Bill.created_at.desc()).all()


def get_bill_by_id(bill_id):
    return Bill.query.get(bill_id)


def create_bill(service_record_id, discount_percent,
                payment_method, cashier_id):

    record = ServiceRecord.query.get(service_record_id)

    if not record:
        raise ValueError("Không tìm thấy phiếu dịch vụ!")

    # Mỗi phiếu dịch vụ chỉ được lập một hóa đơn
    if Bill.query.filter_by(
        service_record_id=service_record_id
    ).first():
        raise ValueError("Phiếu dịch vụ này đã có hóa đơn!")

    appointment = Appointment.query.get(record.appointment_id)

    if not appointment:
        raise ValueError("Không tìm thấy lịch hẹn!")

    if appointment.status != AppointmentStatus.COMPLETED:
        raise ValueError("Dịch vụ chưa hoàn thành!")

    service = Service.query.get(appointment.service_id)

    config = SystemConfig.query.order_by(
        SystemConfig.id.desc()
    ).first()

    if not config:
        raise ValueError("Chưa có cấu hình VAT và giảm giá!")

    discount_percent = int(discount_percent)

    if discount_percent < 0:
        raise ValueError("Mức giảm giá không hợp lệ!")

    if discount_percent > config.max_discount_percent:
        raise ValueError(
            "Mức giảm giá vượt quá giới hạn cho phép!"
        )

    if payment_method == "CASH":
        method = PaymentMethod.CASH
    elif payment_method == "TRANSFER":
        method = PaymentMethod.TRANSFER
    else:
        raise ValueError("Phương thức thanh toán không hợp lệ!")

    price = float(service.price)

    discount_amount = price * discount_percent / 100
    amount_after_discount = price - discount_amount

    vat_percent = config.vat_percent
    vat_amount = amount_after_discount * vat_percent / 100

    total_amount = amount_after_discount + vat_amount

    bill = Bill(
        service_record_id=record.id,
        cashier_id=cashier_id,
        service_price=price,
        discount_percent=discount_percent,
        discount_amount=discount_amount,
        vat_percent=vat_percent,
        vat_amount=vat_amount,
        total_amount=total_amount,
        payment_method=method,
        payment_status=PaymentStatus.PAID
    )

    db.session.add(bill)
    db.session.commit()

    return bill