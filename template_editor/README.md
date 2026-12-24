# DCTQ Template Editor

Ứng dụng desktop độc lập để xem và chỉnh sửa các file template JSON.

## Chạy ứng dụng

Từ thư mục gốc repository:

    .venv\Scripts\python.exe -m template_editor

Ứng dụng dùng PySide6 đã có trong requirements.txt.

## Tính năng

- Mở file JSON bất kỳ và ghi nhớ tối đa 20 file đã mở gần đây.
- Tự mở lại file gần nhất khi khởi động.
- Duyệt tất cả screen và template object trong file.
- Tải source_image của screen và vẽ rect / search_rect theo tọa độ pixel ảnh gốc.
- Chỉnh sửa description, tọa độ, threshold, grayscale và match method.
- Export nhiều template đã chọn từ các screen nguồn vào một target screen: crop theo `rect`, ghép ảnh theo chiều ngang/dọc hoặc tự động chọn hướng có diện tích ảnh nhỏ hơn, cập nhật `source_image` và tính lại `rect` trong target. Các thuộc tính template khác được giữ nguyên.
- **Add Template**: kéo chọn trực tiếp vùng RECT trên source image để tạo template key mới.
- **Import Template**: chọn một ảnh tham chiếu, kéo chọn RECT nguồn và vùng tương ứng trên source image hiện tại; có thể chọn thêm SEARCH RECT trên ảnh đích. Hai ảnh được preview cạnh nhau để đối chiếu.
- **Add Key**: thêm một template key trống để nhập RECT / SEARCH RECT thủ công trong Properties.
- Preview hỗ trợ zoom bằng con lăn chuột và pan bằng chuột phải hoặc chuột giữa.
- Thêm / xóa object, tạo file mới từ file đang mở hoặc từ cấu trúc rỗng.
- Lưu JSON UTF-8, giữ tiếng Việt.

Cấu hình lịch sử riêng được lưu tại %APPDATA%\DCTQAuto\template_editor_settings.ini.
