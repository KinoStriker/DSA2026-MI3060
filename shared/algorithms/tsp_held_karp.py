INF = float("inf")


# ------------------- TSP: láng giềng gần nhất (tham lam, gần đúng) -------------------

def nearest_neighbor_route(cost, m, start, end):         # KHÔNG DÙNG
    """
    Xếp thứ tự ghé m điểm bằng thuật toán láng giềng gần nhất (tham lam).

    - cost là ma trận m x m: cost[i][j] = chi phí đi từ i tới j (INF nếu không đi được).
    - Xuất phát ở start, ghé mọi điểm còn lại đúng một lần, kết thúc ở end:
        end == start: đi một vòng rồi quay về điểm xuất phát (bài TSP thường);
        end != start: dùng khi định tuyến lại (đang đứng ở start, cuối cùng về hub là end).
    - Mỗi bước chọn điểm chưa ghé gần điểm hiện tại nhất.
      Bằng nhau thì chọn điểm có chỉ số nhỏ hơn, nên chạy lại luôn ra cùng một kết quả.

    Trả về (route, count, total):
      route = mảng các điểm theo thứ tự đi, từ start tới end
      count = số điểm trong route
      total = tổng chi phí
    Bị kẹt (không đi tiếp được tới điểm nào) thì trả về (None, 0, INF).
    O(m^2)
    """
    #Edge case
    if start < 0 or start >= m or end < 0 or end >= m:
        raise IndexError(f"Điểm xuất phát hoặc kết thúc nằm ngoài 0..{m - 1}")

    #Khởi tạo
    visited = [False] * m
    visited[start] = True
    visited[end] = True              # điểm kết thúc để dành đi cuối cùng

    size = m + 1 if end == start else m
    route = [None] * size
    route[0] = start
    count = 1
    total = 0
    current = start

    #Số điểm phải ghé ở giữa (trừ start và end)
    middle = m - 1 if end == start else m - 2

    #Phần chính: mỗi bước đi tới điểm chưa ghé gần nhất
    for step in range(middle):
        best = -1
        best_cost = INF
        for j in range(m):
            if not visited[j] and cost[current][j] < best_cost:
                best = j
                best_cost = cost[current][j]

        #Bị kẹt: không còn điểm chưa ghé nào đi tới được
        if best == -1:
            return None, 0, INF

        visited[best] = True
        route[count] = best
        count += 1
        total += best_cost
        current = best

    #Chặng cuối: đi về điểm kết thúc
    if cost[current][end] == INF:
        return None, 0, INF
    route[count] = end
    count += 1
    total += cost[current][end]

    return route, count, total


# ------------------- TSP: Held-Karp (quy hoạch động, luôn tối ưu) -------------------

def held_karp_route(cost, m, start, end):
    """
    Xếp thứ tự ghé m điểm cho tổng chi phí nhỏ nhất, bằng quy hoạch động Held-Karp.

    - cost là ma trận m x m: cost[i][j] = chi phí đi từ i tới j (INF nếu không đi được).
    - Xuất phát ở start, ghé mọi điểm còn lại đúng một lần, kết thúc ở end:
        end == start: đi một vòng rồi quay về điểm xuất phát (bài TSP thường);
        end != start: dùng khi định tuyến lại (đang đứng ở start, cuối cùng về hub là end).
    - Đầu vào, đầu ra giống hệt nearest_neighbor_route ở trên. delivery đang dùng hàm này.

    Trả về (route, count, total):
      route = mảng các điểm theo thứ tự đi, từ start tới end
      count = số điểm trong route
      total = tổng chi phí nhỏ nhất
    Không có thứ tự nào đi được thì trả về (None, 0, INF).
    O(k^2 * 2^k) thời gian, O(k * 2^k) bộ nhớ, k là số điểm ở giữa (trừ start và end)
    """
    mids, k, g, prev = fill_table(cost, m, start, end)

    #Edge case: không có điểm nào ở giữa, đi thẳng từ start tới end
    if k == 0:
        if cost[start][end] == INF:
            return None, 0, INF
        route = [None] * 2
        route[0] = start
        route[1] = end
        return route, 2, cost[start][end]

    #Đóng lộ trình: điểm giữa nào đi tiếp tới end rẻ nhất
    full = (1 << k) - 1               # tập có đủ k điểm giữa
    best = -1
    total = INF
    for j in range(k):
        c = g[full * k + j] + cost[mids[j]][end]
        if c < total:
            total = c
            best = j

    #Không có thứ tự nào đi được
    if best == -1:
        return None, 0, INF

    #Truy vết: từ điểm giữa cuối cùng lần ngược về đầu
    count = k + 2
    route = [None] * count
    route[0] = start
    route[count - 1] = end
    S = full
    j = best
    pos = k
    while j != -1:
        route[pos] = mids[j]
        i = prev[S * k + j]
        S = S - (1 << j)
        j = i
        pos -= 1

    return route, count, total


def fill_table(cost, m, start, end):
    """
    Lập bảng g của Held-Karp.

    - mids: các điểm phải ghé ở giữa (trừ start và end), có k điểm.
    - Một tập S các điểm giữa lưu bằng một số nguyên: bit thứ j bằng 1 nghĩa là mids[j] thuộc S.
    - g[S][j] = chi phí nhỏ nhất đi từ start, ghé đúng các điểm trong S, dừng ở mids[j]:
        g[{j}][j] = cost[start][mids[j]]
        g[S][j]   = min( g[S bỏ j][i] + cost[mids[i]][mids[j]] ), i thuộc S và i khác j
    - prev[S][j] = i cho giá trị nhỏ nhất, để truy vết; -1 nếu S chỉ có j.
    Hai bảng là mảng tĩnh 2^k * k ô, ô (S, j) nằm ở chỉ số S * k + j.
    Trả về (mids, k, g, prev).
    """
    #Edge case
    if start < 0 or start >= m or end < 0 or end >= m:
        raise IndexError(f"Điểm xuất phát hoặc kết thúc nằm ngoài 0..{m - 1}")

    #Các điểm phải ghé ở giữa
    k = m - 1 if end == start else m - 2
    mids = [0] * (k if k > 0 else 1)
    n = 0
    for p in range(m):
        if p != start and p != end:
            mids[n] = p
            n += 1

    size = 1 << k                     # số tập con của các điểm giữa
    g = [INF] * (size * k if k > 0 else 1)
    prev = [-1] * (size * k if k > 0 else 1)

    #Tập có 1 điểm: đi thẳng từ start
    for j in range(k):
        g[(1 << j) * k + j] = cost[start][mids[j]]

    #Phần chính: tập tăng dần, mỗi ô thử mọi điểm i có thể đứng ngay trước j
    for S in range(1, size):
        for j in range(k):
            #j phải thuộc S, và tập 1 điểm đã có ở trên
            if ((S >> j) & 1) == 0 or S == (1 << j):
                continue
            rest = S - (1 << j)       # S bỏ j
            for i in range(k):
                if ((rest >> i) & 1) == 1:
                    c = g[rest * k + i] + cost[mids[i]][mids[j]]
                    if c < g[S * k + j]:
                        g[S * k + j] = c
                        prev[S * k + j] = i

    return mids, k, g, prev


# ------------------- Hiển thị (demo) -------------------

def route_string(route, count):
    """
    Ví dụ "0 -> 2 -> 3 -> 1 -> 0"
    """
    text = ""
    for i in range(count):
        if i > 0:
            text += " -> "
        text += str(route[i])
    return text


def matrix_string(cost, m):
    """
    Ma trận chi phí, ô không đi được in là "-"
    """
    text = "     "
    for j in range(m):
        text += f"{j:>6}"
    text += "\n"
    for i in range(m):
        text += f"{i:>3}  "
        for j in range(m):
            text += f"{'-' if cost[i][j] == INF else cost[i][j]:>6}"
        text += "\n"
    return text


def table_string(mids, k, g):
    """
    In bảng g theo từng tầng (số điểm trong S), giống khi chạy tay.
    Ví dụ dòng "g({1, 2}, 2) = 7.7"
    """
    text = ""
    for layer in range(1, k + 1):
        text += f"Tầng {layer}:\n"
        for S in range(1, 1 << k):
            #Đếm số điểm trong S
            size = 0
            for b in range(k):
                if ((S >> b) & 1) == 1:
                    size += 1
            if size != layer:
                continue

            #Viết S thành {a, b, ...}
            name = "{"
            first = True
            for b in range(k):
                if ((S >> b) & 1) == 1:
                    if not first:
                        name += ", "
                    name += str(mids[b])
                    first = False
            name += "}"

            for j in range(k):
                if ((S >> j) & 1) == 1:
                    value = "-" if g[S * k + j] == INF else f"{g[S * k + j]:.1f}"
                    text += f"  g({name}, {mids[j]}) = {value}\n"
    return text


# ============================== TEST ==============================

if __name__ == "__main__":
    #Ví dụ chạy tay trên bản đồ Hà Nội: 0 = CG (hub), 1 = NTL, 2 = TX, 3 = HD
    #Chi phí là đường ngắn nhất (km); CG - HD không có đường thẳng, đi vòng qua NTL
    m = 4
    cost = [None] * m
    cost[0] = [0, 3.5, 4.0, 8.5]
    cost[1] = [3.5, 0, 4.2, 5.0]
    cost[2] = [4.0, 4.2, 0, 5.5]
    cost[3] = [8.5, 5.0, 5.5, 0]

    while True:
        print("\n========== MENU ==========")
        print("1. Đi một vòng từ một điểm rồi quay về điểm đó")
        print("2. Xuất phát ở một điểm, kết thúc ở điểm khác (định tuyến lại)")
        print("3. In ma trận chi phí")
        print("4. In bảng g của Held-Karp (để chạy tay)")
        print("0. Thoát")

        try:
            choice = int(input("Chọn: "))

            if choice == 1 or choice == 2:
                start = int(input("Điểm xuất phát: "))
                end = start if choice == 1 else int(input("Điểm kết thúc: "))

                #So sánh hai thuật toán trên cùng ma trận
                route, count, total = nearest_neighbor_route(cost, m, start, end)
                if route is None:
                    print("Láng giềng gần nhất: bị kẹt")
                else:
                    print(f"Láng giềng gần nhất: {route_string(route, count)}  (tổng {total:.1f})")

                route, count, total = held_karp_route(cost, m, start, end)
                if route is None:
                    print("Held-Karp          : không có thứ tự nào đi được")
                else:
                    print(f"Held-Karp          : {route_string(route, count)}  (tổng {total:.1f})")
            elif choice == 3:
                print(matrix_string(cost, m), end="")
            elif choice == 4:
                start = int(input("Điểm xuất phát (đi một vòng): "))
                mids, k, g, prev = fill_table(cost, m, start, start)
                print(table_string(mids, k, g), end="")
            elif choice == 0:
                break
            else:
                print("Lựa chọn không hợp lệ!")

        except ValueError:
            print("Giá trị không hợp lệ!")
        except IndexError as e:
            print(e)
