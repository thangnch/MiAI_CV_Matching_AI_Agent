"""Định nghĩa các tool phục vụ agent tìm kiếm việc làm."""

import asyncio
import logging
from typing import List, Dict, Union, Optional

from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_openai import OpenAIEmbeddings
from langchain_chroma import Chroma

logger = logging.getLogger(__name__)

# Cấu hình vector store dùng chung
_COLLECTION_NAME = "job_postings"
_EMBEDDING_MODEL = "text-embedding-3-small"
_PERSIST_DIR = "./chroma_db"



def _get_vector_store() -> Chroma:
    """Khởi tạo kết nối tới ChromaDB vector store."""
    embedding_fn = OpenAIEmbeddings(model=_EMBEDDING_MODEL)
    return Chroma(
        collection_name=_COLLECTION_NAME,
        embedding_function=embedding_fn,
        persist_directory=_PERSIST_DIR,
    )


def _normalize_filter(raw_filter: Optional[Union[str, Dict]]) -> Optional[Dict]:
    """Chuẩn hóa tham số lọc thành format where_document của Chroma."""
    if raw_filter is None:
        return None
    if isinstance(raw_filter, str):
        return {"$contains": raw_filter}
    if isinstance(raw_filter, dict):
        return raw_filter
    return None


def _format_result(metadata: Dict, content: str) -> Dict:
    """Ghép metadata và page_content thành một dictionary kết quả."""
    output = dict(metadata)
    output["content"] = content
    return output


@tool
async def search_jobs(query: str, top_k: int = 5, where_document: Optional[Union[str, Dict]] = None) -> List[Dict]:
    """
    Tìm kiếm các bài đăng tuyển dụng phù hợp dựa trên câu query ngôn ngữ tự nhiên.
    Dùng tool này để tìm việc khớp với kỹ năng và kinh nghiệm của ứng viên.

    Args:
        query: Chuỗi tìm kiếm (ví dụ: "Senior Python Developer with AWS experience")
        top_k: Số lượng kết quả trả về (mặc định: 5)
        where_document: Filter tùy chọn cho nội dung document.
                        - Nếu truyền string, sẽ thực hiện tìm kiếm "$contains" (phân biệt hoa thường).
                        - Nếu truyền dictionary, sẽ được truyền thẳng làm Chroma `where_document` filter.
                          Có thể dùng logical operator như "$and" và "$or".
                          Ví dụ: {"$and": [{"$contains": "Remote"}, {"$contains": "Python"}]}
    """
    store = _get_vector_store()

    # Xây dựng search params
    search_params: Dict = {"k": top_k}
    doc_filter = _normalize_filter(where_document)
    if doc_filter is not None:
        search_params["where_document"] = doc_filter

    # Gọi similarity_search trên vector store
    matched_docs = await store.asimilarity_search(query, **search_params)

    # Format kết quả trả về cho agent
    return [_format_result(doc.metadata, doc.page_content) for doc in matched_docs]
