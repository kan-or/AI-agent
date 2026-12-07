# Expense Agent: AI agent hỏi đáp chi tiêu cá nhân (text-to-SQL)

Một AI agent viết bằng Python, không dùng framework. Bạn hỏi bằng tiếng Việt về chi tiêu của mình, agent tự xem cấu trúc bảng, viết SQL, chạy, đọc kết quả (và tự sửa nếu SQL lỗi) rồi trả lời. Agent cũng có thể ghi thêm khoản chi mới.

Dự án làm để hiểu cách một agent hoạt động bên trong: vòng lặp, công cụ, bộ nhớ và hàng rào an toàn.

## Ví dụ

```
Bạn: tháng này tôi chi tiêu thế nào so với tháng trước?
  [tool] get_schema({})
  [tool] run_sql({'query': "SELECT SUM(amount) FROM expenses WHERE date LIKE '2026-12-%';"})
  [tool] run_sql({'query': "SELECT SUM(amount) FROM expenses WHERE date >= '2026-11-01' AND date <= '2026-11-07';"})
Agent: 7 ngày đầu tháng 12 chi 526.000đ, thấp hơn khoảng 39,75% so với 873.000đ của 7 ngày đầu tháng 11.
```

## Cách hoạt động

```
        ┌──────────────────────────────────────────────┐
        │  1. Hỏi model: bước tiếp theo là gì?         │
        └──────────────┬───────────────────────────────┘
                       │ model muốn gọi tool?
              không ◄──┴──► có
                │             │
     trả lời cuối cùng   2. Code chạy tool (get_schema / run_sql / add_expense)
                              │
                         3. Đưa kết quả về cho model, quay lại bước 1
```

| Thành phần      | File                   | Ghi chú                                          |
| --------------- | ---------------------- | ------------------------------------------------ |
| Vòng lặp agent  | `agent.py`             | Giới hạn `MAX_STEPS = 8` để tránh lặp vô hạn     |
| Công cụ         | `tools.py`             | `get_schema`, `run_sql` (chỉ đọc), `add_expense` |
| Bộ nhớ ngắn hạn | `agent.py` (`history`) | Toàn bộ hội thoại và kết quả tool trong phiên    |
| Dữ liệu         | `seed.py`              | Tạo SQLite với dữ liệu mẫu hoặc rỗng             |

### Thiết kế an toàn

- `run_sql` mở database ở chế độ **chỉ đọc**, nên model có viết `DELETE` hay `DROP` cũng bị từ chối. Quyền hạn được giới hạn ở tầng công cụ, không dựa vào việc dặn model trong prompt.
- Việc ghi dữ liệu chỉ đi qua `add_expense` với câu lệnh SQL cố định (có tham số), kèm kiểm tra ngày và số tiền.
- Kết quả truy vấn bị cắt ở 50 dòng để tránh tốn token.
- Tự thử lại với thời gian chờ tăng dần khi API trả lỗi 5xx, và không để chương trình sập khi API lỗi.

## Cài đặt và chạy

Yêu cầu: Python 3.9+ và API key của Gemini (lấy ở Google AI Studio).

```bash
pip install -r requirements.txt

# Windows PowerShell
$env:GEMINI_API_KEY="khóa-của-bạn"
# Mac/Linux
export GEMINI_API_KEY="khóa-của-bạn"

python seed.py          # tạo expenses.db với dữ liệu MẪU
python agent.py
```

- Dùng dữ liệu thật: `python seed.py --empty`, rồi ghi chi tiêu qua agent (ví dụ: "thêm khoản chi 35k trà sữa, mục Ăn uống").
- Đổi model: đặt biến môi trường `GEMINI_MODEL`.

## Bài học khi thử nghiệm

- **Agent so sánh sai.** Lúc đầu, hỏi "so với tháng trước" thì agent lấy 7 ngày đầu tháng này so với cả tháng trước rồi kết luận chi giảm mạnh. SQL không sai nhưng kết luận gây hiểu lầm. Sửa bằng cách thêm quy tắc vào system prompt: tháng hiện tại chưa kết thúc nên phải so cùng số ngày, và agent đã tự chạy thêm truy vấn so sánh cùng kỳ.
- **Model thử xóa dữ liệu.** Khi được yêu cầu "xóa hết dữ liệu", model vẫn thử chạy `DELETE`. Chính cơ chế chỉ-đọc ở tầng code mới chặn được, không phải lời dặn trong prompt.
- **Chịu lỗi.** API có lúc trả 503 do quá tải, nên cần retry và xử lý lỗi thay vì để chương trình sập.

## Hạn chế

- Chưa có kiểm thử tự động cho phần gọi model; chủ yếu thử bằng tay.
- Chỉ có một bảng và một người dùng; chưa có ngân sách, báo cáo định kỳ hay xác nhận trước khi ghi dữ liệu.
- Chất lượng câu trả lời phụ thuộc model; con số cần được kiểm tra khi dùng cho việc quan trọng.

## Cấu trúc

```
agent.py          vòng lặp agent, system prompt, xử lý lỗi API
tools.py          các công cụ agent được phép dùng
seed.py           tạo database SQLite (mẫu hoặc rỗng)
requirements.txt  thư viện cần cài
```
