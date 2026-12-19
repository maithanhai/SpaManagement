from datetime import datetime as dt, time, timedelta
from SpaApp import db
from SpaApp.models import (
    Appointment, AppointmentStatus, BookingChannel, Category,
    Customer, Notification, Service, SystemConfig, User, UserRole,
)

OPEN_HOUR = 8
CLOSE_HOUR = 20
SLOT_MINUTES = 30
DEFAULT_MAX_PER_DAY = 5


def get_customer_by_user_id(user_id):
    return Customer.query.filter_by(user_id=user_id).first()


def get_customer_appointments(customer_id):
    rows = (
        db.session.query(Appointment, Service, User)
        .join(Service, Appointment.service_id == Service.id)
        .outerjoin(User, Appointment.technician_id == User.id)
        .filter(Appointment.customer_id == customer_id)
        .order_by(Appointment.start_time.desc(), Appointment.id.desc())
        .all()
    )
    ds = []
    for a, s, t in rows:
        ds.append({"appointment": a, "service": s, "technician": t})
    return ds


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


def get_all_services():
    return Service.query.join(Category).order_by(Category.name, Service.name).all()


def get_service_by_id(service_id):
    try:
        return Service.query.get(int(service_id))
    except (TypeError, ValueError):
        return None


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


def parse_start_time(date_str, time_str):
    try:
        return dt.strptime(f"{date_str.strip()} {time_str.strip()}", "%Y-%m-%d %H:%M")
    except (ValueError, AttributeError):
        return None


def check_availability(service, start_time, now=None):
    if now is None:
        now = dt.now()
    end_time = start_time + timedelta(minutes=service.duration_minutes)
    open_t = time(OPEN_HOUR, 0)
    close_t = time(CLOSE_HOUR, 0)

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
        res["reason"] = "Vui lòng chọn giờ theo mốc 30 phút (ví dụ: 08:00, 08:30, ...)."
        return res

    if start_time.date() != end_time.date() or start_time.time() < open_t or end_time.time() > close_t:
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

        bi_trung = Appointment.query.filter(
            Appointment.technician_id == tech.id,
            Appointment.status.in_(blocking),
            Appointment.start_time < end_time,
            Appointment.end_time > start_time,
        ).count()
        if bi_trung == 0:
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
    check = check_availability(service, start_time, now=now)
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
    try:
        db.session.add(appt)
        db.session.commit()
        return appt, check, None
    except Exception:
        db.session.rollback()
        raise


def get_notifications(user_id):
    return (
        Notification.query
        .filter_by(user_id=user_id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .all()
    )


def mark_read(user_id, notification_id):
    n = Notification.query.filter_by(id=notification_id, user_id=user_id).first()
    if not n:
        return None
    if not n.is_read:
        n.is_read = True
        db.session.commit()
    return n


def mark_all_read(user_id):
    count = Notification.query.filter_by(user_id=user_id, is_read=False).update({"is_read": True})
    db.session.commit()
    return count


def create_notification(customer_id, title, content, appointment_id=None, bill_id=None, commit=False):
    # Bỏ qua khách vãng lai (không có tài khoản).
    # Lưu ý: muốn chỉ truyền appointment_id hoặc bill_id thì 2 cột này cần cho phép NULL trong DB.
    title = (title or "").strip()
    content = (content or "").strip()
    if not title or len(title) > 100 or not content or len(content) > 255:
        return None
    if appointment_id is None and bill_id is None:
        return None

    cus = Customer.query.get(customer_id)
    if not cus or not cus.user_id:
        return None

    n = Notification(
        user_id=cus.user_id,
        appointment_id=appointment_id,
        bill_id=bill_id,
        title=title,
        content=content,
        is_read=False,
    )
    db.session.add(n)
    if commit:
        db.session.commit()
    else:
        db.session.flush()
    return n
