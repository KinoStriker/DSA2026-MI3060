from top.top import Top


# ============================== MENU ==============================

if __name__ == "__main__":
    top = Top()

    while True:
        print("\n========== MENU ==========")
        print(top.status_line())
        print("1. Nhận hàng")
        print("2. Tìm lộ trình")
        print("3. Thay đổi lộ trình")
        print("4. Thống kê kết thúc ngày")
        print("0. Thoát")

        try:
            choice = int(input("Chọn: "))
        except ValueError:
            print("Lựa chọn không hợp lệ!")
            continue

        if choice == 1:
            top.receive_goods()
        elif choice == 2:
            top.find_route()
        elif choice == 3:
            top.change_route()
        elif choice == 4:
            top.end_of_day()
        elif choice == 0:
            break
        else:
            print("Lựa chọn không hợp lệ!")
