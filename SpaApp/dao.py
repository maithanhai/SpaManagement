import hashlib
from datetime import datetime as dt, time, timedelta

from SpaApp import db
from SpaApp.models import (
    Appointment, AppointmentStatus, BookingChannel, Category,
    Customer, Notification, Service, ServiceRecord, SystemConfig, User, UserRole,
)

OPEN_HOUR = 8
CLOSE_HOUR = 20
SLOT_MINUTES = 30
DEFAULT_MAX_PER_DAY = 5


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
    return User.query.get(int(user_id))


def get_user_by_username(username):
    return User.query.filter(User.username == username).first()


def get_customer_by_user_id(user_id):
    return Customer.query.filter_by(user_id=user_id).first()


def get_customer_by_phone(phone):
    return Customer.query.filter(Customer.phone == phone).first()


def load_categories():
    return Category.query


def load_services(q=None, cate_id=None, page=1):
    query = Service.query
    if q:
        query = query.filter(Service.name.contains(q))
    if cate_id:
        query = query.filter(Service.category_id == int(cate_id))
    return query.order_by(Service.id).paginate(page=page, per_page=12, error_out=False)


def get_all_services():
    return Service.query.order_by(Service.category_id, Service.name).all()


def get_service_by_id(service_id):
    try:
        return Service.query.get(int(service_id))
    except (TypeError, ValueError):
        return None


def update_user(user_id, fullname, email):
    u = User.query.get(user_id)
    u.fullname = fullname
    u.email = email


def update_customer(user_id, fullname, phone):
    cus = Customer.query.filter_by(user_id=user_id).first()
    cus.fullname = fullname
    cus.phone = phone


def change_password(user_id, old_password, new_password):
    u = User.query.get(user_id)
    old_hash = hashlib.md5(old_password.encode("utf-8")).hexdigest()
    if u.password != old_hash:
        raise ValueError("Mật khẩu cũ không chính xác!")
    u.password = hashlib.md5(new_password.encode("utf-8")).hexdigest()
    db.session.commit()


# --- Lịch hẹn khách hàng (UC04, UC05a) ---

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


def get_max_per_day():
    cfg = SystemConfig.query.order_by(SystemConfig.id.desc()).first()
    return cfg.max_appointment_per_tech_per_day if cfg else DEFAULT_MAX_PER_DAY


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
    res = {
        "available": False,
        "reason": None,
        "start_time": start_time,
        "end_time": end_time,
        "available_tech_count": 0,
        "total_active_techs": 0,
        "pending_overlap_count": 0,
    }

    if start_time <= now:
        res["reason"] = "Thời gian bắt đầu phải lớn hơn hiện tại."
        return res
    if start_time.minute % SLOT_MINUTES != 0 or start_time.second != 0:
        res["reason"] = "Vui lòng chọn giờ theo mốc 30 phút."
        return res
    if start_time.date() != end_time.date() or start_time.time() < time(OPEN_HOUR, 0) or end_time.time() > time(CLOSE_HOUR, 0):
        res["reason"] = f"Spa chỉ nhận lịch trong khung {OPEN_HOUR:02d}:00 - {CLOSE_HOUR:02d}:00."
        return res

    max_per_day = get_max_per_day()
    techs = User.query.filter_by(role=UserRole.TECHNICIAN, is_active=True).all()
    res["total_active_techs"] = len(techs)
    if not techs:
        res["reason"] = "Hiện chưa có kỹ thuật viên khả dụng."
        return res

    day_start = dt.combine(start_time.date(), time.min)
    next_day = day_start + timedelta(days=1)
    blocking = (AppointmentStatus.CONFIRMED, AppointmentStatus.IN_PROGRESS, AppointmentStatus.NO_SHOW_PENDING)

    free = 0
    for tech in techs:
        so_lich = Appointment.query.filter(
            Appointment.technician_id == tech.id,
            Appointment.start_time >= day_start,
            Appointment.start_time < next_day,
            Appointment.status != AppointmentStatus.CANCELLED,
        ).count()
        if so_lich >= max_per_day:
            continue

        trung = Appointment.query.filter(
            Appointment.technician_id == tech.id,
            Appointment.status.in_(blocking),
            Appointment.start_time < end_time,
            Appointment.end_time > start_time,
        ).count()
        if trung == 0:
            free += 1

    res["pending_overlap_count"] = Appointment.query.filter(
        Appointment.technician_id.is_(None),
        Appointment.status == AppointmentStatus.PENDING,
        Appointment.start_time < end_time,
        Appointment.end_time > start_time,
    ).count()

    if free == 0:
        res["reason"] = "Khung giờ này đã hết kỹ thuật viên trống, vui lòng chọn giờ khác."
        return res

    res["available"] = True
    res["available_tech_count"] = free
    return res


def create_booking(customer_id, service, start_time, now=None):
    check = check_booking_availability(service, start_time, now=now)
    if not check["available"]:
        return None, check, check["reason"]

    dup = Appointment.query.filter_by(
        customer_id=customer_id,
        service_id=service.id,
        start_time=start_time,
        status=AppointmentStatus.PENDING,
    ).first()
    if dup:
        return dup, check, "DUPLICATE"

    appt = Appointment(
        customer_id=customer_id,
        service_id=service.id,
        technician_id=None,
        start_time=check["start_time"],
        end_time=check["end_time"],
        booking_channel=BookingChannel.ONLINE,
        status=AppointmentStatus.PENDING,
    )
    db.session.add(appt)
    db.session.commit()
    return appt, check, None


# --- Thông báo khách hàng (UC08) ---

def get_notifications(user_id):
    return Notification.query.filter_by(user_id=user_id).order_by(Notification.created_at.desc(), Notification.id.desc()).all()


def mark_notification_read(user_id, notification_id):
    n = Notification.query.filter_by(id=notification_id, user_id=user_id).first()
    if not n:
        return None
    n.is_read = True
    db.session.commit()
    return n


def mark_all_notifications_read(user_id):
    count = Notification.query.filter_by(user_id=user_id, is_read=False).update({"is_read": True})
    db.session.commit()
    return count


def create_notification(customer_id, title, content, appointment_id=None, bill_id=None):
    # Bỏ qua khách vãng lai chưa có tài khoản (user_id là NULL)
    cus = Customer.query.get(customer_id)
    if not cus or not cus.user_id:
        return None
    n = Notification(
        user_id=cus.user_id,
        appointment_id=appointment_id,
        bill_id=bill_id,
        title=title.strip(),
        content=content.strip(),
        is_read=False,
    )
    db.session.add(n)
    db.session.flush()
    return n


# --- Kỹ thuật viên (UC09, UC10, UC11) ---

def get_technician_appointments(technician_id, selected_date):
    start = dt.combine(selected_date, time.min)
    end = start + timedelta(days=1)
    rows = (
        db.session.query(Appointment, Customer, Service)
        .join(Customer, Appointment.customer_id == Customer.id)
        .join(Service, Appointment.service_id == Service.id)
        .filter(
            Appointment.technician_id == technician_id,
            Appointment.start_time >= start,
            Appointment.start_time < end,
        )
        .order_by(Appointment.start_time, Appointment.id)
        .all()
    )
    return [{"appointment": a, "customer": c, "service": s} for a, c, s in rows]


def get_technician_appointment_detail(technician_id, appointment_id):
    row = (
        db.session.query(Appointment, Customer, Service, Category, ServiceRecord)
        .join(Customer, Appointment.customer_id == Customer.id)
        .join(Service, Appointment.service_id == Service.id)
        .join(Category, Service.category_id == Category.id)
        .outerjoin(ServiceRecord, ServiceRecord.appointment_id == Appointment.id)
        .filter(Appointment.id == appointment_id, Appointment.technician_id == technician_id)
        .first()
    )
    if not row:
        return None
    a, c, s, cat, sr = row
    return {"appointment": a, "customer": c, "service": s, "category": cat, "service_record": sr}


def update_reception_status(technician_id, appointment_id, new_status):
    if new_status not in (AppointmentStatus.IN_PROGRESS, AppointmentStatus.NO_SHOW_PENDING):
        return False
    ok = Appointment.query.filter_by(
        id=appointment_id,
        technician_id=technician_id,
        status=AppointmentStatus.CONFIRMED,
    ).update({"status": new_status})
    if ok == 1:
        db.session.commit()
        return True
    db.session.rollback()
    return False


def create_service_record(technician_id, appointment_id, note, feedback=None):
    # Chỉ lập phiếu dịch vụ và hoàn thành lịch, không tạo hóa đơn ở đây
    try:
        ok = Appointment.query.filter_by(
            id=appointment_id,
            technician_id=technician_id,
            status=AppointmentStatus.IN_PROGRESS,
        ).update({"status": AppointmentStatus.COMPLETED})
        if ok != 1:
            db.session.rollback()
            return False
        db.session.add(ServiceRecord(
            appointment_id=appointment_id,
            technician_note=note.strip(),
            customer_feedback=(feedback or "").strip() or None,
        ))
        db.session.commit()
        return True
    except Exception:
        db.session.rollback()
        return False
