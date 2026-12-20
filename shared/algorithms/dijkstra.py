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
