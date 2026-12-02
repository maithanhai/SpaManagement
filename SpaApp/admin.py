from flask_admin import Admin, AdminIndexView, expose, BaseView
from flask_admin._types import T_ORM_MODEL
from flask_admin.contrib.sqla import ModelView
from flask_admin.theme import Bootstrap4Theme
from flask_login import current_user, logout_user
from wtforms import Form

from SpaApp import app, db, dao
from flask import redirect

from SpaApp.models import UserRole, Category, Service, SystemConfig


class AuthenticatedModelView(ModelView):
    can_edit = True
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == UserRole.MANAGER

class MyCategoryView(AuthenticatedModelView):
    column_list = ['id','name']
    column_searchable_list = ['name']
    column_filters = ['name']

class MyServiceView(AuthenticatedModelView):
    column_list = ['id','name','price']
    column_searchable_list = ['name','price']
    column_filters = ['name']

class MyAdminIndexView(AdminIndexView):
    @expose("/")
    def index(self) -> str:
        return self.render('admin/index.html')

class MySystemConfigView(AuthenticatedModelView):
    can_delete = False
    can_edit = False
    column_list = ['id','vat_percent','max_discount_percent','max_appointment_per_tech_per_day','updated_at','updated_by']
    column_labels={
        'vat_percent':'Thuế VAT (%)',
        'max_discount_percent':'Giảm giá tối đa (%)',
        'max_appointment_per_tech_per_day':'Số khách tối đa mỗi ngày (%)',
        'updated_at':'Thời gian cập nhật',
        'updated_by':'Người cập nhật'
    }
    form_columns = [
        'vat_percent',
        'max_discount_percent',
        'max_appointment_per_tech_per_day',
    ]

    def _on_model_change(self, form: Form, model: T_ORM_MODEL, is_created: bool) -> None:
        model.updated_by = current_user.id

class MyLogoutView(BaseView):
    @expose("/")
    def index(self):
        logout_user()
        return redirect('/login')

admin = Admin(app,name = "Spa Management",theme=Bootstrap4Theme(),index_view=MyAdminIndexView())
admin.add_view(MyCategoryView(Category,db.session))
admin.add_view(MyServiceView(Service,db.session))
admin.add_view(MySystemConfigView(SystemConfig,db.session))
admin.add_view(MyLogoutView(name="Logout", url="/admin/logout"))

