class Node:
    def __init__(self, key, value):
        self.key = key
        self.value = value
        self.next = None


class HashTable:
    """
    Bảng băm (hash table), xử lý va chạm bằng nối chuỗi (separate chaining).

    - Mảng bucket được coi như mảng tĩnh; mỗi ô là đầu một danh sách liên kết đơn các Node.
    - Mỗi Node lưu một cặp khóa - giá trị.
    - Hàm băm đa thức: h = (h * 31 + mã ký tự) mod sức chứa, tính trên dạng chuỗi của khóa,
      nên khóa có thể là chuỗi, số hoặc bộ (tuple).
    - Sức chứa luôn là số nguyên tố để các khóa rải đều hơn.
    - Khi hệ số tải (số phần tử / sức chứa) đạt 0.75 thì băm lại sang mảng mới
      có sức chứa là số nguyên tố gần gấp đôi.
    """

    LOAD_FACTOR_LIMIT = 0.75

    def __init__(self, capacity=11):
        #Edge case
        if capacity <= 0:
            raise ValueError("Sức chứa phải lớn hơn 0")

        self._capacity = self._next_prime(capacity)
        self._buckets = [None] * self._capacity      # mảng tĩnh các đầu chuỗi
        self._size = 0                               # tự đếm thay cho len()

    #------------------- Dùng chung (order, TSP) -------------------

    def put(self, key, value):
        """
        Thêm cặp khóa - giá trị; khóa đã có thì ghi đè giá trị. O(1) trung bình
        """
        #Khóa đã có: ghi đè
        node = self._find_node(key)
        if node is not None:
            node.value = value
            return

        #Khóa mới: chèn vào đầu chuỗi của bucket
        index = self._hash(key)
        new_node = Node(key, value)
        new_node.next = self._buckets[index]
        self._buckets[index] = new_node
        self._size += 1

        #Hệ số tải chạm ngưỡng thì băm lại
        if self._size / self._capacity >= self.LOAD_FACTOR_LIMIT:
            self._rehash(self._next_prime(2 * self._capacity))

    def get(self, key):
        """
        Lấy giá trị của khóa; không có khóa thì trả về None. O(1) trung bình
        """
        node = self._find_node(key)
        if node is None:
            return None
        return node.value

    def contains(self, key):
        """
        Kiểm tra khóa có trong bảng không. O(1) trung bình
        """
        return self._find_node(key) is not None

    def size(self):
        return self._size

    def is_empty(self):
        return self._size == 0

    # ------------------- order -------------------

    def keys(self):
        """
        Mọi khóa, theo thứ tự bucket (không phải thứ tự thêm vào). O(n + sức chứa)
        Trả về (mảng khóa, số phần tử).
        """
        return self._collect("key")

    def values(self):
        """
        Mọi giá trị, theo thứ tự bucket. Dùng để liệt kê và thống kê đơn. O(n + sức chứa)
        Trả về (mảng giá trị, số phần tử).
        """
        return self._collect("value")

    def items(self):
        """
        Mọi cặp (khóa, giá trị), theo thứ tự bucket. O(n + sức chứa)
        Trả về (mảng các cặp, số phần tử).
        """
        return self._collect("item")

    # ------------------- TSP -------------------
    # TSP dùng bảng băm để đổi mã quận thành chỉ số đỉnh của đồ thị (ví dụ "CG" -> 0).
    # Chỉ cần put, get, contains ở phần dùng chung.

    # ------------------- Cơ bản (cho đủ bộ thao tác) -------------------

    def remove(self, key):
        """
        Xóa khóa, trả về giá trị vừa xóa; không có khóa thì trả về None. O(1) trung bình
        """
        index = self._hash(key)
        prev = None
        node = self._buckets[index]

        #Duyệt chuỗi tìm khóa
        while node is not None:
            if node.key == key:
                #Ngắt node khỏi chuỗi
                if prev is None:
                    self._buckets[index] = node.next
                else:
                    prev.next = node.next
                self._size -= 1
                return node.value
            prev = node
            node = node.next

        return None

    # ------------------- Nội bộ -------------------

    def _hash(self, key):
        """
        Hàm băm đa thức cơ số 31 trên dạng chuỗi của khóa
        """
        h = 0
        for ch in str(key):
            h = (h * 31 + ord(ch)) % self._capacity
        return h

    def _find_node(self, key):
        """
        Tìm node chứa khóa trong chuỗi của bucket; không có thì trả về None
        """
        node = self._buckets[self._hash(key)]
        while node is not None:
            if node.key == key:
                return node
            node = node.next
        return None

    def _rehash(self, new_capacity):
        """
        Chuyển mọi node sang mảng bucket mới, tính lại vị trí theo sức chứa mới. O(n + sức chứa)
        Dùng lại các node cũ, không tạo node mới.
        """
        old_buckets = self._buckets
        old_capacity = self._capacity

        self._buckets = [None] * new_capacity
        self._capacity = new_capacity

        for i in range(old_capacity):
            node = old_buckets[i]
            while node is not None:
                next_node = node.next            # giữ lại trước khi đổi liên kết
                index = self._hash(node.key)
                node.next = self._buckets[index]
                self._buckets[index] = node
                node = next_node

    def _collect(self, what):
        """
        Duyệt mọi bucket, gom khóa / giá trị / cặp vào một mảng vừa đủ
        """
        result = [None] * (self._size if self._size > 0 else 1)
        count = 0
        for i in range(self._capacity):
            node = self._buckets[i]
            while node is not None:
                if what == "key":
                    result[count] = node.key
                elif what == "value":
                    result[count] = node.value
                else:
                    result[count] = (node.key, node.value)
                count += 1
                node = node.next
        return result, count

    def _next_prime(self, n):
        candidate = n if n > 2 else 2
        while not self._is_prime(candidate):
            candidate += 1
        return candidate

    def _is_prime(self, x):
        if x < 2:
            return False
        i = 2
        while i * i <= x:
            if x % i == 0:
                return False
            i += 1
        return True

    # ------------------- Hiển thị (demo) -------------------

    def capacity(self):
        return self._capacity

    def load_factor(self):
        return self._size / self._capacity

    def collision_count(self):
        """
        Số khóa bị va chạm: khóa không đứng đầu chuỗi của bucket. O(sức chứa)
        Bằng số phần tử trừ số bucket có dữ liệu.
        """
        used = 0
        for i in range(self._capacity):
            if self._buckets[i] is not None:
                used += 1
        return self._size - used

    def bucket_string(self):
        """
        Từng bucket và chuỗi của nó, để thấy va chạm. Ví dụ dòng "  3: hai -> nam"
        """
        text = ""
        for i in range(self._capacity):
            text += f"{i:>3}: "
            node = self._buckets[i]
            if node is None:
                text += "-"
            while node is not None:
                text += str(node.key)
                if node.next is not None:
                    text += " -> "
                node = node.next
            text += "\n"
        return text

    def __str__(self):
        """
        Dạng {khóa: giá trị, ...} theo thứ tự bucket
        """
        pairs, n = self.items()
        text = "{"
        for i in range(n):
            if i > 0:
                text += ", "
            text += f"{pairs[i][0]}: {pairs[i][1]}"
        return text + "}"


# ============================== TEST ==============================

if __name__ == "__main__":
    table = HashTable(5)                   # sức chứa nhỏ để thấy bảng tự băm lại
    test_keys = ["mot", "hai", "ba", "bon", "nam"]
    for i in range(5):
        table.put(test_keys[i], i + 1)

    while True:
        print("\n========== MENU ==========")
        print("1. Thêm / cập nhật (put)")
        print("2. Lấy giá trị theo khóa (get)")
        print("3. Kiểm tra có khóa (contains)")
        print("4. Xóa khóa (remove)")
        print("5. Đếm số phần tử (size)")
        print("6. In tất cả cặp khóa - giá trị")
        print("7. In các bucket (xem va chạm)")
        print("0. Thoát")

        try:
            choice = int(input("Chọn: "))
        except ValueError:
            print("Lựa chọn không hợp lệ!")
            continue

        if choice == 1:
            key = input("Nhập khóa: ").strip()
            value = input("Nhập giá trị: ").strip()
            table.put(key, value)
            print(table)
        elif choice == 2:
            key = input("Nhập khóa: ").strip()
            print(f"Giá trị: {table.get(key)}")
        elif choice == 3:
            key = input("Nhập khóa: ").strip()
            print(f"Có khóa: {table.contains(key)}")
        elif choice == 4:
            key = input("Nhập khóa: ").strip()
            print(f"Đã xóa, giá trị cũ: {table.remove(key)}")
            print(table)
        elif choice == 5:
            print(f"Số phần tử: {table.size()}")
        elif choice == 6:
            print(table)
        elif choice == 7:
            print(f"Sức chứa: {table.capacity()}, hệ số tải: {table.load_factor():.2f}, "
                  f"số va chạm: {table.collision_count()}")
            print(table.bucket_string(), end="")
        elif choice == 0:
            break
        else:
            print("Lựa chọn không hợp lệ!")