"""Agent chi tiêu: hỏi bằng tiếng Việt, agent tự xem bảng, viết SQL, chạy, sửa lỗi và trả lời.

Chạy:
    $env:GEMINI_API_KEY="khóa của bạn"     (Mac/Linux: export GEMINI_API_KEY="khóa của bạn")
    python agent.py
"""
import os
import time
from datetime import date

from google import genai
from google.genai import errors, types

import tools

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
MAX_STEPS = 8      # giới hạn số vòng lặp, tránh agent chạy mãi và tốn quota
MAX_RETRIES = 4    # số lần thử lại khi server Google bận (lỗi 5xx)

SYSTEM = f"""Bạn là trợ lý quản lý chi tiêu cá nhân. Hôm nay là {date.today().isoformat()}.
Dữ liệu nằm trong bảng SQLite 'expenses'. Số tiền tính bằng VND.
Quy tắc:
- Chưa biết cấu trúc bảng thì gọi get_schema trước.
- Muốn trả lời câu hỏi về số liệu thì phải chạy run_sql, không được đoán số.
- Nếu run_sql báo lỗi, đọc lỗi, sửa câu SQL rồi thử lại.
- Chỉ gọi add_expense khi người dùng yêu cầu rõ ràng là thêm một khoản chi.
- Tháng hiện tại chưa kết thúc. Khi so sánh với tháng trước, phải so cùng số ngày (hoặc so mức trung bình mỗi ngày) và nói rõ điều đó trong câu trả lời.
- Với add_expense, nếu người dùng không nêu ghi chú thì để note rỗng, không lặp lại danh mục.
- Trả lời ngắn gọn bằng tiếng Việt, định dạng tiền như 1.850.000đ."""


def call_model(client, history, config):
    """Gọi model, tự thử lại khi server bận (503...). Lỗi khác thì ném ra ngoài."""
    for attempt in range(MAX_RETRIES):
        try:
            return client.models.generate_content(model=MODEL, contents=history, config=config)
        except errors.ServerError as e:  # lỗi phía server, thường chỉ tạm thời
            if attempt == MAX_RETRIES - 1:
                raise
            wait = 2 * (2 ** attempt)  # 2s, 4s, 8s...
            print(f"  [server Google đang bận ({getattr(e, 'code', '5xx')}), thử lại sau {wait}s...]")
            time.sleep(wait)


def run_agent(client, history, user_text):
    """Một lượt hỏi-đáp. Đây chính là VÒNG LẶP AGENT."""
    history.append(types.Content(role="user", parts=[types.Part.from_text(text=user_text)]))

    config = types.GenerateContentConfig(
        system_instruction=SYSTEM,
        tools=tools.TOOLS,
        # Tắt chế độ tự động của SDK để chính mình điều khiển vòng lặp
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )

    for _ in range(MAX_STEPS):
        # 1. SUY NGHĨ: hỏi mô hình xem bước tiếp theo là gì
        response = call_model(client, history, config)
        history.append(response.candidates[0].content)

        # 2. Mô hình không yêu cầu tool nào nữa -> đây là câu trả lời cuối
        calls = response.function_calls
        if not calls:
            return response.text

        # 3. HÀNH ĐỘNG: chạy từng tool mô hình yêu cầu
        result_parts = []
        for call in calls:
            args = dict(call.args or {})
            print(f"  [tool] {call.name}({args})")
            result = tools.run_tool(call.name, args)
            result_parts.append(
                types.Part.from_function_response(name=call.name, response={"result": result})
            )

        # 4. QUAN SÁT: đưa kết quả tool về cho mô hình, rồi lặp lại từ bước 1
        history.append(types.Content(role="user", parts=result_parts))

    return "Mình dừng lại vì đã quá số bước cho phép. Bạn thử hỏi cụ thể hơn nhé."


def main():
    if not os.path.exists(tools.DB_PATH):
        print("Chưa có expenses.db. Hãy chạy `python seed.py` trước.")
        return
    client = genai.Client()  # tự đọc biến môi trường GEMINI_API_KEY
    history = []  # lịch sử hội thoại = "bộ nhớ ngắn hạn" của agent
    print("Agent chi tiêu sẵn sàng. Gõ câu hỏi, hoặc 'thoat' để thoát.")
    while True:
        text = input("\nBạn: ").strip()
        if text.lower() in {"thoat", "exit", "quit"}:
            break
        if not text:
            continue
        turn_start = len(history)
        try:
            print("Agent:", run_agent(client, history, text))
        except errors.APIError as e:
            del history[turn_start:]  # bỏ lượt dở dang để lịch sử không bị lệch
            print(f"Agent: Xin lỗi, gọi API thất bại ({e}). Bạn thử hỏi lại nhé.")


if __name__ == "__main__":
    main()
