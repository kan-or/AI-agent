"""Tạo database SQLite cho agent chi tiêu.

Cách dùng:
    python seed.py            # tạo expenses.db với dữ liệu MẪU (khoảng 90 ngày gần nhất)
    python seed.py --empty    # tạo expenses.db rỗng để bạn tự ghi chi tiêu thật
"""
import random
import sqlite3
import sys
from datetime import date, timedelta

DB_PATH = "expenses.db"

SCHEMA = """
CREATE TABLE expenses (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    date     TEXT    NOT NULL,   -- định dạng YYYY-MM-DD
    amount   INTEGER NOT NULL,   -- số tiền, đơn vị VND
    category TEXT    NOT NULL,   -- ví dụ: Ăn uống, Đi lại, Học tập...
    note     TEXT                -- ghi chú ngắn
)
"""

# (danh mục, ghi chú, khoảng tiền thấp nhất, cao nhất, xác suất xảy ra mỗi ngày)
SAMPLE_RULES = [
    ("Ăn uống", "Cơm phần", 25000, 40000, 0.9),
    ("Ăn uống", "Cà phê / trà sữa", 20000, 45000, 0.4),
    ("Ăn uống", "Ăn vặt", 10000, 30000, 0.3),
    ("Đi lại", "Xăng xe", 40000, 80000, 0.15),
    ("Học tập", "Photo tài liệu / sách", 15000, 120000, 0.08),
    ("Giải trí", "Xem phim / game", 50000, 150000, 0.07),
    ("Sinh hoạt", "Đồ dùng cá nhân", 20000, 200000, 0.1),
]


def main() -> None:
    empty = "--empty" in sys.argv
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DROP TABLE IF EXISTS expenses")
    conn.execute(SCHEMA)

    if not empty:
        random.seed(42)  # cố định để lần nào chạy cũng ra cùng dữ liệu
        today = date.today()
        rows = []
        for offset in range(90):
            day = today - timedelta(days=offset)
            for category, note, low, high, prob in SAMPLE_RULES:
                if random.random() < prob:
                    amount = random.randrange(low, high + 1, 1000)
                    rows.append((day.isoformat(), amount, category, note))
        conn.executemany(
            "INSERT INTO expenses (date, amount, category, note) VALUES (?, ?, ?, ?)", rows
        )
        print(f"Đã tạo {DB_PATH} với {len(rows)} khoản chi MẪU.")
    else:
        print(f"Đã tạo {DB_PATH} rỗng.")

    conn.commit()
    conn.close()


if __name__ == "__main__":
    main()
