class MinHeap:
    """
    Heap nhị phân nhỏ nhất (min-heap).

    - Phần tử nhỏ nhất (theo phép so sánh <) luôn nằm ở gốc, chỉ số 0.
    - Với nút ở chỉ số i: con trái 2i + 1, con phải 2i + 2, cha (i - 1) // 2.
    - Phần tử chỉ cần so sánh được bằng <: số, cặp (khoảng cách, đỉnh),
      hoặc đối tượng tự định nghĩa __lt__.
    - Mảng bên trong được coi như mảng tĩnh: cấp phát một lần, chỉ đọc/ghi theo chỉ số.
      Đầy thì cấp phát mảng mới gấp đôi rồi chép sang, giống vector trong C++.
    """

    def __init__(self, capacity=8):
        #Edge case
        if capacity <= 0:
            raise ValueError("Sức chứa phải lớn hơn 0")

        self._data = [None] * capacity      # mảng tĩnh capacity ô
        self._capacity = capacity           # tự nhớ sức chứa thay cho len()
        self._size = 0                      # số phần tử đang có

    #------------------- Dùng chung (order, TSP) -------------------

    def push(self, value):
        """
        Thêm một phần tử. O(log n)
        """
        #Edge case: mảng đầy thì nới gấp đôi
        if self._size == self._capacity:
            self._resize(2 * self._capacity)

        #Đặt vào ô trống cuối cùng rồi đẩy lên
        self._data[self._size] = value
        self._size += 1
        self._sift_up(self._size - 1)

    def pop(self):
        """
        Lấy ra phần tử nhỏ nhất. O(log n)
        """
        #Edge case
        if self._size == 0:
            raise IndexError("Heap rỗng")

        top = self._data[0]
        self._size -= 1

        #Đưa phần tử cuối lên gốc rồi đẩy xuống
        self._data[0] = self._data[self._size]
        self._data[self._size] = None       # xóa tham chiếu thừa ở ô cuối
        if self._size > 0:
            self._sift_down(0)
        return top

    def peek(self):
        """
        Xem phần tử nhỏ nhất, không lấy ra. O(1)
        """
        #Edge case
        if self._size == 0:
            raise IndexError("Heap rỗng")
        return self._data[0]

    def is_empty(self):
        return self._size == 0

    def size(self):
        return self._size

    # ------------------- order -------------------

    def build(self, items, n):
        """
        Dựng heap từ n phần tử đầu của mảng items. O(n)
        Nhanh hơn thêm lần lượt từng phần tử (O(n log n)), dùng khi nạp cả lô đơn hàng.
        Dữ liệu cũ trong heap bị thay thế.
        """
        #Edge case
        if n < 0:
            raise ValueError("Số phần tử không được âm")

        #Cấp phát mảng mới (ít nhất 1 ô) rồi chép sang
        self._capacity = n if n > 0 else 1
        self._data = [None] * self._capacity
        for i in range(n):
            self._data[i] = items[i]
        self._size = n

        #Heapify: đẩy xuống lần lượt từ nút cha cuối cùng về gốc
        for i in range(n // 2 - 1, -1, -1):
            self._sift_down(i)

    def pop_all(self):
        """
        Lấy toàn bộ phần tử ra theo thứ tự từ nhỏ đến lớn (chính là heap sort). O(n log n)
        Trả về (mảng kết quả, số phần tử). Sau khi gọi, heap rỗng.
        Dùng khi lấy toàn bộ đơn đang chờ cho một chuyến.
        """
        n = self._size
        result = [None] * (n if n > 0 else 1)
        for i in range(n):
            result[i] = self.pop()
        return result, n

    # ------------------- TSP -------------------
    # Dijkstra chỉ cần push, pop, is_empty ở phần dùng chung.
    # Mỗi khi khoảng cách tới một đỉnh giảm, đẩy thêm cặp (khoảng cách mới, đỉnh) vào heap.
    # Khi lấy ra một cặp đã cũ (khoảng cách lớn hơn giá trị đã biết) thì bỏ qua.
    # Cách này gọi là "xóa lười", nhờ vậy heap không cần thao tác giảm khóa.

    # ------------------- Nội bộ -------------------

    def _sift_up(self, i):
        """
        Đẩy phần tử ở vị trí i lên tới khi không còn nhỏ hơn cha. O(log n)
        """
        while i > 0:
            parent = (i - 1) // 2
            if self._data[i] < self._data[parent]:
                self._swap(i, parent)
                i = parent
            else:
                break

    def _sift_down(self, i):
        """
        Đẩy phần tử ở vị trí i xuống tới khi không còn lớn hơn con nào. O(log n)
        """
        while True:
            left = 2 * i + 1
            right = 2 * i + 2
            smallest = i

            if left < self._size and self._data[left] < self._data[smallest]:
                smallest = left
            if right < self._size and self._data[right] < self._data[smallest]:
                smallest = right

            if smallest == i:
                break
            self._swap(i, smallest)
            i = smallest

    def _swap(self, i, j):
        temp = self._data[i]
        self._data[i] = self._data[j]
        self._data[j] = temp

    def _resize(self, new_capacity):
        """
        Cấp phát mảng mới rồi chép từng phần tử sang, giống vector trong C++. O(n)
        Nhờ nới gấp đôi, tính trung bình mỗi lần push vẫn chỉ tốn O(1) cho việc nới.
        """
        new_data = [None] * new_capacity
        for i in range(self._size):
            new_data[i] = self._data[i]
        self._data = new_data
        self._capacity = new_capacity

    # ------------------- Hiển thị (demo) -------------------

    def __str__(self):
        """
        Mảng bên trong theo đúng thứ tự lưu trữ, ví dụ [10, 20, 40, 50, 30]
        """
        text = "["
        for i in range(self._size):
            if i > 0:
                text += ", "
            text += str(self._data[i])
        return text + "]"


# ============================== TEST ==============================

if __name__ == "__main__":
    heap = MinHeap(4)                       # sức chứa nhỏ để thấy heap tự nới mảng
    test = [50, 20, 40, 10, 30]
    for i in range(5):
        heap.push(test[i])

    while True:
        print("\n========== MENU ==========")
        print("1. Thêm phần tử (push)")
        print("2. Lấy phần tử nhỏ nhất (pop)")
        print("3. Xem phần tử nhỏ nhất (peek)")
        print("4. Đếm số phần tử (size)")
        print("5. In mảng bên trong")
        print("6. Dựng heap từ một dãy số (build)")
        print("7. Lấy toàn bộ theo thứ tự (pop_all)")
        print("0. Thoát")

        try:
            choice = int(input("Chọn: "))

            if choice == 1:
                value = int(input("Nhập giá trị: "))
                heap.push(value)
                print(heap)
            elif choice == 2:
                print(f"Lấy ra: {heap.pop()}")
                print(heap)
            elif choice == 3:
                print(f"Nhỏ nhất: {heap.peek()}")
            elif choice == 4:
                print(f"Số phần tử: {heap.size()}")
            elif choice == 5:
                print(heap)
            elif choice == 6:
                n = int(input("Số phần tử: "))
                if n < 0:
                    print("Số phần tử không được âm!")
                    continue
                items = [None] * (n if n > 0 else 1)
                for i in range(n):
                    items[i] = int(input(f"  Phần tử thứ {i + 1}: "))
                heap.build(items, n)
                print(heap)
            elif choice == 7:
                result, n = heap.pop_all()
                text = ""
                for i in range(n):
                    text += str(result[i]) + " "
                print(f"Thứ tự lấy ra: {text}")
            elif choice == 0:
                break
            else:
                print("Lựa chọn không hợp lệ!")

        except ValueError:
            print("Giá trị không hợp lệ, hãy nhập số nguyên!")
        except IndexError as e:
            print(e)