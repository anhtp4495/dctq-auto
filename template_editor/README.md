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
- **Chọn RECT / SEARCH_RECT trên ảnh**: bấm nút chọn tương ứng trong Properties rồi kéo chuột trái trên preview; tọa độ pixel tự cập nhật vào các ô. Vẫn có thể nhập hoặc tinh chỉnh tọa độ thủ công. Khi đang chọn vùng, chuột phải/giữa vẫn dùng để pan và con lăn để zoom.
- Export nhiều template đã chọn từ các screen nguồn vào một target screen: tách từng RECT thành PNG trong thư mục `<source>_templates/`, sau đó tự động ghép bằng MaxRects Best Short Side Fit (padding 2 px, không resize). Ảnh atlas được lưu thành `<source>_templates.png`; các template đang có ở target cũng được đưa vào atlas để giữ nguyên khả năng nhận diện. `source_image` và RECT được cập nhật, các thuộc tính template khác được giữ nguyên. Thư mục ảnh con được giữ lại để kiểm tra/debug và người dùng tự xóa thủ công khi không cần nữa.
- **Add Template**: kéo chọn trực tiếp vùng RECT trên source image để tạo template key mới; `source_rect` được khởi tạo bằng RECT vừa chọn.
- **Import Template**: chọn một ảnh nguồn, dùng nút `Chọn RECT ảnh nguồn` để kéo chọn vùng cần import và (nếu cần) chọn `SEARCH RECT`. Dùng nút `Chọn điểm neo ảnh đích` rồi click góc trên-trái; preview hiển thị ngay vùng ảnh nguồn sẽ thay thế. Khi nhấn `Import`, pixel được ghép vào và cập nhật trực tiếp file ảnh đích. `rect` được tự tính theo kích thước RECT nguồn; `source_rect` lưu tọa độ RECT trên ảnh nguồn. Export luôn cắt từ `source_image` hiện tại của screen theo `rect`.
- Hiển thị `source_rect` trong Properties khi metadata này tồn tại; template cũ không có trường này vẫn mở và chỉnh sửa bình thường.
- **Export Templates**: trước khi chuyển `rect` sang tọa độ atlas, lưu RECT trên ảnh nguồn vào `source_rect` nếu trường này chưa có; giữ nguyên `source_rect` đã tồn tại.
- **Add Key**: thêm một template key trống để nhập RECT / SEARCH RECT thủ công trong Properties.
- Preview hỗ trợ zoom bằng con lăn chuột và pan bằng chuột phải hoặc chuột giữa.
- Thêm / xóa object, tạo file mới từ file đang mở hoặc từ cấu trúc rỗng.
- **Undo / Redo**: nút icon ngay cạnh nút Lưu thay đổi; hỗ trợ `Ctrl+Z`, `Ctrl+Y` và `Ctrl+Shift+Z`. Lịch sử snapshot tối đa 100 bước, gộp các lần gõ/chỉnh thông số liên tiếp, áp dụng cho chỉnh sửa thuộc tính, thêm/xóa screen hoặc template, Import và Export. Undo / Redo cập nhật lại cây và preview; Save vẫn ghi file như trước.
- Metadata cấp file gồm `version`, `resolution` (`width`, `height`, `dpi`, `aspect_ratio`) và `screens`. File mới tạo rỗng mặc định `resolution` là 640×360, DPI 120, tỉ lệ 16:9.
- Lưu JSON UTF-8, giữ tiếng Việt.

Cấu hình lịch sử riêng được lưu tại %APPDATA%\DCTQAuto\template_editor_settings.ini.
