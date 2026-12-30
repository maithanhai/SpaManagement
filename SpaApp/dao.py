import json
import hashlib

from flask_sqlalchemy.model import Model
from sqlalchemy import func, and_, or_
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

def get_customer_by_phone(phone):
    return Customer.query.filter_by(phone=phone).first()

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

def get_all_services(cate_id=None):
    query = Service.query
    if cate_id:
        query = query.filter(Service.category_id == int(cate_id))
    return query.order_by(Service.category_id, Service.name).all()


def get_service_by_id(service_id):
    try:
        return Service.query.get(int(service_id))
    except (TypeError, ValueError):
        return None

def get_customer_appointments(customer_id):
    return (
        db.session.query(Appointment, Service, User)
        .join(Service, Appointment.service_id == Service.id)
        .outerjoin(User, Appointment.technician_id == User.id)
        .filter(Appointment.customer_id == customer_id)
        .order_by(Appointment.start_time.desc(), Appointment.id.desc())
        .all()
    )


def get_customer_appointment_detail(customer_id, appointment_id):
    appointment = Appointment.query.filter_by(id=appointment_id, customer_id=customer_id).first()
    if not appointment:
        return None
    service = Service.query.get(appointment.service_id)
    category = Category.query.get(service.category_id)
    technician = User.query.get(appointment.technician_id) if appointment.technician_id else None
    return {
        "appointment": appointment,
        "service": service,
        "category": category,
        "technician": technician,
    }


# Hoa don cua khach hang
def get_customer_bills(customer_id):
    return (
        db.session.query(Bill, ServiceRecord, Appointment, Service)
        .join(ServiceRecord, Bill.service_record_id == ServiceRecord.id)
        .join(Appointment, ServiceRecord.appointment_id == Appointment.id)
        .join(Service, Appointment.service_id == Service.id)
        .filter(Appointment.customer_id == customer_id)
        .order_by(Bill.created_at.desc(), Bill.id.desc())
        .all()
    )


def get_customer_bill_detail(customer_id, bill_id):
    bill = Bill.query.get(bill_id)
    if not bill:
        return None
    service_record = ServiceRecord.query.get(bill.service_record_id)
    appointment = Appointment.query.get(service_record.appointment_id)
    if appointment.customer_id != customer_id:
        return None
    service = Service.query.get(appointment.service_id)
    category = Category.query.get(service.category_id)
    technician = User.query.get(appointment.technician_id) if appointment.technician_id else None
    cashier = User.query.get(bill.cashier_id) if bill.cashier_id else None
    return {
        "bill": bill,
        "service_record": service_record,
        "appointment": appointment,
        "service": service,
        "category": category,
        "technician": technician,
        "cashier": cashier,
    }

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

def check_booking_availability(service, start_time):
    end_time = start_time + timedelta(minutes=service.duration_minutes)
    if start_time <= dt.now():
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

    if free == 0:
        raise ValueError("Khung giờ này đã hết kỹ thuật viên trống.")
    return end_time

def create_booking(customer_id, service, start_time):
    end_time = check_booking_availability(service, start_time)
    duplicate = Appointment.query.filter_by(
        customer_id=customer_id, service_id=service.id,
        start_time=start_time, status=AppointmentStatus.PENDING,
    ).first()
    if duplicate:
        raise ValueError("Bạn đã đặt lịch chờ xác nhận cho khung giờ này rồi.")

    appointment = Appointment(
        customer_id=customer_id, service_id=service.id, technician_id=None,
        start_time=start_time, end_time=end_time,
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


def get_technician_appointments_by_status(technician_id, status):
    return (
        db.session.query(
            Appointment.id.label('appointment_id'),
            Appointment.start_time.label('start_time'),
            Appointment.end_time.label('end_time'),
            Appointment.status.label('status'),
            Customer.fullname.label('customer_name'),
            Service.name.label('service_name'),
            Service.duration_minutes.label('duration_minutes'),
        )
        .select_from(Appointment)
        .join(Customer, Appointment.customer_id == Customer.id)
        .join(Service, Appointment.service_id == Service.id)
        .filter(
            Appointment.technician_id == technician_id,
            Appointment.status == status,
        )
        .order_by(Appointment.start_time, Appointment.id)
        .all()
    )


def get_technician_service_records(technician_id):
    return (
        db.session.query(ServiceRecord, Appointment, Customer, Service)
        .join(Appointment, ServiceRecord.appointment_id == Appointment.id)
        .join(Customer, Appointment.customer_id == Customer.id)
        .join(Service, Appointment.service_id == Service.id)
        .filter(Appointment.technician_id == technician_id)
        .order_by(ServiceRecord.created_at.desc(), ServiceRecord.id.desc())
        .all()
    )


# UC05-UC08: NGHIỆP VỤ LỄ TÂN (Receptionist)
def get_receptionist_appointments(status=None, booking_channel=None):
    """Danh sách lịch hẹn kèm khách hàng, dịch vụ và kỹ thuật viên."""
    query = (db.session.query(Appointment, Customer, Service, User)
             .join(Customer, Appointment.customer_id == Customer.id)
             .join(Service, Appointment.service_id == Service.id)
             .outerjoin(User, Appointment.technician_id == User.id))
    if status:
        if isinstance(status, str):
            status = AppointmentStatus[status]
        query = query.filter(Appointment.status == status)
    if booking_channel:
        if isinstance(booking_channel, str):
            booking_channel = BookingChannel[booking_channel]
        query = query.filter(Appointment.booking_channel == booking_channel)
    return query.order_by(Appointment.start_time, Appointment.id).all()

def get_appointments_for_processing(q=None, date=None, status=None,booking_channel=None, page=1):
    query = (db.session.query(Appointment, Customer, Service, User)
             .join(Customer, Appointment.customer_id == Customer.id)
             .join(Service, Appointment.service_id == Service.id)
             .outerjoin(User, Appointment.technician_id == User.id)
             .filter(Appointment.status.in_([
                AppointmentStatus.CONFIRMED,
                AppointmentStatus.NO_SHOW_PENDING,
                AppointmentStatus.CANCELLED,
             ])))
    if q:
        query=query.filter(or_(
            Customer.fullname.contains(q),
            Customer.phone.contains(q),
        ))
    if date:
        selected_date = dt.strptime(date, '%Y-%m-%d')
        query = query.filter(
            func.day(Appointment.start_time) == selected_date.day,
            func.month(Appointment.start_time) == selected_date.month,
            func.year(Appointment.start_time) == selected_date.year
        )
    if status:
        query = query.filter(Appointment.status == status)
    elif status is None:
        query = query.filter(Appointment.status == AppointmentStatus.NO_SHOW_PENDING)
    if booking_channel:
        query = query.filter(Appointment.booking_channel == booking_channel)
    return (query.order_by(Appointment.start_time,Appointment.id)
                .paginate(page=page, per_page=12, error_out=False))

def get_pending_appointments(q=None,date=None,page=1):
    query = db.session.query(
        Appointment.id.label('appointment_id'),
        Customer.fullname.label('fullname'),
        Customer.phone.label('phone'),
        Service.name.label('service_name'),
        Appointment.start_time.label('start_time'),
        Appointment.end_time.label('end_time'),
        Appointment.status.label('status'),
    ).select_from(Appointment) \
        .join(Customer, Appointment.customer_id == Customer.id) \
        .join(Service, Appointment.service_id == Service.id) \
        .filter(
        Appointment.status == AppointmentStatus.PENDING,
        Appointment.booking_channel == BookingChannel.ONLINE)
    if q:
        query = query.filter(or_(
            Customer.fullname.contains(q),
            Customer.phone.contains(q),
        ))
    if date:
        selected_date = dt.strptime(date, '%Y-%m-%d')
        query = query.filter(
            func.day(Appointment.start_time) == selected_date.day,
            func.month(Appointment.start_time) == selected_date.month,
            func.year(Appointment.start_time) == selected_date.year
        )
    return (query.order_by(Appointment.start_time,Appointment.id)
                .paginate(page=page, per_page=12, error_out=False))

def get_receptionist_appointment_detail(appointment_id):
    row = (db.session.query(Appointment, Customer, Service, Category, User)
           .join(Customer, Appointment.customer_id == Customer.id)
           .join(Service, Appointment.service_id == Service.id)
           .join(Category, Service.category_id == Category.id)
           .outerjoin(User, Appointment.technician_id == User.id)
           .filter(Appointment.id == appointment_id)
           .first())
    if not row:
        return None
    appointment, customer, service, category, technician = row
    return {
        "appointment": appointment,
        "customer": customer,
        "service": service,
        "category": category,
        "technician": technician,
    }


def _get_appointment_time_range(service, start_time):
    if not isinstance(start_time, dt):
        raise ValueError("Thời gian hẹn không hợp lệ.")
    end_time = start_time + timedelta(minutes=service.duration_minutes)
    if start_time <= dt.now():
        raise ValueError("Thời gian bắt đầu phải lớn hơn hiện tại.")
    if start_time.minute % SLOT_MINUTES != 0 or start_time.second or start_time.microsecond:
        raise ValueError("Vui lòng chọn giờ theo mốc 30 phút.")
    if (start_time.date() != end_time.date()
            or start_time.time() < time(OPEN_HOUR, 0)
            or end_time.time() > time(CLOSE_HOUR, 0)):
        raise ValueError(f"Spa chỉ nhận lịch từ {OPEN_HOUR:02d}:00 đến {CLOSE_HOUR:02d}:00.")
    return end_time


def get_available_technicians(start_time, service_id, exclude_appointment_id=None):
    try:
        service_id = int(service_id)
    except (TypeError, ValueError):
        raise ValueError("Mã dịch vụ không hợp lệ.")
    service = Service.query.get(service_id)
    if not service:
        raise ValueError("Không tìm thấy dịch vụ.")
    end_time = _get_appointment_time_range(service, start_time)
    max_per_day = get_max_per_day()
    if max_per_day <= 0:
        return []

    day_start = dt.combine(start_time.date(), time.min)
    next_day = day_start + timedelta(days=1)
    blocking_statuses = [
        AppointmentStatus.CONFIRMED,
        AppointmentStatus.IN_PROGRESS,
        AppointmentStatus.NO_SHOW_PENDING,
    ]
    technicians = User.query.filter_by(role=UserRole.TECHNICIAN, is_active=True).order_by(User.fullname).all()
    available = []
    for technician in technicians:
        daily_query = Appointment.query.filter(
            Appointment.technician_id == technician.id,
            Appointment.start_time >= day_start,
            Appointment.start_time < next_day,
            Appointment.status != AppointmentStatus.CANCELLED,
        )
        overlap_query = Appointment.query.filter(
            Appointment.technician_id == technician.id,
            Appointment.status.in_(blocking_statuses),
            Appointment.start_time < end_time,
            Appointment.end_time > start_time,
        )
        if exclude_appointment_id is not None:
            daily_query = daily_query.filter(Appointment.id != exclude_appointment_id)
            overlap_query = overlap_query.filter(Appointment.id != exclude_appointment_id)
        if daily_query.count() < max_per_day and overlap_query.first() is None:
            available.append(technician)
    return available


def confirm_appointment(appointment_id, technician_id):
    """UC06: Gán KTV, xác nhận lịch online và gửi thông báo cho khách có tài khoản."""
    try:
        appointment_id = int(appointment_id)
        technician_id = int(technician_id)
    except (TypeError, ValueError):
        raise ValueError("Mã lịch hẹn hoặc mã kỹ thuật viên không hợp lệ.")
    appointment = Appointment.query.get(appointment_id)
    if not appointment:
        raise ValueError("Không tìm thấy yêu cầu đặt lịch.")
    if appointment.status != AppointmentStatus.PENDING:
        raise ValueError("Yêu cầu này đã được xử lý hoặc không còn ở trạng thái chờ.")
    if appointment.booking_channel != BookingChannel.ONLINE:
        raise ValueError("Chỉ xác nhận yêu cầu đặt lịch trực tuyến tại chức năng này.")

    technician = User.query.filter_by(
        id=technician_id, role=UserRole.TECHNICIAN, is_active=True
    ).first()
    if not technician:
        raise ValueError("Kỹ thuật viên không hợp lệ hoặc đã ngừng hoạt động.")
    available_ids = {tech.id for tech in get_available_technicians(
        appointment.start_time, appointment.service_id,
        exclude_appointment_id=appointment.id,
    )}
    if technician.id not in available_ids:
        raise ValueError("Kỹ thuật viên không còn trống ở khung giờ này.")

    try:
        appointment.technician_id = technician.id
        appointment.status = AppointmentStatus.CONFIRMED
        customer = Customer.query.get(appointment.customer_id)
        create_notification(
            customer.id,
            "Đặt lịch đã được xác nhận",
            "Lịch hẹn của bạn đã được xác nhận và phân công kỹ thuật viên.",
            appointment_id=appointment.id,
        )
        db.session.commit()
        return appointment
    except Exception:
        db.session.rollback()
        raise


def cancel_appointment(appointment_id):
    appointment = Appointment.query.get(appointment_id)
    if not appointment:
        raise ValueError("Không tìm thấy lịch hẹn.")
    if appointment.status not in (AppointmentStatus.PENDING,AppointmentStatus.CONFIRMED,AppointmentStatus.NO_SHOW_PENDING):
        raise ValueError("Chỉ có thể hủy lịch đang chờ xác nhận hoặc đã xác nhận.")
    try:
        appointment.status = AppointmentStatus.CANCELLED
        customer = Customer.query.get(appointment.customer_id)
        create_notification(customer.id, "Lịch hẹn đã bị hủy","Lịch hẹn đã bị hủy, cảm ơn quý khách.",appointment_id=appointment.id)
        db.session.commit()
        return appointment
    except Exception:
        db.session.rollback()
        raise


def reject_pending_appointment(appointment_id):
    appointment = Appointment.query.get(appointment_id)
    if not appointment:
        raise ValueError("Không tìm thấy yêu cầu đặt lịch.")
    if (appointment.status != AppointmentStatus.PENDING
            or appointment.booking_channel != BookingChannel.ONLINE):
        raise ValueError("Chỉ có thể từ chối yêu cầu đặt lịch online đang chờ.")
    return cancel_appointment(appointment.id)


def create_walkin_appointment(fullname, phone, service_id, start_time, technician_id):
    """UC05: Tạo lịch khách vãng lai; bắt buộc chọn KTV còn khả dụng."""
    try:
        service_id = int(service_id)
        technician_id = int(technician_id)
    except (TypeError, ValueError):
        raise ValueError("Mã dịch vụ hoặc mã kỹ thuật viên không hợp lệ.")
    fullname = (fullname or "").strip()
    phone = (phone or "").strip()
    if not fullname or not phone:
        raise ValueError("Vui lòng nhập họ tên và số điện thoại khách hàng.")
    service = Service.query.get(service_id)
    if not service:
        raise ValueError("Không tìm thấy dịch vụ.")
    available_ids = {tech.id for tech in get_available_technicians(start_time, service.id)}
    if technician_id not in available_ids:
        raise ValueError("Kỹ thuật viên không còn khả dụng ở khung giờ đã chọn.")

    try:
        customer = Customer.query.filter_by(phone=phone).first()
        if customer is None:
            customer = Customer(fullname=fullname, phone=phone, user_id=None)
            db.session.add(customer)
            db.session.flush()
        end_time = _get_appointment_time_range(service, start_time)
        appointment = Appointment(
            customer_id=customer.id,
            service_id=service.id,
            technician_id=technician_id,
            start_time=start_time,
            end_time=end_time,
            booking_channel=BookingChannel.WALK_IN,
            status=AppointmentStatus.CONFIRMED,
        )
        db.session.add(appointment)
        db.session.commit()
        return appointment
    except Exception:
        db.session.rollback()
        raise


def get_no_show_pending_appointments():
    """UC07: Lấy lịch được đánh dấu chờ lễ tân xác nhận khách không đến."""
    return get_receptionist_appointments(status=AppointmentStatus.NO_SHOW_PENDING)



# UC12-UC14: NGHIỆP VỤ THU NGÂN (Cashier)
# Phiếu hóa đơn đã được tạo ở UC11 khi kỹ thuật viên lập ServiceRecord.
# Thu ngân chỉ tra cứu, tính lại giảm giá/VAT và xác nhận thanh toán.



def _bill_query():
    return (db.session.query(Bill, ServiceRecord, Appointment, Customer, Service)
            .join(ServiceRecord, Bill.service_record_id == ServiceRecord.id)
            .join(Appointment, ServiceRecord.appointment_id == Appointment.id)
            .join(Customer, Appointment.customer_id == Customer.id)
            .join(Service, Appointment.service_id == Service.id))


def get_all_bills(payment_status=None):
    query = _bill_query()
    if payment_status:
        if isinstance(payment_status, str):
            payment_status = PaymentStatus[payment_status]
        query = query.filter(Bill.payment_status == payment_status)
    return query.order_by(Bill.created_at.desc(), Bill.id.desc()).all()


def search_bills(keyword=None, payment_status=None):
    """UC12: Tìm hóa đơn theo mã hóa đơn, tên hoặc số điện thoại khách hàng."""
    query = _bill_query()
    if keyword is not None and str(keyword).strip():
        keyword = str(keyword).strip()
        filters = [Customer.fullname.contains(keyword), Customer.phone.contains(keyword)]
        if keyword.isdigit():
            filters.append(Bill.id == int(keyword))
        query = query.filter(or_(*filters))
    if payment_status:
        if isinstance(payment_status, str):
            payment_status = PaymentStatus[payment_status]
        query = query.filter(Bill.payment_status == payment_status)
    return query.order_by(Bill.created_at.desc(), Bill.id.desc()).all()


def get_bill_detail(bill_id):
    row = _bill_query().filter(Bill.id == bill_id).first()
    if not row:
        return None
    bill, service_record, appointment, customer, service = row
    cashier = User.query.get(bill.cashier_id) if bill.cashier_id else None
    technician = User.query.get(appointment.technician_id) if appointment.technician_id else None
    return {
        "bill": bill,
        "service_record": service_record,
        "appointment": appointment,
        "customer": customer,
        "service": service,
        "cashier": cashier,
        "technician": technician,
    }


def calculate_bill(bill_id, discount_percent=0):
    """UC13-UC14: Tính giảm giá, VAT và tổng tiền; chưa ghi nhận thanh toán."""
    bill = Bill.query.get(bill_id)
    if not bill:
        raise ValueError("Không tìm thấy hóa đơn.")
    if bill.payment_status == PaymentStatus.PAID:
        raise ValueError("Hóa đơn này đã được thanh toán.")
    try:
        discount_percent = int(discount_percent)
    except (TypeError, ValueError):
        raise ValueError("Phần trăm giảm giá phải là số nguyên.")
    config = SystemConfig.query.order_by(SystemConfig.id.desc()).first()
    if not config:
        raise ValueError("Chưa có cấu hình VAT và mức giảm giá tối đa.")
    if discount_percent < 0 or discount_percent > config.max_discount_percent:
        raise ValueError(
            f"Mức giảm giá phải từ 0 đến {config.max_discount_percent}%."
        )

    service_price = float(bill.service_price)
    discount_amount = round(service_price * discount_percent / 100, 2)
    taxable_amount = service_price - discount_amount
    vat_percent = int(config.vat_percent)
    vat_amount = round(taxable_amount * vat_percent / 100, 2)
    total_amount = round(taxable_amount + vat_amount, 2)
    return {
        "service_price": service_price,
        "discount_percent": discount_percent,
        "discount_amount": discount_amount,
        "vat_percent": vat_percent,
        "vat_amount": vat_amount,
        "total_amount": total_amount,
    }


def confirm_payment(bill_id, cashier_id, payment_method, discount_percent=0):
    """UC13: Ghi nhận phương thức thanh toán, cập nhật hóa đơn và báo khách."""
    cashier = User.query.filter_by(
        id=cashier_id, role=UserRole.CASHIER, is_active=True
    ).first()
    if not cashier:
        raise ValueError("Tài khoản thu ngân không hợp lệ hoặc đã ngừng hoạt động.")
    bill = Bill.query.get(bill_id)
    if not bill:
        raise ValueError("Không tìm thấy hóa đơn.")
    if bill.payment_status != PaymentStatus.UNPAID:
        raise ValueError("Hóa đơn này không ở trạng thái chờ thanh toán.")

    # Chấp nhận enum hoặc chuỗi CASH/TRANSFER từ form.
    from SpaApp.models import PaymentMethod
    if isinstance(payment_method, str):
        try:
            payment_method = PaymentMethod[payment_method.strip().upper()]
        except KeyError:
            raise ValueError("Phương thức thanh toán không hợp lệ.")
    if payment_method not in (PaymentMethod.CASH, PaymentMethod.TRANSFER):
        raise ValueError("Phương thức thanh toán không hợp lệ.")

    amounts = calculate_bill(bill.id, discount_percent)
    detail = get_bill_detail(bill.id)
    try:
        bill.cashier_id = cashier.id
        bill.service_price = amounts["service_price"]
        bill.discount_percent = amounts["discount_percent"]
        bill.discount_amount = amounts["discount_amount"]
        bill.vat_percent = amounts["vat_percent"]
        bill.vat_amount = amounts["vat_amount"]
        bill.total_amount = amounts["total_amount"]
        bill.payment_method = payment_method
        bill.payment_status = PaymentStatus.PAID
        bill.paid_at = dt.now()

        # Notification.appointment_id là NOT NULL trong models.py, do đó dùng
        # appointment_id có sẵn của hóa đơn; khách vãng lai không có user thì bỏ qua.
        create_notification(
            detail["customer"].id,
            "Thanh toán thành công",
            "Hóa đơn dịch vụ của bạn đã được thanh toán thành công.",
            appointment_id=detail["appointment"].id,
            bill_id=bill.id,
        )
        db.session.commit()
        return bill
    except Exception:
        db.session.rollback()
        raise