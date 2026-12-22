import json
import hashlib

from flask_sqlalchemy.model import Model
from sqlalchemy import func, and_
from datetime import datetime as dt, time, timedelta
from SpaApp import db, app
from SpaApp.models import User, UserRole, Category, Service, Customer, Bill, Appointment, ServiceRecord, PaymentStatus, \
    AppointmentStatus, SystemConfig, BookingChannel, Notification

OPEN_HOUR = 8
CLOSE_HOUR = 20
SLOT_MINUTES = 30
DEFAULT_MAX_PER_DAY = 5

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

def get_all_services():
    return Service.query.order_by(Service.category_id, Service.name).all()


def get_service_by_id(service_id):
    try:
        return Service.query.get(int(service_id))
    except (TypeError, ValueError):
        return None

def get_customer_appointments(customer_id):
    rows = (
        db.session.query(Appointment, Service, User)
        .join(Service, Appointment.service_id == Service.id)
        .outerjoin(User, Appointment.technician_id == User.id)
        .filter(Appointment.customer_id == customer_id)
        .order_by(Appointment.start_time.desc(), Appointment.id.desc())
        .all()
    )
    return [{"appointment": a, "service": s, "technician": t} for a, s, t in rows]


def get_customer_appointment_detail(customer_id, appointment_id):
    row = (
        db.session.query(Appointment, Service, Category, User)
        .join(Service, Appointment.service_id == Service.id)
        .join(Category, Service.category_id == Category.id)
        .outerjoin(User, Appointment.technician_id == User.id)
        .filter(Appointment.id == appointment_id, Appointment.customer_id == customer_id)
        .first()
    )
    if not row:
        return None
    a, s, c, t = row
    return {"appointment": a, "service": s, "category": c, "technician": t}

# UC05a: Dat lich truc tuyen
def get_max_per_day():
    cfg = SystemConfig.query.order_by(SystemConfig.id.desc()).first()
    if cfg:
        return cfg.max_appointment_per_tech_per_day
    return DEFAULT_MAX_PER_DAY

def get_time_slots():
    slots = []
    cur = dt.combine(dt.today().date(), time(OPEN_HOUR, 0))
    end = dt.combine(dt.today().date(), time(CLOSE_HOUR, 0))
    while cur < end:
        slots.append(cur.strftime("%H:%M"))
        cur += timedelta(minutes=SLOT_MINUTES)
    return slots

def check_booking_availability(service, start_time, now=None):
    if now is None:
        now = dt.now()
    end_time = start_time + timedelta(minutes=service.duration_minutes)
    if start_time <= now:
        raise ValueError("Thời gian bắt đầu phải lớn hơn hiện tại.")
    if start_time.minute % SLOT_MINUTES != 0:
        raise ValueError("Vui lòng chọn giờ theo mốc 30 phút.")
    if (start_time.date() != end_time.date()
            or start_time.time() < time(OPEN_HOUR, 0)
            or end_time.time() > time(CLOSE_HOUR, 0)):
        raise ValueError(f"Spa chỉ nhận lịch từ {OPEN_HOUR:02d}:00 đến {CLOSE_HOUR:02d}:00.")

    max_per_day = get_max_per_day()
    techs = User.query.filter_by(role=UserRole.TECHNICIAN, is_active=True).all()
    if not techs:
        raise ValueError("Hiện chưa có kỹ thuật viên khả dụng.")

    day_start = dt.combine(start_time.date(), time.min)
    next_day = day_start + timedelta(days=1)
    blocking = [AppointmentStatus.CONFIRMED, AppointmentStatus.IN_PROGRESS, AppointmentStatus.NO_SHOW_PENDING]

    # Dem so KTV chua vuot quota ngay va khong bi trung gio
    free = 0
    for tech in techs:
        so_lich = Appointment.query.filter(
            Appointment.technician_id == tech.id,
            Appointment.start_time >= day_start,
            Appointment.start_time < next_day,
            Appointment.status != AppointmentStatus.CANCELLED,
        ).count()
        trung = Appointment.query.filter(
            Appointment.technician_id == tech.id,
            Appointment.status.in_(blocking),
            Appointment.start_time < end_time,
            Appointment.end_time > start_time,
        ).count()
        if so_lich < max_per_day and trung == 0:
            free += 1

    pending = Appointment.query.filter(
        Appointment.technician_id.is_(None),
        Appointment.status == AppointmentStatus.PENDING,
        Appointment.start_time < end_time,
        Appointment.end_time > start_time,
    ).count()
    if free == 0:
        raise ValueError("Khung giờ này đã hết kỹ thuật viên trống.")
    return {
        "start_time": start_time, "end_time": end_time,
        "available_tech_count": free, "total_active_techs": len(techs),
        "pending_overlap_count": pending,
    }

def create_booking(customer_id, service, start_time, now=None):
    check = check_booking_availability(service, start_time, now=now)
    duplicate = Appointment.query.filter_by(
        customer_id=customer_id, service_id=service.id,
        start_time=start_time, status=AppointmentStatus.PENDING,
    ).first()
    if duplicate:
        raise ValueError("Bạn đã đặt lịch chờ xác nhận cho khung giờ này rồi.")

    appointment = Appointment(
        customer_id=customer_id, service_id=service.id, technician_id=None,
        start_time=check["start_time"], end_time=check["end_time"],
        booking_channel=BookingChannel.ONLINE, status=AppointmentStatus.PENDING,
    )
    db.session.add(appointment)
    db.session.commit()
    return appointment

# UC08: Thong bao khach hang
def get_notifications(user_id):
    return (Notification.query.filter_by(user_id=user_id)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .all())

def mark_notification_read(user_id, notification_id):
    notification = Notification.query.filter_by(id=notification_id, user_id=user_id).first()
    if not notification:
        raise ValueError("Không tìm thấy thông báo.")
    notification.is_read = True
    db.session.commit()
    return notification

def mark_all_notifications_read(user_id):
    Notification.query.filter_by(user_id=user_id, is_read=False).update({"is_read": True})
    db.session.commit()

def create_notification(customer_id, title, content, appointment_id=None, bill_id=None):
    customer = Customer.query.get(customer_id)
    if not customer or not customer.user_id:  # khach vang lai khong co tai khoan
        return None
    n = Notification(
        user_id=customer.user_id, appointment_id=appointment_id, bill_id=bill_id,
        title=title.strip(), content=content.strip(), is_read=False,
    )
    db.session.add(n)
    db.session.flush()
    return n


# UC09: Ky thuat vien xem lich phan cong
def get_technician_appointments(technician_id, selected_date):
    start = dt.combine(selected_date, time.min)
    end = start + timedelta(days=1)
    return db.session.query(
        Appointment.id.label('appointment_id'),
        Appointment.start_time.label('start_time'),
        Appointment.end_time.label('end_time'),
        Appointment.status.label('status'),
        Customer.fullname.label('customer_name'),
        Service.name.label('service_name'),
        Service.duration_minutes.label('duration_minutes'),
    ).select_from(Appointment)\
        .join(Customer, Appointment.customer_id == Customer.id)\
        .join(Service, Appointment.service_id == Service.id)\
        .filter(
            Appointment.technician_id == technician_id,
            Appointment.start_time >= start,
            Appointment.start_time < end,
        )\
        .order_by(Appointment.start_time, Appointment.id).all()

def get_technician_appointment_detail(technician_id, appointment_id):
    appointment = Appointment.query.filter_by(id=appointment_id,technician_id=technician_id).first()
    if not appointment:
        return None
    customer = Customer.query.get(appointment.customer_id)
    service = Service.query.get(appointment.service_id)
    category = Category.query.get(service.category_id)
    service_record = ServiceRecord.query.filter_by(appointment_id=appointment.id).first()
    return {
        "appointment": appointment,
        "customer": customer,
        "service": service,
        "category": category,
        "service_record": service_record
    }

# UC10: Ghi nhan tiep nhan khach
def update_reception_status(technician_id, appointment_id, new_status):
    if new_status not in (AppointmentStatus.IN_PROGRESS, AppointmentStatus.NO_SHOW_PENDING):
        raise ValueError("Thao tác tiếp nhận không hợp lệ.")
    appointment = Appointment.query.filter_by(id=appointment_id, technician_id=technician_id).first()
    if not appointment:
        raise ValueError("Không tìm thấy lịch hẹn được phân công.")
    if appointment.status != AppointmentStatus.CONFIRMED:
        raise ValueError("Chỉ có thể tiếp nhận lịch hẹn đang ở trạng thái Đã xác nhận.")
    appointment.status = new_status
    db.session.commit()
    return appointment

# UC11: Lap phieu dich vu(tao bill sau service_record thanh cong)
def create_service_record(technician_id, appointment_id, note, feedback=None):
    appointment = Appointment.query.filter_by(id=appointment_id, technician_id=technician_id).first()
    if not appointment:
        raise ValueError("Không tìm thấy lịch hẹn được phân công.")
    if ServiceRecord.query.filter_by(appointment_id=appointment_id).first():
        raise ValueError("Lịch hẹn này đã có phiếu dịch vụ.")
    if appointment.status != AppointmentStatus.IN_PROGRESS:
        raise ValueError("Chỉ có thể lập phiếu cho lịch hẹn đang thực hiện.")
    note = note.strip()
    feedback = (feedback or "").strip()
    if not note:
        raise ValueError("Vui lòng nhập ghi chú thực hiện dịch vụ!")
    if len(note) > 255 or len(feedback) > 255:
        raise ValueError("Ghi chú và phản hồi không được vượt quá 255 ký tự.")
    service_record = ServiceRecord(appointment_id=appointment_id,technician_note=note,customer_feedback=feedback or None)
    appointment.status = AppointmentStatus.COMPLETED
    db.session.add(service_record)
    #add bill
    service = Service.query.get(appointment.service_id)
    config = SystemConfig.query.order_by(SystemConfig.id.desc()).first()
    if not config:
        raise ValueError("Chưa có cấu hình VAT!")
    db.session.flush()
    vat_amount = service.price * config.vat_percent / 100
    bill = Bill(
        service_record_id=service_record.id,cashier_id=None,service_price=service.price,
        discount_percent=0,discount_amount=0,vat_percent=config.vat_percent,
        vat_amount=vat_amount,total_amount=service.price + vat_amount,
        payment_method=None,payment_status=PaymentStatus.UNPAID,paid_at=None
    )
    db.session.add(bill)
    db.session.commit()
    return service_record
