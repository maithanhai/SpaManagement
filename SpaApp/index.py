import re

from flask import render_template, request, redirect, abort
from flask_login import current_user, login_user, logout_user
from sqlalchemy.exc import SQLAlchemyError, IntegrityError

from SpaApp import app, login, db, admin, dao
from SpaApp.models import User, Customer, UserRole
from SpaApp.customer_routes import customer_bp
from SpaApp.technician_routes import technician_bp

app.register_blueprint(customer_bp)
app.register_blueprint(technician_bp)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_REGEX = re.compile(r"^0\d{9,10}$")
USERNAME_REGEX = re.compile(r"^[a-zA-Z0-9_.-]{3,30}$")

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
    if page is None or page < 1:
        page = 1
    pagination = dao.load_services(q=q, cate_id=cate_id, page=page)
    return render_template("customer/index.html",
                           services=pagination.items,
                           pagination=pagination,
                           cates=dao.load_categories(),
                           q=q,
                           cate_id=cate_id)

@app.route("/services/<int:service_id>")
def service_detail(service_id):
    service = dao.get_service_by_id(service_id)
    if not service:
        abort(404)
    return render_template("customer/service_detail.html",
                           service=service,
                           cates=dao.load_categories())

@app.route("/login", methods=['GET', 'POST'])
def login_my_user():
    if current_user.is_authenticated:
        return redirect('/')
    err_msg = None
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        if not username or not password:
            err_msg = 'Vui lòng nhập đầy đủ tài khoản và mật khẩu!'
        else:
            user = dao.auth_user(username, password)
            if not user:
                err_msg = 'Tài khoản hoặc mật khẩu không chính xác!'
            elif not user.is_active:
                err_msg = 'Tài khoản đã bị khóa, vui lòng liên hệ quản trị viên!'
            elif login_user(user):
                return redirect('/')
            else:
                err_msg = 'Không thể đăng nhập vào tài khoản này!'
    return render_template('auth/login.html', err_msg=err_msg)

@app.route("/register", methods=['GET', 'POST'])
def register_my_user():
    if current_user.is_authenticated:
        return redirect('/')
    err_msg = None
    suc_msg = None
    form_data = {
        'fullname': '',
        'phone': '',
        'email': '',
        'username': ''
    }
    if request.method == 'POST':
        fullname = request.form.get('fullname', '').strip()
        phone = request.form.get('phone', '').strip()
        email = request.form.get('email', '').strip()
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        form_data = {
            'fullname': fullname,
            'phone': phone,
            'email': email,
            'username': username
        }

        if not all([fullname, phone, email, username, password, confirm_password]):
            err_msg = "Vui lòng nhập đầy đủ tất cả thông tin bắt buộc!"
        elif len(fullname) > 45:
            err_msg = "Họ và tên không được vượt quá 45 ký tự!"
        elif len(phone) > 30 or not PHONE_REGEX.match(phone):
            err_msg = "Số điện thoại không hợp lệ (gồm 10-11 chữ số, bắt đầu bằng 0)!"
        elif len(email) > 100 or not EMAIL_REGEX.match(email):
            err_msg = "Địa chỉ email không hợp lệ!"
        elif not USERNAME_REGEX.match(username):
            err_msg = "Tên đăng nhập phải từ 3-30 ký tự, chỉ gồm chữ, số và dấu '_', '.', '-'!"
        elif len(password) < 6:
            err_msg = "Mật khẩu phải có ít nhất 6 ký tự!"
        elif password != confirm_password:
            err_msg = "Mật khẩu xác nhận không khớp!"
        elif dao.get_user_by_username(username):
            err_msg = "Tên đăng nhập đã tồn tại!"
        elif dao.get_customer_by_phone(phone):
            err_msg = "Số điện thoại đã được đăng ký!"
        else:
            try:
                dao.register_customer(
                    fullname=fullname,
                    phone=phone,
                    email=email,
                    username=username,
                    password=password
                )
                suc_msg = "Đăng ký thành công, bạn có thể quay lại trang Đăng nhập."
                form_data = {
                    'fullname': '',
                    'phone': '',
                    'email': '',
                    'username': ''
                }
            except IntegrityError:
                err_msg = "Thông tin đăng ký đã tồn tại hoặc không hợp lệ!"
            except SQLAlchemyError:
                err_msg = "Đăng ký thất bại, vui lòng thử lại sau!"

    return render_template('auth/register.html',
                           err_msg=err_msg,
                           suc_msg=suc_msg,
                           cates=dao.load_categories(),
                           **form_data)
@login.user_loader
def load_user(user_id):
    user = dao.get_user_by_id(user_id)
    if not user or not user.is_active:
        return None
    return user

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

if __name__=="__main__":
    app.run(debug=True, port=5001)