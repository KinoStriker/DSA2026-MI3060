INF = float("inf")


# ------------------- TSP: Held-Karp (quy hoạch động, luôn tối ưu) -------------------

def held_karp_route(cost, m, start, end):
    """
    Xếp thứ tự ghé m điểm cho tổng chi phí nhỏ nhất, bằng quy hoạch động Held-Karp.

    - cost là ma trận m x m: cost[i][j] = chi phí đi từ i tới j (INF nếu không đi được).
    - Xuất phát ở start, ghé mọi điểm còn lại đúng một lần, kết thúc ở end:
        end == start: đi một vòng rồi quay về điểm xuất phát (bài TSP thường);
        end != start: dùng khi định tuyến lại (đang đứng ở start, cuối cùng về hub là end).
    - delivery đang dùng hàm này.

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
