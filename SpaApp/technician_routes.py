from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy.exc import SQLAlchemyError

from SpaApp import technician_dao
from SpaApp.models import AppointmentStatus, UserRole
from SpaApp.utils import role_required

technician_bp = Blueprint("technician", __name__)

STATUS_META = {
    AppointmentStatus.PENDING: {"label": "Chờ xác nhận", "badge": "bg-warning text-dark"},
    AppointmentStatus.CONFIRMED: {"label": "Đã xác nhận", "badge": "bg-primary"},
    AppointmentStatus.IN_PROGRESS: {"label": "Đang thực hiện", "badge": "bg-info text-dark"},
    AppointmentStatus.COMPLETED: {"label": "Hoàn thành", "badge": "bg-success"},
    AppointmentStatus.CANCELLED: {"label": "Đã hủy", "badge": "bg-secondary"},
    AppointmentStatus.NO_SHOW_PENDING: {"label": "Chờ xử lý vắng mặt", "badge": "bg-danger"},
}


@technician_bp.route("/technician")
@role_required(UserRole.TECHNICIAN)
def dashboard():
    raw_date = request.args.get("date", "")
    selected_date, hop_le = technician_dao.parse_date_safe(raw_date)
    date_err = None
    if raw_date and not hop_le:
        date_err = "Ngày tra cứu không hợp lệ, hệ thống đang hiển thị lịch hôm nay."
    ds = technician_dao.get_assigned_appointments(current_user.id, selected_date)
    return render_template(
        "technician/index.html",
        appointments=ds,
        selected_date=selected_date,
        selected_date_str=selected_date.strftime("%Y-%m-%d"),
        date_err=date_err,
        status_meta=STATUS_META,
    )


@technician_bp.route("/technician/appointments/<int:appointment_id>")
@role_required(UserRole.TECHNICIAN)
def appointment_detail(appointment_id):
    detail = technician_dao.get_assigned_appointment_detail(current_user.id, appointment_id)
    if not detail:
        abort(404)
    raw_date = request.args.get("date", "")
    parsed, hop_le = technician_dao.parse_date_safe(raw_date)
    if not raw_date or not hop_le:
        parsed = detail["appointment"].start_time.date()
    return render_template(
        "technician/appointment_detail.html",
        appointment=detail["appointment"],
        customer=detail["customer"],
        service=detail["service"],
        category=detail["category"],
        service_record=detail["service_record"],
        back_date_str=parsed.strftime("%Y-%m-%d"),
        status_meta=STATUS_META,
        sr_form_data={"technician_note": "", "customer_feedback": ""},
        sr_err_msg=None,
    )


@technician_bp.route("/technician/appointments/<int:appointment_id>/reception", methods=["POST"])
@role_required(UserRole.TECHNICIAN)
def update_reception(appointment_id):
    detail = technician_dao.get_assigned_appointment_detail(current_user.id, appointment_id)
    if not detail:
        abort(404)
    date_str = request.form.get("date") or detail["appointment"].start_time.strftime("%Y-%m-%d")
    action = request.form.get("action", "").strip()

    if action == "check_in":
        new_status = AppointmentStatus.IN_PROGRESS
    elif action == "no_show":
        new_status = AppointmentStatus.NO_SHOW_PENDING
    else:
        flash("Thao tác không hợp lệ.", "danger")
        return redirect(url_for("technician.appointment_detail", appointment_id=appointment_id, date=date_str))

    try:
        ok = technician_dao.update_reception_status(current_user.id, appointment_id, new_status)
    except SQLAlchemyError:
        flash("Không thể cập nhật trạng thái lịch hẹn, vui lòng thử lại sau.", "danger")
        return redirect(url_for("technician.appointment_detail", appointment_id=appointment_id, date=date_str))

    if not ok:
        flash("Chỉ có thể tiếp nhận lịch hẹn đang ở trạng thái Đã xác nhận.", "warning")
    elif new_status == AppointmentStatus.IN_PROGRESS:
        flash("Đã xác nhận tiếp nhận khách. Lịch hẹn chuyển sang Đang thực hiện.", "success")
    else:
        flash("Đã ghi nhận khách chưa xuất hiện đúng giờ, chờ lễ tân xử lý.", "success")

    return redirect(url_for("technician.appointment_detail", appointment_id=appointment_id, date=date_str))


@technician_bp.route("/technician/appointments/<int:appointment_id>/service-record", methods=["POST"])
@role_required(UserRole.TECHNICIAN)
def submit_service_record(appointment_id):
    detail = technician_dao.get_assigned_appointment_detail(current_user.id, appointment_id)
    if not detail:
        abort(404)
    date_str = request.form.get("date") or detail["appointment"].start_time.strftime("%Y-%m-%d")
    note = request.form.get("technician_note", "").strip()
    feedback = request.form.get("customer_feedback", "").strip()

    if detail["service_record"] or detail["appointment"].status != AppointmentStatus.IN_PROGRESS:
        flash("Chỉ có thể lập phiếu dịch vụ cho lịch hẹn đang thực hiện và chưa có phiếu.", "warning")
        return redirect(url_for("technician.appointment_detail", appointment_id=appointment_id, date=date_str))

    err_msg = None
    if not note:
        err_msg = "Vui lòng nhập ghi chú quá trình thực hiện dịch vụ!"
    elif len(note) > 255 or len(feedback) > 255:
        err_msg = "Ghi chú và phản hồi không được vượt quá 255 ký tự!"

    if err_msg:
        return render_template(
            "technician/appointment_detail.html",
            appointment=detail["appointment"],
            customer=detail["customer"],
            service=detail["service"],
            category=detail["category"],
            service_record=detail["service_record"],
            back_date_str=date_str,
            status_meta=STATUS_META,
            sr_form_data={"technician_note": note, "customer_feedback": feedback},
            sr_err_msg=err_msg,
        ), 400

    try:
        ok, err = technician_dao.create_service_record(current_user.id, appointment_id, note, feedback)
    except SQLAlchemyError:
        flash("Không thể lưu phiếu dịch vụ, vui lòng thử lại sau.", "danger")
        return redirect(url_for("technician.appointment_detail", appointment_id=appointment_id, date=date_str))

    if ok:
        flash("Đã lưu phiếu dịch vụ và hoàn thành lịch hẹn.", "success")
    else:
        flash(err, "warning")

    return redirect(url_for("technician.appointment_detail", appointment_id=appointment_id, date=date_str))
