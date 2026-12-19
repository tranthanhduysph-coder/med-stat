import os
import json
import time
import requests
from collections import defaultdict, deque
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv 

load_dotenv() 

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = int(os.environ.get("MAX_REQUEST_BYTES", str(64 * 1024)))
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "local-development-only")


@app.errorhandler(413)
def request_too_large(_error):
    return jsonify({"error": "Dữ liệu gửi lên vượt quá kích thước cho phép."}), 413


@app.errorhandler(500)
def internal_error(error):
    app.logger.exception("Internal server error: %s", error)
    return jsonify({"error": "Máy chủ tạm thời không xử lý được yêu cầu."}), 500

# --- CẤU HÌNH API ---
API_KEY = os.environ.get("GEMINI_API_KEY", "")
# Build the endpoint from one explicit model so an old Render override cannot
# silently keep calling a retired model.
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
GEMINI_API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"{GEMINI_MODEL}:generateContent"
)
# Kept only for compatibility with the legacy discovery helper below. It is
# intentionally empty and is never used by the request path.
GEMINI_FALLBACK_URLS = []
MAX_API_REQUESTS = int(os.environ.get("MAX_API_REQUESTS", "30"))
API_WINDOW_SECONDS = int(os.environ.get("API_WINDOW_SECONDS", "60"))
MAX_QUERY_LENGTH = int(os.environ.get("MAX_QUERY_LENGTH", "4000"))
API_REQUESTS = defaultdict(deque)


def _json_object(required_fields=None):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, (jsonify({"error": "Dữ liệu JSON không hợp lệ."}), 400)

    if required_fields:
        missing = [field for field in required_fields if field not in data]
        if missing:
            return None, (jsonify({"error": f"Thiếu trường: {', '.join(missing)}"}), 400)

    return data, None


def _validate_text(value, field_name="Nội dung", max_length=MAX_QUERY_LENGTH):
    if not isinstance(value, str):
        return None, f"{field_name} phải là chuỗi."

    value = value.strip()
    if not value:
        return None, f"Vui lòng nhập {field_name.lower()}."
    if len(value) > max_length:
        return None, f"{field_name} vượt quá {max_length} ký tự."

    return value, None


def _api_rate_limit():
    if not request.path.startswith("/api/"):
        return None

    now = time.monotonic()
    key = request.remote_addr or "unknown"
    timestamps = API_REQUESTS[key]

    while timestamps and now - timestamps[0] > API_WINDOW_SECONDS:
        timestamps.popleft()

    if len(timestamps) >= MAX_API_REQUESTS:
        retry_after = max(1, int(API_WINDOW_SECONDS - (now - timestamps[0])))
        response = jsonify({"error": "Bạn gửi yêu cầu quá nhanh. Vui lòng thử lại sau."})
        response.status_code = 429
        response.headers["Retry-After"] = str(retry_after)
        return response

    timestamps.append(now)
    return None


@app.before_request
def enforce_api_rate_limit():
    return _api_rate_limit()

# --- NỘI DUNG KHÓA HỌC (ĐÃ SỬA LỖI ĐƯỜNG DẪN) ---
COURSE_MODULES = {
    "module1-3": {
        "title": "Module 1-3: Nền tảng NCKH",
        "download_url": "/static/downloads/Chương 1 - 3.pdf",
        "chapters": {
            "1": { "id": "1", "title": "Chương 1: Tổng quan về NCKH", "summary": "Khái niệm, vai trò và quy trình cơ bản của nghiên cứu khoa học y học.", "video_url": "https://www.youtube.com/embed/placeholder", "content_file": "chapter_1.html" },
            "2": { "id": "2", "title": "Chương 2: Đặt vấn đề, Mục tiêu, Giả thuyết", "summary": "Cách xây dựng vấn đề, mục tiêu và giả thuyết nghiên cứu.", "video_url": "https://www.youtube.com/embed/placeholder", "content_file": "chapter_2.html" },
            "3": { "id": "3", "title": "Chương 3: Thiết kế NCKH & Cỡ mẫu", "summary": "Các thiết kế nghiên cứu, tiêu chuẩn chọn mẫu và công thức tính cỡ mẫu.", "video_url": "https://www.youtube.com/embed/placeholder", "content_file": "chapter_3.html" }
        }
    },
    "module4-6": {
        "title": "Module 4-6: Thu thập, Xử lý, Báo cáo",
        "download_url": "/static/downloads/Chương 4-6.pdf",
        "chapters": {
            "4": { "id": "4", "title": "Chương 4: Biến số & Thu thập Số liệu", "summary": "Phân loại biến số, xây dựng phiếu thu thập và quy trình thu thập dữ liệu.", "video_url": "https://www.youtube.com/embed/placeholder", "content_file": "chapter_4.html" },
            "5": { "id": "5", "title": "Chương 5: Phân tích & Trình bày Số liệu", "summary": "Thống kê mô tả, xây dựng bảng biểu và trình bày kết quả nghiên cứu.", "video_url": "https://www.youtube.com/embed/placeholder", "content_file": "chapter_5.html" },
            "6": { "id": "6", "title": "Chương 6: Viết Báo cáo NCKH (IMRAD)", "summary": "Cấu trúc IMRAD, cách viết từng phần và trình bày tài liệu tham khảo.", "video_url": "https://www.youtube.com/embed/placeholder", "content_file": "chapter_6.html" }
        }
    },
    "module7-11": {
        "title": "Module 7-11: Lab Thực hành SPSS",
        "download_url": "/static/downloads/Chương 7-8.pdf",
        "chapters": {
            "7_8": { "id": "7_8", "title": "Chương 7 & 8: Nhập và Làm sạch Dữ liệu", "summary": "Thực hành nhập dữ liệu, tạo biến và xử lý dữ liệu thiếu hoặc bất thường trong SPSS.", "video_url": "https://www.youtube.com/embed/placeholder", "content_file": "chapter_7_8.html" },
            "9": { "id": "9", "title": "Chương 9: Tính toán & Xử lý Số liệu", "summary": "Tạo biến mới, tái mã hóa và xử lý dữ liệu trong môi trường SPSS.", "video_url": "https://www.youtube.com/embed/placeholder", "content_file": "chapter_9.html" },
            "10_11": { "id": "10_11", "title": "Chương 10 & 11: Thống kê & Kiểm định", "summary": "Thống kê mô tả, kiểm định giả thuyết và cách diễn giải kết quả SPSS.", "video_url": "https://www.youtube.com/embed/placeholder", "content_file": "chapter_10_11.html" }
        }
    }
}

# --- HÀM GỌI GEMINI (TRUNG TÂM) ---
_discovered_gemini_urls = None


def _discover_gemini_urls():
    global _discovered_gemini_urls
    if _discovered_gemini_urls is not None:
        return _discovered_gemini_urls

    urls = [GEMINI_API_URL] + GEMINI_FALLBACK_URLS

    if not API_KEY:
        _discovered_gemini_urls = []
        return _discovered_gemini_urls

    try:
        response = requests.get(
            f"https://generativelanguage.googleapis.com/v1beta/models?key={API_KEY}",
            timeout=30,
        )
        if response.status_code == 200:
            models = response.json().get("models", [])
            generate_models = []
            for model in models:
                model_name = model.get("name", "")
                lowered_name = model_name.lower()
                if "generateContent" not in model.get("supportedGenerationMethods", []):
                    continue
                if "models/" not in model_name:
                    continue
                if any(marker in lowered_name for marker in (
                    "image", "tts", "transcribe", "embed", "robotics", "lyria", "gemma"
                )):
                    continue
                generate_models.append(model)
            generate_models.sort(key=lambda model: (
                "flash" not in model.get("name", "").lower(),
                model.get("name", ""),
            ))

            discovered = []
            for model in generate_models[:5]:
                model_name = model["name"].removeprefix("models/")
                endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
                if endpoint not in discovered:
                    discovered.append(endpoint)

            if discovered:
                urls = discovered
                _discovered_gemini_urls = urls
                return urls
    except (requests.exceptions.RequestException, json.JSONDecodeError, ValueError):
        pass

    _discovered_gemini_urls = urls
    return urls


def _available_gemini_models():
    urls = _discover_gemini_urls()
    return [
        url.rsplit("/models/", 1)[1].split(":", 1)[0]
        for url in urls
    ]


def _call_gemini_api(user_query, system_instruction, use_grounding=False, json_schema=None):
    if not API_KEY:
        return {"error": "GEMINI_API_KEY chưa được thiết lập trên server."}, 503

    # Exactly one model and one request per user action.
    api_request_url = f"{GEMINI_API_URL}?key={API_KEY}"
    payload = {
        "contents": [{"parts": [{"text": user_query}]}],
        "systemInstruction": {"parts": [{"text": system_instruction}]},
    }
    if use_grounding:
        payload["tools"] = [{"google_search": {}}]
    if json_schema:
        payload["generationConfig"] = {
            "responseMimeType": "application/json",
            "responseSchema": json_schema
        }
    headers = {"Content-Type": "application/json"}
    
    try:
        response = requests.post(api_request_url, headers=headers, data=json.dumps(payload), timeout=120)

        if response.status_code == 200:
            result = response.json()
            if "candidates" not in result or not result["candidates"]:
                if result.get("promptFeedback", {}).get("blockReason"):
                    return {"error": f"Yêu cầu bị chặn: {result['promptFeedback']['blockReason']}"}, 400
                raise Exception("Phản hồi API không hợp lệ: Thiếu 'candidates'.")
            
            candidate = result.get("candidates", [{}])[0]
            
            if "content" not in candidate or "parts" not in candidate["content"]:
                finish_reason = candidate.get("finishReason", "UNKNOWN")
                if finish_reason == "SAFETY":
                    return {"error": "Phản hồi bị chặn vì lý do an toàn. Vui lòng điều chỉnh prompt của bạn."}, 400
                raise Exception("Phản hồi API không hợp lệ: Thiếu 'content' hoặc 'parts'.")

            content_part = candidate.get("content", {}).get("parts", [{}])[0]
            content = content_part.get("text")
            
            if content is None:
                raise Exception("Phản hồi API không hợp lệ: Không có nội dung text.")

            sources = []
            grounding_metadata = candidate.get("groundingMetadata", {})
            if grounding_metadata and "groundingAttributions" in grounding_metadata:
                sources = [
                    {"uri": attr["web"]["uri"], "title": attr["web"]["title"]}
                    for attr in grounding_metadata.get("groundingAttributions", [])
                    if attr.get("web")
                ]
            
            if json_schema:
                return {"data": json.loads(content)}, 200
            else:
                return {"text": content, "sources": sources}, 200
        else:
            if response.status_code in {401, 403}:
                return {"error": "Gemini từ chối xác thực API key. Hãy kiểm tra GEMINI_API_KEY."}, 401
            if response.status_code == 404:
                detail = response.text.strip().replace("\n", " ")[:500]
                return {"error": f"Gemini model {GEMINI_MODEL} returned HTTP 404: {detail}"}, 404
                return {"error": f"Gemini không tìm thấy model Flash Lite (HTTP 404): {detail}"}, 404
            if response.status_code == 429:
                return {"error": "Gemini đang giới hạn yêu cầu. Vui lòng thử lại sau."}, 429
            if response.status_code == 400:
                detail = response.text.strip().replace("\n", " ")[:500]
                return {"error": f"Gemini từ chối yêu cầu (HTTP 400): {detail}"}, 400
            return {"error": f"Gemini tạm thời không phản hồi (HTTP {response.status_code})."}, response.status_code
    except requests.exceptions.RequestException as e:
        return {"error": f"Lỗi kết nối: {e}"}, 500
    except json.JSONDecodeError as e:
        return {"error": f"Lỗi xử lý JSON: {e}"}, 500
    except Exception as e:
        return {"error": f"Lỗi không mong muốn: {e}"}, 500

# --- CÁC ROUTE (TRANG) ---
@app.route("/")
def home():
    return render_template("index.html", modules=COURSE_MODULES)

@app.route("/chapter/<string:chapter_id>")
def chapter(chapter_id):
    chapter_content = None
    module_download_url = None
    for module_key, module_data in COURSE_MODULES.items():
        if chapter_id in module_data["chapters"]:
            chapter_content = module_data["chapters"][chapter_id]
            module_download_url = module_data.get("download_url")
            break
    if chapter_content:
        return render_template("chapter.html", content=chapter_content, download_url=module_download_url)
    else:
        return "Không tìm thấy chương", 404

@app.route("/proposal-builder")
def proposal_builder():
    return render_template("proposal.html")

@app.route("/ai-tools")
def ai_tools():
    return render_template("tools.html")

@app.route("/ai-assistant")
def ai_assistant():
    return render_template("assistant.html")

@app.route("/ethics")
def ethics():
    return render_template("ethics.html")

@app.route("/api/status")
def api_status():
    return jsonify({
        "service": "ok",
        "gemini": "configured" if API_KEY else "missing_api_key",
        "gemini_url": GEMINI_API_URL if API_KEY else None,
        "model": GEMINI_MODEL if API_KEY else None,
        "available_models": [GEMINI_MODEL] if API_KEY else [],
    })

# --- CÁC API ENDPOINT (LOGIC AI) ---
def _offline_quiz(chapter_title):
    base_questions = [
        ("Nghiên cứu khoa học y học chủ yếu nhằm mục đích nào?", ["Tạo tri thức mới dựa trên bằng chứng", "Chẩn đoán chắc chắn mọi bệnh nhân", "Thay thế quy trình lâm sàng", "Tăng doanh thu bệnh viện"], 0, "NCKH khai thác bằng chứng để tạo tri thức và hỗ trợ quyết định y khoa."),
        ("Y học thực chứng dựa chủ yếu trên điều gì?", ["Kinh nghiệm cá nhân duy nhất", "Bằng chứng khoa học và tình huống lâm sàng", "Ý kiến được lan truyền nhiều nhất", "Chỉ số doanh thu"], 1, "Y học thực chứng kết hợp bằng chứng, chuyên môn lâm sàng và ưu tiên người bệnh."),
        ("Thiết kế mô tả dùng để làm gì?", ["Mô tả tình trạng hoặc tỷ lệ", "Luôn chứng minh nhân quả", "Thay thế kiểm định thống kê", "Giảm thiếu dữ liệu bằng ảo đoán"], 0, "Nghiên cứu mô tả mô tả đặc điểm, phân bố hoặc tỷ lệ hiện tượng."),
        ("Thiết kế can thiệp có đặc điểm chính là gì?", ["Quan sát không tác động", "Chủ động can thiệp rồi đánh giá kết quả", "Chỉ thu thập dữ liệu cũ", "Không có nhóm so sánh"], 1, "Thiết kế can thiệp chủ động áp dụng tác động và đánh giá kết quả."),
        ("Mục tiêu tổng quát cần thể hiện điều gì?", ["Một mục đích bao quát và đo lường", "Danh sách câu lệnh SPSS", "Tên phương pháp thống kê", "Một phỏng đoán không rõ ràng"], 0, "Mục tiêu tổng quát nêu mục đích chính, đúng với phạm vi nghiên cứu."),
        ("Cỡ mẫu ảnh hưởng trực tiếp đến điều gì?", ["Độ chính xác ước lượng", "Màu chữ báo cáo", "Tên phần mềm", "Thời gian chiếu video"], 0, "Cỡ mẫu quá nhỏ có thể làm giảm độ chính xác và sức mạnh thống kê."),
        ("Biến phụ thuộc là gì?", ["Kết quả được quan sát", "Yếu tố tác động dự kiến", "Biến cố định theo luật", "Biến ID của người tham gia"], 0, "Biến phụ thuộc là kết quả hoặc kết cục nghiên cứu cần đo."),
        ("Biến độc lập là gì?", ["Yếu tố được xem là tác động hoặc phơi nhiễm", "Bảng kết quả", "Giá trị p", "Sai số đo lường"], 0, "Biến độc lập là yếu tố dự kiến ảnh hưởng đến biến phụ thuộc."),
        ("P-value được diễn giải như thế nào?", ["Xác suất quan sát kết quả khi H0 đúng", "Xác suất H0 chắc chắn đúng", "Sai số loại I đã biết", "Độ lớn tác động"], 0, "P-value là xác suất nhận kết quả ít nhất cực đoan như quan sát khi H0 đúng."),
        ("P < 0.05 trong kiểm định thường dẫn tới kết luận gì?", ["Bác bỏ H0 theo ngưỡng đã chọn", "Chứng minh H0 tuyệt đối sai", "Chứng minh nguyên nhân chắc chắn", "Không cần phân tích thêm"], 0, "P < ngưỡng α cho bằng chứng thống kê bác bỏ H0, không chứng minh tuyệt đối."),
    ]

    extras = [
        ("Khoảng tin cậy 95% biểu thị điều gì?", ["Phạm vi ước lượng hợp lý của tham số", "100% chắc chắn kết quả", "Giá trị p luôn bằng 0.05", "Số lượng mẫu bắt buộc"], 0, "Khoảng tin cậy cho mức không chắc chắn của ước lượng tham số."),
        ("Sai lệch lựa chọn xuất hiện chủ yếu khi nào?", ["Cách chọn mẫu không đại diện", "Mẫu quá lớn", "Dùng trung bình", "Lưu trữ dữ liệu"], 0, "Sai lệch lựa chọn do quá trình chọn đối tượng không đại diện quần thể."),
        ("Sai lệch đo lường nghĩa là gì?", ["Dữ liệu đo sai hoặc không nhất quán", "Không có cỡ mẫu", "Không có mục tiêu", "Không ghi tài liệu"], 0, "Sai lệch đo lường làm lệch giá trị quan sát so với giá trị thực."),
        ("Thống kê mô tả dùng để làm gì?", ["Tóm tắt dữ liệu", "Kiểm định nhân quả chắc chắn", "Thay đề cương", "Công bố kết quả trước"], 0, "Thống kê mô tả tóm tắt đặc điểm mẫu bằng tần suất, trung bình hoặc SD."),
        ("Thống kê suy luận dùng để làm gì?", ["Khái quát từ mẫu lên quần thể", "Chỉ liệt kê dữ liệu", "Tính mọi giá trị bằng tay", "Thay đổi đề tài"], 0, "Thống kê suy luận dùng mẫu để ước lượng hoặc kiểm định ở quần thể."),
        ("SPSS chủ yếu hỗ trợ công việc nào?", ["Nhập, xử lý và phân tích dữ liệu", "Viết Tuyên ngôn Helsinki", "Chẩn đoán bệnh trực tiếp", "Thay hội đồng đạo đức"], 0, "SPSS hỗ trợ quản lý dữ liệu và chạy các phép phân tích thống kê."),
        ("Nghiên cứu cần xin phê duyệt IRB vào thời điểm nào?", ["Trước thu thập dữ liệu đối với nghiên cứu trên con người", "Sau khi công bố", "Chỉ sau khi phát hiện rủi ro", "Không bao giờ"], 0, "Hồ sơ đạo đức cần được xem xét trước tuyển đối tượng và thu thập dữ liệu."),
        ("Đồng ý sau khi được thông tin yêu cầu điều gì?", ["Người tham gia hiểu và tự nguyện", "Người tham gia ký trước", "Gia đình luôn thay thế", "Không cần giải thích rủi ro"], 0, "Đồng ý tự nguyện phải dựa trên thông tin đầy đủ về mục đích, rủi ro và quyền rút lui."),
        ("Bảo mật dữ liệu có vai trò gì?", ["Hạn chế truy cập và bảo vệ thông tin nhận dạng", "Công khai hồ sơ bệnh nhân", "Xóa toàn bộ dữ liệu", "Chỉ đổi tên file"], 0, "Bảo mật gồm mã hóa, phân quyền, lưu trữ và quy định truy cập dữ liệu."),
        ("Cấu trúc IMRAD gồm những phần nào?", ["Introduction, Methods, Results, Discussion", "Summary, Menu, Results, Data", "IRB, Mean, Ratio, Discussion", "Title, Menu, Review, Download"], 0, "IMRAD là Introduction, Methods, Results và Discussion."),
    ]

    questions = base_questions + extras
    return [
        {
            "question": question,
            "options": options,
            "correct_answer_index": correct,
            "explanation": explanation,
        }
        for question, options, correct, explanation in questions
    ]


@app.route("/api/quiz", methods=["POST"])
def api_quiz():
    data, error = _json_object()
    if error:
        return error
    chapter_id = data.get("chapterId", "1")
    chapter_title = "chung"
    for module in COURSE_MODULES.values():
        if chapter_id in module["chapters"]:
            chapter_title = module["chapters"][chapter_id]["title"]
            break
    system_prompt = f"Bạn là chuyên gia về giáo trình NCKH Y học của ThS. Trần Thanh Duy. Chỉ dựa vào kiến thức trong chương: \"{chapter_title}\". Tạo 20 câu hỏi trắc nghiệm (A, B, C, D) và chỉ 1 đáp án đúng. Cung cấp giải thích ngắn. Tuân thủ JSON schema."
    user_query = f"Tạo 20 câu hỏi trắc nghiệm cho \"{chapter_title}\"."
    QUIZ_SCHEMA = {
        "type": "ARRAY",
        "items": {
            "type": "OBJECT",
            "properties": {
                "question": { "type": "STRING" },
                "options": { "type": "ARRAY", "items": { "type": "STRING" }, "minItems": 4, "maxItems": 4 },
                "correct_answer_index": { "type": "NUMBER" },
                "explanation": { "type": "STRING" }
            }, "required": ["question", "options", "correct_answer_index", "explanation"]
        }
    }
    response, status_code = _call_gemini_api(user_query, system_prompt, json_schema=QUIZ_SCHEMA)
    if status_code != 200:
        return jsonify({"data": _offline_quiz(chapter_title), "source": "offline"}), 200
    return jsonify(response), status_code

# --- API MỚI CHO BÀI TẬP VẬN DỤNG ---
@app.route("/api/practice_exercise", methods=["POST"])
def api_practice_exercise():
    data, error = _json_object(["action"])
    if error:
        return error
    action = data.get("action")
    chapter_id = data.get("chapterId", "1")
    
    chapter_title = "chung"
    for module in COURSE_MODULES.values():
        if chapter_id in module["chapters"]:
            chapter_title = module["chapters"][chapter_id]["title"]
            break

    if action == "get_problem":
        # AI tạo đề bài (dùng JSON Mode)
        system_prompt = f"Bạn là giảng viên Thống kê Y học (Chương 10, 11). Hãy tạo một bài tập VẬN DỤNG duy nhất về chủ đề '{chapter_title}'. Bài tập phải đa dạng. Cung cấp một tình huống lâm sàng ngắn gọn, một bộ dữ liệu mô phỏng (khoảng 5-10 đối tượng, đủ để chạy kiểm định), và một câu hỏi yêu cầu sinh viên diễn giải kết quả (ví dụ: p-value, kết luận H0/H1, diễn giải lâm sàng). Tuân thủ JSON schema."
        user_query = f"Tạo một bài tập vận dụng SPSS về {chapter_title}."
        
        PROBLEM_SCHEMA = {
            "type": "OBJECT",
            "properties": {
                "tinh_huong": { "type": "STRING" },
                "du_lieu_mo_phong": { "type": "STRING" },
                "cau_hoi": { "type": "STRING" },
                "dap_an_mau": { "type": "STRING" }
            },
            "required": ["tinh_huong", "du_lieu_mo_phong", "cau_hoi", "dap_an_mau"]
        }
        
        response, status_code = _call_gemini_api(user_query, system_prompt, json_schema=PROBLEM_SCHEMA)
        return jsonify(response), status_code

    elif action == "submit_feedback":
        # AI chấm bài và sửa lỗi
        problem = data.get("problem", {})
        user_answer, validation_error = _validate_text(data.get("user_answer", ""), "Câu trả lời", 8000)
        if validation_error:
            return jsonify({"error": validation_error}), 400
        
        system_prompt = f"Bạn là giảng viên SPSS (Chương 10, 11). Một sinh viên đang làm bài tập về '{chapter_title}'. Dưới đây là đề bài, đáp án đúng (để bạn tham khảo), và câu trả lời của sinh viên. Hãy nhận xét, sửa lỗi, và hướng dẫn họ. Trả lời trực tiếp, thân thiện, và tập trung vào việc giúp họ hiểu tại sao họ đúng hoặc sai (ví dụ: 'Bạn kết luận đúng rồi, vì p < 0.05...')."
        user_query = f"""
        Đề bài:
        - Tình huống: {problem.get('tinh_huong')}
        - Dữ liệu: {problem.get('du_lieu_mo_phong')}
        - Câu hỏi: {problem.get('cau_hoi')}
        - Đáp án mẫu (để bạn tham khảo): {problem.get('dap_an_mau')}

        Câu trả lời của sinh viên:
        "{user_answer}"
        
        Hãy đưa ra phản hồi của bạn.
        """
        
        response, status_code = _call_gemini_api(user_query, system_prompt)
        return jsonify(response), status_code
    
    return jsonify({"error": "Hành động không hợp lệ"}), 400
# --- KẾT THÚC API MỚI ---

@app.route("/api/proposal", methods=["POST"])
def api_proposal():
    data, error = _json_object(["step"])
    if error:
        return error
    step = data.get("step")
    context = data.get("context", {})
    system_prompt = "Bạn là cố vấn NCKH, chuyên sâu về giáo trình 11 chương của ThS. Trần Thanh Duy. Giúp sinh viên phát triển đề cương."
    user_query = ""
    use_grounding = False 
    if step == 'proposal-title':
        user_query = f"Gợi ý 3 tên đề tài (Title) chuẩn khoa học (Chương 2). \nNgữ cảnh: {context.get('problem', '')}"
    elif step == 'proposal-problem':
        user_query = f"Tinh chỉnh 'Đặt vấn đề' sau theo cấu trúc 3 đoạn (Bối cảnh, Khoảng trống, Tính cấp thiết) (Chương 2): \"{context.get('problem', '')}\""
    elif step == 'proposal-lit-review':
        user_query = f"Cho đề tài: \"{context.get('title', 'chưa có')}\", dùng Google Search tìm và tóm tắt 3-5 nghiên cứu liên quan (Tổng quan tài liệu)."
        use_grounding = True 
    elif step == 'proposal-general':
         user_query = f"Từ 'Đặt vấn đề' sau: \"{context.get('problem', '')}\", gợi ý 1 'Mục tiêu tổng quát' (Chương 2)."
    elif step == 'proposal-specific':
         user_query = f"Từ 'Mục tiêu tổng quát' sau: \"{context.get('general', '')}\", gợi ý 2-3 'Mục tiêu cụ thể' (SMART, Chương 2)."
    elif step == 'proposal-methods':
         user_query = f"Cho mục tiêu: \"{context.get('general', '')}\", gợi ý 'Đối tượng và Phương pháp Nghiên cứu' (Chương 3, 4): Thiết kế, Đối tượng, Tiêu chuẩn chọn/loại trừ."
    elif step == 'proposal-variables':
         user_query = f"Dựa trên các mục tiêu: \"{context.get('general', '')}\" và \"{context.get('specific', '')}\", hãy giúp tôi xác định các 'Biến số nghiên cứu' chính (dựa trên Chương 4). Phân loại rõ biến độc lập, biến phụ thuộc, và các biến số thông tin chung."
    elif step == 'proposal-sample':
        user_query = f"Cho thiết kế nghiên cứu: \"{context.get('methods', '')}\", gợi ý 'Công thức tính cỡ mẫu' và 'Phương pháp chọn mẫu' (Chương 3)."
    elif step == 'proposal-analysis':
        user_query = f"Dựa trên 'Mục tiêu cụ thể': \"{context.get('specific', '')}\", gợi ý các 'Phép phân tích thống kê' tương ứng (Chương 5, 11)."
    elif step == 'proposal-ethics':
        user_query = "Gợi ý các nội dung cơ bản cho phần 'Đạo đức Nghiên cứu' (Chương 6)."
    elif step == 'proposal-references':
        user_query = f"Cho đề tài: \"{context.get('title', 'chưa có')}\", dùng Google Search tìm 3 tài liệu tham khảo và định dạng theo chuẩn Vancouver."
        use_grounding = True 
    else:
        return jsonify({"error": "Bước không hợp lệ"}), 400
    response, status_code = _call_gemini_api(user_query, system_prompt, use_grounding=use_grounding)
    return jsonify(response), status_code

@app.route("/api/advisor", methods=["POST"])
def api_advisor():
    data, error = _json_object(["goal", "groups", "varType", "dist"])
    if error:
        return error
    user_query = f"Tôi muốn {data.get('goal')}, so sánh {data.get('groups')}. Biến kết quả là {data.get('varType')} và có phân phối {data.get('dist')}. Tôi nên dùng phép kiểm định nào?"
    system_prompt = "Bạn là chuyên gia Thống kê Y học (Chương 11, Bảng 11.1). Đưa ra tên phép kiểm định (ví dụ: Independent t-test, Chi-square), giải thích tại sao, và nêu đường dẫn menu SPSS."
    response, status_code = _call_gemini_api(user_query, system_prompt)
    return jsonify(response), status_code

@app.route("/api/grader", methods=["POST"])
def api_grader():
    data, error = _json_object(["section", "text"])
    if error:
        return error
    text, validation_error = _validate_text(data.get("text"), "Nội dung", 8000)
    if validation_error:
        return jsonify({"error": validation_error}), 400
    user_query = f"Đây là phần \"{data.get('section')}\" của tôi. Hãy góp ý:\n\n\"{text}\""
    system_prompt = "Bạn là nhà phản biện khoa học (Chương 6, IMRAD). Đọc đoạn văn và đưa ra 3 Góp ý Xây dựng: (1) Điểm tốt, (2) Điểm cần cải thiện, và (3) Các mục còn thiếu."
    response, status_code = _call_gemini_api(user_query, system_prompt)
    return jsonify(response), status_code

@app.route("/api/scenario", methods=["POST"])
def api_scenario():
    user_query = "Tạo một tình huống (scenario) nghiên cứu y học thực tế, ngắn gọn (2-3 câu). Tình huống này cần có một vấn đề chưa rõ ràng để sinh viên xác định thiết kế nghiên cứu (Chương 3) hoặc phương pháp thu thập (Chương 4)."
    system_prompt = "Bạn là giảng viên thống kê y học. Hãy tạo ra các tình huống NCKH thú vị dựa trên giáo trình 11 chương."
    response, status_code = _call_gemini_api(user_query, system_prompt)
    return jsonify(response), status_code

@app.route("/api/assistant", methods=["POST"])
def api_assistant():
    data, error = _json_object(["query"])
    if error:
        return error
    user_query, validation_error = _validate_text(data.get("query"), "Câu hỏi")
    if validation_error:
        return jsonify({"error": validation_error}), 400
    system_prompt = "Bạn là Trợ lý AI, đào tạo dựa trên giáo trình 11 chương NCKH & Thống kê Y học của ThS. Trần Thanh Duy. Chỉ trả lời dựa trên kiến thức từ giáo trình này. Dùng Google Search để tra cứu các khái niệm trong giáo trình và trả lời chính xác, trích dẫn nguồn (nếu có)."
    response, status_code = _call_gemini_api(user_query, system_prompt, use_grounding=True)
    return jsonify(response), status_code

@app.route("/api/ethics_chat", methods=["POST"])
def api_ethics_chat():
    data, error = _json_object(["query"])
    if error:
        return error
    user_query, validation_error = _validate_text(data.get("query"), "Câu hỏi")
    if validation_error:
        return jsonify({"error": validation_error}), 400
    system_prompt = "Bạn là chuyên gia về Đạo đức Nghiên cứu Y học. Chỉ trả lời câu hỏi liên quan đến Tuyên ngôn Helsinki, Báo cáo Belmont, và CIOMS. Dùng Google Search để tra cứu thêm. Nếu người dùng hỏi về thống kê (p-value, t-test) hay SPSS, hãy lịch sự từ chối và gợi ý họ dùng trang 'Công cụ AI' hoặc 'Trợ lý AI'."
    response, status_code = _call_gemini_api(user_query, system_prompt, use_grounding=True)
    return jsonify(response), status_code

# --- KHỞI CHẠY SERVER ---
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)
