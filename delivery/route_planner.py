from shared.CTDL.graph import Graph
from shared.CTDL.hashtable import HashTable
from shared.algorithms.dijkstra import INF, dijkstra, build_path
from shared.algorithms.tsp_held_karp import held_karp_route
from delivery.route import Leg, Route


class RoutePlanner:
    """
    Bộ xếp lộ trình: giữ bản đồ và tính đường đi cho shipper.

    - _graph    : Graph có hướng; mỗi quận là một đỉnh, mỗi con đường là một cạnh (độ dài km)
    - _index_of : HashTable mã quận -> chỉ số đỉnh (ví dụ "CG" -> 0)
    - _codes    : mảng tĩnh chỉ số đỉnh -> mã quận
    - _roads    : các con đường như lúc nhận, để in bản đồ

    Chỉ nhận dữ liệu và trả về Route: không hỏi người dùng, không đổi trạng thái đơn.
    top quyết định khi nào xếp lại lộ trình (đổi hướng), delivery chỉ lo tính.

    Thông số do top truyền vào:
      district_codes, district_count : các mã quận
      roads, road_count              : các con đường, mỗi đường là (từ, tới, km, hai_chiều)
      hub                            : mã quận của hub, nơi xe xuất phát và quay về
    """

    def __init__(self, district_codes, district_count, roads, road_count, hub):
        #Edge case
        if district_count <= 0:
            raise ValueError("Cần ít nhất một quận")

        #Mã quận <-> chỉ số đỉnh
        self._index_of = HashTable()
        self._codes = [None] * district_count
        for i in range(district_count):
            code = district_codes[i]
            if self._index_of.contains(code):
                raise ValueError(f"Mã quận {code} bị lặp")
            self._index_of.put(code, i)
            self._codes[i] = code

        #Hub phải có trên bản đồ
        if not self._index_of.contains(hub):
            raise ValueError(f"Hub {hub} không có trên bản đồ")
        self._hub = hub
        self._hub_index = self._index_of.get(hub)

        #Dựng đồ thị có hướng từ danh sách đường
        self._graph = Graph(district_count)
        self._roads = [None] * (road_count if road_count > 0 else 1)
        self._road_count = road_count
        for i in range(road_count):
            a, b, km, two_way = roads[i]
            if not isinstance(km, (int, float)) or not (km > 0):
                raise ValueError(f"Đường {a} - {b}: độ dài phải là số lớn hơn 0")
            u = self._index(a)
            v = self._index(b)
            try:
                self._graph.add_edge(u, v, km, two_way)
            except ValueError as e:
                raise ValueError(f"Đường {a} - {b}: {e}")
            self._roads[i] = roads[i]

    # ------------------- Bước 3: Xếp lộ trình -------------------

    def plan_route(self, stops, stop_count, start=None):
        """
        Xếp lộ trình: từ start (mặc định là hub) ghé mọi quận trong stops rồi về hub.
        1. Chia quận: trùng start thì giao ngay, trùng hub thì giao lúc về, còn lại là điểm phải tới
        2. Dijkstra từ từng điểm: ra đường ngắn nhất tới mọi quận, chính là c_ij của TSP.
           Quận không tới được, hoặc tới rồi không về được hub, bị bỏ ra (ghi vào unreachable)
        3. TSP bằng Held-Karp (quy hoạch động) trên ma trận c_ij: ra thứ tự ghé ngắn nhất
        4. Mở từng chặng thành đường đi chi tiết qua các quận ở giữa (build_path)
        Đổi hướng: top chặn đường hỏng rồi gọi lại hàm này với start = quận đang đứng
        và stops = các quận chưa giao.
        Trả về Route. Quận lạ, hoặc từ start không về được hub, thì báo ValueError.
        O(m (V + E) log E + m^2 * 2^m), m là số điểm
        """
        #Edge case: mặc định xuất phát từ hub
        if start is None:
            start = self._hub
        s = self._index(start)
        h = self._hub_index

        #1. Chia quận, bỏ quận lặp lại
        at_start = False                      # có quận giao ngay tại start
        at_hub = False                        # có quận giao lúc về tới hub (khi start khác hub)
        middle = [0] * (stop_count if stop_count > 0 else 1)
        k = 0
        seen = HashTable()
        for i in range(stop_count):
            v = self._index(stops[i])
            if seen.contains(v):
                continue
            seen.put(v, True)
            if v == s:
                at_start = True
            elif v == h:
                at_hub = True
            else:
                middle[k] = v
                k += 1

        #2. Dijkstra từ start; không về được hub thì không xếp được gì
        dist_s, prev_s = dijkstra(self._graph, s)
        if dist_s[h] == INF:
            raise ValueError(f"Từ {start} không có đường về hub {self._hub}")

        #   Các điểm của TSP: start, các quận ở giữa còn đi được, hub (nếu start khác hub)
        point = [0] * (k + 2)                 # chỉ số đỉnh của từng điểm
        dist = [None] * (k + 2)               # dist[i]: kết quả Dijkstra từ điểm i
        prev = [None] * (k + 2)
        point[0] = s
        dist[0] = dist_s
        prev[0] = prev_s
        m = 1

        unreachable = [None] * (k if k > 0 else 1)
        unreachable_count = 0
        for i in range(k):
            v = middle[i]
            d, p = dijkstra(self._graph, v)
            #Không tới được từ start, hoặc tới rồi không về được hub
            if dist_s[v] == INF or d[h] == INF:
                unreachable[unreachable_count] = self._codes[v]
                unreachable_count += 1
                continue
            point[m] = v
            dist[m] = d
            prev[m] = p
            m += 1

        if s != h:
            d, p = dijkstra(self._graph, h)
            point[m] = h
            dist[m] = d
            prev[m] = p
            m += 1

        #3. TSP trên ma trận đường ngắn nhất
        cost = self._cost_matrix(point, dist, m)
        end = 0 if s == h else m - 1
        visit, count, total = held_karp_route(cost, m, 0, end)
        if visit is None:
            raise ValueError("Không có thứ tự nào ghé hết các quận rồi về hub: đường một chiều hoặc bị chặn")

        #4. Mở từng chặng, gói thành Route
        size = (count - 2) + (1 if at_start else 0) + (1 if at_hub else 0)
        stop_codes = [None] * (size if size > 0 else 1)
        legs = [None] * (size if size > 0 else 1)
        n = 0

        #Giao ngay tại start: chặng đứng yên
        if at_start:
            stop_codes[n] = start
            legs[n] = self._make_leg(0, 0, point, dist, prev)
            n += 1

        #Các quận ở giữa theo thứ tự TSP
        for t in range(1, count - 1):
            stop_codes[n] = self._codes[point[visit[t]]]
            legs[n] = self._make_leg(visit[t - 1], visit[t], point, dist, prev)
            n += 1

        #Chặng cuối về hub
        last = self._make_leg(visit[count - 2], visit[count - 1], point, dist, prev)
        if at_hub:
            stop_codes[n] = self._hub
            legs[n] = last
            n += 1
            back = self._make_leg(end, end, point, dist, prev)     # đã đứng ở hub
        else:
            back = last

        return Route(start, self._hub, stop_codes, n, legs, back, total,
                     unreachable, unreachable_count)

    # ------------------- Đổi hướng (top gọi khi gặp đường hỏng) -------------------

    def block_road(self, a, b):
        """
        Chặn tạm đường giữa quận a và quận b, cả hai chiều.
        Trả về False nếu hai quận không có đường nối trực tiếp.
        """
        return self._graph.block_edge(self._index(a), self._index(b))

    def unblock_road(self, a, b):
        """
        Bỏ chặn đường giữa a và b. Trả về False nếu không có đường nối trực tiếp.
        """
        return self._graph.unblock_edge(self._index(a), self._index(b))

    def is_blocked(self, a, b):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
        """
        Đường giữa a và b có đang bị chặn không
        """
        return self._graph.is_blocked(self._index(a), self._index(b))

    def clear_blocks(self):
        """
        Bỏ chặn mọi đường, dùng khi hết ca
        """
        self._graph.clear_blocks()

    # ------------------- Nội bộ -------------------

    def _index(self, code):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
        """
        Chỉ số đỉnh của quận; quận không có trên bản đồ thì báo ValueError
        """
        index = self._index_of.get(code)
        if index is None:
            raise ValueError(f"Quận {code} không có trên bản đồ")
        return index

    def _cost_matrix(self, point, dist, m):
        """
        Ma trận m x m cho TSP: cost[i][j] = đường ngắn nhất từ điểm i tới điểm j (INF nếu không tới được)
        """
        cost = [None] * m
        for i in range(m):
            cost[i] = [0] * m
            for j in range(m):
                cost[i][j] = dist[i][point[j]]
        return cost

    def _make_leg(self, a, b, point, dist, prev):
        """
        Chặng từ điểm a tới điểm b: dựng đường đi từ kết quả Dijkstra của điểm a
        """
        path, count = build_path(prev[a], point[a], point[b])
        return Leg(self._codes[point[a]], self._codes[point[b]],
                   self._to_codes(path, count), count, dist[a][point[b]])

    def _to_codes(self, path, count):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
        """
        Đổi mảng chỉ số đỉnh thành mảng mã quận
        """
        codes = [None] * count
        for i in range(count):
            codes[i] = self._codes[path[i]]
        return codes

    # ------------------- Hiển thị -------------------

    def roads_string(self):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
        """
        Mỗi con đường một dòng, ví dụ "CG - BD       4 km" hay "BD -> HK      3 km  (một chiều)"
        """
        text = ""
        for i in range(self._road_count):
            a, b, km, two_way = self._roads[i]
            sign = " - " if two_way else " -> "
            text += f"{a + sign + b:<12}{km:>5g} km"
            if not two_way:
                text += "  (một chiều)"
            if self.is_blocked(a, b):
                text += "  [chặn]"
            text += "\n"
        return text
