from datetime import datetime as dt
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy.exc import SQLAlchemyError

from SpaApp import customer_dao
from SpaApp.dao import load_categories
from SpaApp.models import AppointmentStatus, BookingChannel, UserRole
from SpaApp.utils import role_required

customer_bp = Blueprint("customer", __name__)

STATUS_META = {
    AppointmentStatus.PENDING: {"label": "Chờ xác nhận", "badge": "bg-warning text-dark"},
    AppointmentStatus.CONFIRMED: {"label": "Đã xác nhận", "badge": "bg-primary"},
    AppointmentStatus.IN_PROGRESS: {"label": "Đang thực hiện", "badge": "bg-info text-dark"},
    AppointmentStatus.COMPLETED: {"label": "Hoàn thành", "badge": "bg-success"},
    AppointmentStatus.CANCELLED: {"label": "Đã hủy", "badge": "bg-secondary"},
    AppointmentStatus.NO_SHOW_PENDING: {"label": "Chờ xử lý vắng mặt", "badge": "bg-danger"},
}

CHANNEL_LABELS = {
    BookingChannel.ONLINE: "Đặt lịch trực tuyến",
    BookingChannel.WALK_IN: "Đặt lịch trực tiếp tại spa",
}


@customer_bp.route("/customer/appointments")
@role_required(UserRole.CUSTOMER)
def appointments():
    cus = customer_dao.get_customer_by_user_id(current_user.id)
    ds = []
    err_msg = None
    if not cus:
        err_msg = "Không tìm thấy hồ sơ khách hàng liên kết với tài khoản hiện tại."
    else:
        ds = customer_dao.get_customer_appointments(cus.id)
    return render_template(
        "customer/appointments.html",
        appointments=ds,
        err_msg=err_msg,
        status_meta=STATUS_META,
        cates=load_categories(),
    )


@customer_bp.route("/customer/appointments/<int:appointment_id>")
@role_required(UserRole.CUSTOMER)
def appointment_detail(appointment_id):
    cus = customer_dao.get_customer_by_user_id(current_user.id)
    if not cus:
        abort(404)
    detail = customer_dao.get_customer_appointment_detail(cus.id, appointment_id)
    if not detail:
        abort(404)
    return render_template(
        "customer/appointment_detail.html",
        appointment=detail["appointment"],
        service=detail["service"],
        category=detail["category"],
        technician=detail["technician"],
        status_meta=STATUS_META,
        channel_labels=CHANNEL_LABELS,
        cates=load_categories(),
    )


@customer_bp.route("/customer/appointments/book", methods=["GET", "POST"])
@role_required(UserRole.CUSTOMER)
def book_appointment():
    cus = customer_dao.get_customer_by_user_id(current_user.id)
    services = customer_dao.get_all_services()
    time_slots = customer_dao.get_time_slots()
    cates = load_categories()
    open_time = f"{customer_dao.OPEN_HOUR:02d}:00"
    close_time = f"{customer_dao.CLOSE_HOUR:02d}:00"
    min_date = dt.now().date().strftime("%Y-%m-%d")

    form_data = {"service_id": request.args.get("service_id", "").strip(), "date": "", "time": ""}
    selected_service = None
    check_result = None
    err_msg = None

    if not cus:
        return render_template(
            "customer/book_appointment.html",
            services=services,
            selected_service=None,
            form_data=form_data,
            check_result=None,
            err_msg="Không tìm thấy hồ sơ khách hàng liên kết với tài khoản hiện tại.",
            profile_missing=True,
            open_time=open_time,
            close_time=close_time,
            time_slots=time_slots,
            slot_step_minutes=customer_dao.SLOT_MINUTES,
            cates=cates,
            min_date=min_date,
        )

    if request.method == "GET" and form_data["service_id"]:
        selected_service = customer_dao.get_service_by_id(form_data["service_id"])
        if not selected_service:
            form_data["service_id"] = ""

    if request.method == "POST":
        action = request.form.get("action", "check").strip()
        service_id = request.form.get("service_id", "").strip()
        date_str = request.form.get("date", "").strip()
        time_str = request.form.get("time", "").strip()
        form_data = {"service_id": service_id, "date": date_str, "time": time_str}

        selected_service = customer_dao.get_service_by_id(service_id)
        start_time = customer_dao.parse_start_time(date_str, time_str)

        if not selected_service:
            err_msg = "Vui lòng chọn dịch vụ hợp lệ!"
        elif not start_time:
            err_msg = "Vui lòng chọn đầy đủ ngày và giờ hẹn!"
        elif action == "check":
            check_result = customer_dao.check_availability(selected_service, start_time)
            if not check_result["available"]:
                err_msg = check_result["reason"]
        elif action == "confirm":
            try:
                appt, check_result, err = customer_dao.create_booking(cus.id, selected_service, start_time)
            except SQLAlchemyError:
                err_msg = "Không thể gửi yêu cầu đặt lịch, vui lòng thử lại sau!"
            else:
                if err == "DUPLICATE":
                    flash("Bạn đã có yêu cầu đặt lịch chờ xác nhận cho khung giờ này.", "warning")
                    return redirect(url_for("customer.appointment_detail", appointment_id=appt.id))
                if err:
                    err_msg = err
                else:
                    flash("Đặt lịch thành công! Lịch hẹn đang chờ lễ tân xác nhận và phân công kỹ thuật viên.", "success")
                    return redirect(url_for("customer.appointment_detail", appointment_id=appt.id))
        else:
            err_msg = "Thao tác không hợp lệ."

    return render_template(
        "customer/book_appointment.html",
        services=services,
        selected_service=selected_service,
        form_data=form_data,
        check_result=check_result,
        err_msg=err_msg,
        profile_missing=False,
        open_time=open_time,
        close_time=close_time,
        time_slots=time_slots,
        slot_step_minutes=customer_dao.SLOT_MINUTES,
        cates=cates,
        min_date=min_date,
    )


@customer_bp.route("/customer/notifications")
@role_required(UserRole.CUSTOMER)
def notifications():
    ds = customer_dao.get_notifications(current_user.id)
    chua_doc = 0
    for n in ds:
        if not n.is_read:
            chua_doc += 1
    return render_template(
        "customer/notifications.html",
        notifications=ds,
        unread_count=chua_doc,
        cates=load_categories(),
    )


@customer_bp.route("/customer/notifications/<int:notification_id>/read", methods=["POST"])
@role_required(UserRole.CUSTOMER)
def read_notification(notification_id):
    try:
        n = customer_dao.mark_read(current_user.id, notification_id)
    except SQLAlchemyError:
        flash("Không thể cập nhật thông báo, vui lòng thử lại sau.", "danger")
        return redirect(url_for("customer.notifications"))
    if not n:
        abort(404)
    return redirect(url_for("customer.notifications"))


@customer_bp.route("/customer/notifications/read-all", methods=["POST"])
@role_required(UserRole.CUSTOMER)
def read_all_notifications():
    try:
        so_luong = customer_dao.mark_all_read(current_user.id)
        if so_luong > 0:
            flash(f"Đã đánh dấu {so_luong} thông báo là đã đọc.", "success")
    except SQLAlchemyError:
        flash("Không thể cập nhật thông báo, vui lòng thử lại sau.", "danger")
    return redirect(url_for("customer.notifications"))
