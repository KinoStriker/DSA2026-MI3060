class Leg:
    """
    Một chặng: đi từ quận from_code tới quận to_code theo đường ngắn nhất.

    - path, path_count : các quận đi qua, kể cả hai đầu, ví dụ HD -> TX -> DD -> HK
    - km               : độ dài chặng
    Chặng có from_code == to_code (giao ngay tại chỗ) thì path chỉ có một quận, km = 0.
    """

    def __init__(self, from_code, to_code, path, path_count, km):
        self.from_code = from_code
        self.to_code = to_code
        self.path = path
        self.path_count = path_count
        self.km = km

    # ------------------- Hiển thị -------------------

    def __str__(self):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
        """
        Ví dụ "HD -> TX -> DD -> HK (11.7 km)"
        """
        text = ""
        for i in range(self.path_count):
            if i > 0:
                text += " -> "
            text += self.path[i]
        return text + f" ({self.km:g} km)"


class Route:
    """
    Lộ trình delivery tính cho một chuyến, hoặc cho phần còn lại của chuyến khi đổi hướng.

    - start, hub                     : nơi xuất phát và nơi về cuối cùng
    - stops, stop_count              : các quận giao hàng theo thứ tự ghé
    - legs                           : legs[i] là chặng đi tới stops[i]
    - back                           : chặng cuối, từ quận giao cuối cùng về hub
    - total_km                       : tổng quãng đường, kể cả chặng về
    - unreachable, unreachable_count : các quận không tới được, hoặc tới rồi không về được hub

    Cách top dùng: lần lượt i = 0, 1, ...: đi theo legs[i], tới stops[i] thì giao các đơn ở đó;
    giao xong hết thì đi theo back để về hub.
    """

    def __init__(self, start, hub, stops, stop_count, legs, back, total_km,
                 unreachable, unreachable_count):
        self.start = start
        self.hub = hub
        self.stops = stops
        self.stop_count = stop_count
        self.legs = legs
        self.back = back
        self.total_km = total_km
        self.unreachable = unreachable
        self.unreachable_count = unreachable_count

    # ------------------- Hiển thị -------------------

    def __str__(self):  # KHÔNG CẦN THIẾT PHẢI ĐỂ Ý, VÌ LÀ PHỤ TRỢ
        """
        Ví dụ:
        Thứ tự giao: CG, BD, HK, DD, TX (tổng 19 km)
          Tới CG  : CG (0 km)
          Tới BD  : CG -> BD (4 km)
          ...
          Về hub  : TX -> CG (5.5 km)
        """
        #Dòng đầu: thứ tự giao và tổng quãng đường
        if self.stop_count == 0:
            text = "Không có quận nào để giao"
        else:
            text = "Thứ tự giao: "
            for i in range(self.stop_count):
                if i > 0:
                    text += ", "
                text += self.stops[i]
        text += f" (tổng {self.total_km:g} km)\n"

        #Từng chặng
        for i in range(self.stop_count):
            text += f"  Tới {self.stops[i]:<4}: {self.legs[i]}\n"
        text += f"  Về hub  : {self.back}"

        #Các quận phải bỏ lại
        if self.unreachable_count > 0:
            text += "\nKhông tới được (hoặc không về được hub): "
            for i in range(self.unreachable_count):
                if i > 0:
                    text += ", "
                text += self.unreachable[i]
        return text
