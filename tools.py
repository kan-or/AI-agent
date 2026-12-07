"""Các công cụ (tools) mà agent được phép dùng.

Quy tắc an toàn quan trọng: agent chỉ được ĐỌC database qua run_sql
(mở ở chế độ chỉ-đọc), và chỉ được GHI qua add_expense (câu lệnh cố định).
Nhờ vậy dù mô hình viết SQL sai hoặc bị lừa, nó cũng không xóa được dữ liệu.
"""
import sqlite3
from datetime import datetime

DB_PATH = "expenses.db"
MAX_ROWS = 50  # giới hạn số dòng trả về để khỏi tốn token


def get_schema() -> str:
    """Xem cấu trúc bảng chi tiêu và danh sách các danh mục đang có.
    Hãy gọi hàm này trước khi viết SQL nếu chưa biết tên cột."""
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        schema = conn.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'expenses'"
        ).fetchone()[0]
        cats = [r[0] for r in conn.execute("SELECT DISTINCT category FROM expenses")]
        return f"{schema}\nCác danh mục đang có: {', '.join(cats) or '(chưa có)'}"
    finally:
        conn.close()


def run_sql(query: str) -> str:
    """Chạy một câu lệnh SQL SELECT (chỉ đọc) trên bảng expenses và trả về kết quả.
    Nếu SQL bị lỗi, hàm trả về thông báo lỗi để bạn sửa lại và thử tiếp.

    Args:
        query: câu lệnh SQL SELECT cho SQLite.
    """
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)  # ro = chỉ đọc
    try:
        cur = conn.execute(query)
        cols = [d[0] for d in cur.description or []]
        rows = cur.fetchmany(MAX_ROWS + 1)
        truncated = len(rows) > MAX_ROWS
        rows = rows[:MAX_ROWS]
        lines = [" | ".join(cols)] + [" | ".join(str(v) for v in r) for r in rows]
        if truncated:
            lines.append(f"... (đã cắt, chỉ hiển thị {MAX_ROWS} dòng đầu)")
        return "\n".join(lines) if rows else "(không có dòng nào)"
    except Exception as e:  # trả lỗi về cho mô hình tự sửa
        return f"LỖI SQL: {e}"
    finally:
        conn.close()


def add_expense(date: str, amount: int, category: str, note: str = "") -> str:
    """Thêm một khoản chi mới vào database.

    Args:
        date: ngày chi, định dạng YYYY-MM-DD.
        amount: số tiền, đơn vị VND, là số nguyên dương.
        category: danh mục, ưu tiên dùng lại danh mục đã có (xem get_schema).
        note: ghi chú ngắn.
    """
    try:
        datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        return "LỖI: date phải có dạng YYYY-MM-DD."
    if int(amount) <= 0:
        return "LỖI: amount phải là số dương."
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(
            "INSERT INTO expenses (date, amount, category, note) VALUES (?, ?, ?, ?)",
            (date, int(amount), category, note),
        )
        conn.commit()
        return f"Đã thêm: {date}, {int(amount):,}đ, {category}, {note}"
    finally:
        conn.close()


# Danh sách tool đưa cho mô hình, và bảng tra tên -> hàm để chạy
TOOLS = [get_schema, run_sql, add_expense]
REGISTRY = {fn.__name__: fn for fn in TOOLS}


def run_tool(name: str, args: dict) -> str:
    """Chạy tool theo tên mô hình yêu cầu."""
    fn = REGISTRY.get(name)
    if fn is None:
        return f"LỖI: không có tool tên '{name}'."
    try:
        return fn(**args)
    except Exception as e:
        return f"LỖI khi chạy {name}: {e}"
