from datetime import datetime as dt, time, timedelta
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from SpaApp import db
from SpaApp.models import Appointment, AppointmentStatus, Category, Customer, Service, ServiceRecord


def parse_date_safe(date_str):
    if not date_str:
        return dt.now().date(), True
    try:
        return dt.strptime(date_str.strip(), "%Y-%m-%d").date(), True
    except (ValueError, AttributeError):
        return dt.now().date(), False


def get_assigned_appointments(technician_id, selected_date):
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
    ds = []
    for a, c, s in rows:
        ds.append({"appointment": a, "customer": c, "service": s})
    return ds


def get_assigned_appointment_detail(technician_id, appointment_id):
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
    try:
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
    except SQLAlchemyError:
        db.session.rollback()
        raise


def create_service_record(technician_id, appointment_id, note, feedback=None):
    # Chỉ lập phiếu dịch vụ và chuyển COMPLETED (không tạo Bill)
    note = (note or "").strip()
    feedback = (feedback or "").strip() or None
    try:
        ok = Appointment.query.filter_by(
            id=appointment_id,
            technician_id=technician_id,
            status=AppointmentStatus.IN_PROGRESS,
        ).update({"status": AppointmentStatus.COMPLETED})
        if ok != 1:
            db.session.rollback()
            return False, "Chỉ có thể lập phiếu cho lịch hẹn đang thực hiện."

        phieu = ServiceRecord(
            appointment_id=appointment_id,
            technician_note=note,
            customer_feedback=feedback,
        )
        db.session.add(phieu)
        db.session.commit()
        return True, None
    except IntegrityError:
        db.session.rollback()
        return False, "Phiếu dịch vụ cho lịch hẹn này đã tồn tại."
    except SQLAlchemyError:
        db.session.rollback()
        raise
