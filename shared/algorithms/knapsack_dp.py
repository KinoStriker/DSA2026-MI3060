# ------------------- knapsack -------------------

def knapsack_01(weights, values, n, capacity):
    """
    Bài toán cái túi 0/1 bằng quy hoạch động trên ma trận F gồm (n + 1) hàng, (capacity + 1) cột.

    - F[i][w] = tổng giá trị lớn nhất khi chỉ xét i món đầu và sức chứa w.
    - Hàng 0 toàn số 0 (chưa xét món nào).
    - Công thức: F[i][w] = max(F[i-1][w], F[i-1][w - a_i] + c_i), vế sau chỉ khi a_i <= w.
    - Khối lượng và sức chứa phải là số nguyên không âm, vì chúng là chỉ số cột của ma trận.
      Đổi đơn vị trước khi gọi (ví dụ kg x 10), và nên làm tròn lên để không bao giờ quá tải.

    Trả về (best, chosen, count, F):
      best   = tổng giá trị lớn nhất
      chosen = mảng chỉ số các món được chọn, tăng dần (đánh số từ 0)
      count  = số món được chọn
      F      = ma trận, để in ra khi trình bày
    O(n x capacity) thời gian và bộ nhớ.
    """
    #Edge case
    if n < 0 or not isinstance(capacity, int) or capacity < 0:
        raise ValueError("Số món phải không âm, sức chứa phải là số nguyên không âm")
    for i in range(n):
        if not isinstance(weights[i], int) or weights[i] < 0:
            raise ValueError(f"Khối lượng món {i} phải là số nguyên không âm")

    #Khởi tạo ma trận (n + 1) x (capacity + 1), toàn số 0
    F = [None] * (n + 1)
    for i in range(n + 1):
        F[i] = [0] * (capacity + 1)

    #Điền ma trận theo từng hàng
    for i in range(1, n + 1):
        a = weights[i - 1]
        c = values[i - 1]
        for w in range(capacity + 1):
            F[i][w] = F[i - 1][w]                            # không lấy món i
            if a <= w and F[i - 1][w - a] + c > F[i][w]:    # lấy món i nếu lợi hơn
                F[i][w] = F[i - 1][w - a] + c

    chosen, count = _trace_back(F, weights, n, capacity)
    return F[n][capacity], chosen, count, F


# ------------------- Nội bộ -------------------

def _trace_back(F, weights, n, capacity):
    """
    Truy vết từ ô F[n][capacity] đi ngược lên:
    ô khác ô ngay trên nghĩa là có lấy món đó, khi đó lùi sang trái a_i cột.
    """
    chosen = [None] * (n if n > 0 else 1)
    count = 0
    w = capacity

    for i in range(n, 0, -1):
        if F[i][w] != F[i - 1][w]:
            chosen[count] = i - 1
            count += 1
            w -= weights[i - 1]

    #Truy vết cho ra chỉ số giảm dần, đảo lại thành tăng dần
    left = 0
    right = count - 1
    while left < right:
        temp = chosen[left]
        chosen[left] = chosen[right]
        chosen[right] = temp
        left += 1
        right -= 1

    return chosen, count
