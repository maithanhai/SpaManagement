from datetime import datetime

import cloudinary.uploader
from flask_admin import Admin, AdminIndexView, expose, BaseView
from flask_admin._types import T_ORM_MODEL
from flask_admin.contrib.sqla import ModelView
from flask_admin.theme import Bootstrap4Theme
from flask_login import current_user, logout_user
from wtforms import Form, FloatField
from wtforms.fields.simple import FileField

from SpaApp import app, db, dao
from flask import redirect, request

from SpaApp.models import UserRole, Category, Service, SystemConfig

class AuthenticatedModelView(ModelView):
    can_edit = True

    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == UserRole.MANAGER


class MyCategoryView(AuthenticatedModelView):
    column_list = ['id', 'name']
    column_searchable_list = ['name']
    column_filters = ['name']


class MyServiceView(AuthenticatedModelView):
    column_list = ['id', 'name', 'price']
    column_searchable_list = ['name', 'price']
    column_filters = ['name']

    form_excluded_columns = ['image']
    form_overrides = {
        'price': FloatField
    }
    form_extra_fields = {
        'image_upload':FileField(
            'Ảnh dịch vụ',
            render_kw={'accept': 'image/*'},
        )
    }
    def _on_model_change(self, form: Form, model: T_ORM_MODEL, is_created: bool) -> None:
        image=form.image_upload.data
        if image and image.filename:
            result = cloudinary.uploader.upload(
                image,
                folder='spa/services',
                resource_type='image'
            )
            model.image = result['secure_url']

class MyAdminIndexView(AdminIndexView):
    @expose("/", methods=["GET", "POST"])
    def index(self) -> str:
        now = datetime.now()
        month = request.form.get("month", default=now.month, type=int)
        year = request.form.get("year", default=now.year, type=int)
        stats_revenue = dao.stats_revenue_by_category(month, year)
        stats_frequency = dao.stats_frequency_by_category(month, year)
        stats_channel = dao.stats_appointment_by_channel(month, year)
        stats_technician = dao.stats_frequency_by_technician(month, year)

        total_revenue = sum(data.revenue for data in stats_revenue)
        return self.render(
            "admin/index.html",
            stats_revenue=stats_revenue,
            stats_frequency=stats_frequency,
            total_revenue=total_revenue,
            stats_channel=stats_channel,
            stats_technician=stats_technician,
            month=month,year=year,current_year=now.year)

    def is_accessible(self) -> bool:
        return current_user.is_authenticated and current_user.role == UserRole.MANAGER

class MySystemConfigView(AuthenticatedModelView):
    can_delete = False
    can_edit = False
    column_list = ['id', 'vat_percent', 'max_discount_percent', 'max_appointment_per_tech_per_day', 'updated_at',
                   'updated_by']
    column_labels = {
        'vat_percent': 'Thuế VAT (%)',
        'max_discount_percent': 'Giảm giá tối đa (%)',
        'max_appointment_per_tech_per_day': 'Số khách tối đa mỗi ngày (%)',
        'updated_at': 'Thời gian cập nhật',
        'updated_by': 'Người cập nhật'
    }
    form_columns = ['vat_percent','max_discount_percent','max_appointment_per_tech_per_day']

    def _on_model_change(self, form, model, is_created) -> None:
        model.updated_by = current_user.id

class MyLogoutView(BaseView):
    @expose("/")
    def index(self):
        logout_user()
        return redirect('/login')

admin = Admin(app, name="Spa Management", theme=Bootstrap4Theme(), index_view=MyAdminIndexView())
admin.add_view(MyCategoryView(Category, db.session))
admin.add_view(MyServiceView(Service, db.session))
admin.add_view(MySystemConfigView(SystemConfig, db.session))
admin.add_view(MyLogoutView(name="Logout", url="/admin/logout"))

from SpaApp import index, admin
