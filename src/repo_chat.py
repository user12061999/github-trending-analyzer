"""Interactive Repo Q&A / Chat module for GitHub Trending Analyzer.

Allows developers to ask deep technical questions about any trending repository,
answered via Gemini AI with citation grounding or through heuristic semantic
document retrieval with zero external dependencies.
"""

import json
import os
import re
import sys
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from src.fetcher import fetch_repo_readme
from src.grounding import soften_hype_phrases


def get_repo_context_from_db(full_name: str, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Retrieve existing analysis snapshot from SQLite history."""
    try:
        from src.history_db import get_connection
        conn = get_connection(db_path)
        try:
            row = conn.execute("""
                SELECT analysis_json FROM repo_snapshots
                WHERE full_name = ?
                ORDER BY captured_at DESC LIMIT 1
            """, (full_name,)).fetchone()
            if row and row["analysis_json"]:
                return json.loads(row["analysis_json"])
        finally:
            conn.close()
    except Exception:
        pass
    return None


def heuristic_search_answer(
    full_name: str,
    question: str,
    analysis_dict: Optional[Dict[str, Any]] = None,
    readme_text: Optional[str] = None
) -> Tuple[str, List[Dict[str, str]]]:
    """Provide a grounded answer using semantic keyword matching and document extraction."""
    q_lower = question.lower()
    sources = []
    paragraphs = []

    # 1. Comprehensive Intent Analysis
    is_offline_req = any(w in q_lower for w in ["offline", "local", "cục bộ", "mạng", "gpu", "phần cứng", "hardware", "yêu cầu", "cấu hình", "hệ điều hành", "os", "windows", "linux", "mac", "ram", "cpu"])
    is_comparison = any(w in q_lower for w in ["so sánh", "so voi", "khác gì", "thay thế", "alternative", "hơn gì", "kém gì", "vs", "compare"])
    is_architecture = any(w in q_lower for w in ["cơ chế", "hoạt động", "luồng", "kiến trúc", "how it works", "architecture", "nguyên lý"])
    is_install = any(w in q_lower for w in ["cài đặt", "chạy thử", "lệnh", "install", "quick run", "bắt đầu", "setup", "hướng dẫn", "cách dùng", "cách chạy", "how to use", "how to run"])
    is_license = any(w in q_lower for w in ["license", "bản quyền", "thương mại", "commercial", "agpl", "mit", "apache", "miễn phí", "free", "chi phí", "tính phí", "trả phí", "có mất tiền"])
    is_purpose = any(w in q_lower for w in ["làm gì", "tác dụng", "mục đích", "sinh ra để", "bài toán", "giải quyết", "công dụng", "chức năng", "purpose", "what does", "to do"])
    is_audience = any(w in q_lower for w in ["ai nên dùng", "dành cho ai", "đối tượng", "chuyên ngành", "vị trí", "phù hợp", "target", "audience", "who is", "who should"])
    is_tech = any(w in q_lower for w in ["viết bằng", "ngôn ngữ", "tech stack", "công nghệ", "framework", "thư viện", "language", "written in"])
    is_features = any(w in q_lower for w in ["tính năng", "điểm mạnh", "ưu điểm", "nổi bật", "có gì hay", "có tính năng", "features", "highlights"])
    is_maturity = any(w in q_lower for w in ["đánh giá", "ổn định", "sẵn sàng", "độ chín", "chín muồi", "production", "beta", "thử nghiệm", "maturity", "stable", "an toàn"])
    is_trending = any(w in q_lower for w in ["tại sao hot", "bao nhiêu star", "stars", "lượt star", "nhiều sao", "thịnh hành", "tăng trưởng", "bứt phá", "velocity", "why trending"])

    if analysis_dict:
        # Check specific fields
        if is_purpose:
            core = analysis_dict.get("core_purpose") or analysis_dict.get("description")
            if core:
                paragraphs.append(f"**Tác dụng cốt lõi:** {core}")
            impact = analysis_dict.get("real_world_impact")
            if impact and "Chưa có bằng chứng độc lập" not in impact:
                paragraphs.append(f"**Bài toán thực tế giải quyết:** {impact}")
            if analysis_dict.get("category"):
                paragraphs.append(f"**Lĩnh vực chuyên môn:** {analysis_dict['category']}")
            sources.append({"id": "[S1]", "title": "core_purpose"})

        if is_audience:
            if analysis_dict.get("target_roles"):
                paragraphs.append(f"**Vị trí công việc phù hợp:** {analysis_dict['target_roles']}")
            if analysis_dict.get("suitable_major"):
                paragraphs.append(f"**Chuyên ngành đào tạo:** {analysis_dict['suitable_major']}")
            sources.append({"id": "[S1]", "title": "target_roles"})

        if is_tech:
            if analysis_dict.get("language"):
                paragraphs.append(f"**Ngôn ngữ lập trình chính:** {analysis_dict['language']}")
            if analysis_dict.get("tech_stack"):
                paragraphs.append(f"**Tech Stack nhận diện:** {', '.join(analysis_dict['tech_stack'])}")
            sources.append({"id": "[S1]", "title": "tech_stack"})

        if is_features and analysis_dict.get("key_features"):
            feats = "\n".join(f"- {f}" for f in analysis_dict["key_features"])
            paragraphs.append(f"**Tính năng nổi bật:**\n{feats}")
            sources.append({"id": "[S1]", "title": "key_features"})

        if is_maturity:
            badge = analysis_dict.get("maturity_badge", "")
            verdict = analysis_dict.get("quick_verdict", "")
            paragraphs.append(f"**Mức độ hoàn thiện:** {badge}\n{verdict}")
            if analysis_dict.get("limitations"):
                paragraphs.append("**Giới hạn cần lưu ý:** " + " ".join(analysis_dict["limitations"]))
            sources.append({"id": "[S1]", "title": "maturity"})

        if is_trending:
            stars = analysis_dict.get("stars_total", "")
            since = analysis_dict.get("stars_since", "")
            why = analysis_dict.get("why_trending", "")
            vel = analysis_dict.get("velocity_badge", "")
            paragraphs.append(f"**Tốc độ tăng trưởng:** {vel} (★ +{since} stars trong kỳ, tổng cộng {stars} stars)")
            if why:
                paragraphs.append(f"**Lý do thịnh hành:** {why}")
            sources.append({"id": "[S1]", "title": "velocity"})

        if is_offline_req and analysis_dict.get("adoption_notes"):
            notes = " ".join(analysis_dict["adoption_notes"])
            paragraphs.append(f"**Yêu cầu môi trường & Cấu hình:** {notes}")
            sources.append({"id": "[S1]", "title": "adoption_notes"})

        if is_comparison:
            if analysis_dict.get("commercial_alternative"):
                paragraphs.append(f"**Định vị thay thế:** Dự án được định vị là giải pháp thay thế mã nguồn mở cho **{analysis_dict['commercial_alternative']}**.")
            if analysis_dict.get("comparisons"):
                paragraphs.append("**So sánh kỹ thuật:** " + " ".join(analysis_dict["comparisons"]))
            sources.append({"id": "[S1]", "title": "comparisons"})

        if is_architecture and analysis_dict.get("how_it_works"):
            paragraphs.append("**Cơ chế hoạt động:** " + " ".join(analysis_dict["how_it_works"]))
            sources.append({"id": "[S1]", "title": "how_it_works"})

        if is_install:
            if analysis_dict.get("quick_run"):
                paragraphs.append(f"**Lệnh cài đặt / chạy nhanh:** `{analysis_dict['quick_run']}`")
            if analysis_dict.get("adoption_notes"):
                paragraphs.append("**Hướng dẫn triển khai:** " + " ".join(analysis_dict["adoption_notes"]))
            if analysis_dict.get("practical_examples"):
                paragraphs.append("**Ví dụ sử dụng:** " + " ".join(analysis_dict["practical_examples"]))
            sources.append({"id": "[S1]", "title": "quick_run"})

        if is_license:
            alt = analysis_dict.get("commercial_alternative", "")
            paragraphs.append(f"**Bản quyền & Sử dụng:** Đây là dự án mã nguồn mở công khai trên GitHub ({analysis_dict.get('url', '')}).")
            if alt:
                paragraphs.append(f"Dự án cho phép sử dụng miễn phí thay thế cho giải pháp thương mại đắt đỏ **{alt}**.")
            sources.append({"id": "[S1]", "title": "license"})

    # If specific paragraphs found, format coherent answer
    if paragraphs:
        answer = "\n\n".join(paragraphs)
        return answer, sources

    # Fallback to searching README if available (with bilingual keyword expansion)
    if readme_text:
        keywords = [w for w in re.split(r"\s+", q_lower) if len(w) >= 3 and w not in ("cho", "với", "như", "nào", "được", "không", "những", "trong", "dự", "án")]
        
        # Expand common Vietnamese terms to English equivalents for README search
        VI_EN_MAP = {
            "cài đặt": ["install", "installation", "setup", "build"],
            "chạy": ["run", "quickstart", "start", "exec"],
            "dữ liệu": ["data", "dataset", "database"],
            "mô hình": ["model", "weights"],
            "cấu hình": ["config", "configuration", "settings", "env"],
            "bảo mật": ["security", "auth", "token", "permission"],
            "mạng": ["network", "proxy", "http", "api", "port"],
            "tốc độ": ["performance", "benchmark", "fast", "speed", "throughput"],
            "bộ nhớ": ["memory", "ram", "cache"],
            "tính năng": ["features", "highlight"],
            "hỗ trợ": ["support", "compatible"],
            "tìm kiếm": ["search", "query"],
        }
        for vi_kw, en_synonyms in VI_EN_MAP.items():
            if vi_kw in q_lower:
                keywords.extend(en_synonyms)

        matched_lines = []
        for line in readme_text.splitlines():
            line_str = line.strip()
            if not line_str or line_str.startswith("#"):
                continue
            matches = sum(1 for kw in keywords if kw in line_str.lower())
            if matches >= 1:
                matched_lines.append((matches, line_str))

        if matched_lines:
            matched_lines.sort(key=lambda x: -x[0])
            best_excerpts = [line for _, line in matched_lines[:3]]
            sources.append({"id": "[README]", "title": "README.md"})
            answer = "Dựa trên tài liệu README của dự án:\n\n" + "\n\n".join(f"- {exc}" for exc in best_excerpts)
            return answer, sources

    # General default summary fallback
    if analysis_dict:
        core = analysis_dict.get("core_purpose") or analysis_dict.get("description", "")
        verdict = analysis_dict.get("quick_verdict", "")
        roles = analysis_dict.get("target_roles", "")
        quick = analysis_dict.get("quick_run", "")
        
        parts = [f"**Tác dụng cốt lõi của {full_name}:** {core}"]
        if roles:
            parts.append(f"**Đối tượng sử dụng:** {roles}")
        if quick:
            parts.append(f"**Lệnh chạy nhanh:** `{quick}`")
        if verdict:
            parts.append(f"**Đánh giá tổng quan:** {verdict}")
        
        parts.append("*(💡 Mẹo: Bạn có thể bật cờ `--ai` khi khởi động server với khóa DEEPSEEK_API_KEY hoặc GEMINI_API_KEY để trò chuyện và hỏi đáp tự do không giới hạn với mô hình AI chuyên sâu).*")
        return ("\n\n".join(parts), [{"id": "[S1]", "title": "summary"}])

    return ("Chưa có đủ tài liệu hoặc dữ liệu phân tích cho repository này. Hãy đảm bảo repository có README hoặc thử tải lại.", [])


def _format_chat_history(history: Optional[List[Dict[str, Any]]], max_turns: int = 6) -> str:
    """Sanitize and format recent conversation turns for multi-turn Q&A context."""
    if not isinstance(history, list) or not history:
        return ""
    lines = []
    for item in history[-max_turns:]:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role", "")).strip().lower()
        content = str(item.get("content", "")).strip()
        if not content or role not in ("user", "assistant"):
            continue
        prefix = "Người dùng" if role == "user" else "Trợ lý"
        lines.append(f"{prefix}: {content[:800]}")
    return "\n".join(lines)


def ask_repo_ai(
    full_name: str,
    question: str,
    context_text: str,
    gemini_api_key: Optional[str] = None,
    model: Optional[str] = None,
    provider: Optional[str] = None,
    deepseek_api_key: Optional[str] = None,
    openai_api_key: Optional[str] = None,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    history: Optional[List[Dict[str, Any]]] = None,
) -> Optional[Tuple[str, List[Dict[str, str]]]]:
    """Ask DeepSeek, OpenAI, Custom OpenAI-compatible, or Gemini a technical question."""
    from src.analyzer import call_ai_completion, resolve_ai_provider

    resolved_provider, key, resolved_model = resolve_ai_provider(
        provider=provider,
        gemini_api_key=gemini_api_key,
        deepseek_api_key=deepseek_api_key,
        openai_api_key=openai_api_key,
        api_key=api_key,
        base_url=base_url,
        model=model,
    )
    if not key:
        return None

    context_limit = 24000 if resolved_provider in ("deepseek", "openai", "custom") else 12000

    system_prompt = (
        f"Bạn là chuyên gia tư vấn kỹ thuật mã nguồn mở cấp cao. "
        f"Người dùng đang đặt câu hỏi kỹ thuật về repository '{full_name}'.\n"
        f"Hãy trả lời bằng tiếng Việt dựa TRỰC TIẾP trên ngữ cảnh tài liệu dự án được cung cấp dưới đây.\n"
        f"Nguyên tắc cốt lõi:\n"
        f"1. Khách quan, trung thực; trích dẫn nguồn ID [S1], [S2] hoặc section tài liệu khi nêu chi tiết kỹ thuật.\n"
        f"2. Phân biệt rõ ràng giữa tuyên bố của tác giả với kiểm chứng thực tế.\n"
        f"3. Nếu tài liệu không nhắc đến hoặc chưa có thông tin, hãy trả lời thẳng thắn là 'Tài liệu chưa cung cấp thông tin này' thay vì tự suy đoán.\n"
        f"4. Súc tích, thực dụng, đi thẳng vào câu trả lời có cấu trúc rõ ràng."
    )

    history_block = _format_chat_history(history)
    history_section = f"\nLịch sử trao đổi gần đây:\n{history_block}\n" if history_block else ""

    user_prompt = f"""Ngữ cảnh tài liệu về dự án '{full_name}':
\"\"\"
{context_text[:context_limit]}
\"\"\"
{history_section}
Câu hỏi của lập trình viên:
{question}
"""

    try:
        answer = call_ai_completion(
            provider=resolved_provider,
            api_key=key,
            model=resolved_model,
            system_instruction=system_prompt,
            prompt=user_prompt,
            json_mode=False,
            temperature=0.2,
            timeout=60 if resolved_provider in ("deepseek", "openai", "custom") else 45,
            base_url=base_url,
        )
        answer = soften_hype_phrases(answer)
        label_map = {"deepseek": "DeepSeek", "openai": "OpenAI", "custom": "Custom AI", "gemini": "Gemini"}
        provider_label = label_map.get(resolved_provider, resolved_provider.capitalize())
        return answer, [{"id": "[AI]", "title": f"{provider_label} ({resolved_model})"}]
    except Exception as exc:
        print(f"⚠️ Repo Q&A AI ({resolved_provider}) không hoàn thành ({type(exc).__name__}): {exc}", file=sys.stderr)
        return None


def ask_repo(
    full_name: str,
    question: str,
    use_ai: bool = False,
    gemini_api_key: Optional[str] = None,
    model: Optional[str] = None,
    db_path: Optional[str] = None,
    cached_analysis: Optional[Dict[str, Any]] = None,
    provider: Optional[str] = None,
    deepseek_api_key: Optional[str] = None,
    openai_api_key: Optional[str] = None,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    history: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Main Q&A interface for a repository."""
    # 1. Fetch analysis from memory/DB or argument
    analysis = cached_analysis or get_repo_context_from_db(full_name, db_path=db_path)

    # 2. Fetch README if available
    owner, repo_name = full_name.split("/") if "/" in full_name else ("", full_name)
    readme_text = fetch_repo_readme(owner, repo_name, use_cache=True) if owner else None

    # 3. Assemble context
    context_parts = []
    if analysis:
        context_parts.append(f"Mô tả: {analysis.get('description', '')}")
        context_parts.append(f"Tác dụng cốt lõi: {analysis.get('core_purpose', '')}")
        if analysis.get("key_features"):
            context_parts.append("Tính năng: " + "; ".join(analysis["key_features"]))
        if analysis.get("how_it_works"):
            context_parts.append("Cách hoạt động: " + "; ".join(analysis["how_it_works"]))
        if analysis.get("adoption_notes"):
            context_parts.append("Yêu cầu triển khai: " + "; ".join(analysis["adoption_notes"]))
        if analysis.get("limitations"):
            context_parts.append("Giới hạn: " + "; ".join(analysis["limitations"]))
        if analysis.get("comparisons"):
            context_parts.append("So sánh: " + "; ".join(analysis["comparisons"]))
        if analysis.get("commercial_alternative"):
            context_parts.append(f"Thay thế thương mại: {analysis['commercial_alternative']}")
        if analysis.get("quick_run"):
            context_parts.append(f"Lệnh chạy thử: {analysis['quick_run']}")

    if readme_text:
        context_parts.append(f"Nội dung README:\n{readme_text[:12000]}")

    q_lower = (question or "").lower()
    wants_code_context = any(
        kw in q_lower
        for kw in (
            "kiến trúc", "architecture", "file", "thư mục", "folder", "code", "mã nguồn",
            "entry", "cấu hình", "config", "docker", "dependencies", "package", "triển khai", "luồng",
        )
    )
    if use_ai and wants_code_context and owner and repo_name:
        try:
            from types import SimpleNamespace
            from src.research import collect_code_context_sources
            code_sources, _ = collect_code_context_sources(SimpleNamespace(owner=owner, repo=repo_name), start_id=2)
            for src in code_sources[:3]:
                snippet = (src.get("content") or "")[:3000]
                if snippet:
                    context_parts.append(f"[{src.get('id', 'CODE')}] {src.get('title', 'Code context')}:\n{snippet}")
        except Exception:
            pass

    full_context = "\n\n".join(context_parts)

    # 4. Resolve via AI or Heuristic
    answer_text = None
    sources = []
    engine = "heuristic"

    if use_ai:
        from src.analyzer import resolve_ai_provider
        resolved_provider, _, resolved_model = resolve_ai_provider(
            provider=provider,
            gemini_api_key=gemini_api_key,
            deepseek_api_key=deepseek_api_key,
            openai_api_key=openai_api_key,
            api_key=api_key,
            base_url=base_url,
            model=model,
        )
        ai_res = ask_repo_ai(
            full_name=full_name,
            question=question,
            context_text=full_context,
            gemini_api_key=gemini_api_key,
            model=model,
            provider=provider,
            deepseek_api_key=deepseek_api_key,
            openai_api_key=openai_api_key,
            api_key=api_key,
            base_url=base_url,
            history=history,
        )
        if ai_res:
            answer_text, sources = ai_res
            engine = f"ai ({resolved_provider}: {resolved_model})"

    if not answer_text:
        answer_text, sources = heuristic_search_answer(
            full_name=full_name,
            question=question,
            analysis_dict=analysis,
            readme_text=readme_text,
        )

    return {
        "full_name": full_name,
        "question": question,
        "answer": answer_text,
        "sources": sources,
        "engine_used": engine,
    }
