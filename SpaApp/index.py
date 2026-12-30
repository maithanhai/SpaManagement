from flask import render_template, request, redirect
from flask_login import current_user, login_user, logout_user
from sqlalchemy.exc import SQLAlchemyError
from datetime import datetime as dt

from SpaApp import app, login, db,admin, dao
from SpaApp.models import User, Customer, UserRole, AppointmentStatus
from SpaApp.utils import check_receptionist, check_cashier, check_customer, check_technician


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
    if not check_customer():
        return redirect('/login')
    cus = dao.get_customer_by_user_id(current_user.id)
    if not cus:
        return render_template("customer/appointments.html", appointments=[],
                               cates=dao.load_categories(),
                               err_msg="Không tìm thấy hồ sơ khách hàng.")
    ds = dao.get_customer_appointments(cus.id)
    return render_template("customer/appointments.html", appointments=ds,
                           cates=dao.load_categories())


@app.route("/customer/appointments/<int:appointment_id>")
def customer_appointment_detail(appointment_id):
    if not check_customer():
        return redirect('/login')
    cus = dao.get_customer_by_user_id(current_user.id)
    detail = dao.get_customer_appointment_detail(cus.id, appointment_id) if cus else None
    if not detail:
        return redirect('/customer/appointments')
    return render_template("customer/appointment_detail.html", detail=detail,
                           cates=dao.load_categories())


# UC05a: Dat lich truc tuyen
@app.route("/customer/appointments/book", methods=['GET', 'POST'])
def book_appointment():
    if not check_customer():
        return redirect('/login')
    cus = dao.get_customer_by_user_id(current_user.id)
    cates = dao.load_categories().all()
    time_slots = dao.get_time_slots()
    min_date = dt.now().date().strftime("%Y-%m-%d")

    cate_id = (request.form.get("cate_id") or request.args.get("cate_id") or "").strip()
    service_id = (request.form.get("service_id") or request.args.get("service_id") or "").strip()
    date_str = request.form.get("date", "").strip()
    time_str = request.form.get("time", "").strip()

    if service_id and not cate_id:
        sv = dao.get_service_by_id(service_id)
        if sv:
            cate_id = str(sv.category_id)

    services = dao.get_all_services(cate_id=cate_id if cate_id.isdigit() else None)
    err_msg = None
    suc_msg = None

    if not cus:
        err_msg = "Không tìm thấy hồ sơ khách hàng."
    elif request.method == 'POST':
        service = dao.get_service_by_id(service_id)
        try:
            start_time = dt.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
        except ValueError:
            start_time = None

        if not service:
            err_msg = "Vui lòng chọn dịch vụ!"
        elif not start_time:
            err_msg = "Vui lòng chọn đầy đủ ngày và khung giờ!"
        else:
            try:
                dao.create_booking(cus.id, service, start_time)
                suc_msg = "Đặt lịch thành công! Lịch hẹn đang chờ lễ tân xác nhận."
                date_str = ""
                time_str = ""
            except ValueError as ex:
                err_msg = str(ex)
            except SQLAlchemyError:
                db.session.rollback()
                err_msg = "Đặt lịch thất bại, vui lòng thử lại!"

    return render_template("customer/book_appointment.html",
                           cates=cates, services=services, time_slots=time_slots,
                           cate_id=cate_id, service_id=service_id,
                           date_str=date_str, time_str=time_str, min_date=min_date,
                           err_msg=err_msg, suc_msg=suc_msg)


# Hoa don cua khach hang
@app.route("/customer/bills")
def customer_bills():
    if not check_customer():
        return redirect('/login')
    cus = dao.get_customer_by_user_id(current_user.id)
    if not cus:
        return render_template("customer/bills.html", bills=[],
                               cates=dao.load_categories(),
                               err_msg="Không tìm thấy hồ sơ khách hàng.")
    bills = dao.get_customer_bills(cus.id)
    return render_template("customer/bills.html", bills=bills,
                           cates=dao.load_categories())


@app.route("/customer/bills/<int:bill_id>")
def customer_bill_detail(bill_id):
    if not check_customer():
        return redirect('/login')
    cus = dao.get_customer_by_user_id(current_user.id)
    detail = dao.get_customer_bill_detail(cus.id, bill_id) if cus else None
    if not detail:
        return redirect('/customer/bills')
    return render_template("customer/bill_detail.html", detail=detail,
                           cates=dao.load_categories())


# UC08: Thong bao khach hang
@app.route("/customer/notifications")
def customer_notifications():
    if not check_customer():
        return redirect('/login')
    ds = dao.get_notifications(current_user.id)
    chua_doc = sum(1 for n in ds if not n.is_read)
    return render_template("customer/notifications.html", notifications=ds,
                           unread_count=chua_doc, cates=dao.load_categories())


@app.route("/customer/notifications/<int:notification_id>/read", methods=['POST'])
def read_notification(notification_id):
    if not check_customer():
        return redirect('/login')
    err_msg = None
    suc_msg = None
    try:
        dao.mark_notification_read(current_user.id, notification_id)
        suc_msg = "Đã đánh dấu đã đọc."
    except ValueError as ex:
        err_msg = str(ex)
    except SQLAlchemyError:
        db.session.rollback()
        err_msg = "Không thể cập nhật thông báo!"
    ds = dao.get_notifications(current_user.id)
    chua_doc = sum(1 for n in ds if not n.is_read)
    return render_template("customer/notifications.html", notifications=ds,
                           unread_count=chua_doc, err_msg=err_msg, suc_msg=suc_msg,
                           cates=dao.load_categories())


@app.route("/customer/notifications/read-all", methods=['POST'])
def read_all_notifications():
    if not check_customer():
        return redirect('/login')
    err_msg = None
    suc_msg = None
    try:
        dao.mark_all_notifications_read(current_user.id)
        suc_msg = "Đã đánh dấu tất cả thông báo là đã đọc."
    except SQLAlchemyError:
        db.session.rollback()
        err_msg = "Không thể cập nhật thông báo!"
    ds = dao.get_notifications(current_user.id)
    chua_doc = sum(1 for n in ds if not n.is_read)
    return render_template("customer/notifications.html", notifications=ds,
                           unread_count=chua_doc, err_msg=err_msg, suc_msg=suc_msg,
                           cates=dao.load_categories())


# UC09: Ky thuat vien xem lich phan cong
@app.route("/technician")
def technician_dashboard():
    if not check_technician():
        return redirect('/login')
    raw_date = request.args.get("date", "").strip()
    err_msg = None
    try:
        selected_date = dt.strptime(raw_date, "%Y-%m-%d").date() if raw_date else dt.now().date()
    except ValueError:
        selected_date = dt.now().date()
        err_msg = "Ngày không hợp lệ, đang hiển thị lịch hôm nay."
    ds = dao.get_technician_appointments(current_user.id, selected_date)
    return render_template("technician/index.html", appointments=ds,
                           selected_date=selected_date,
                           selected_date_str=selected_date.strftime("%Y-%m-%d"),
                           err_msg=err_msg)


@app.route("/technician/reception")
def technician_reception():
    if not check_technician():
        return redirect('/login')
    ds = dao.get_technician_appointments_by_status(current_user.id, AppointmentStatus.CONFIRMED)
    return render_template("technician/reception.html", appointments=ds)


@app.route("/technician/service-records")
def technician_service_records():
    if not check_technician():
        return redirect('/login')
    pending = dao.get_technician_appointments_by_status(current_user.id, AppointmentStatus.IN_PROGRESS)
    records = dao.get_technician_service_records(current_user.id)
    return render_template("technician/service_records.html",
                           pending_appointments=pending, records=records)


@app.route("/technician/appointments/<int:appointment_id>")
def technician_appointment_detail(appointment_id):
    if not check_technician():
        return redirect('/login')
    detail = dao.get_technician_appointment_detail(current_user.id, appointment_id)
    if not detail:
        return redirect('/technician')
    return render_template("technician/appointment_detail.html", detail=detail)


# UC10: Ghi nhan tiep nhan khach
@app.route("/technician/appointments/<int:appointment_id>/reception", methods=['POST'])
def update_reception(appointment_id):
    if not check_technician():
        return redirect('/login')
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
            err_msg = "Không thể cập nhật lịch hẹn!"

    detail = dao.get_technician_appointment_detail(current_user.id, appointment_id)
    if not detail:
        return redirect('/technician')
    return render_template("technician/appointment_detail.html", detail=detail,
                           err_msg=err_msg, suc_msg=suc_msg)


# UC11: Lap phieu dich vu
@app.route("/technician/appointments/<int:appointment_id>/service-record", methods=['POST'])
def submit_service_record(appointment_id):
    if not check_technician():
        return redirect('/login')
    note = request.form.get("technician_note", "").strip()
    feedback = request.form.get("customer_feedback", "").strip()
    err_msg = None
    suc_msg = None

    try:
        dao.create_service_record(current_user.id, appointment_id, note, feedback)
        suc_msg = "Lưu phiếu dịch vụ thành công."
        note = ""
        feedback = ""
    except ValueError as ex:
        err_msg = str(ex)
    except SQLAlchemyError:
        db.session.rollback()
        err_msg = "Không thể lưu phiếu dịch vụ!"

    detail = dao.get_technician_appointment_detail(current_user.id, appointment_id)
    if not detail:
        return redirect('/technician')
    return render_template("technician/appointment_detail.html", detail=detail,
                           note=note, feedback=feedback,
                           err_msg=err_msg, suc_msg=suc_msg)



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