from datetime import datetime as dt
from flask import render_template, request, redirect, abort, flash, url_for
from flask_login import current_user, login_user, logout_user
from sqlalchemy.exc import SQLAlchemyError

from SpaApp import app, login, db, admin, dao
from SpaApp.models import AppointmentStatus, BookingChannel, UserRole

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


@app.context_processor
def common_attribute():
    return {"cates": dao.load_categories()}


@login.user_loader
def load_user(user_id):
    user = dao.get_user_by_id(user_id)
    if not user or not user.is_active:
        return None
    return user


@app.route("/")
def index():
    if current_user.is_authenticated:
        if current_user.role == UserRole.MANAGER:
            return redirect('/admin')
        elif current_user.role == UserRole.RECEPTIONIST:
            return redirect('/receptionist')
        elif current_user.role == UserRole.TECHNICIAN:
            return redirect('/technician')
        elif current_user.role == UserRole.CASHIER:
            return redirect('/cashier')
    q = request.args.get('q', '').strip()
    cate_id = request.args.get('cate_id', type=int)
    page = request.args.get('page', 1, type=int)
    if not page or page < 1:
        page = 1
    pagination = dao.load_services(q=q, cate_id=cate_id, page=page)
    return render_template("customer/index.html",
                           services=pagination.items,
                           pagination=pagination,
                           q=q,
                           cate_id=cate_id)


@app.route("/services/<int:service_id>")
def service_detail(service_id):
    service = dao.get_service_by_id(service_id)
    if not service:
        abort(404)
    return render_template("customer/service_detail.html", service=service)


@app.route("/login", methods=['GET', 'POST'])
def login_my_user():
    if current_user.is_authenticated:
        return redirect('/')
    err_msg = None
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = dao.auth_user(username, password)
        if not user:
            err_msg = 'Tài khoản hoặc mật khẩu không chính xác!'
        elif not user.is_active:
            err_msg = 'Tài khoản đã bị khóa!'
        else:
            login_user(user)
            return redirect('/')
    return render_template('auth/login.html', err_msg=err_msg)


@app.route("/register", methods=['GET', 'POST'])
def register_my_user():
    if current_user.is_authenticated:
        return redirect('/')
    err_msg = None
    suc_msg = None
    fullname = phone = email = username = ''

    if request.method == 'POST':
        fullname = request.form.get('fullname', '').strip()
        phone = request.form.get('phone', '').strip()
        email = request.form.get('email', '').strip()
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not all([fullname, phone, email, username, password, confirm_password]):
            err_msg = "Vui lòng nhập đầy đủ thông tin bắt buộc!"
        elif not phone.isdigit() or not (10 <= len(phone) <= 11):
            err_msg = "Số điện thoại phải gồm 10-11 chữ số!"
        elif '@' not in email or '.' not in email:
            err_msg = "Email không hợp lệ!"
        elif len(password) < 6:
            err_msg = "Mật khẩu phải từ 6 ký tự trở lên!"
        elif password != confirm_password:
            err_msg = "Mật khẩu xác nhận không khớp!"
        elif dao.get_user_by_username(username):
            err_msg = "Tên đăng nhập đã tồn tại!"
        elif dao.get_customer_by_phone(phone):
            err_msg = "Số điện thoại đã được đăng ký!"
        else:
            try:
                dao.register_customer(fullname, phone, email, username, password)
                suc_msg = "Đăng ký thành công, bạn có thể quay lại trang Đăng nhập."
                fullname = phone = email = username = ''
            except SQLAlchemyError:
                err_msg = "Đăng ký thất bại, vui lòng thử lại!"

    return render_template('auth/register.html',
                           err_msg=err_msg,
                           suc_msg=suc_msg,
                           fullname=fullname,
                           phone=phone,
                           email=email,
                           username=username)


@app.route("/logout")
def logout_my_user():
    logout_user()
    return redirect('/login')


@app.route("/profile", methods=['GET', 'POST'])
def my_profile():
    if not current_user.is_authenticated:
        return redirect('/login')
    err_msg = None
    suc_msg = None
    phone = None
    if request.method == 'POST':
        fullname = request.form.get('fullname')
        email = request.form.get('email')
        try:
            dao.update_user(current_user.id, fullname, email)
            if current_user.role == UserRole.CUSTOMER:
                phone = request.form.get('phone')
                dao.update_customer(current_user.id, fullname, phone)
            db.session.commit()
            suc_msg = "Cập nhật thông tin thành công!"
        except SQLAlchemyError:
            db.session.rollback()
            err_msg = "Cập nhật thất bại, vui lòng thử lại sau!"
    if request.method == 'GET' and current_user.role == UserRole.CUSTOMER:
        cus = dao.get_customer_by_user_id(current_user.id)
        if cus:
            phone = cus.phone
    return render_template('auth/profile.html', phone=phone, err_msg=err_msg, suc_msg=suc_msg)


@app.route('/password', methods=['GET', 'POST'])
def change_my_password():
    if not current_user.is_authenticated:
        return redirect('/login')
    err_msg = None
    suc_msg = None
    if request.method == 'POST':
        old_password = request.form.get('old_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        try:
            if new_password != confirm_password:
                err_msg = 'Xác nhận mật khẩu không chính xác!'
            else:
                dao.change_password(current_user.id, old_password, new_password)
                suc_msg = 'Đổi mật khẩu thành công.'
        except ValueError as ex:
            db.session.rollback()
            err_msg = str(ex)
        except SQLAlchemyError:
            db.session.rollback()
            err_msg = 'Cập nhật thất bại, vui lòng thử lại sau!'
    return render_template('auth/change_password.html', suc_msg=suc_msg, err_msg=err_msg)


# --- Customer: Lịch hẹn, Đặt lịch, Thông báo ---

@app.route("/customer/appointments")
def customer_appointments():
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.CUSTOMER:
        abort(403)
    cus = dao.get_customer_by_user_id(current_user.id)
    if not cus:
        return render_template("customer/appointments.html",
                               appointments=[],
                               err_msg="Không tìm thấy hồ sơ khách hàng.",
                               status_meta=STATUS_META)
    ds = dao.get_customer_appointments(cus.id)
    return render_template("customer/appointments.html",
                           appointments=ds,
                           err_msg=None,
                           status_meta=STATUS_META)


@app.route("/customer/appointments/<int:appointment_id>")
def customer_appointment_detail(appointment_id):
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.CUSTOMER:
        abort(403)
    cus = dao.get_customer_by_user_id(current_user.id)
    if not cus:
        abort(404)
    detail = dao.get_customer_appointment_detail(cus.id, appointment_id)
    if not detail:
        abort(404)
    return render_template("customer/appointment_detail.html",
                           appointment=detail["appointment"],
                           service=detail["service"],
                           category=detail["category"],
                           technician=detail["technician"],
                           status_meta=STATUS_META,
                           channel_labels=CHANNEL_LABELS)


@app.route("/customer/appointments/book", methods=['GET', 'POST'])
def book_appointment():
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.CUSTOMER:
        abort(403)

    cus = dao.get_customer_by_user_id(current_user.id)
    services = dao.get_all_services()
    time_slots = dao.get_time_slots()
    open_time = f"{dao.OPEN_HOUR:02d}:00"
    close_time = f"{dao.CLOSE_HOUR:02d}:00"
    min_date = dt.now().date().strftime("%Y-%m-%d")

    form_data = {"service_id": request.args.get("service_id", "").strip(), "date": "", "time": ""}
    selected_service = None
    check_result = None
    err_msg = None

    if not cus:
        return render_template("customer/book_appointment.html",
                               services=services, selected_service=None, form_data=form_data,
                               check_result=None, err_msg="Không tìm thấy hồ sơ khách hàng.",
                               profile_missing=True, open_time=open_time, close_time=close_time,
                               time_slots=time_slots, slot_step_minutes=dao.SLOT_MINUTES, min_date=min_date)

    if request.method == 'GET' and form_data["service_id"]:
        selected_service = dao.get_service_by_id(form_data["service_id"])

    if request.method == 'POST':
        action = request.form.get("action", "check")
        service_id = request.form.get("service_id", "").strip()
        date_str = request.form.get("date", "").strip()
        time_str = request.form.get("time", "").strip()
        form_data = {"service_id": service_id, "date": date_str, "time": time_str}
        selected_service = dao.get_service_by_id(service_id)

        try:
            start_time = dt.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
        except ValueError:
            start_time = None

        if not selected_service:
            err_msg = "Vui lòng chọn dịch vụ!"
        elif not start_time:
            err_msg = "Vui lòng chọn đầy đủ ngày và giờ hẹn!"
        elif action == "check":
            check_result = dao.check_booking_availability(selected_service, start_time)
            if not check_result["available"]:
                err_msg = check_result["reason"]
        elif action == "confirm":
            try:
                appt, check_result, err = dao.create_booking(cus.id, selected_service, start_time)
            except SQLAlchemyError:
                db.session.rollback()
                err_msg = "Đặt lịch thất bại, vui lòng thử lại!"
            else:
                if err == "DUPLICATE":
                    flash("Bạn đã đặt lịch chờ xác nhận cho khung giờ này rồi.", "warning")
                    return redirect(url_for("customer_appointment_detail", appointment_id=appt.id))
                if err:
                    err_msg = err
                else:
                    flash("Đặt lịch thành công! Lịch hẹn đang chờ lễ tân xác nhận.", "success")
                    return redirect(url_for("customer_appointment_detail", appointment_id=appt.id))

    return render_template("customer/book_appointment.html",
                           services=services, selected_service=selected_service, form_data=form_data,
                           check_result=check_result, err_msg=err_msg, profile_missing=False,
                           open_time=open_time, close_time=close_time, time_slots=time_slots,
                           slot_step_minutes=dao.SLOT_MINUTES, min_date=min_date)


@app.route("/customer/notifications")
def customer_notifications():
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.CUSTOMER:
        abort(403)
    ds = dao.get_notifications(current_user.id)
    chua_doc = sum(1 for n in ds if not n.is_read)
    return render_template("customer/notifications.html", notifications=ds, unread_count=chua_doc)


@app.route("/customer/notifications/<int:notification_id>/read", methods=['POST'])
def read_notification(notification_id):
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.CUSTOMER:
        abort(403)
    if not dao.mark_notification_read(current_user.id, notification_id):
        abort(404)
    return redirect(url_for("customer_notifications"))


@app.route("/customer/notifications/read-all", methods=['POST'])
def read_all_notifications():
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.CUSTOMER:
        abort(403)
    dao.mark_all_notifications_read(current_user.id)
    return redirect(url_for("customer_notifications"))


# --- Technician: Lịch phân công, Tiếp nhận khách, Phiếu dịch vụ ---

@app.route("/technician")
def technician_dashboard():
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.TECHNICIAN:
        abort(403)
    raw_date = request.args.get("date", "").strip()
    date_err = None
    try:
        selected_date = dt.strptime(raw_date, "%Y-%m-%d").date() if raw_date else dt.now().date()
    except ValueError:
        selected_date = dt.now().date()
        date_err = "Ngày không hợp lệ, đang hiển thị lịch hôm nay."
    ds = dao.get_technician_appointments(current_user.id, selected_date)
    return render_template("technician/index.html",
                           appointments=ds,
                           selected_date=selected_date,
                           selected_date_str=selected_date.strftime("%Y-%m-%d"),
                           date_err=date_err,
                           status_meta=STATUS_META)


@app.route("/technician/appointments/<int:appointment_id>")
def technician_appointment_detail(appointment_id):
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.TECHNICIAN:
        abort(403)
    detail = dao.get_technician_appointment_detail(current_user.id, appointment_id)
    if not detail:
        abort(404)
    back_date_str = request.args.get("date") or detail["appointment"].start_time.strftime("%Y-%m-%d")
    return render_template("technician/appointment_detail.html",
                           appointment=detail["appointment"],
                           customer=detail["customer"],
                           service=detail["service"],
                           category=detail["category"],
                           service_record=detail["service_record"],
                           back_date_str=back_date_str,
                           status_meta=STATUS_META,
                           sr_form_data={"technician_note": "", "customer_feedback": ""},
                           sr_err_msg=None)


@app.route("/technician/appointments/<int:appointment_id>/reception", methods=['POST'])
def update_reception(appointment_id):
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.TECHNICIAN:
        abort(403)
    detail = dao.get_technician_appointment_detail(current_user.id, appointment_id)
    if not detail:
        abort(404)
    date_str = request.form.get("date") or detail["appointment"].start_time.strftime("%Y-%m-%d")
    action = request.form.get("action", "")

    if action == "check_in":
        new_status = AppointmentStatus.IN_PROGRESS
    elif action == "no_show":
        new_status = AppointmentStatus.NO_SHOW_PENDING
    else:
        flash("Thao tác không hợp lệ.", "danger")
        return redirect(url_for("technician_appointment_detail", appointment_id=appointment_id, date=date_str))

    if dao.update_reception_status(current_user.id, appointment_id, new_status):
        flash("Cập nhật trạng thái thành công.", "success")
    else:
        flash("Chỉ có thể tiếp nhận lịch hẹn đang ở trạng thái Đã xác nhận.", "warning")
    return redirect(url_for("technician_appointment_detail", appointment_id=appointment_id, date=date_str))


@app.route("/technician/appointments/<int:appointment_id>/service-record", methods=['POST'])
def submit_service_record(appointment_id):
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.TECHNICIAN:
        abort(403)
    detail = dao.get_technician_appointment_detail(current_user.id, appointment_id)
    if not detail:
        abort(404)
    date_str = request.form.get("date") or detail["appointment"].start_time.strftime("%Y-%m-%d")
    note = request.form.get("technician_note", "").strip()
    feedback = request.form.get("customer_feedback", "").strip()

    if detail["service_record"] or detail["appointment"].status != AppointmentStatus.IN_PROGRESS:
        flash("Chỉ có thể lập phiếu cho lịch hẹn đang thực hiện và chưa có phiếu.", "warning")
        return redirect(url_for("technician_appointment_detail", appointment_id=appointment_id, date=date_str))

    if not note:
        return render_template("technician/appointment_detail.html",
                               appointment=detail["appointment"],
                               customer=detail["customer"],
                               service=detail["service"],
                               category=detail["category"],
                               service_record=detail["service_record"],
                               back_date_str=date_str,
                               status_meta=STATUS_META,
                               sr_form_data={"technician_note": note, "customer_feedback": feedback},
                               sr_err_msg="Vui lòng nhập ghi chú thực hiện dịch vụ!"), 400

    if dao.create_service_record(current_user.id, appointment_id, note, feedback):
        flash("Đã lưu phiếu dịch vụ và hoàn thành lịch hẹn.", "success")
    else:
        flash("Không thể lưu phiếu dịch vụ (có thể phiếu đã tồn tại).", "warning")
    return redirect(url_for("technician_appointment_detail", appointment_id=appointment_id, date=date_str))


if __name__ == "__main__":
    app.run(debug=True, port=5001)
