from shared.CTDL.hashtable import HashTable
from shared.CTDL.heap import MinHeap
from shared.algorithms.knapsack_dp import knapsack_01
from order.order import (Trip, PENDING, ASSIGNED, DELIVERED, FAILED, MIN_PRIORITY, MAX_PRIORITY,
                         status_name)

# Knapsack cần khối lượng là số nguyên, nên tính theo lạng (1 lạng = 0.1 kg)
UNITS_PER_KG = 10


def weight_units(kg):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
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

    # ------------------- Nội bộ -------------------

    def _check_new_order(self, order):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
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

    def _get_assigned(self, order_id):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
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
