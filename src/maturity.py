"""Maturity Evaluation, Tech Stack Extraction, Quick Run & Velocity Detection.

Provides:
1. Velocity Score & Breakout Star detection based on star trajectory.
2. Maturity rating (Production Ready 🟢 / Beta 🟡 / Experimental 🟠).
3. Underlying tech stack extraction.
4. One-line quick run/install command detection from README.
"""

import re
from typing import List, Optional, Tuple


def measured_star_count(val: Optional[str]) -> Optional[int]:
    """Keep missing or malformed measurements distinct from an observed zero."""
    clean = str(val).strip().replace(",", "").replace(" ", "").lower()
    match = re.fullmatch(r"\+?(\d+(?:\.\d+)?)([km]?)", clean)
    if not match:
        return None
    count = float(match[1]) * {"": 1, "k": 1000, "m": 1000000}[match[2]]
    return int(count) if count < 2**63 else None


def parse_star_count(val: Optional[str]) -> int:
    """Use zero as the fallback for sorting and velocity calculations."""
    return measured_star_count(val) or 0


def calculate_velocity(
    stars_since_str: str,
    stars_total_str: str,
    timeframe: str = "daily",
) -> Tuple[float, str, str]:
    """Estimate stars per day and classify activity using a normalized period.

    The score is stars/day, not a percentage of total stars. It is an estimate
    because GitHub's weekly and monthly Trending windows are calendar periods.
    Returns (estimated_stars_per_day, label, badge).
    """
    since = max(0, parse_star_count(stars_since_str))
    total = max(0, parse_star_count(stars_total_str))
    period_days = {"daily": 1, "weekly": 7, "monthly": 30}.get(timeframe, 1)
    period_name = {"daily": "ngày", "weekly": "tuần", "monthly": "tháng"}.get(timeframe, "kỳ")

    if total <= 0 or stars_since_str in (None, ""):
        return 0.0, "⚪ CHƯA ĐỦ DỮ LIỆU", "⚪ Chưa đủ dữ liệu tăng trưởng"

    stars_per_day = round(since / period_days, 2)
    daily_share_pct = (stars_per_day / total) * 100
    count_badge = f"+{since:,}★/{period_name}"

    # These thresholds are estimates, not predictions or verified growth rates.
    if (total < 3000 and stars_per_day >= 150) or (daily_share_pct >= 10.0 and stars_per_day >= 100):
        return stars_per_day, "🔥 MỚI NỔI & CỰC HOT", f"🔥 Breakout Star ({count_badge}; ước tính)"

    if daily_share_pct >= 5.0 or stars_per_day >= 350:
        return stars_per_day, "⚡ TĂNG TRƯỞNG THẦN TỐC", f"⚡ High Velocity ({count_badge}; ước tính)"

    if total >= 25000 and daily_share_pct < 3.0:
        return stars_per_day, "🏛️ DỰ ÁN KINH ĐIỂN", f"🏛️ Established ({total // 1000}k★; {count_badge})"

    return stars_per_day, "📈 TĂNG TRƯỞNG ỔN ĐỊNH", f"📈 Steady ({count_badge}; ước tính)"


# Common tech stack signatures to detect in README or description
TECH_STACK_SIGNATURES = {
    # AI / ML
    "PyTorch": [r"\bpytorch\b", r"\btorch\b"],
    "TensorFlow": [r"\btensorflow\b"],
    "Transformers": [r"\btransformers\b", r"\bhuggingface\b"],
    "LangChain": [r"\blangchain\b"],
    "LlamaIndex": [r"\bllamaindex\b"],
    "Ollama": [r"\bollama\b"],
    "vLLM": [r"\bvllm\b"],
    "CUDA": [r"\bcuda\b", r"\bnvidia\b"],
    "ONNX": [r"\bonnx\b"],
    # Backend & Web
    "FastAPI": [r"\bfastapi\b"],
    "Next.js": [r"\bnext\.?js\b"],
    "React": [r"\breact\b", r"\breactjs\b"],
    "Vue": [r"\bvue\.?js\b", r"\bvue\b"],
    "Svelte": [r"\bsvelte\b"],
    "Tailwind": [r"\btailwind\b", r"\btailwindcss\b"],
    "Tokio": [r"\btokio\b"],
    "Express": [r"\bexpress\.?js\b"],
    # Infra & DB
    "Docker": [r"\bdocker\b", r"\bdocker-compose\b", r"\bdockerfile\b"],
    "Kubernetes": [r"\bkubernetes\b", r"\bk8s\b"],
    "PostgreSQL": [r"\bpostgres\b", r"\bpostgresql\b"],
    "SQLite": [r"\bsqlite\b"],
    "Redis": [r"\bredis\b"],
    "DuckDB": [r"\bduckdb\b"],
    "Qdrant": [r"\bqdrant\b"],
    "Chroma": [r"\bchromadb\b", r"\bchroma\b"],
    "Milvus": [r"\bmilvus\b"],
    # Client / Native
    "WebAssembly": [r"\bwebassembly\b", r"\bwasm\b"],
    "Electron": [r"\belectron\b"],
    "Tauri": [r"\btauri\b"],
}


def extract_tech_stack(corpus: str) -> List[str]:
    """Extract recognized technologies and frameworks from README/description."""
    if not corpus:
        return []
    corpus_lower = corpus.lower()
    detected = []
    for tech, patterns in TECH_STACK_SIGNATURES.items():
        for pat in patterns:
            if re.search(pat, corpus_lower):
                detected.append(tech)
                break
    return detected[:6]


def collect_maturity_signals(readme_raw: Optional[str], repo_type: str = "tool_app") -> List[str]:
    """List maturity indicators mentioned in the README; these are not verified."""
    if repo_type == "course_tutorial":
        return ["Đánh giá mức độ đầy đủ của tài liệu, không phải độ sẵn sàng phần mềm."]
    if repo_type == "awesome_list":
        return ["Repository là danh mục tài nguyên; không áp dụng tiêu chí triển khai phần mềm."]
    if repo_type == "dataset_benchmark":
        return ["Repository là dataset/benchmark; không áp dụng tiêu chí triển khai phần mềm."]

    readme = (readme_raw or "").lower()
    if not readme.strip():
        return []

    checks = (
        (r"actions/workflows|circleci|travis-ci|codecov|badge\.svg", "README đề cập CI hoặc badge (chưa xác minh trạng thái chạy)."),
        (r"\btests?\b|pytest|npm test|cargo test|go test|benchmark", "README đề cập test/benchmark (chưa chạy xác minh)."),
        (r"docker run|docker-compose|helm|kubernetes|k8s|deploy", "README đề cập cách triển khai."),
        (r"pip install|npm install|cargo install|brew install|go install", "README đề cập gói/lệnh cài đặt."),
        (r"license|apache 2\.0|mit license|bsd", "README đề cập license (chưa xác minh file/license áp dụng)."),
        (r"documentation|docs\.|readthedocs|contributing\.md|api reference", "README đề cập tài liệu hướng dẫn."),
    )
    return [description for pattern, description in checks if re.search(pattern, readme)]


def evaluate_maturity(
    name: str,
    description: str,
    readme_raw: Optional[str] = None,
    stars_total_str: str = "0",
    repo_type: str = "tool_app",
) -> Tuple[str, str]:
    """Estimate maturity from documented signals; do not treat it as verification.

    Returns:
        (maturity_level, maturity_badge)
        Levels include 'production' (signals only), 'beta', 'experimental', and 'unknown'.
    """
    # 0. Specialized evaluation for non-software repositories
    if repo_type == "course_tutorial":
        readme = (readme_raw or "").lower()
        if any(w in readme for w in ("syllabus", "table of contents", "chapter", "lecture", "assignment", "curriculum")):
            return "comprehensive", "📚 Giáo trình hoàn chỉnh"
        return "unknown", "⚪ Chưa đủ dữ liệu về tài liệu giáo trình"

    if repo_type == "awesome_list":
        return "unknown", "📋 Danh mục tài nguyên (không áp dụng maturity phần mềm)"

    if repo_type == "dataset_benchmark":
        return "unknown", "📊 Dataset / Benchmark (không áp dụng maturity phần mềm)"

    readme = (readme_raw or "").lower()
    desc = (description or "").lower()
    full_text = f"{desc}\n{readme[:4000]}"

    # Explicit project status is useful evidence, but the score below is not a
    # substitute for checking CI, releases, license, or running the software.
    experimental_keywords = [
        "proof of concept", "poc", "experimental", "toy project", "demo only",
        "research prototype", "work in progress", "wip", "not ready for production",
        "early preview", "pre-alpha", "for research purposes only"
    ]
    for exp_kw in experimental_keywords:
        if exp_kw in full_text:
            return "experimental", "🟠 Experimental / Prototype"

    if not readme.strip():
        return "unknown", "⚪ Chưa đủ dữ liệu để đánh giá"

    # Score only indicators present in documentation. Star count is not a
    # maturity signal and is deliberately excluded.
    score = 0
    if re.search(r"actions/workflows|circleci|travis-ci|codecov|badge\.svg", readme):
        score += 2
    if re.search(r"\btests?\b|pytest|npm test|cargo test|go test|benchmark", readme):
        score += 2

    # Docker / Deployment ready
    if re.search(r"docker run|docker-compose|helm|kubernetes|k8s|deploy", readme):
        score += 2

    # Package distribution (pip, npm, cargo, brew)
    if re.search(r"pip install|npm install|cargo install|brew install|go install", readme):
        score += 2

    # License
    if re.search(r"license|apache 2\.0|mit license|bsd", readme):
        score += 1

    # Community & Documentation
    if re.search(r"documentation|docs\.|readthedocs|contributing\.md|api reference", readme):
        score += 2

    if score >= 6:
        return "production", "🟢 Nhiều tín hiệu triển khai (chưa xác minh)"
    elif score >= 3:
        return "beta", "🟡 Có tín hiệu phát triển (chưa xác minh)"
    else:
        return "unknown", "⚪ Chưa đủ tín hiệu để đánh giá"


def extract_quick_run(
    readme_raw: Optional[str] = None,
    language: str = "",
    repo_type: str = "tool_app",
) -> Optional[str]:
    """Detect and extract a one-liner quick run / installation command from README."""
    if not readme_raw or repo_type in ("course_tutorial", "awesome_list", "dataset_benchmark"):
        return None

    # Prefer installation/quick-start sections. Keep exact arguments and versions.
    from src.research import sections
    parts = sections(readme_raw)
    preferred = [(title, body) for title, body in parts if any(word in title.lower() for word in
                 ("install", "quickstart", "quick start", "getting started", "setup"))]
    candidates = preferred or parts
    command_start = re.compile(r"^(?:docker run|docker compose up|docker-compose up|pip install|pip3 install|uv pip install|npx|npm install|pnpm add|cargo install|brew install|go install|curl)\s+\S", re.I)
    for _, body in candidates:
        for line in body.splitlines():
            command = line.strip()
            if command.startswith("$ "):
                command = command[2:]
            if command.startswith("`") and command.endswith("`"):
                command = command.strip("`")
            # Inline installation instructions: extract the complete backtick command.
            inline = re.findall(r"`([^`\n]+)`", command)
            for value in inline or [command]:
                if command_start.match(value) and len(value) <= 500 and not value.endswith("\\") and "..." not in value:
                    return value
    return None
