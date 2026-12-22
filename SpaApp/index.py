from flask import render_template, request, redirect
from flask_login import current_user, login_user, logout_user
from sqlalchemy.exc import SQLAlchemyError
from datetime import datetime as dt

from SpaApp import app, login, db, admin, dao
from SpaApp.models import User, Customer, UserRole, AppointmentStatus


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
    q = request.args.get('q','')
    cate_id = request.args.get('cate_id')
    page = request.args.get('page',type=int)
    page_size = request.args.get('page_size',10)
    pagination = dao.load_services(q=q, cate_id=cate_id, page=page)
    return render_template("customer/index.html",
                           services=pagination.items,
                           pagination=pagination,
                           cates=dao.load_categories(),
                           q=q,
                           cate_id=cate_id)

@app.route("/login", methods = ['get','post'])
def login_my_user():
    if current_user.is_authenticated:
        return redirect('/')
    err_msg = None
    if request.method.__eq__('POST'):
        username = request.form.get('username')
        password = request.form.get('password')
        user = dao.auth_user(username, password)
        if user:
            login_user(user)
            return redirect('/')

        err_msg = 'Tài khoản hoặc mật khẩu không chính xác!'
    return render_template('auth/login.html', err_msg = err_msg)

@app.route("/register", methods = ['get','post'])
def register_my_user():
    if current_user.is_authenticated:
        return redirect('/')
    err_msg = None
    suc_msg = None
    if request.method.__eq__('POST'):
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        phone = request.form.get('phone')
        fullname = request.form.get('fullname')
        if dao.get_user_by_username(username):
            err_msg = "Tài khoản đã tồn tại!"
            return render_template('auth/register.html',
                                   err_msg=err_msg,
                                   phone=phone,
                                   fullname=fullname)
        if password != confirm_password:
            err_msg = "Mật khẩu xác nhận không khớp"
            return render_template('auth/register.html',
                                   err_msg=err_msg,
                                   fullname=fullname,
                                   username=username,
                                   phone=phone)
        else:
            u=dao.add_user(fullname,username,password)
            cus = Customer(fullname=fullname, phone=phone, user_id=u.id)
            db.session.add(cus)
            db.session.commit()
            suc_msg = "Đăng ký thành công, quay lại trang Đăng nhập"
    return render_template('auth/register.html', suc_msg=suc_msg)
@login.user_loader
def load_user(user_id):
    return dao.get_user_by_id(user_id)

@app.route("/logout")
def logout_my_user():
    logout_user()
    return redirect('/login')

@app.route("/profile", methods = ['GET','POST'])
def my_profile():
    if not current_user.is_authenticated:
        return redirect('/login')
    err_msg = None
    suc_msg = None
    phone = None
    if request.method.__eq__('POST'):
        fullname = request.form.get('fullname')
        email = request.form.get('email')
        try:
            dao.update_user(current_user.id, fullname, email)
            if current_user.role.name.__eq__('CUSTOMER'):
                phone = request.form.get('phone')
                dao.update_customer(current_user.id, fullname, phone)
                db.session.commit()
            else:
                dao.update_user(current_user.id, fullname, email)
                db.session.commit()
            suc_msg = "Cập nhật thông tin thành công!"
        except SQLAlchemyError:
            db.session.rollback()
            err_msg = "Cập nhật thất bại, vui lòng thử lại sau!"
    if request.method.__eq__('GET'):
        if current_user.role.name.__eq__('CUSTOMER'):
            cus = dao.get_customer_by_user_id(current_user.id)
            phone = cus.phone
    return render_template('auth/profile.html',phone=phone, err_msg=err_msg, suc_msg=suc_msg)

@app.route('/password',methods=['GET','POST'])
def change_my_password():
    if not current_user.is_authenticated:
        return redirect('/login')
    err_msg = None
    suc_msg = None
    old_password = request.form.get('old_password')
    new_password = request.form.get('new_password')
    confirm_password = request.form.get('confirm_password')
    if request.method.__eq__('POST'):
        try:
            if new_password.__ne__(confirm_password):
                err_msg='Xác nhận mật khẩu không chính xác!'
            else:
                dao.change_password(current_user.id,old_password, new_password)
                suc_msg = 'Đổi mật khẩu thành công.'
        except ValueError as ex:
            db.session.rollback()
            err_msg = str(ex)
        except SQLAlchemyError:
            db.session.rollback()
            err_msg = 'Cập nhật thất bại, vui lòng thử lại sau!'
    return render_template('auth/change_password.html',suc_msg=suc_msg, err_msg=err_msg)

@app.route("/services/<int:service_id>")
def service_detail(service_id):
    err_msg = None
    service = dao.get_service_by_id(service_id)
    if not service:
        err_msg="Không tìm thấy dịch vụ!"
    return render_template("customer/service_detail.html", service=service, err_msg=err_msg)

# UC04: Khach hang theo doi lich hen
@app.route("/customer/appointments")
def customer_appointments():
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.CUSTOMER:
        return redirect('/')
    cus = dao.get_customer_by_user_id(current_user.id)
    if not cus:
        return render_template("customer/appointments.html", appointments=[],
                               err_msg="Không tìm thấy hồ sơ khách hàng.")
    ds = dao.get_customer_appointments(cus.id)
    return render_template("customer/appointments.html", appointments=ds, err_msg=None)


@app.route("/customer/appointments/<int:appointment_id>")
def customer_appointment_detail(appointment_id):
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.CUSTOMER:
        return redirect('/')
    cus = dao.get_customer_by_user_id(current_user.id)
    if not cus:
        return render_template("customer/appointment_detail.html", appointment=None,
                               err_msg="Không tìm thấy hồ sơ khách hàng.")
    detail = dao.get_customer_appointment_detail(cus.id, appointment_id)
    if not detail:
        return render_template("customer/appointment_detail.html", appointment=None,
                               err_msg="Không tìm thấy lịch hẹn.")
    return render_template("customer/appointment_detail.html",
                           appointment=detail["appointment"], service=detail["service"],
                           category=detail["category"], technician=detail["technician"])


# UC05a: Dat lich truc tuyen
@app.route("/customer/appointments/book", methods=['GET', 'POST'])
def book_appointment():
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.CUSTOMER:
        return redirect('/')
    cus = dao.get_customer_by_user_id(current_user.id)
    services = dao.get_all_services()
    time_slots = dao.get_time_slots()
    open_time = f"{dao.OPEN_HOUR:02d}:00"
    close_time = f"{dao.CLOSE_HOUR:02d}:00"
    min_date = dt.now().date().strftime("%Y-%m-%d")

    form_data = {"service_id": request.args.get("service_id", "").strip(), "date": "", "time": ""}
    selected_service = dao.get_service_by_id(form_data["service_id"]) if form_data["service_id"] else None
    check_result = err_msg = None
    if not cus:
        return render_template("customer/book_appointment.html",
                               services=services, selected_service=None, form_data=form_data,
                               check_result=None, err_msg="Không tìm thấy hồ sơ khách hàng.",
                               profile_missing=True, open_time=open_time, close_time=close_time,
                               time_slots=time_slots, slot_step_minutes=dao.SLOT_MINUTES, min_date=min_date)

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
        elif action in ("check", "confirm"):
            try:
                if action == "check":
                    check_result = dao.check_booking_availability(selected_service, start_time)
                else:
                    appt = dao.create_booking(cus.id, selected_service, start_time)
            except ValueError as ex:
                err_msg = str(ex)
            except SQLAlchemyError:
                db.session.rollback()
                err_msg = "Đặt lịch thất bại, vui lòng thử lại!"
            else:
                if action == "confirm":
                    detail = dao.get_customer_appointment_detail(cus.id, appt.id)
                    return render_template("customer/appointment_detail.html",
                                           appointment=detail["appointment"], service=detail["service"],
                                           category=detail["category"], technician=detail["technician"],
                                           suc_msg="Đặt lịch thành công! Lịch hẹn đang chờ lễ tân xác nhận.")
        else:
            err_msg = "Thao tác đặt lịch không hợp lệ."
    return render_template("customer/book_appointment.html",
                           services=services, selected_service=selected_service, form_data=form_data,
                           check_result=check_result, err_msg=err_msg, profile_missing=False,
                           open_time=open_time, close_time=close_time, time_slots=time_slots,
                           slot_step_minutes=dao.SLOT_MINUTES, min_date=min_date)


# UC08: Thong bao khach hang
@app.route("/customer/notifications")
def customer_notifications():
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.CUSTOMER:
        return redirect('/')
    ds = dao.get_notifications(current_user.id)
    chua_doc = sum(1 for n in ds if not n.is_read)
    return render_template("customer/notifications.html", notifications=ds, unread_count=chua_doc)


@app.route("/customer/notifications/<int:notification_id>/read", methods=['POST'])
def read_notification(notification_id):
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.CUSTOMER:
        return redirect('/')
    err_msg = None
    suc_msg = None
    try:
        dao.mark_notification_read(current_user.id, notification_id)
        suc_msg = "Đã đánh dấu thông báo là đã đọc."
    except ValueError as ex:
        err_msg = str(ex)
    except SQLAlchemyError:
        db.session.rollback()
        err_msg = "Không thể cập nhật thông báo, vui lòng thử lại!"
    ds = dao.get_notifications(current_user.id)
    chua_doc = sum(1 for n in ds if not n.is_read)
    return render_template("customer/notifications.html", notifications=ds, unread_count=chua_doc,
                           err_msg=err_msg, suc_msg=suc_msg)


@app.route("/customer/notifications/read-all", methods=['POST'])
def read_all_notifications():
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.CUSTOMER:
        return redirect('/')
    err_msg = None
    suc_msg = None
    try:
        dao.mark_all_notifications_read(current_user.id)
        suc_msg = "Đã đánh dấu tất cả thông báo là đã đọc."
    except SQLAlchemyError:
        db.session.rollback()
        err_msg = "Không thể cập nhật thông báo, vui lòng thử lại!"
    ds = dao.get_notifications(current_user.id)
    chua_doc = sum(1 for n in ds if not n.is_read)
    return render_template("customer/notifications.html", notifications=ds, unread_count=chua_doc,
                           err_msg=err_msg, suc_msg=suc_msg)


# UC09: Ky thuat vien xem lich phan cong
@app.route("/technician")
def technician_dashboard():
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.TECHNICIAN:
        return redirect('/')
    raw_date = request.args.get("date", "").strip()
    date_err = None
    try:
        selected_date = dt.strptime(raw_date, "%Y-%m-%d").date() if raw_date else dt.now().date()
    except ValueError:
        selected_date = dt.now().date()
        date_err = "Ngày không hợp lệ, đang hiển thị lịch hôm nay."
    ds = dao.get_technician_appointments(current_user.id, selected_date)
    return render_template("technician/index.html", appointments=ds,
                           selected_date=selected_date, selected_date_str=selected_date.strftime("%Y-%m-%d"),
                           date_err=date_err)


@app.route("/technician/appointments/<int:appointment_id>")
def technician_appointment_detail(appointment_id):
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.TECHNICIAN:
        return redirect('/')
    detail = dao.get_technician_appointment_detail(current_user.id, appointment_id)
    if not detail:
        return render_template("technician/appointment_detail.html", appointment=None,
                               back_date_str=request.args.get("date") or dt.now().strftime("%Y-%m-%d"),
                               err_msg="Không tìm thấy lịch hẹn được phân công.")
    back_date = request.args.get("date") or detail["appointment"].start_time.strftime("%Y-%m-%d")
    return render_template("technician/appointment_detail.html",
                           appointment=detail["appointment"], customer=detail["customer"],
                           service=detail["service"], category=detail["category"],
                           service_record=detail["service_record"], back_date_str=back_date,
                           sr_form_data={"technician_note": "", "customer_feedback": ""},
                           err_msg=None)


# UC10: Ghi nhan tiep nhan khach
@app.route("/technician/appointments/<int:appointment_id>/reception", methods=['POST'])
def update_reception(appointment_id):
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.TECHNICIAN:
        return redirect('/')
    detail = dao.get_technician_appointment_detail(current_user.id, appointment_id)
    if not detail:
        return render_template("technician/appointment_detail.html", appointment=None,
                               back_date_str=request.form.get("date") or dt.now().strftime("%Y-%m-%d"),
                               err_msg="Không tìm thấy lịch hẹn được phân công.")
    date_str = request.form.get("date") or detail["appointment"].start_time.strftime("%Y-%m-%d")
    action = request.form.get("action", "")

    err_msg = None
    suc_msg = None
    if action == "check_in":
        new_status = AppointmentStatus.IN_PROGRESS
    elif action == "no_show":
        new_status = AppointmentStatus.NO_SHOW_PENDING
    else:
        new_status = None
        err_msg = "Thao tác không hợp lệ."

    if new_status:
        try:
            dao.update_reception_status(current_user.id, appointment_id, new_status)
            suc_msg = "Cập nhật trạng thái thành công."
        except ValueError as ex:
            err_msg = str(ex)
        except SQLAlchemyError:
            db.session.rollback()
            err_msg = "Không thể cập nhật lịch hẹn, vui lòng thử lại!"

    detail = dao.get_technician_appointment_detail(current_user.id, appointment_id)
    return render_template("technician/appointment_detail.html",
                           appointment=detail["appointment"], customer=detail["customer"],
                           service=detail["service"], category=detail["category"],
                           service_record=detail["service_record"], back_date_str=date_str,
                           sr_form_data={"technician_note": "", "customer_feedback": ""},
                           err_msg=err_msg, suc_msg=suc_msg)


# UC11: Lap phieu dich vu
@app.route("/technician/appointments/<int:appointment_id>/service-record", methods=['POST'])
def submit_service_record(appointment_id):
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.TECHNICIAN:
        return redirect('/')
    detail = dao.get_technician_appointment_detail(current_user.id, appointment_id)
    if not detail:
        return render_template("technician/appointment_detail.html", appointment=None,
                               back_date_str=request.form.get("date") or dt.now().strftime("%Y-%m-%d"),
                               err_msg="Không tìm thấy lịch hẹn được phân công.")
    date_str = request.form.get("date") or detail["appointment"].start_time.strftime("%Y-%m-%d")
    note = request.form.get("technician_note", "").strip()
    feedback = request.form.get("customer_feedback", "").strip()

    err_msg = None
    suc_msg = None
    try:
        dao.create_service_record(current_user.id, appointment_id, note, feedback)
        suc_msg = "Đã lưu phiếu dịch vụ, hoàn thành lịch hẹn và tạo hóa đơn chờ thanh toán."
        detail = dao.get_technician_appointment_detail(current_user.id, appointment_id)
    except ValueError as ex:
        err_msg = str(ex)
    except SQLAlchemyError:
        db.session.rollback()
        err_msg = "Không thể lưu phiếu dịch vụ, vui lòng thử lại!"

    return render_template("technician/appointment_detail.html",
                           appointment=detail["appointment"], customer=detail["customer"],
                           service=detail["service"], category=detail["category"],
                           service_record=detail["service_record"], back_date_str=date_str,
                           sr_form_data={"technician_note": note, "customer_feedback": feedback},
                           err_msg=err_msg, suc_msg=suc_msg)

if __name__=="__main__":
    app.run(debug=True, port=5001)