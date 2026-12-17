from shared.CTDL.heap import MinHeap

INF = float("inf")


# ------------------- TSP -------------------

def dijkstra(graph, source):
    """
    Đường đi ngắn nhất từ source tới mọi đỉnh của đồ thị có hướng, trọng số không âm.

    - Dùng MinHeap theo cách "xóa lười": khoảng cách tới một đỉnh giảm thì đẩy thêm
      cặp (khoảng cách mới, đỉnh); lấy ra cặp của đỉnh đã chốt thì bỏ qua.
    - Cạnh đang bị chặn tự được bỏ qua, vì graph.neighbors() không trả về chúng.

    Trả về (dist, prev):
      dist[v] = khoảng cách ngắn nhất từ source tới v (INF nếu không tới được)
      prev[v] = đỉnh liền trước v trên đường ngắn nhất (-1 nếu không có)
    O((V + E) log E)
    """
    n = graph.vertex_count()

    #Edge case
    if source < 0 or source >= n:
        raise IndexError(f"Đỉnh {source} không tồn tại (0..{n - 1})")

    #Khởi tạo
    dist = [INF] * n
    prev = [-1] * n
    done = [False] * n          # đỉnh đã chốt khoảng cách
    dist[source] = 0

    heap = MinHeap()
    heap.push((0, source))

    #Phần chính
    while not heap.is_empty():
        d, u = heap.pop()

        #Cặp cũ của đỉnh đã chốt: bỏ qua
        if done[u]:
            continue
        done[u] = True

        #Thử đi tiếp từ u tới từng đỉnh kề
        pairs, count = graph.neighbors(u)
        for i in range(count):
            v, w = pairs[i]
            if w < 0:
                raise ValueError("Dijkstra cần trọng số không âm")
            if not done[v] and d + w < dist[v]:
                dist[v] = d + w
                prev[v] = u
                heap.push((dist[v], v))

    return dist, prev


def shortest_path(graph, source, target):
    """
    Đường đi ngắn nhất từ source tới target.
    Trả về (cost, path, count): path là mảng các đỉnh từ source tới target, count là số đỉnh.
    Không tới được thì trả về (INF, None, 0).
    """
    #Edge case
    if target < 0 or target >= graph.vertex_count():
        raise IndexError(f"Đỉnh {target} không tồn tại (0..{graph.vertex_count() - 1})")

    dist, prev = dijkstra(graph, source)
    if dist[target] == INF:
        return INF, None, 0

    path, count = build_path(prev, source, target)
    return dist[target], path, count


def build_path(prev, source, target):
    """
    Dựng lại đường đi source -> target từ mảng prev (target phải tới được).
    Đếm số đỉnh trước, rồi ghi từ cuối mảng ngược về đầu. O(độ dài đường đi)
    Trả về (mảng các đỉnh, số đỉnh).
    """
    #Đếm số đỉnh trên đường đi
    count = 1
    v = target
    while v != source:
        v = prev[v]
        count += 1

    #Ghi ngược từ target về source
    path = [None] * count
    v = target
    for i in range(count - 1, -1, -1):
        path[i] = v
        v = prev[v]

    return path, count


# ------------------- Hiển thị (demo) -------------------

def path_string(path, count):
    """
    Ví dụ "0 -> 2 -> 1"
    """
    text = ""
    for i in range(count):
        if i > 0:
            text += " -> "
        text += str(path[i])
    return text


# ============================== TEST ==============================

if __name__ == "__main__":
    from shared.CTDL.graph import Graph

    g = Graph(5)
    test = [(0, 1, 4), (0, 2, 1), (2, 1, 2), (1, 3, 1), (2, 3, 5), (3, 4, 3)]
    for i in range(6):
        u, v, w = test[i]
        g.add_edge(u, v, w)
    g.add_edge(4, 0, 7, two_way=False)    # một đường một chiều 4 -> 0

    while True:
        print("\n========== MENU ==========")
        print("1. Đường ngắn nhất từ u tới v")
        print("2. Khoảng cách từ u tới mọi đỉnh")
        print("3. Chặn tạm một đường")
        print("4. Bỏ chặn tất cả")
        print("5. In danh sách cạnh")
        print("0. Thoát")

        try:
            choice = int(input("Chọn: "))

            if choice == 1:
                u = int(input("Từ đỉnh: "))
                v = int(input("Tới đỉnh: "))
                cost, path, count = shortest_path(g, u, v)
                if path is None:
                    print("Không có đường đi")
                else:
                    print(f"{path_string(path, count)}  (tổng {cost})")
            elif choice == 2:
                u = int(input("Từ đỉnh: "))
                dist, prev = dijkstra(g, u)
                for v in range(g.vertex_count()):
                    print(f"  tới {v}: {'không tới được' if dist[v] == INF else dist[v]}")
            elif choice == 3:
                u = int(input("Đỉnh u: "))
                v = int(input("Đỉnh v: "))
                print("Xong" if g.block_edge(u, v) else "Không có đường này")
            elif choice == 4:
                g.clear_blocks()
                print("Đã bỏ chặn tất cả")
            elif choice == 5:
                print(g.edges_string(), end="")
            elif choice == 0:
                break
            else:
                print("Lựa chọn không hợp lệ!")

        except ValueError:
            print("Giá trị không hợp lệ!")
        except IndexError as e:
            print(e)