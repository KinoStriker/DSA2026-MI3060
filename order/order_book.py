from shared.CTDL.hashtable import HashTable
from shared.CTDL.heap import MinHeap
from shared.algorithms.knapsack_dp import knapsack_01
from order.order import (Trip, PENDING, ASSIGNED, DELIVERED, FAILED, MIN_PRIORITY, MAX_PRIORITY,
                         TIME_FORMAT, is_valid_time, status_name)

# Knapsack cần khối lượng là số nguyên, nên tính theo lạng (1 lạng = 0.1 kg)
UNITS_PER_KG = 10


def weight_units(kg):
    """
    Đổi kg sang số lạng, làm tròn LÊN: thà tính dư một chút để xe không bao giờ chở quá tải.
    Ví dụ 3.2 kg -> 32 lạng, 12.54 kg -> 126 lạng
    """
    exact = kg * UNITS_PER_KG
    units = int(exact)
    if units < exact - 1e-9:        # còn phần lẻ thật sự (bỏ qua sai số của số thực, như 0.3 x 10)
        units += 1
    return units


class OrderBook:
    """
    Sổ đơn hàng: nhận đơn, chọn đơn lên xe bằng knapsack, và là nơi duy nhất đổi trạng thái đơn.

    - _orders    : HashTable mã đơn -> Order, chứa MỌI đơn (tra cứu O(1) trung bình)
    - _pending   : MinHeap chỉ chứa đơn PENDING, đơn cần giao nhất nằm ở gốc
    - _districts : HashTable mã quận -> True, để kiểm tra quận có trên bản đồ không

    Thứ tự top gọi trong một ca:
      receive(order)                          nạp từng đơn từ data
      trip = prepare_trip()                   knapsack chọn đơn, ra dữ liệu chuyến cho TSP, delivery
      mark_delivered(mã) / mark_failed(mã)    delivery báo kết quả từng đơn
      còn pending_count() > 0 thì xếp chuyến tiếp

    Thông số do top truyền vào:
      district_codes, district_count : các mã quận có trên bản đồ
      capacity_kg                    : sức chở của xe
      max_retries                    : số lần một đơn được giao lại sau khi giao hỏng
    """

    def __init__(self, district_codes, district_count, capacity_kg, max_retries):
        #Edge case
        if district_count <= 0:
            raise ValueError("Cần ít nhất một quận")
        if max_retries < 0:
            raise ValueError("Số lần giao lại không được âm")

        self._capacity_kg = capacity_kg
        self._capacity_units = int(capacity_kg * UNITS_PER_KG + 1e-9)    # làm tròn XUỐNG
        if self._capacity_units <= 0:
            raise ValueError("Sức chở phải từ 0.1 kg trở lên")

        self._districts = HashTable()
        for i in range(district_count):
            self._districts.put(district_codes[i], True)

        self._orders = HashTable()
        self._pending = MinHeap()
        self._max_retries = max_retries

    # ------------------- Bước 1: Nhận đơn -------------------

    def receive(self, order):
        """
        Nhận một đơn mới: kiểm tra dữ liệu, cất vào bảng băm, đẩy vào hàng chờ. O(log n)
        Dữ liệu sai thì báo ValueError kèm lý do, đơn không được nhận.
        """
        #Edge case: dữ liệu sai
        self._check_new_order(order)

        #Phần chính
        order.status = PENDING
        order.retry_count = 0
        self._orders.put(order.order_id, order)
        self._pending.push(order)

    # ------------------- Tra cứu -------------------

    def find(self, order_id):
        """
        Đơn có mã order_id; không có thì trả về None. O(1) trung bình
        """
        return self._orders.get(order_id)

    def peek_next(self):
        """
        Đơn chờ sẽ được giao trước nhất, không lấy ra; không có thì trả về None. O(1)
        """
        if self._pending.is_empty():
            return None
        return self._pending.peek()

    def list_orders(self, status=None):
        """
        Lọc đơn theo trạng thái (status=None là mọi đơn), xếp theo thứ tự được giao. O(n log n)
        Lấy từ bảng băm rồi heap sort trên một heap tạm, hàng chờ thật không bị đụng tới.
        Trả về (mảng đơn, số đơn).
        """
        values, n = self._orders.values()

        #Đếm trước để cấp phát mảng vừa đủ
        count = 0
        for i in range(n):
            if status is None or values[i].status == status:
                count += 1

        #Chép các đơn cần lấy sang mảng mới
        items = [None] * (count if count > 0 else 1)
        k = 0
        for i in range(n):
            if status is None or values[i].status == status:
                items[k] = values[i]
                k += 1

        #Heap sort trên heap tạm
        temp = MinHeap()
        temp.build(items, count)
        return temp.pop_all()

    def size(self):
        """
        Tổng số đơn đã nhận
        """
        return self._orders.size()

    def pending_count(self):
        """
        Số đơn đang chờ giao. O(1)
        top dùng để biết còn phải chạy chuyến nữa không.
        """
        return self._pending.size()

    # ------------------- Bước 2: Xếp đơn lên xe (knapsack) -------------------

    def prepare_trip(self):
        """
        Chọn đơn cho một chuyến rồi gói thành Trip để nạp cho TSP và delivery.
        1. Lấy hết đơn chờ ra khỏi heap: đã xếp sẵn Hỏa tốc -> Giao nhanh -> Tiêu chuẩn
        2. Knapsack 0/1 cho từng mức ưu tiên, mức cao trước, trên chỗ còn trống của xe:
           chọn nhóm đơn có tổng phí ship lớn nhất mà xe vẫn chở được
        3. Lọc trạng thái: đơn được chọn -> ASSIGNED, vào chuyến;
           đơn không được chọn -> vẫn PENDING, trả lại heap chờ chuyến sau
        Không còn đơn chờ thì trả về chuyến rỗng (order_count = 0).
        O(m log m + m x sức chở), m là số đơn chờ
        """
        #Edge case: một xe, chuyến trước phải báo kết quả xong mới xếp chuyến sau
        if self.count_status(ASSIGNED) > 0:
            raise ValueError("Chuyến trước còn đơn chưa báo kết quả giao")

        #1. Lấy hết đơn chờ theo thứ tự ưu tiên (heap sort)
        orders, n = self._pending.pop_all()

        #2. Knapsack theo từng mức ưu tiên
        chosen = self._choose(orders, n)

        #3. Lọc trạng thái, gói dữ liệu chuyến
        return self._build_trip(orders, n, chosen)

    def _choose(self, orders, n):
        """
        Knapsack 0/1 cho từng nhóm cùng mức ưu tiên, nhóm cao trước, trên chỗ còn trống.
        orders đã xếp theo ưu tiên nên mỗi nhóm là một đoạn liền nhau [i, j).
        Trả về mảng chosen: chosen[i] = True nếu đơn orders[i] được lên xe.
        """
        chosen = [False] * (n if n > 0 else 1)
        remaining = self._capacity_units              # chỗ trống của xe, tính bằng lạng

        i = 0
        while i < n and remaining > 0:
            #Tìm hết nhóm cùng mức ưu tiên với orders[i]
            j = i
            while j < n and orders[j].priority_level == orders[i].priority_level:
                j += 1
            m = j - i

            #Dữ liệu cho knapsack: khối lượng (lạng) và giá trị (phí ship)
            weights = [0] * m
            values = [0] * m
            for k in range(m):
                weights[k] = weight_units(orders[i + k].weight_kg)
                values[k] = orders[i + k].shipping_fee_vnd

            #Phần chính (best và ma trận F không cần dùng ở đây)
            best, picked, count, F = knapsack_01(weights, values, m, remaining)
            for c in range(count):
                chosen[i + picked[c]] = True
                remaining -= weights[picked[c]]

            i = j

        return chosen

    def _build_trip(self, orders, n, chosen):
        """
        Lọc trạng thái: đơn được chọn -> ASSIGNED, vào chuyến; đơn còn lại trả về heap.
        Đồng thời gom các quận phải tới, mỗi quận một lần (bảng băm cho biết quận đã có chưa).
        """
        #Đếm số đơn được chọn để cấp phát mảng vừa đủ
        count = 0
        for i in range(n):
            if chosen[i]:
                count += 1

        trip_orders = [None] * (count if count > 0 else 1)
        districts = [None] * (count if count > 0 else 1)     # số quận không vượt quá số đơn
        seen = HashTable()
        k = 0
        d = 0
        total_weight = 0
        total_fee = 0

        for i in range(n):
            order = orders[i]

            #Không được chọn: vẫn PENDING, chờ chuyến sau
            if not chosen[i]:
                self._pending.push(order)
                continue

            #Được chọn: lên xe
            order.status = ASSIGNED
            trip_orders[k] = order
            k += 1
            total_weight += order.weight_kg
            total_fee += order.shipping_fee_vnd

            #Quận chưa có trong danh sách thì thêm vào
            if not seen.contains(order.receiver_district):
                seen.put(order.receiver_district, True)
                districts[d] = order.receiver_district
                d += 1

        return Trip(trip_orders, count, districts, d, total_weight, total_fee)

    # ------------------- Bước 3: Lộ trình (TSP) -------------------
    # TSP không đổi gì trong sổ đơn, chỉ đọc trip.districts.

    # ------------------- Bước 4: Nhận kết quả giao (delivery) -------------------

    def mark_delivered(self, order_id):
        """
        Giao thành công: ASSIGNED -> DELIVERED. O(1) trung bình
        """
        order = self._get_assigned(order_id)
        order.status = DELIVERED

    def mark_failed(self, order_id):
        """
        Giao không thành công. O(log n)
        - Còn lượt (retry_count < max_retries): retry_count + 1, về PENDING,
          đẩy lại vào hàng chờ để giao ở chuyến sau.
        - Hết lượt: FAILED, không giao nữa.
        Trả về trạng thái mới.
        """
        order = self._get_assigned(order_id)

        if order.retry_count < self._max_retries:
            order.retry_count += 1
            order.status = PENDING
            self._pending.push(order)
        else:
            order.status = FAILED
        return order.status

    # ------------------- Tổng kết ca -------------------

    def count_status(self, status):
        """
        Số đơn đang ở trạng thái status. O(n)
        """
        values, n = self._orders.values()
        count = 0
        for i in range(n):
            if values[i].status == status:
                count += 1
        return count

    def total_fee(self, status):
        """
        Tổng phí ship của các đơn ở trạng thái status, ví dụ DELIVERED là tiền đã thu. O(n)
        """
        values, n = self._orders.values()
        total = 0
        for i in range(n):
            if values[i].status == status:
                total += values[i].shipping_fee_vnd
        return total

    # ------------------- Nội bộ -------------------

    def _check_new_order(self, order):
        """
        Kiểm tra đơn mới, sai ở đâu thì báo ValueError ở đó
        """
        #Mã đơn: chuỗi khác rỗng, chưa có trong sổ
        if not isinstance(order.order_id, str) or order.order_id == "":
            raise ValueError("Mã đơn phải là chuỗi khác rỗng")
        if self._orders.contains(order.order_id):
            raise ValueError(f"Mã đơn {order.order_id} đã có")

        #Quận nhận phải có trên bản đồ
        if not self._districts.contains(order.receiver_district):
            raise ValueError(f"Quận {order.receiver_district} không có trên bản đồ")

        #Khối lượng: lớn hơn 0 và một mình đơn phải lên được xe, nếu không sẽ chờ mãi
        weight = order.weight_kg
        if not isinstance(weight, (int, float)) or not (weight > 0):
            raise ValueError("Khối lượng phải là số lớn hơn 0")
        if weight > self._capacity_kg or weight_units(weight) > self._capacity_units:
            raise ValueError(f"Đơn nặng {weight} kg, vượt sức chở {self._capacity_kg} kg của xe")

        #Phí ship: số nguyên lớn hơn 0, phí bằng 0 thì knapsack không bao giờ chọn đơn
        fee = order.shipping_fee_vnd
        if not isinstance(fee, int) or fee <= 0:
            raise ValueError("Phí ship phải là số nguyên lớn hơn 0")

        #Mức ưu tiên từ 1 tới 3
        level = order.priority_level
        if not isinstance(level, int) or level < MIN_PRIORITY or level > MAX_PRIORITY:
            raise ValueError(f"Mức ưu tiên phải từ {MIN_PRIORITY} tới {MAX_PRIORITY}")

        #Thời điểm tạo đúng định dạng, vì heap so sánh chuỗi này
        if not is_valid_time(order.created_at):
            raise ValueError(f"Thời điểm tạo phải có dạng {TIME_FORMAT} (d là một chữ số), "
                             f"ví dụ 2026-10-03 08:05:00")

    def _get_assigned(self, order_id):
        """
        Lấy đơn đang trên xe; không có đơn hoặc đơn không ở trên xe thì báo ValueError
        """
        order = self._orders.get(order_id)
        if order is None:
            raise ValueError(f"Không có đơn {order_id}")
        if order.status != ASSIGNED:
            raise ValueError(f"Đơn {order_id} đang ở trạng thái {status_name(order.status)}, "
                             f"không ở trên xe")
        return order

    # ------------------- Hiển thị (demo) -------------------

    def summary_string(self):
        """
        Số đơn theo từng trạng thái và tiền đã thu, dùng cho mục Tổng kết ca
        """
        return (f"Tổng số đơn : {self.size()}\n"
                f"  Chờ giao  : {self.count_status(PENDING)}\n"
                f"  Trên xe   : {self.count_status(ASSIGNED)}\n"
                f"  Đã giao   : {self.count_status(DELIVERED)} "
                f"(đã thu {self.total_fee(DELIVERED):,}đ)\n"
                f"  Thất bại  : {self.count_status(FAILED)}")


# ============================== TEST ==============================

if __name__ == "__main__":
    from order.order import Order, table_string

    #Bản đồ mẫu 12 quận, xe chở 25 kg, mỗi đơn được giao lại tối đa 1 lần
    districts = ["CG", "HK", "BD", "DD", "HBT", "TX", "HD", "TH", "LB", "HM", "NTL", "BTL"]
    capacity = 25
    book = OrderBook(districts, 12, capacity, 1)

    test = [
        Order("HN_ORD_101", "Nguyễn Văn An", "CG", "12 Trần Thái Tông", "Tài liệu", 0.5, 20000, 1, "2026-12-17 07:45:00"),
        Order("HN_ORD_102", "Trần Thị Bình", "HK", "5 Hàng Bài", "Điện tử", 3.2, 45000, 3, "2026-12-17 08:05:00"),
        Order("HN_ORD_103", "Lê Văn Cường", "DD", "88 Xã Đàn", "Quần áo", 2.0, 30000, 2, "2026-12-17 08:10:00"),
        Order("HN_ORD_104", "Phạm Thu Dung", "HD", "21 Quang Trung", "Thực phẩm", 8.5, 55000, 1, "2026-12-17 08:20:00"),
        Order("HN_ORD_105", "Hoàng Minh Đức", "TX", "3 Nguyễn Trãi", "Gia dụng", 12, 70000, 2, "2026-12-17 08:30:00"),
        Order("HN_ORD_106", "Vũ Thị Hà", "BD", "15 Kim Mã", "Sách", 4.0, 35000, 3, "2026-12-17 08:35:00"),
        Order("HN_ORD_107", "Đặng Quốc Huy", "LB", "9 Nguyễn Văn Cừ", "Điện tử", 6.5, 60000, 1, "2026-12-17 08:50:00"),
        Order("HN_ORD_108", "Bùi Lan Hương", "CG", "40 Xuân Thủy", "Mỹ phẩm", 1.0, 25000, 2, "2026-12-17 09:00:00"),
        Order("HN_ORD_109", "Đỗ Thanh Tùng", "HBT", "7 Bạch Mai", "Gia dụng", 9.0, 60000, 2, "2026-12-17 08:15:00"),
    ]
    for i in range(9):
        book.receive(test[i])

    #Thử 2 đơn sai để thấy phần kiểm tra khi nhận đơn
    bad = [
        Order("HN_ORD_101", "Ngô Văn Long", "HK", "1 Tràng Tiền", "Sách", 1.0, 20000, 1, "2026-12-17 09:05:00"),
        Order("HN_ORD_110", "Ngô Văn Long", "CG", "1 Cầu Giấy", "Tủ lạnh", 60, 150000, 1, "2026-12-17 09:10:00"),
    ]
    for i in range(2):
        try:
            book.receive(bad[i])
        except ValueError as e:
            print(f"Không nhận {bad[i].order_id}: {e}")

    trip = None                              # chuyến đang chạy, chưa báo kết quả
    while True:
        print("\n========== MENU ==========")
        print(f"(Có {book.size()} đơn, {book.pending_count()} đơn đang chờ giao)")
        print("1. Nhận đơn mới")
        print("2. Tra cứu đơn")
        print("3. Xếp chuyến (knapsack)")
        print("4. Giao hàng (giả lập bước delivery)")
        print("5. Tổng kết")
        print("0. Thoát")

        try:
            choice = int(input("Chọn: "))
        except ValueError:
            print("Lựa chọn không hợp lệ!")
            continue

        if choice == 1:
            order_id = input("Mã đơn: ").strip().upper()
            name = input("Tên người nhận: ").strip()
            district = input("Mã quận nhận: ").strip().upper()
            address = input("Địa chỉ: ").strip()
            package = input("Loại hàng: ").strip()
            try:
                weight = float(input("Khối lượng (kg): "))
                fee = int(input("Phí ship (đồng): "))
                priority = int(input("Mức ưu tiên (1 Tiêu chuẩn, 2 Giao nhanh, 3 Hỏa tốc): "))
            except ValueError:
                print("Khối lượng, phí ship và mức ưu tiên phải là số!")
                continue
            created = input("Tạo lúc (YYYY-MM-DD HH:MM:SS): ").strip()

            try:
                book.receive(Order(order_id, name, district, address, package,
                                   weight, fee, priority, created))
                print(f"Đã nhận đơn {order_id}")
            except ValueError as e:
                print(f"Không nhận được đơn: {e}")

        elif choice == 2:
            orders, n = book.list_orders()
            print(table_string(orders, n), end="")
            first = book.peek_next()
            if first is not None:
                print(f"Đơn chờ sẽ được giao trước nhất: {first.order_id}")

            #Nhập mã để xem chi tiết, Enter để thoát
            while True:
                order_id = input("\nNhập mã đơn để xem chi tiết (Enter để thoát): ").strip().upper()
                if order_id == "":
                    break
                order = book.find(order_id)
                if order is None:
                    print("Không tìm thấy đơn này")
                else:
                    print(order.detail_string())

        elif choice == 3:
            try:
                trip = book.prepare_trip()
            except ValueError as e:
                print(e)
                continue

            if trip.order_count == 0:
                print("Không có đơn nào đang chờ")
                trip = None
                continue
            print(table_string(trip.orders, trip.order_count), end="")
            print(trip)
            print(f"Xe chở {trip.total_weight_kg:g}/{capacity} kg, "
                  f"còn {book.pending_count()} đơn chờ chuyến sau")

        elif choice == 4:
            if trip is None:
                print("Chưa có chuyến nào, hãy chọn 3 trước")
                continue

            #Tạm đi theo thứ tự quận trong trip; ở project thật TSP sẽ xếp lại thứ tự này
            for d in range(trip.district_count):
                district = trip.districts[d]
                here, m = trip.orders_in(district)
                print(f"Tới quận {district}:")
                for i in range(m):
                    answer = input(f"  Giao {here[i].order_id} thành công? (y/n): ").strip().lower()
                    if answer == "y":
                        book.mark_delivered(here[i].order_id)
                        print("    -> Đã giao")
                    elif book.mark_failed(here[i].order_id) == PENDING:
                        print("    -> Giao hỏng, quay lại hàng chờ để giao ở chuyến sau")
                    else:
                        print("    -> Giao hỏng, hết lượt giao lại: thất bại")
            trip = None

        elif choice == 5:
            print(book.summary_string())
            failed, n = book.list_orders(FAILED)
            if n > 0:
                print("\nCác đơn thất bại:")
                print(table_string(failed, n), end="")

        elif choice == 0:
            break
        else:
            print("Lựa chọn không hợp lệ!")
