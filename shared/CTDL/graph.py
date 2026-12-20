import math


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
        if isinstance(vertex_count, bool) or not isinstance(vertex_count, int) or vertex_count < 0:
            raise ValueError("Số đỉnh phải là số nguyên không âm")
        self._n = vertex_count
        self._heads = [None] * vertex_count          # mảng tĩnh các đầu danh sách kề
        self._out_degree = [0] * vertex_count        # số cung đi ra từ mỗi đỉnh
        self._edge_count = 0                         # số cạnh (con đường)
        self._arc_count = 0                          # số cung (chiều đi được)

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

        if isinstance(weight, bool) or not isinstance(weight, (int, float)) or not math.isfinite(weight):
            raise ValueError("Trọng số cạnh phải là số hữu hạn")

        #Edge case
        if u == v:
            raise ValueError("Không cho phép cạnh từ một đỉnh tới chính nó")

        edge = self._find_edge(u, v)

        #Cạnh mới
        if edge is None:
            edge = Edge(u, v, weight)
            self._edge_count += 1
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

    def weight(self, u, v):
        """
        Trọng số khi đi từ u tới v, kể cả khi cạnh đang bị chặn.
        Không có chiều u -> v thì trả về None. O(bậc của u)
        """
        self._check_vertex(u)
        self._check_vertex(v)

        arc = self._find_arc(u, v)
        if arc is None:
            return None
        return arc.edge.weight

    def has_edge(self, u, v):
        """
        Có đi được từ u tới v trực tiếp không (kể cả khi cạnh đang bị chặn). O(bậc của u)
        """
        self._check_vertex(u)
        self._check_vertex(v)
        return self._find_arc(u, v) is not None

    def vertex_count(self):
        return self._n

    def edge_count(self):
        """
        Số cạnh (con đường). Đường hai chiều vẫn tính là 1 cạnh.
        """
        return self._edge_count

    def arc_count(self):
        """
        Số cung (chiều đi được). Đường hai chiều tính là 2 cung.
        """
        return self._arc_count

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

    def is_blocked(self, u, v):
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
        self._arc_count += 1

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

    def _check_vertex(self, u):
        if u < 0 or u >= self._n:
            raise IndexError(f"Đỉnh {u} không tồn tại (0..{self._n - 1})")

    # ------------------- Hiển thị (demo) -------------------

    def edges_string(self):
        """
        Mỗi cạnh một dòng. Ví dụ "0 - 2 (1)" là đường hai chiều, "4 -> 0 (7)" là đường một chiều
        """
        text = ""
        for u in range(self._n):
            arc = self._heads[u]
            while arc is not None:
                edge = arc.edge
                #In mỗi cạnh đúng một lần, tại đỉnh đầu lúc tạo
                if edge.u == u:
                    sign = " - " if edge.two_way else " -> "
                    text += f"{edge.u}{sign}{edge.v} ({edge.weight})"
                    if edge.blocked:
                        text += " [chặn]"
                    text += "\n"
                arc = arc.next
        return text

    def __str__(self):
        """
        Danh sách kề, mỗi đỉnh một dòng. Ví dụ "0: -> 2 (1), -> 1 (4) [chặn]"
        """
        text = ""
        for u in range(self._n):
            text += f"{u}: "
            arc = self._heads[u]
            if arc is None:
                text += "-"
            while arc is not None:
                text += f"-> {arc.to} ({arc.edge.weight})"
                if arc.edge.blocked:
                    text += " [chặn]"
                if arc.next is not None:
                    text += ", "
                arc = arc.next
            text += "\n"
        return text


# ============================== TEST ==============================

if __name__ == "__main__":
    g = Graph(5)
    test = [(0, 1, 4), (0, 2, 1), (2, 1, 2), (1, 3, 1), (2, 3, 5), (3, 4, 3)]
    for i in range(6):
        u, v, w = test[i]
        g.add_edge(u, v, w)
    g.add_edge(4, 0, 7, two_way=False)    # một đường một chiều 4 -> 0

    while True:
        print("\n========== MENU ==========")
        print("1. Thêm đường hai chiều (add_edge)")
        print("2. Thêm đường một chiều (add_edge, two_way=False)")
        print("3. Xem các đỉnh đi tới được từ một đỉnh (neighbors)")
        print("4. Xem trọng số khi đi từ u tới v (weight)")
        print("5. Chặn tạm một đường (block_edge)")
        print("6. Bỏ chặn một đường (unblock_edge)")
        print("7. Bỏ chặn tất cả (clear_blocks)")
        print("8. Đếm số đỉnh, số cạnh, số cung")
        print("9. In danh sách kề")
        print("10. In danh sách cạnh")
        print("0. Thoát")

        try:
            choice = int(input("Chọn: "))

            if choice == 1 or choice == 2:
                u = int(input("Đỉnh đầu u: "))
                v = int(input("Đỉnh cuối v: "))
                w = float(input("Trọng số: "))
                try:
                    g.add_edge(u, v, w, two_way=(choice == 1))
                    print(g.edges_string(), end="")
                except ValueError as e:
                    print(f"Không thêm được: {e}")
            elif choice == 3:
                u = int(input("Đỉnh: "))
                pairs, n = g.neighbors(u)
                text = ""
                for i in range(n):
                    text += f"{pairs[i][0]} ({pairs[i][1]})  "
                print(f"Đi tới được: {text if n > 0 else 'không có'}")
            elif choice == 4:
                u = int(input("Đỉnh đầu u: "))
                v = int(input("Đỉnh cuối v: "))
                print(f"Trọng số: {g.weight(u, v)}")
            elif choice == 5 or choice == 6:
                u = int(input("Đỉnh u: "))
                v = int(input("Đỉnh v: "))
                if choice == 5:
                    found = g.block_edge(u, v)
                else:
                    found = g.unblock_edge(u, v)
                print("Xong" if found else "Không có đường này")
                print(g.edges_string(), end="")
            elif choice == 7:
                g.clear_blocks()
                print(g.edges_string(), end="")
            elif choice == 8:
                print(f"Số đỉnh: {g.vertex_count()}, số cạnh: {g.edge_count()}, số cung: {g.arc_count()}")
            elif choice == 9:
                print(g, end="")
            elif choice == 10:
                print(g.edges_string(), end="")
            elif choice == 0:
                break
            else:
                print("Lựa chọn không hợp lệ!")

        except ValueError:
            print("Giá trị không hợp lệ!")
        except IndexError as e:
            print(e)