# Trạng thái của một đơn
PENDING = "PENDING"          # chờ giao, đang nằm trong hàng chờ (heap)
ASSIGNED = "ASSIGNED"        # đã lên xe, đang trong chuyến
DELIVERED = "DELIVERED"      # đã giao xong
FAILED = "FAILED"            # giao hỏng và đã hết lượt giao lại

# Tên mức ưu tiên: mảng tĩnh, chỉ số chính là mức ưu tiên (ô 0 bỏ trống)
PRIORITY_NAMES = [None, "Tiêu chuẩn", "Giao nhanh", "Hỏa tốc"]
MIN_PRIORITY = 1
MAX_PRIORITY = 3

# Định dạng của created_at: mỗi chữ d là một chữ số, các ký tự khác phải trùng khớp.
# Mọi đơn cùng một định dạng, đủ số 0 ở đầu, thì so sánh chuỗi cũng chính là so sánh thời gian.
TIME_FORMAT = "dddd-dd-dd dd:dd:dd"  # ví dụ "2026-10-03 08:05:00", đúng như trong sample_orders.json
TIME_LENGTH = 19                     # số ký tự của TIME_FORMAT, đổi định dạng thì đổi cả số này


class Order:
    """
    Một đơn hàng.

    - Chỉ chứa dữ liệu. Trạng thái (status, retry_count) do OrderBook đổi, không tự đổi ở đây.
    - Người gửi luôn là hub cố định nên không lưu thông tin người gửi.
    - a < b nghĩa là "a được giao trước b", nhờ vậy MinHeap đưa đơn cần giao nhất lên gốc.
    """

    def __init__(self, order_id, receiver_name, receiver_district, receiver_address,
                 package_type, weight_kg, shipping_fee_vnd, priority_level, created_at):
        self.order_id = order_id                     # ví dụ "HN_ORD_101"
        self.receiver_name = receiver_name
        self.receiver_district = receiver_district   # mã quận, ví dụ "CG"
        self.receiver_address = receiver_address
        self.package_type = package_type
        self.weight_kg = weight_kg
        self.shipping_fee_vnd = shipping_fee_vnd
        self.priority_level = priority_level         # 1 Tiêu chuẩn, 2 Giao nhanh, 3 Hỏa tốc
        self.created_at = created_at                 # dạng TIME_FORMAT

        self.status = PENDING
        self.retry_count = 0                         # số lần đã quay lại hàng chờ sau khi giao hỏng

    # ------------------- So sánh (cho MinHeap) -------------------

    def __lt__(self, other):
        """
        self < other nghĩa là self được giao trước other:
        1. Mức ưu tiên cao hơn đi trước
        2. Cùng mức: tạo sớm hơn đi trước (giống xếp hàng)
        3. Vẫn bằng: mã đơn nhỏ hơn đi trước, để thứ tự luôn cố định
        """
        if self.priority_level != other.priority_level:
            return self.priority_level > other.priority_level
        if self.created_at != other.created_at:
            return self.created_at < other.created_at
        return self.order_id < other.order_id

    # ------------------- Hiển thị -------------------

    def detail_string(self):
        """
        Toàn bộ thông tin của đơn, mỗi trường một dòng
        """
        return (f"Mã đơn      : {self.order_id}\n"
                f"Người nhận  : {self.receiver_name}\n"
                f"Quận nhận   : {self.receiver_district}\n"
                f"Địa chỉ     : {self.receiver_address}\n"
                f"Loại hàng   : {self.package_type}\n"
                f"Khối lượng  : {self.weight_kg:g} kg\n"
                f"Phí ship    : {self.shipping_fee_vnd:,}đ\n"
                f"Ưu tiên     : {self.priority_level} - {priority_name(self.priority_level)}\n"
                f"Tạo lúc     : {self.created_at}\n"
                f"Trạng thái  : {status_name(self.status)}\n"
                f"Đã giao lại : {self.retry_count} lần")

    def __str__(self):
        """
        Một dòng ngắn, ví dụ "HN_ORD_102 (HK, 3.2 kg, Hỏa tốc, Chờ giao)"
        """
        return (f"{self.order_id} ({self.receiver_district}, {self.weight_kg:g} kg, "
                f"{priority_name(self.priority_level)}, {status_name(self.status)})")


class Trip:
    """
    Một chuyến xe sau khi order chọn đơn xong: dữ liệu đã xử lý sẵn để nạp cho TSP và delivery.

    - orders, order_count        : các đơn trên xe (đã ASSIGNED), theo thứ tự ưu tiên
    - districts, district_count  : các quận phải tới, mỗi quận một lần
    - total_weight_kg, total_fee : tổng khối lượng và tổng phí ship của chuyến
    """

    def __init__(self, orders, order_count, districts, district_count, total_weight_kg, total_fee):
        self.orders = orders
        self.order_count = order_count
        self.districts = districts
        self.district_count = district_count
        self.total_weight_kg = total_weight_kg
        self.total_fee = total_fee

    # ------------------- TSP -------------------
    # TSP chỉ cần districts và district_count để xếp thứ tự đi qua các quận.

    # ------------------- delivery -------------------

    def orders_in(self, district):
        """
        Các đơn của chuyến phải giao ở quận district, theo thứ tự ưu tiên. O(số đơn)
        Dùng khi xe tới một quận trên lộ trình.
        Trả về (mảng đơn, số đơn).
        """
        #Đếm trước để cấp phát mảng vừa đủ
        count = 0
        for i in range(self.order_count):
            if self.orders[i].receiver_district == district:
                count += 1

        result = [None] * (count if count > 0 else 1)
        k = 0
        for i in range(self.order_count):
            if self.orders[i].receiver_district == district:
                result[k] = self.orders[i]
                k += 1
        return result, count

    # ------------------- Hiển thị -------------------

    def __str__(self):
        """
        Ví dụ:
        Chuyến: 6 đơn, 22.7 kg, 225,000đ
        Quận phải tới: HK, BD, DD, TX, CG
        """
        text = (f"Chuyến: {self.order_count} đơn, {self.total_weight_kg:g} kg, "
                f"{self.total_fee:,}đ\nQuận phải tới: ")
        for i in range(self.district_count):
            if i > 0:
                text += ", "
            text += self.districts[i]
        return text


# ------------------- Hàm hỗ trợ -------------------

def priority_name(level):
    """
    Tên của mức ưu tiên; mức không hợp lệ thì trả về "?"
    """
    #Edge case
    if not isinstance(level, int) or level < MIN_PRIORITY or level > MAX_PRIORITY:
        return "?"
    return PRIORITY_NAMES[level]


def status_name(status):
    """
    Tên tiếng Việt của trạng thái
    """
    if status == PENDING:
        return "Chờ giao"
    if status == ASSIGNED:
        return "Trên xe"
    if status == DELIVERED:
        return "Đã giao"
    if status == FAILED:
        return "Thất bại"
    return "?"


def is_valid_time(text):
    """
    Kiểm tra text có đúng định dạng TIME_FORMAT không. O(độ dài chuỗi)
    Ví dụ "2026-10-03 08:05:00" đúng; "2026-10-03 8:05:00" và "03/10/2026 08:05:00" sai.
    Chỉ kiểm tra hình dạng, không kiểm tra tháng 13 hay giờ 25.
    """
    #Edge case
    if not isinstance(text, str):
        return False

    #Phần chính: so từng ký tự với định dạng
    i = 0
    for ch in text:
        if i == TIME_LENGTH:                 # dài hơn định dạng
            return False
        if TIME_FORMAT[i] == "d":
            if ch < "0" or ch > "9":
                return False
        elif ch != TIME_FORMAT[i]:
            return False
        i += 1

    return i == TIME_LENGTH                  # ngắn hơn định dạng cũng sai


def table_string(orders, n):
    """
    Bảng n đơn đầu của mảng orders, mỗi đơn một dòng, có số thứ tự. Dùng cho màn hình tra cứu.
    """
    #Edge case
    if n == 0:
        return "(Không có đơn nào)\n"

    text = (f"{'STT':>3}  {'Mã đơn':<12}{'Quận':<6}{'Kg':>5}  {'Phí ship':>9}  "
            f"{'Ưu tiên':<12}{'Tạo lúc':<21}Trạng thái\n")
    for i in range(n):
        order = orders[i]
        text += (f"{i + 1:>3}  {order.order_id:<12}{order.receiver_district:<6}"
                 f"{order.weight_kg:>5g}  {order.shipping_fee_vnd:>8,}đ  "
                 f"{priority_name(order.priority_level):<12}{order.created_at:<21}"
                 f"{status_name(order.status)}\n")
    return text


# ============================== TEST ==============================

if __name__ == "__main__":
    a = Order("HN_ORD_101", "Nguyễn Văn An", "CG", "12 Trần Thái Tông", "Tài liệu", 0.5, 20000, 1, "2026-12-17 07:45:00")
    b = Order("HN_ORD_102", "Trần Thị Bình", "HK", "5 Hàng Bài", "Điện tử", 3.2, 45000, 3, "2026-12-17 08:05:00")
    c = Order("HN_ORD_106", "Vũ Thị Hà", "BD", "15 Kim Mã", "Sách", 4.0, 35000, 3, "2026-12-17 08:35:00")
    test = [a, b, c]
    print(table_string(test, 3))

    #Quy tắc ưu tiên
    print(f"{b.order_id} < {c.order_id}: {b < c}   (cùng Hỏa tốc, 102 tạo sớm hơn)")
    print(f"{c.order_id} < {a.order_id}: {c < a}   (Hỏa tốc đi trước Tiêu chuẩn dù tạo muộn hơn)")
    print(f"{a.order_id} < {b.order_id}: {a < b}")

    #Định dạng thời điểm tạo
    print(f"\nis_valid_time('2026-12-17 08:05:00') = {is_valid_time('2026-12-17 08:05:00')}")
    print(f"is_valid_time('2026-12-17 8:05:00')  = {is_valid_time('2026-12-17 8:05:00')}")
