import json
import os

from shared.CTDL.hashtable import HashTable
from order.order import Order, PENDING, ASSIGNED, FAILED, table_string
from order.order_book import OrderBook
from delivery.route_planner import RoutePlanner
from top.stat import DayStat

# Tên các file trong thư mục data
DISTRICTS_FILE = "hanoi_districts.json"
GRAPH_FILE = "hanoi_graph.json"
ORDERS_FILE = "sample_orders.json"

# Ràng buộc mặc định khi bấm Enter
DEFAULT_HUB = "CG"
DEFAULT_CAPACITY_KG = 25
DEFAULT_MAX_RETRIES = 1


class Top:
    """
    Nối các bước trong một ngày:
    nhận hàng -> xếp chuyến (order) -> tìm lộ trình (delivery) -> hỏi shipper từng đơn
    -> cập nhật trạng thái (order) -> thống kê (stat).

    - _book     : OrderBook, giữ đơn và trạng thái đơn
    - _planner  : RoutePlanner, giữ bản đồ và tính lộ trình
    - _stat     : DayStat, cộng dồn số liệu trong ngày
    - _trip     : chuyến đang chạy (Trip), None nếu chưa có
    - _left, _left_count : các quận của chuyến chưa giao (mảng tĩnh)
    - _position : quận shipper đang đứng
    - _names    : HashTable mã quận -> tên quận, để in cho dễ đọc

    Mỗi mục của menu là một hàm: receive_goods, find_route, change_route, end_of_day.
    """

    def __init__(self):
        self._book = None
        self._planner = None
        self._stat = None
        self._names = None
        self._codes = None
        self._district_count = 0
        self._roads = None
        self._road_count = 0
        self._hub = None
        self._capacity_kg = 0
        self._position = None

        self._trip = None
        self._left = None
        self._left_count = 0
        self._routed = False             # chuyến đang chạy đã được xếp lộ trình lần nào chưa

    # ------------------- 1. Nhận hàng -------------------

    def receive_goods(self):
        """
        Đọc bản đồ, nhập ràng buộc (hub, sức chở, số lần giao lại), nạp đơn vào order.
        """
        #Edge case: nhận lại từ đầu thì mất số liệu hôm nay
        if self._book is not None:
            if not ask_yes("Hôm nay đã nhận hàng. Nhận lại từ đầu, xóa hết số liệu? (y/n): "):
                return

        #Đọc bản đồ
        data_dir = find_data_dir()
        if data_dir is None:
            data_dir = input("Không tìm thấy thư mục data, nhập đường dẫn: ").strip()
        try:
            self._read_map(data_dir)
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            print(f"Lỗi dữ liệu bản đồ: {e}")
            return

        #Nhập ràng buộc
        hub = DEFAULT_HUB if self._names.contains(DEFAULT_HUB) else self._codes[0]
        hub = self._ask_district(f"Hub (Enter = {hub}): ", hub)
        capacity = ask_number(f"Sức chở của xe, kg (Enter = {DEFAULT_CAPACITY_KG}): ",
                              DEFAULT_CAPACITY_KG, False, 0.1, 1000)
        max_retries = ask_number(f"Số lần giao lại tối đa (Enter = {DEFAULT_MAX_RETRIES}): ",
                                 DEFAULT_MAX_RETRIES, True, 0, 10)

        #Dựng order và delivery cho một ngày mới
        try:
            self._planner = RoutePlanner(self._codes, self._district_count,
                                         self._roads, self._road_count, hub)
        except ValueError as e:
            print(f"Lỗi dữ liệu bản đồ: {e}")
            self._planner = None
            self._book = None
            return
        self._book = OrderBook(self._codes, self._district_count, capacity, max_retries)
        self._stat = DayStat(capacity)
        self._hub = hub
        self._capacity_kg = capacity
        self._position = hub
        self._trip = None
        self._left_count = 0
        self._routed = False
        print(f"Bản đồ {self._district_count} quận, {self._road_count} đường. "
              f"Hub {hub}, xe chở {capacity:g} kg, giao lại tối đa {max_retries} lần")

        #Nạp đơn; không đọc được file đơn thì coi như chưa nhận hàng
        try:
            self._load_orders(data_dir)
        except ValueError as e:
            print(e)
            self._planner = None
            self._book = None
            return

        #Danh sách đơn, đã xếp theo thứ tự ưu tiên
        orders, n = self._book.list_orders()
        print(table_string(orders, n), end="")

    # ------------------- 2. Tìm lộ trình, rồi đi giao -------------------

    def find_route(self):
        """
        Chưa có chuyến thì xếp chuyến mới (knapsack trong order).
        Hỏi điểm xuất phát, tìm lộ trình cho các quận chưa giao (delivery), rồi hỏi shipper đi giao.
        """
        #Edge case
        if self._book is None:
            print("Chưa nhận hàng, hãy chọn 1 trước")
            return
        if self._trip is None:
            if self._book.pending_count() == 0:
                print("Hết đơn chờ giao. Chọn 4 để xem thống kê cuối ngày")
                return
            self._start_trip()

        #Điểm xuất phát: mặc định là chỗ đang đứng
        start = self._ask_district(f"Xuất phát từ (Enter = {self._position}): ", self._position)
        if start != self._position:
            print(f"Xuất phát từ {start} thay vì {self._position} "
                  f"(quãng đường ngoài lộ trình không tính)")
            self._position = start

        #Tìm lộ trình cho các quận chưa giao
        try:
            route = self._planner.plan_route(self._left, self._left_count, self._position)
        except ValueError as e:
            print(e)
            print("Hãy mở lại đường ở mục 3 rồi tìm lại")
            return
        if self._routed:
            self._stat.add_reroute()
        self._routed = True

        print(route)
        if route.unreachable_count > 0:
            print("Đơn ở quận không tới được sẽ báo giao hỏng khi hết chuyến, "
                  "trừ khi mở lại đường (mục 3) rồi tìm lại")

        #Hỏi shipper
        if not ask_yes("Bắt đầu đi giao? (y/n): "):
            return
        if self._walk(route):
            self._finish_trip()
        else:
            print(f"Đã dừng ở {self._position}. Đổi lộ trình ở mục 3, rồi chọn 2 để đi tiếp")

    def _start_trip(self):
        """
        Xếp chuyến mới: order chọn đơn bằng knapsack, các quận của chuyến là các quận chưa giao
        """
        self._trip = self._book.prepare_trip()
        self._routed = False

        count = self._trip.district_count
        self._left = [None] * (count if count > 0 else 1)
        for i in range(count):
            self._left[i] = self._trip.districts[i]
        self._left_count = count

        self._stat.add_trip(self._trip.order_count, self._trip.total_weight_kg)
        print(f"\n----- Chuyến {self._stat.trips} (knapsack chọn) -----")
        print(table_string(self._trip.orders, self._trip.order_count), end="")
        print(self._trip)
        print(f"Xe chở {self._trip.total_weight_kg:g}/{self._capacity_kg:g} kg, "
              f"còn {self._book.pending_count()} đơn chờ chuyến sau")

    def _walk(self, route):
        """
        Đi theo lộ trình: trước mỗi chặng hỏi đi hay dừng; tới quận thì hỏi từng đơn.
        Trả về True nếu đã về tới hub (hết chuyến), False nếu shipper dừng giữa chừng.
        """
        for i in range(route.stop_count):
            if not self._drive(route.legs[i]):
                return False
            self._deliver_at(route.stops[i])
        return self._drive(route.back)

    def _drive(self, leg):
        """
        Đi một chặng; chặng đứng yên (giao ngay tại chỗ) thì không hỏi. Gõ d để dừng.
        """
        if leg.path_count > 1:
            answer = input(f"\nĐi {leg} [Enter = đi, d = dừng]: ").strip().lower()
            if answer == "d":
                return False
            self._stat.add_km(leg.km)
            self._position = leg.to_code
        return True

    def _deliver_at(self, district):
        """
        Tới quận district: hỏi shipper từng đơn, báo kết quả cho order
        """
        orders, k = self._trip.orders_in(district)
        print(f"Tới {district} - {self._names.get(district)}: {k} đơn")
        for i in range(k):
            order = orders[i]
            if order.status != ASSIGNED:
                continue
            if ask_yes(f"  Giao {order.order_id} cho {order.receiver_name} thành công? (y/n): "):
                self._book.mark_delivered(order.order_id)
                self._stat.add_delivered(order.priority_level, order.shipping_fee_vnd)
                print("    -> Đã giao")
            else:
                self._fail(order)
        self._remove_left(district)

    def _fail(self, order):
        """
        Báo giao hỏng cho order: còn lượt thì đơn quay lại hàng chờ, hết lượt thì thất bại
        """
        if self._book.mark_failed(order.order_id) == PENDING:
            print("    -> Giao hỏng, quay lại hàng chờ để giao ở chuyến sau")
        else:
            print("    -> Giao hỏng, hết lượt giao lại: thất bại")
        self._stat.add_failed_attempt()

    def _finish_trip(self):
        """
        Đã về hub: đơn ở quận không tới được báo giao hỏng, in tóm tắt chuyến
        """
        for i in range(self._left_count):
            orders, k = self._trip.orders_in(self._left[i])
            for j in range(k):
                if orders[j].status == ASSIGNED:
                    print(f"  {orders[j].order_id}: không tới được quận {self._left[i]}")
                    self._fail(orders[j])

        print(self._stat.trip_summary())
        self._trip = None
        self._left_count = 0
        self._routed = False

    def _remove_left(self, district):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
        """
        Bỏ district khỏi các quận chưa giao: đưa phần tử cuối vào chỗ trống
        """
        for i in range(self._left_count):
            if self._left[i] == district:
                self._left_count -= 1
                self._left[i] = self._left[self._left_count]
                self._left[self._left_count] = None
                return

    # ------------------- 3. Thay đổi lộ trình -------------------

    def change_route(self):
        """
        Xóa (chặn) / khôi phục đường, đổi điểm xuất phát. Chọn 2 sau đó để tìm lại lộ trình.
        """
        #Edge case
        if self._planner is None:
            print("Chưa có bản đồ, hãy chọn 1 trước")
            return

        while True:
            print("\n----- THAY ĐỔI LỘ TRÌNH -----")
            print("1. Xóa cạnh (chặn đường giữa 2 quận)")
            print("2. Khôi phục một cạnh")
            print("3. Khôi phục tất cả")
            print("4. Đổi điểm xuất phát (shipper nghỉ giữa giờ)")
            print("5. Xem bản đồ")
            print("0. Quay lại")

            try:
                choice = int(input("Chọn: "))
            except ValueError:
                print("Lựa chọn không hợp lệ!")
                continue

            if choice == 1 or choice == 2:
                a = self._ask_district("Quận thứ nhất: ", None)
                b = self._ask_district("Quận thứ hai: ", None)
                if a is None or b is None:
                    continue
                if choice == 1:
                    found = self._planner.block_road(a, b)
                else:
                    found = self._planner.unblock_road(a, b)
                if not found:
                    print(f"{a} và {b} không có đường nối trực tiếp")
                elif choice == 1:
                    print(f"Đã xóa cạnh {a} - {b}")
                else:
                    print(f"Đã khôi phục cạnh {a} - {b}")
            elif choice == 3:
                self._planner.clear_blocks()
                print("Đã khôi phục mọi cạnh")
            elif choice == 4:
                start = self._ask_district(f"Đang đứng ở (Enter = {self._position}): ", self._position)
                print(f"Lần tìm lộ trình sau sẽ xuất phát từ {start}")
                self._position = start
            elif choice == 5:
                print(self._districts_string())
                print(self._planner.roads_string(), end="")
            elif choice == 0:
                if self._trip is not None:
                    print("Chọn 2 để tìm lại lộ trình cho các quận chưa giao")
                return
            else:
                print("Lựa chọn không hợp lệ!")

    # ------------------- 4. Thống kê kết thúc ngày -------------------

    def end_of_day(self):
        """
        In các chỉ số của stat, kèm danh sách đơn thất bại và đơn còn chờ
        """
        #Edge case
        if self._book is None:
            print("Chưa nhận hàng, hãy chọn 1 trước")
            return

        print(self._stat.report(self._book.count_status(FAILED),
                                self._book.count_status(PENDING),
                                self._book.count_status(ASSIGNED)))

        failed, n = self._book.list_orders(FAILED)
        if n > 0:
            print("\nĐơn thất bại:")
            print(table_string(failed, n), end="")
        pending, n = self._book.list_orders(PENDING)
        if n > 0:
            print("\nĐơn còn chờ giao:")
            print(table_string(pending, n), end="")

    # ------------------- Trạng thái (menu in ở đầu) -------------------

    def status_line(self):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
        """
        Ví dụ "(Đang ở CG | chờ giao 8 đơn | chuyến 1 còn 3 quận | đang chặn 1 đường)"
        """
        if self._book is None:
            return "(Chưa nhận hàng)"

        text = f"(Đang ở {self._position} | chờ giao {self._book.pending_count()} đơn"
        if self._trip is not None:
            text += f" | chuyến {self._stat.trips} còn {self._left_count} quận"

        blocked = 0
        for i in range(self._road_count):
            a, b, km, two_way = self._roads[i]
            if self._planner.is_blocked(a, b):
                blocked += 1
        if blocked > 0:
            text += f" | đang chặn {blocked} đường"
        return text + ")"

    # ------------------- Đọc data (mỗi item JSON là dict của thư viện json, chép ngay sang mảng tĩnh) -------------------

    def _read_map(self, data_dir):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
        """
        Đọc quận và đường từ JSON, chép vào mảng tĩnh của top
        """
        items, n = read_items(data_dir, DISTRICTS_FILE, "districts")
        codes = [None] * (n if n > 0 else 1)
        names = HashTable()
        for i in range(n):
            code = str(items[i]["id"]).strip().upper()
            codes[i] = code
            names.put(code, items[i].get("name", code))

        edges, r = read_items(data_dir, GRAPH_FILE, "edges")
        roads = [None] * (r if r > 0 else 1)
        for i in range(r):
            e = edges[i]
            roads[i] = (str(e["from"]).strip().upper(), str(e["to"]).strip().upper(),
                        e["distance_km"], e.get("bidirectional", True))

        self._codes = codes
        self._district_count = n
        self._names = names
        self._roads = roads
        self._road_count = r

    def _load_orders(self, data_dir):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
        """
        Đọc đơn từ JSON, nạp từng đơn vào order; đơn sai dữ liệu thì báo lý do và bỏ qua.
        Người gửi luôn là hub nên các trường sender_ trong file không dùng; created_at cũng không dùng.
        """
        items, n = read_items(data_dir, ORDERS_FILE, "orders")

        for i in range(n):
            item = items[i]
            reason = None
            try:
                order = Order(str(item["order_id"]).strip(),
                              item.get("receiver_name", ""),
                              str(item["receiver_district"]).strip().upper(),
                              item.get("receiver_address", ""),
                              item.get("package_type", ""),
                              item["weight_kg"],
                              item["shipping_fee_vnd"],
                              item.get("priority_level", 1))
                self._book.receive(order)
            except KeyError as e:
                reason = f"thiếu trường {e}"
            except (ValueError, TypeError, AttributeError) as e:
                reason = str(e)

            if reason is None:
                self._stat.add_received(order.priority_level)
            else:
                self._stat.add_rejected()
                print(f"  Không nhận đơn thứ {i + 1}: {reason}")

        print(f"Nhận {self._stat.received}/{n} đơn")

    # ------------------- Nhập liệu -------------------

    def _ask_district(self, prompt, default):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
        """
        Hỏi một mã quận có trên bản đồ; bấm Enter thì trả về default
        """
        while True:
            code = input(prompt).strip().upper()
            if code == "":
                return default
            if self._names.contains(code):
                return code
            print(f"Không có quận {code}. Các quận: {self._codes_string()}")

    def _codes_string(self):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
        """
        Ví dụ "BD, HK, DD, ..."
        """
        text = ""
        for i in range(self._district_count):
            if i > 0:
                text += ", "
            text += self._codes[i]
        return text

    def _districts_string(self):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
        """
        Mỗi quận một dòng: mã, tên, đánh dấu hub và chỗ đang đứng
        """
        text = "Các quận:\n"
        for i in range(self._district_count):
            code = self._codes[i]
            text += f"  {code:<4}{self._names.get(code)}"
            if code == self._hub:
                text += "  (hub)"
            if code == self._position:
                text += "  (đang đứng)"
            text += "\n"
        return text


# ------------------- Đọc file (chỉ ở đây dùng thư viện: json đọc file, os tìm thư mục) -------------------

def find_data_dir():  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
    """
    Tìm thư mục data: đi ngược từ thư mục chứa file này lên tối đa 3 cấp
    """
    folder = os.path.dirname(os.path.abspath(__file__))
    for level in range(4):
        candidate = os.path.join(folder, "data")
        if os.path.isfile(os.path.join(candidate, DISTRICTS_FILE)):
            return candidate
        folder = os.path.dirname(folder)
    return None


def read_items(data_dir, file_name, key):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
    """
    Đọc danh sách data[key] trong file JSON rồi chép sang mảng tĩnh.
    Trả về (mảng, số phần tử). Không đọc được thì báo ValueError.
    """
    path = os.path.join(data_dir, file_name)
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        items = data[key]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ValueError(f"Không đọc được {path}: {e}")

    #Đếm rồi chép sang mảng tĩnh
    n = 0
    for item in items:
        n += 1
    result = [None] * (n if n > 0 else 1)
    i = 0
    for item in items:
        result[i] = item
        i += 1
    return result, n


# ------------------- Nhập liệu -------------------

def ask_yes(prompt):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
    """
    True nếu người dùng gõ y
    """
    return input(prompt).strip().lower() == "y"


def ask_number(prompt, default, integer, low, high):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
    """
    Hỏi một số trong khoảng [low, high]; bấm Enter thì trả về default.
    integer=True thì phải là số nguyên.
    """
    while True:
        text = input(prompt).strip()
        if text == "":
            return default
        try:
            value = int(text) if integer else float(text)
        except ValueError:
            print("Hãy nhập một số")
            continue
        if not (low <= value <= high):
            print(f"Phải từ {low:g} tới {high:g}")
            continue
        return value
