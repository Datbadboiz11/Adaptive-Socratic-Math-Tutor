# Tài khoản, đăng nhập và trang giáo viên, bản v1

**Trạng thái:** đã cài đặt (7/12/2026). Code: `backend/app/accounts.py`, `backend/app/account_contracts.py`,
`backend/migrations/007_accounts.sql`; giao diện: `frontend/app/login`, `frontend/app/account`, `frontend/app/teacher`.
Test: `tests/test_accounts.py`.

## 1. Hai vai trò

| Vai trò | Trang | Làm được gì |
|---|---|---|
| Học sinh | `/` | Học như trước; xem tiến độ của chính mình; đổi mật khẩu |
| Giáo viên | `/teacher`, `/teacher/students/<id>` | Tạo tài khoản học sinh (từng em hoặc cả danh sách), đặt lại mật khẩu, khóa/mở khóa; xem tổng quan lớp, tiến độ, phiên học và báo cáo phiên của từng học sinh trong lớp mình |

Không có trang tự đăng ký. Giáo viên được tạo bằng lệnh `python -m app.manage create-teacher` (xem `DOCKER_GUIDE.md` §4.1).
Học sinh do giáo viên tạo và thuộc đúng một giáo viên (`teacher_students`). Giáo viên chỉ thấy học sinh của mình;
gọi tới học sinh khác trả 404.

## 2. Dữ liệu

- `accounts`: tên đăng nhập (chữ thường không dấu, số, `.`, `-`, `_`; 3–40 ký tự), mật khẩu đã băm, vai trò, tên hiển thị,
  `student_id` (chỉ với học sinh, trỏ tới `profiles`), cờ phải đổi mật khẩu, cờ khóa, đếm lần đăng nhập sai.
- `teacher_students`: giáo viên nào quản lý học sinh nào.
- `auth_tokens`: phiên đăng nhập; chỉ lưu SHA-256 của token, hết hạn sau 24 giờ.

Mọi dữ liệu học (phiên, quan sát, BKT, báo cáo) vẫn gắn với `profiles.student_id`, nên tài khoản chỉ là một lớp phía
trên: tạo học sinh mới là tạo thêm một `profiles` mã `STU-<16 hex>`.

## 3. Bảo mật

- Mật khẩu băm bằng `scrypt` (thư viện chuẩn Python, n = 2^14, r = 8, p = 1, salt 16 byte), so sánh bằng `hmac.compare_digest`.
- Đăng nhập sai trả cùng một thông báo dù tên đăng nhập có tồn tại hay không; tên không tồn tại vẫn chạy một lần băm.
  Sai 5 lần liền thì khóa đăng nhập 5 phút.
- Mật khẩu tạm 10 ký tự ngẫu nhiên (bỏ các ký tự dễ nhầm như `0/o`, `1/l/i`), chỉ trả về một lần lúc tạo hoặc đặt lại.
  Tài khoản có mật khẩu tạm phải đổi mật khẩu trước khi gọi API học (`password_change_required`).
- Đổi mật khẩu đăng xuất mọi phiên khác; đặt lại mật khẩu hoặc khóa tài khoản đăng xuất mọi phiên của học sinh đó.
- Trình duyệt không thấy token: proxy Next.js lưu token trong cookie `mo_session` (`httpOnly`, `sameSite=strict`).

## 4. API

| API | Ai gọi |
|---|---|
| `POST /api/v1/auth/login`, `POST /auth/logout`, `GET /auth/me`, `POST /auth/password` | Cả hai |
| `GET /teacher/overview` | Giáo viên: số học sinh, số em học trong 7 ngày, kỹ năng theo lớp, lỗi sai hay gặp |
| `GET /teacher/students`, `POST /teacher/students` | Danh sách lớp; tạo 1–60 học sinh trong một giao dịch |
| `POST /teacher/username-suggestions` | Gợi ý tên đăng nhập không trùng từ họ tên ("Nguyễn Văn An" → `an.nguyen`, trùng thì `an.nguyen2`) |
| `POST /teacher/students/{id}/reset-password`, `POST /teacher/students/{id}/status` | Đặt lại mật khẩu; khóa/mở khóa |
| `GET /teacher/students/{id}/progress`, `.../sessions`, `.../sessions/{session_id}/report` | Dùng lại đúng hàm của API học sinh |

"Cần ôn" là kỹ năng có ít nhất 3 lần tự làm và ước lượng BKT dưới ngưỡng `good` (0,6) của Agent.

API học sinh cũ giữ nguyên. Khi `DEMO_MODE=true`, token của `/demo/login` vẫn dùng được (test và công cụ nội bộ dùng
lối này), nhưng giao diện không còn ô chọn hồ sơ demo; thay vào đó `bootstrap` tạo tài khoản demo `giaovien`,
`minhanh`, `giahuy`.

## 5. Giới hạn

- Một học sinh chỉ thuộc một giáo viên; chưa có lớp học nhiều giáo viên hay giao bài cho học sinh.
- Chưa có học sinh tự đăng ký bằng mã lớp; có thể thêm sau mà không đổi bảng hiện có.
- Khóa sau 5 lần sai tính theo tài khoản, không theo địa chỉ IP.
