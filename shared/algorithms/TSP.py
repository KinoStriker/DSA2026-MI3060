INF = float("inf")


# ------------------- TSP -------------------

def nearest_neighbor_route(cost, m, start, end):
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


# ------------------- Hiển thị (demo) -------------------

def route_string(route, count):
    """
    Ví dụ "0 -> 2 -> 1 -> 0"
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


# ============================== TEST ==============================

if __name__ == "__main__":
    m = 5
    cost = [None] * m
    cost[0] = [0, 4, 1, 5, 8]
    cost[1] = [4, 0, 2, 1, 4]
    cost[2] = [1, 2, 0, 3, 6]
    cost[3] = [5, 1, 3, 0, 3]
    cost[4] = [7, 4, 6, 3, 0]

    while True:
        print("\n========== MENU ==========")
        print("1. Đi một vòng từ một điểm rồi quay về điểm đó")
        print("2. Xuất phát ở một điểm, kết thúc ở điểm khác (định tuyến lại)")
        print("3. In ma trận chi phí")
        print("0. Thoát")

        try:
            choice = int(input("Chọn: "))

            if choice == 1 or choice == 2:
                start = int(input("Điểm xuất phát: "))
                end = start if choice == 1 else int(input("Điểm kết thúc: "))
                route, count, total = nearest_neighbor_route(cost, m, start, end)
                if route is None:
                    print("Bị kẹt: có điểm không đi tới được")
                else:
                    print(f"{route_string(route, count)}  (tổng {total})")
            elif choice == 3:
                print(matrix_string(cost, m), end="")
            elif choice == 0:
                break
            else:
                print("Lựa chọn không hợp lệ!")

        except ValueError:
            print("Giá trị không hợp lệ!")
        except IndexError as e:
            print(e)