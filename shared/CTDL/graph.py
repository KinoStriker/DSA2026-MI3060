class Edge:
    def __init__(self, u, v, weight):
        self.u = u                  # đỉnh đầu (lúc tạo)
        self.v = v                  # đỉnh cuối (lúc tạo)
        self.weight = weight        # trọng số, lưu đúng một chỗ cho cả hai chiều
        self.two_way = False        # đi được cả v -> u hay không
        self.blocked = False        # đang bị chặn tạm thời hay không


class ArcNode:
    def __init__(self, to, edge):
        self.to = to                # đỉnh đi tới
        self.edge = edge            # cạnh mà cung này thuộc về
        self.next = None


class Graph:
    """
    Đồ thị có hướng, có trọng số, lưu bằng danh sách kề.

    - Các đỉnh được đánh số 0, 1, ..., n - 1; số đỉnh cố định khi tạo.
    - Mỗi con đường là một Edge, giữ trọng số duy nhất của cạnh.
    - Mảng heads (coi như mảng tĩnh): heads[u] là đầu danh sách các cung đi ra từ u.
      Mỗi cung là một ArcNode trỏ tới Edge của nó.
    - Đường một chiều u -> v: chỉ có cung trong danh sách của u.
      Đường hai chiều: có cung ở cả hai đầu, cùng trỏ tới một Edge,
      nên hai chiều luôn có cùng trọng số.
    - Mỗi cặp đỉnh có tối đa một cạnh. Không có cạnh từ một đỉnh tới chính nó.
    - Cạnh có thể bị chặn tạm thời: vẫn nằm trong đồ thị nhưng neighbors() bỏ qua.
    """

    def __init__(self, vertex_count):
        self._n = vertex_count
        self._heads = [None] * vertex_count          # mảng tĩnh các đầu danh sách kề
        self._out_degree = [0] * vertex_count        # số cung đi ra từ mỗi đỉnh

    # ------------------- TSP: dựng đồ thị -------------------

    def add_edge(self, u, v, weight, two_way=True):
        """
        Thêm đường u - v. two_way=True: hai chiều; False: chỉ một chiều u -> v. O(bậc của u + bậc của v)
        Nếu giữa u và v đã có cạnh:
          - cùng trọng số: chỉ thêm chiều còn thiếu (ví dụ một chiều thành hai chiều);
          - khác trọng số: báo lỗi, vì mỗi cạnh chỉ có một trọng số.
        """
        self._check_vertex(u)
        self._check_vertex(v)

        #Edge case
        if u == v:
            raise ValueError("Không cho phép cạnh từ một đỉnh tới chính nó")

        edge = self._find_edge(u, v)

        #Cạnh mới
        if edge is None:
            edge = Edge(u, v, weight)
        #Cạnh đã có: trọng số phải giữ nguyên
        elif edge.weight != weight:
            raise ValueError(f"Cạnh {u} - {v} đã có trọng số {edge.weight}, mỗi cạnh chỉ có một trọng số")

        #Thêm các chiều còn thiếu
        if self._find_arc(u, v) is None:
            self._add_arc(u, v, edge)
        if two_way and self._find_arc(v, u) is None:
            self._add_arc(v, u, edge)

        #Cạnh đi được cả hai chiều khi có cung ở cả hai đầu
        edge.two_way = self._find_arc(v, u) is not None and self._find_arc(u, v) is not None

    # ------------------- TSP: Dijkstra và lộ trình -------------------

    def neighbors(self, u):
        """
        Các đỉnh đi tới được từ u qua những cạnh không bị chặn. O(bậc của u)
        Trả về (mảng các cặp (đỉnh kề, trọng số), số cặp).
        """
        self._check_vertex(u)

        #Cấp phát mảng vừa đủ cho mọi cung đi ra từ u
        size = self._out_degree[u]
        result = [None] * (size if size > 0 else 1)
        count = 0

        #Duyệt danh sách kề, bỏ qua cạnh bị chặn
        arc = self._heads[u]
        while arc is not None:
            if not arc.edge.blocked:
                result[count] = (arc.to, arc.edge.weight)
                count += 1
            arc = arc.next

        return result, count

    def vertex_count(self):
        return self._n

    # ------------------- TSP: chặn đường tạm thời (định tuyến lại 2.3.1) -------------------

    def block_edge(self, u, v):
        """
        Chặn tạm cạnh giữa u và v (mọi chiều). Trả về True nếu có cạnh để chặn. O(bậc của u + bậc của v)
        """
        return self._set_blocked(u, v, True)

    def unblock_edge(self, u, v):
        """
        Bỏ chặn cạnh giữa u và v. Trả về True nếu có cạnh để bỏ chặn. O(bậc của u + bậc của v)
        """
        return self._set_blocked(u, v, False)

    def is_blocked(self, u, v):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
        """
        Cạnh giữa u và v có đang bị chặn không; không có cạnh thì trả về False. O(bậc của u + bậc của v)
        """
        self._check_vertex(u)
        self._check_vertex(v)

        edge = self._find_edge(u, v)
        return edge is not None and edge.blocked

    def clear_blocks(self):
        """
        Bỏ chặn mọi cạnh, dùng khi hết ca. O(số đỉnh + số cung)
        """
        for u in range(self._n):
            arc = self._heads[u]
            while arc is not None:
                arc.edge.blocked = False
                arc = arc.next

    # ------------------- Nội bộ -------------------

    def _add_arc(self, u, v, edge):
        """
        Chèn cung u -> v vào đầu danh sách kề của u
        """
        new_arc = ArcNode(v, edge)
        new_arc.next = self._heads[u]
        self._heads[u] = new_arc
        self._out_degree[u] += 1

    def _find_arc(self, u, v):
        """
        Tìm cung u -> v trong danh sách kề của u; không có thì trả về None
        """
        arc = self._heads[u]
        while arc is not None:
            if arc.to == v:
                return arc
            arc = arc.next
        return None

    def _find_edge(self, u, v):
        """
        Tìm cạnh giữa u và v theo chiều nào cũng được; không có thì trả về None
        """
        arc = self._find_arc(u, v)
        if arc is not None:
            return arc.edge

        arc = self._find_arc(v, u)
        if arc is not None:
            return arc.edge

        return None

    def _set_blocked(self, u, v, value):
        self._check_vertex(u)
        self._check_vertex(v)

        edge = self._find_edge(u, v)
        if edge is None:
            return False
        edge.blocked = value
        return True

    def _check_vertex(self, u):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
        if u < 0 or u >= self._n:
            raise IndexError(f"Đỉnh {u} không tồn tại (0..{self._n - 1})")
