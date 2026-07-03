"""Khởi tạo và cấu hình LangChain agent cho hệ thống resume matching."""

import asyncio
import logging

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from langchain.agents.structured_output import ProviderStrategy

from hr_agent_tools import search_jobs
from hr_agent_format import MatchResponse

load_dotenv()

logger = logging.getLogger(__name__)


# Prompt hệ thống hướng dẫn agent hành xử như một Career Coach
_SYSTEM_INSTRUCTION = (
    "You act as a seasoned talent advisor with deep knowledge of hiring practices.\n"
    "Your mission is to match a candidate's profile against available positions in the database.\n\n"
    "Follow these steps:\n"
    "1. Review the candidate's background, skills, and experience from their resume.\n"
    "2. Use the `search_jobs` tool to query relevant openings. Run multiple searches with different keywords if necessary.\n"
    "3. Compare each returned position against the candidate's strengths and gaps.\n"
    "4. Pick the 3 strongest matches overall.\n"
    "5. For each match, you MUST provide ALL of these fields:\n"
    "   - job_id: the job posting ID\n"
    "   - job_title: position title\n"
    "   - job_url: the source URL of the posting\n"
    "   - match_score: integer 0-100\n"
    "   - strengths: list of candidate strengths matching this role\n"
    "   - reasoning: a single string explaining WHY this job is a good fit (DO NOT skip this field)\n"
    "   - missing_skills: list of skills the candidate lacks for this role\n"
    "   - improvement_tips: a single string with actionable advice (NOT a list)\n\n"
    "CRITICAL: The 'reasoning' field must be a non-empty string. "
    "The 'improvement_tips' field must be a single string, NOT a list.\n"
)

# Cấu hình model LLM
_LLM_MODEL = "gpt-4o-mini"
_LLM_TEMPERATURE = 0

def _build_llm() -> ChatOpenAI:
    """Tạo instance ChatOpenAI với cấu hình đã định."""
    return ChatOpenAI(model=_LLM_MODEL, temperature=_LLM_TEMPERATURE)



def get_agent():
    """Tạo và trả về Career Coach agent đã được cấu hình đầy đủ."""
    llm = _build_llm()

    agent = create_agent(
        model=llm,
        tools=[search_jobs],
        system_prompt=_SYSTEM_INSTRUCTION,
        response_format=ProviderStrategy(MatchResponse),
    )
    return agent


async def _run_demo():
    """Chạy demo agent với một resume mẫu."""
    logging.basicConfig(level=logging.INFO)
    logger.info("Khởi tạo agent...")

    agent = get_agent()

    # Resume mẫu để test
    sample_resume = (
        "John Doe\n"
        "Senior Software Engineer\n"
        "Skills: Python, AWS, Docker, Kubernetes, FastAPI, React\n"
        "Experience: 5 years building cloud-native applications.\n"
    )

    logger.info("Gửi resume mẫu cho agent xử lý...")
    result = await agent.ainvoke({
        "messages": [{"role": "user", "content": f"Here is my resume:\n{sample_resume}"}]
    })

    # Parse structured response
    structured_data: MatchResponse = result["structured_response"]

    print(f"\nTìm được {len(structured_data.matches)} kết quả phù hợp:\n")
    for match in structured_data.matches:
        print(f"  {match.job_title} (Score: {match.match_score}/100)")
        print(f"    Lý do: {match.reasoning}")
        print(f"    Điểm mạnh: {', '.join(match.strengths)}")
        print(f"    Thiếu: {', '.join(match.missing_skills)}")
        print("-" * 50)


if __name__ == "__main__":
    asyncio.run(_run_demo())