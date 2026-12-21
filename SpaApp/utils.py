from SpaApp.models import AppointmentStatus, BookingChannel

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
