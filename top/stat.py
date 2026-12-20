from order.order import priority_name


# ------------------- Hàm tính -------------------

def ratio(part, whole):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
    """
    part / whole; whole bằng 0 thì trả về 0 để không chia cho 0
    """
    if whole == 0:
        return 0
    return part / whole


class DayStat:
    """
    Thống kê một ngày làm việc của shipper.

    Trong ngày, top chỉ gọi các hàm add_... để cộng dồn.
    Hết chuyến, trip_summary() tóm tắt chuyến đó; cuối ngày, report() tính các chỉ số.
    Mọi chỉ số chỉ dùng cộng, trừ, nhân, chia.
    """

    def __init__(self, capacity_kg):
        self.capacity_kg = capacity_kg

        #Đơn hàng
        self.received = 0                    # đơn nhận được
        self.rejected = 0                    # đơn bị từ chối lúc nhận (dữ liệu sai)
        self.delivered = 0                   # đơn đã giao
        self.failed_attempts = 0             # số lượt giao hỏng
        self.revenue = 0                     # tổng phí ship của các đơn đã giao

        #Theo mức ưu tiên: mảng tĩnh, chỉ số là mức ưu tiên (ô 0 bỏ trống)
        self.level_received = [0, 0, 0, 0]
        self.level_delivered = [0, 0, 0, 0]

        #Cả ngày
        self.trips = 0
        self.loaded_orders = 0               # lượt đơn lên xe (đơn giao lại được tính thêm lượt)
        self.loaded_kg = 0
        self.km = 0
        self.reroutes = 0                    # số lần xếp lại lộ trình giữa chuyến

        #Chuyến đang chạy
        self.trip_orders = 0
        self.trip_delivered = 0
        self.trip_failed = 0
        self.trip_km = 0

    # ------------------- top gọi trong ngày -------------------

    def add_received(self, level):
        self.received += 1
        self.level_received[level] += 1

    def add_rejected(self):
        self.rejected += 1

    def add_trip(self, order_count, weight_kg):
        """
        Một chuyến mới vừa xếp xong
        """
        self.trips += 1
        self.loaded_orders += order_count
        self.loaded_kg += weight_kg

        self.trip_orders = order_count
        self.trip_delivered = 0
        self.trip_failed = 0
        self.trip_km = 0

    def add_km(self, km):
        self.km += km
        self.trip_km += km

    def add_delivered(self, level, fee):
        self.delivered += 1
        self.level_delivered[level] += 1
        self.revenue += fee
        self.trip_delivered += 1

    def add_failed_attempt(self):
        self.failed_attempts += 1
        self.trip_failed += 1

    def add_reroute(self):
        self.reroutes += 1

    # ------------------- Hết chuyến -------------------

    def trip_summary(self):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
        """
        Ví dụ "Chuyến 1 xong: giao 6/7 đơn, hỏng 1, chạy 27.3 km"
        """
        return (f"Chuyến {self.trips} xong: giao {self.trip_delivered}/{self.trip_orders} đơn, "
                f"hỏng {self.trip_failed}, chạy {self.trip_km:.1f} km")

    # ------------------- Cuối ngày -------------------

    def report(self, failed, pending, on_truck):
        """
        Bảng chỉ số cuối ngày.
        failed, pending, on_truck: số đơn thất bại hẳn, còn chờ, còn trên xe (top lấy từ order).
        """
        attempts = self.delivered + self.failed_attempts         # tổng số lượt giao

        text = "===== THỐNG KÊ CUỐI NGÀY =====\n"

        #Đơn hàng
        text += "Đơn hàng\n"
        text += f"  Nhận vào              : {self.received} (từ chối {self.rejected})\n"
        text += (f"  Đã giao               : {self.delivered} "
                 f"({ratio(self.delivered, self.received) * 100:.1f}% số đơn nhận)\n")
        text += f"  Thất bại              : {failed}\n"
        text += f"  Còn chờ / trên xe     : {pending} / {on_truck}\n"
        text += (f"  Lượt giao             : {attempts}, hỏng {self.failed_attempts} "
                 f"(thành công {ratio(self.delivered, attempts) * 100:.1f}%)\n")

        #Theo mức ưu tiên, từ cao xuống thấp
        text += "Theo mức ưu tiên (đã giao / nhận)\n"
        for level in range(3, 0, -1):
            done = self.level_delivered[level]
            total = self.level_received[level]
            text += f"  {priority_name(level):<22}: {done} / {total} ({ratio(done, total) * 100:.1f}%)\n"

        #Chuyến xe
        text += "Chuyến xe\n"
        text += f"  Số chuyến             : {self.trips}\n"
        text += f"  Đơn mỗi chuyến        : {ratio(self.loaded_orders, self.trips):.1f}\n"
        text += (f"  Kg mỗi chuyến         : {ratio(self.loaded_kg, self.trips):.1f} kg "
                 f"({ratio(self.loaded_kg, self.trips * self.capacity_kg) * 100:.1f}% "
                 f"sức chở {self.capacity_kg:g} kg)\n")
        text += f"  Đổi lộ trình          : {self.reroutes} lần\n"

        #Quãng đường
        text += "Quãng đường\n"
        text += f"  Tổng                  : {self.km:.1f} km\n"
        text += f"  Mỗi chuyến            : {ratio(self.km, self.trips):.1f} km\n"
        text += f"  Mỗi đơn đã giao       : {ratio(self.km, self.delivered):.1f} km\n"

        #Tiền
        text += "Tiền (phí ship đơn đã giao)\n"
        text += f"  Doanh thu             : {self.revenue:,}đ\n"
        text += f"  Mỗi đơn đã giao       : {ratio(self.revenue, self.delivered):,.0f}đ\n"
        text += f"  Mỗi km                : {ratio(self.revenue, self.km):,.0f}đ"
        return text
