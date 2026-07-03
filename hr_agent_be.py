import uvicorn
import json
import base64
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from hr_agent import get_agent

app = FastAPI(
    title="Trợ Lý Tuyển Dụng AI",
    description="API hỗ trợ phân tích CV và gợi ý công việc phù hợp bằng AI Agent",
    version="1.0.0",
)

# Cho phép CORS khi phát triển local
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check():
    """Kiểm tra trạng thái hoạt động của server."""
    return {"status": "ok", "message": "Hệ thống đang hoạt động bình thường"}


@app.post("/find_jobs")
async def find_jobs(resume: UploadFile = File(...)):
    """
    Nhận file CV (PDF), phân tích và tìm kiếm công việc phù hợp.
    Trả về kết quả dạng Server-Sent Events (SSE) để cập nhật tiến trình realtime.
    """
    # Đọc và mã hoá PDF sang base64
    content = await resume.read()
    base64_pdf = base64.b64encode(content).decode("utf-8")
    file_size_kb = len(content) / 1024

    async def event_generator():
        agent = get_agent()
        print(f"🚀 Bắt đầu phân tích CV: {resume.filename} ({file_size_kb:.1f} KB)")

        # Gửi thông báo bắt đầu xử lý
        yield f"data: {json.dumps({'type': 'status', 'content': '📄 Đã nhận CV, đang bắt đầu phân tích...'})}\n\n"

        # Xây dựng message đa phương tiện (text + file)
        msg_content = [
            {
                "type": "text",
                "text": "Đây là CV của tôi. Hãy phân tích và tìm các công việc phù hợp nhất cho tôi.",
            },
            {
                "type": "file",
                "base64": base64_pdf,
                "mime_type": "application/pdf",
                "filename": resume.filename,
            },
        ]

        # Stream quá trình thực thi của agent
        async for chunk in agent.astream(
                {"messages": [{"role": "user", "content": msg_content}]},
                stream_mode="values",
        ):
            # Kiểm tra message mới nhất trong cuộc hội thoại
            if "messages" in chunk:
                latest_message = chunk["messages"][-1]

                # 1. Agent quyết định gọi tool (tìm kiếm việc làm)
                if hasattr(latest_message, "tool_calls") and latest_message.tool_calls:
                    for tool_call in latest_message.tool_calls:
                        tool_name = tool_call.get("name", "unknown")
                        yield f"data: {json.dumps({'type': 'status', 'content': f'🔍 Đang tìm kiếm việc làm ({tool_name})...'})}\n\n"

                # 2. Kết quả trả về từ tool
                elif latest_message.type == "tool":
                    yield f"data: {json.dumps({'type': 'status', 'content': '✅ Đã tìm thấy việc làm, đang phân tích mức độ phù hợp...'})}\n\n"

                # 3. Kết quả cuối cùng từ AI
                elif latest_message.type == "ai" and latest_message.content:
                    content = latest_message.content
                    yield f"data: {json.dumps({'type': 'result', 'content': content})}\n\n"

        # Kết thúc stream
        print(f"✅ Hoàn tất phân tích CV: {resume.filename}")
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")

if __name__ == "__main__":
    uvicorn.run("hr_agent_be:app", host="0.0.0.0", port=8000, reload=True)