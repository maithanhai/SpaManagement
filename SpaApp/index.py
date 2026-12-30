from flask import render_template, request, redirect, abort, flash
from flask_login import current_user, login_user, logout_user
from sqlalchemy.exc import SQLAlchemyError
from datetime import datetime as dt

from SpaApp import app, login, db,admin, dao
from SpaApp.models import User, Customer, UserRole, AppointmentStatus
from SpaApp.utils import check_receptionist, check_cashier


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
        abort(403)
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
        abort(403)
    cus = dao.get_customer_by_user_id(current_user.id)
    if not cus:
        abort(404)
    detail = dao.get_customer_appointment_detail(cus.id, appointment_id)
    if not detail:
        abort(404)
    return render_template("customer/appointment_detail.html",
                           appointment=detail["appointment"], service=detail["service"],
                           category=detail["category"], technician=detail["technician"])


# UC05a: Dat lich truc tuyen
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
                    flash("Đặt lịch thành công! Lịch hẹn đang chờ lễ tân xác nhận.", "success")
                    return redirect(f'/customer/appointments/{appt.id}')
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
    flash(err_msg or suc_msg, "danger" if err_msg else "success")
    return redirect('/customer/notifications')


@app.route("/customer/notifications/read-all", methods=['POST'])
def read_all_notifications():
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.CUSTOMER:
        abort(403)
    err_msg = None
    suc_msg = None
    try:
        dao.mark_all_notifications_read(current_user.id)
        suc_msg = "Đã đánh dấu tất cả thông báo là đã đọc."
    except SQLAlchemyError:
        db.session.rollback()
        err_msg = "Không thể cập nhật thông báo, vui lòng thử lại!"
    flash(err_msg or suc_msg, "danger" if err_msg else "success")
    return redirect('/customer/notifications')


# UC09: Ky thuat vien xem lich phan cong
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
    return render_template("technician/index.html", appointments=ds,
                           selected_date=selected_date, selected_date_str=selected_date.strftime("%Y-%m-%d"),
                           date_err=date_err)


@app.route("/technician/appointments/<int:appointment_id>")
def technician_appointment_detail(appointment_id):
    if not current_user.is_authenticated:
        return redirect('/login')
    if current_user.role != UserRole.TECHNICIAN:
        abort(403)
    detail = dao.get_technician_appointment_detail(current_user.id, appointment_id)
    if not detail:
        abort(404)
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
        return redirect(f'/technician/appointments/{appointment_id}?date={date_str}')

    err_msg = None
    suc_msg = None
    try:
        dao.update_reception_status(current_user.id, appointment_id, new_status)
        suc_msg = "Cập nhật trạng thái thành công."
    except ValueError as ex:
        err_msg = str(ex)
    except SQLAlchemyError:
        db.session.rollback()
        err_msg = "Không thể cập nhật lịch hẹn, vui lòng thử lại!"
    flash(err_msg or suc_msg, "danger" if err_msg else "success")
    return redirect(f'/technician/appointments/{appointment_id}?date={date_str}')


# UC11: Lap phieu dich vu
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

    err_msg = None
    try:
        dao.create_service_record(current_user.id, appointment_id, note, feedback)
    except ValueError as ex:
        err_msg = str(ex)
    except SQLAlchemyError:
        db.session.rollback()
        err_msg = "Không thể lưu phiếu dịch vụ, vui lòng thử lại!"
    else:
        flash("Đã lưu phiếu dịch vụ và hoàn thành lịch hẹn.", "success")
        return redirect(f'/technician/appointments/{appointment_id}?date={date_str}')
    return render_template("technician/appointment_detail.html",
                           appointment=detail["appointment"], customer=detail["customer"],
                           service=detail["service"], category=detail["category"],
                           service_record=detail["service_record"], back_date_str=date_str,
                           sr_form_data={"technician_note": note, "customer_feedback": feedback},
                           err_msg=err_msg)



# RECEPTIONIST - LỄ TÂN

# Trang yêu cầu đặt lịch
@app.route("/receptionist")
def receptionist_index():
    if not check_receptionist():
        return redirect("/login")
    q=request.args.get("q")
    date = request.args.get("date")
    page = request.args.get('page',type=int)
    pagination = dao.get_pending_appointments(q=q,date=date,page=page)
    min_date = dt.now().date().strftime("%Y-%m-%d")
    return render_template(
        "receptionist/index.html",
        appointments=pagination.items,pagination=pagination,
        q=q,date=date,min_date=min_date)


# Xử lý lịch đặt có status pending
@app.route("/receptionist/appointments/<int:appointment_id>")
def receptionist_appointment_detail(appointment_id):
    err_msg = None
    succ_msg = None
    if not check_receptionist():
        return redirect("/login")

    detail = dao.get_receptionist_appointment_detail(appointment_id)
    if not detail:
        err_msg="Lỗi không lấy được chi tết đơn đặt #{:04d} !".format(appointment_id)
        return render_template("receptionist/index.html",err_msg=err_msg)
    technicians = []
    if detail["appointment"].status == AppointmentStatus.PENDING:
        try:
            technicians = dao.get_available_technicians(
                detail["appointment"].start_time,
                detail["appointment"].service_id,
                exclude_appointment_id=appointment_id)
            succ_msg=f"Có {len(technicians)} kỹ thuật viên có thể tiếp nhận đơn đặt."
        except ValueError as ex:
            err_msg=str(ex)
            technicians = []
        except SQLAlchemyError:
            err_msg="Có lỗi xảy ra kiểm tra KTV có khả năng tiếp nhận đơn đặt!"
    return render_template("receptionist/appointment_detail.html",
                           detail=detail,technicians=technicians,err_msg=err_msg,succ_msg=succ_msg)

@app.route("/receptionist/appointments")
def receptionist_available_technicians():
    if not check_receptionist():
        return redirect("/login")
    q=request.args.get("q")
    date = request.args.get("date")
    page = request.args.get("page",default=1,type=int)
    status = request.args.get("status")
    booking_channel = request.args.get("booking_channel")
    pagination = dao.get_appointments_for_processing(q=q,date=date,page=page,status=status,booking_channel=booking_channel)
    return render_template("receptionist/appointments.html",
                           appointments=pagination.items,pagination=pagination,
                           q=q,date=date,status=status,booking_channel=booking_channel)

# Xác nhận lịch đặt online và phân công kỹ thuật viên
@app.route("/receptionist/appointment/<int:appointment_id>/confirm",methods=["POST"])
def receptionist_confirm_appointment(appointment_id):
    if not check_receptionist():
        return redirect("/login")
    err_msg = None
    suc_msg = None
    try:
        technician_id = request.form.get("technician_id")
        dao.confirm_appointment(appointment_id,technician_id)
        suc_msg = "Đã xác nhận đơn đặt #{:04d} !".format(appointment_id)
    except ValueError as ex:
        db.session.rollback()
        detail = dao.get_receptionist_appointment_detail(appointment_id)
        return render_template(
            "receptionist/appointment_detail.html",
            detail=detail,technicians=[],err_msg=str(ex))
    except SQLAlchemyError:
        err_msg="Xử lý xác nhận đơn đặt thất bại!"
        db.session.rollback()
        return render_template("receptionist/appointment_detail.html",err_msg=err_msg)
    pagination = dao.get_pending_appointments(q=None,date='')
    return render_template("receptionist/index.html",
                           err_msg=err_msg,suc_msg=suc_msg,
                           appointments=pagination.items,
                           pagination=pagination)

# Hủy lịch hẹn
@app.route("/receptionist/appointments/<int:appointment_id>/cancel",methods=["POST"])
def receptionist_cancel_appointment(appointment_id):
    if not check_receptionist():
        return redirect("/login")
    err_msg = None
    suc_msg = None
    try:
        dao.cancel_appointment(appointment_id)
        suc_msg = "Hủy lịch hẹn #{:04d} thành công!".format(appointment_id)
    except ValueError as ex:
        db.session.rollback()
        err_msg = str(ex)
    except SQLAlchemyError:
        db.session.rollback()
        err_msg = "Không thể hủy lịch hẹn, vui lòng thử lại!"
    pagination = dao.get_appointments_for_processing()
    return render_template(
        "receptionist/appointments.html",
        appointments=pagination.items,
        pagination=pagination,
        q=None,
        date=None,
        status=None,
        booking_channel=None,
        err_msg=err_msg,
        suc_msg=suc_msg
    )

# Từ chối yêu cầu đặt lịch online
@app.route("/receptionist/appointments/<int:appointment_id>/reject",methods=["POST"])
def receptionist_reject_appointment(appointment_id):
    if not check_receptionist():
        return redirect("/login")
    err_msg = None
    suc_msg = None
    try:
        dao.reject_pending_appointment(appointment_id)
        suc_msg = "Hủy yêu cầu mã đơn đặt #{:04d} thành công!".format(appointment_id)
    except ValueError as ex:
        db.session.rollback()
        err_msg=str(ex)
    except SQLAlchemyError:
        db.session.rollback()
        err_msg = "Không thể hủy yêu cầu mã đơn đặt #{:04d}, vui lòng thử lại!".format(appointment_id)
    pagination = dao.get_pending_appointments()
    return render_template(
        "receptionist/index.html",
        appointments=pagination.items,
        pagination=pagination,
        err_msg=err_msg,
        suc_msg=suc_msg
    )

# Tạo lịch hẹn cho khách vãng lai
@app.route("/receptionist/booking", methods=["GET", "POST"])
def receptionist_booking():
    if not check_receptionist():
        return redirect("/login")
    err_msg = None
    suc_msg = None
    customer = None
    technicians = []
    end_time = None
    services = dao.get_all_services()
    min_date = dt.now().strftime("%Y-%m-%d")
    action = request.values.get("action")
    try:
        if request.method == "GET" and action == "find_customer":
            phone = request.args.get("phone")
            if not phone:
                raise ValueError("Vui lòng nhập số điện thoại.")
            customer = dao.get_customer_by_phone(phone)
            if not customer:
                err_msg = "Chưa có hồ sơ khách hàng, vui lòng nhập họ tên."
        elif request.method == "GET" and action == "check_technicians" or request.method == "POST":
            service_id = request.values.get("service_id")
            date = request.values.get("date")
            time = request.values.get("time")
            if not service_id or not date or not time:
                raise ValueError("Vui lòng chọn dịch vụ, ngày và giờ hẹn.")
            start_time = dt.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
            if request.method == "GET":
                technicians = dao.get_available_technicians(start_time, service_id)
            else:
                fullname = request.form.get("fullname")
                phone = request.form.get("phone")
                technician_id = request.form.get("technician_id")
                dao.create_walkin_appointment(fullname, phone, service_id,start_time, technician_id)
                suc_msg = "Tạo lịch hẹn và phân công thành công!"
    except ValueError as ex:
        db.session.rollback()
        err_msg = str(ex)
    except SQLAlchemyError:
        db.session.rollback()
        err_msg = "Đã xảy ra lỗi, vui lòng thử lại!"
    return render_template("receptionist/booking.html",
        services=services,customer=customer,technicians=technicians,min_date=min_date,
        time_slots=dao.get_time_slots(),slot_step_minutes=dao.SLOT_MINUTES,
        open_time=f"{dao.OPEN_HOUR:02d}:00",close_time=f"{dao.CLOSE_HOUR:02d}:00",
        err_msg=err_msg,suc_msg=suc_msg)

# CASHIER - THU NGÂN

# Danh sách và tìm kiếm hóa đơn
@app.route("/cashier")
def cashier_index():
    if not check_cashier():
        return redirect("/login")
    keyword = request.args.get("keyword", "").strip()
    payment_status = request.args.get("payment_status", "")
    try:
        bills = dao.search_bills(keyword=keyword,payment_status=payment_status or None)
    except (KeyError, ValueError):
        bills = dao.search_bills(keyword=keyword)
    return render_template("cashier/index.html",bills=bills,keyword=keyword,payment_status=payment_status)

# Xem chi tiết hóa đơn
@app.route("/cashier/bill/<int:bill_id>")
def cashier_bill_detail(bill_id):
    if not check_cashier():
        return redirect("/login")
    detail = dao.get_bill_detail(bill_id)
    if not detail:
        return redirect("/cashier")
    return render_template("cashier/bill_detail.html",detail=detail)

# Tính thử hóa đơn trước khi thanh toán
@app.route("/cashier/bill/<int:bill_id>/calculate",methods=["POST"])
def cashier_calculate_bill(bill_id):
    if not check_cashier():
        return redirect("/login")
    try:
        discount_percent = request.form.get("discount_percent", 0)
        amounts = dao.calculate_bill(bill_id,discount_percent)
        detail = dao.get_bill_detail(bill_id)
        return render_template("cashier/bill_detail.html",detail=detail,amounts=amounts)
    except ValueError as ex:
        db.session.rollback()
        return render_template("cashier/bill_detail.html",detail=dao.get_bill_detail(bill_id),err_msg=str(ex))

# Xác nhận thanh toán
@app.route("/cashier/bills/<int:bill_id>/pay",methods=["POST"])
def cashier_confirm_payment(bill_id):
    if not check_cashier():
        return redirect("/login")
    try:
        discount_percent = request.form.get("discount_percent", 0)
        payment_method = request.form.get("payment_method")
        dao.confirm_payment(bill_id,current_user.id,payment_method,discount_percent)
        return redirect("/cashier")
    except ValueError as ex:
        db.session.rollback()
        return render_template("cashier/bill_detail.html",detail=dao.get_bill_detail(bill_id),err_msg=str(ex))
    except SQLAlchemyError:
        db.session.rollback()
        return render_template("cashier/bill_detail.html",detail=dao.get_bill_detail(bill_id),err_msg="Thanh toán thất bại. Vui lòng thử lại!")

if __name__=="__main__":
    app.run(debug=True, port=5001)