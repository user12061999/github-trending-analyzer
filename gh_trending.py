#!/usr/bin/env python3
"""
GitHub Trending Analyzer (`gh-trending`)
CLI entry point for analyzing trending repositories and their practical applications.
Zero-dependency by default (Python 3.8+ standard library).
"""

import argparse
import json
import os
import sys
import webbrowser

if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from src.analyzer import analyze_batch, analyze_repository
from src.fetcher import fetch_repo_readme
from src.formatter import (
    BOLD,
    CYAN,
    DIM,
    GREEN,
    MAGENTA,
    RESET,
    WHITE,
    YELLOW,
    format_repo_card,
    generate_markdown_report,
    print_banner,
)
from src.html_dashboard import save_and_open_html_dashboard
from src.scraper import get_trending_repos
from src.watchlist import load_watchlist, merge_watchlists, parse_match_argument


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="🔥 GitHub Trending Analyzer — Phân tích tác dụng và tính năng của các repo đang hot trên GitHub.",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        "--since", "-s",
        choices=["daily", "weekly", "monthly"],
        default="daily",
        help="Mốc thời gian trending (mặc định: daily)\n- daily: hôm nay\n- weekly: tuần này\n- monthly: tháng này",
    )
    parser.add_argument(
        "--lang", "--language", "-l",
        dest="language",
        type=str,
        default=None,
        help="Lọc theo ngôn ngữ lập trình (ví dụ: python, rust, typescript, go, c++...)",
    )
    parser.add_argument(
        "--limit", "-n",
        type=int,
        default=10,
        help="Số lượng repository cần phân tích (mặc định: 10)",
    )
    parser.add_argument(
        "--source",
        choices=["github", "hn"],
        default="github",
        help="Nguồn dữ liệu xu hướng:\n- github: GitHub Trending (mặc định)\n- hn: Hacker News Developer Trends",
    )
    parser.add_argument(
        "--hn",
        action="store_true",
        help="Lấy các repository đang được cộng đồng bàn luận sôi nổi nhất trên Hacker News",
    )
    parser.add_argument("--serve", action="store_true", help="Mở dashboard tìm kiếm project mới từ GitHub")
    parser.add_argument("--port", type=int, default=8766, help="Port dashboard local (mặc định 8766)")
    parser.add_argument("--no-browser", action="store_true", help="Không tự mở trình duyệt khi chạy server")
    parser.add_argument("--deep", action="store_true", help="Đọc README mới, metadata và tối đa 3 tài liệu trong repo; khi bật AI, thêm cây thư mục và tối đa 2 file cấu hình/điểm vào")
    parser.add_argument("--model", default=None, help="Model AI; ưu tiên hơn biến model của provider. Cờ này tự nó chưa bật AI")
    parser.add_argument(
        "--provider",
        choices=["auto", "deepseek", "openai", "gemini", "custom"],
        default=None,
        help="Provider AI; chọn deepseek/openai/gemini/custom tự bật AI, còn auto cần cờ kích hoạt như --ai",
    )
    parser.add_argument(
        "--api-key",
        type=str,
        default=None,
        help="Khoá API cho provider đã chọn; tự bật AI. Cờ key chỉ truyền vào CLI trực tiếp; --serve/lịch chạy dùng biến môi trường",
    )
    parser.add_argument(
        "--base-url",
        type=str,
        default=None,
        help="Base URL tương thích OpenAI cho CLI trực tiếp; tự bật AI. --serve/lịch chạy dùng biến base URL của provider; không áp dụng cho Gemini",
    )
    parser.add_argument(
        "--openai-key",
        type=str,
        default=None,
        help="Khoá OpenAI cho CLI trực tiếp; tự bật AI. --serve/lịch chạy dùng OPENAI_API_KEY",
    )
    parser.add_argument(
        "--deepseek-key",
        type=str,
        default=None,
        help="Khoá DeepSeek cho CLI trực tiếp; tự bật AI. --serve/lịch chạy dùng DEEPSEEK_API_KEY",
    )
    parser.add_argument(
        "--ai",
        action="store_true",
        help="Bật AI (DeepSeek, OpenAI, Gemini hoặc custom); gửi nội dung nguồn tới API đã chọn, có thể phát sinh phí",
    )
    parser.add_argument(
        "--gemini-key",
        type=str,
        default=None,
        help="Khoá Gemini cho CLI trực tiếp; tự bật AI. --serve/lịch chạy dùng GEMINI_API_KEY",
    )
    parser.add_argument(
        "--html", "--web",
        dest="open_web",
        action="store_true",
        help="Sinh và tự động mở Dashboard HTML trực quan trên trình duyệt",
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default=None,
        help="Đường dẫn file để xuất báo cáo Markdown (ví dụ: -o report.md)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Xuất dữ liệu thô dưới dạng JSON",
    )
    parser.add_argument(
        "--no-readme",
        action="store_true",
        help="Bỏ qua việc tải README chi tiết (chạy nhanh hơn, phân tích dựa trên mô tả)",
    )
    parser.add_argument(
        "--refresh-cache",
        action="store_true",
        help="Tải lại README, release và hoạt động cộng đồng. Khi chạy dashboard, bỏ qua cache phân tích AI.",
    )
    parser.add_argument(
        "--watchlist", "-w",
        action="store_true",
        help="Lọc và ưu tiên sắp xếp theo sở thích cấu hình trong watchlist.json",
    )
    parser.add_argument(
        "--topic",
        type=str,
        default=None,
        help="Tìm kiếm hoặc lọc repository theo GitHub topic / chủ đề cụ thể (ví dụ: --topic agent, --topic mcp, --topic rag)",
    )
    parser.add_argument(
        "--match", "-m",
        type=str,
        default=None,
        help="Chấm điểm tương thích theo từ khóa tức thì (ví dụ: -m 'agent,rag,rust')",
    )
    parser.add_argument(
        "--min-maturity",
        choices=["production", "beta", "experimental"],
        default=None,
        help="Lọc theo tín hiệu độ hoàn thiện tối thiểu; production chỉ là tín hiệu README, chưa xác minh",
    )
    parser.add_argument(
        "--alt", "--alternatives-only",
        dest="alternatives_only",
        action="store_true",
        help="Chỉ hiển thị các dự án định vị thay thế cho phần mềm/SaaS thương mại (ví dụ: ElevenLabs, Notion, Datadog...)",
    )
    parser.add_argument(
        "--type", "--repo-type",
        dest="repo_type",
        choices=["tool", "library", "model", "course", "awesome", "dataset"],
        default=None,
        help="Lọc theo loại repository:\n- tool: Công cụ / CLI / App\n- library: Thư viện / SDK\n- model: AI Model / Weights\n- course: Khóa học / Giáo trình / Sách\n- awesome: Awesome List\n- dataset: Dataset / Benchmark",
    )
    parser.add_argument(
        "--interactive", "-i",
        action="store_true",
        help="Bật chế độ menu tương tác (chọn repo để xem chi tiết hoặc mở trình duyệt)",
    )
    parser.add_argument(
        "--schedule-once",
        action="store_true",
        help="Chạy tác vụ tự động một lần, lưu báo cáo vào reports/ và gửi webhook nếu có",
    )
    parser.add_argument(
        "--daemon",
        action="store_true",
        help="Chạy ở chế độ tiến trình nền định kỳ (Scheduler Daemon)",
    )
    parser.add_argument(
        "--daemon-time",
        type=str,
        default="08:00",
        help="Thời gian chạy định kỳ mỗi ngày cho daemon (mặc định: 08:00)",
    )
    parser.add_argument(
        "--export-task",
        choices=["windows", "cron"],
        default=None,
        help="Xuất lệnh cài đặt tác vụ tự động theo hệ điều hành (windows hoặc cron)",
    )
    parser.add_argument(
        "--webhook",
        type=str,
        default=None,
        help="Webhook URL nhận thông báo tóm tắt khi hoàn thành tác vụ tự động (Discord / Slack)",
    )
    args = parser.parse_args()
    if args.deep and args.no_readme:
        parser.error("--deep cần README; không kết hợp với --no-readme")
    return args


def interactive_menu(analyses):
    """Provide an interactive terminal prompt to inspect repos or open them."""
    while True:
        print(f"\n{BOLD}{CYAN}=== MENU TƯƠNG TÁC ==={RESET}")
        print(f"Nhập số thứ tự (1-{len(analyses)}) để xem phân tích chi tiết")
        print(f"Nhập 'ask <số> <câu hỏi>' để đặt câu hỏi kỹ thuật (ví dụ: ask 1 có chạy offline không?)")
        print(f"Nhập 'o <số>' để mở repo trên trình duyệt (ví dụ: o 1)")
        print(f"Nhập 'w' để mở Dashboard HTML | Nhập 'q' để thoát")

        try:
            choice = input(f"{YELLOW}👉 Lựa chọn của bạn: {RESET}").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nĐã thoát.")
            break

        if not choice or choice.lower() == "q":
            print("Tạm biệt!")
            break

        if choice.lower() == "w":
            save_and_open_html_dashboard(analyses, open_browser=True)
            print(f"{GREEN}✓ Đã mở Dashboard HTML trên trình duyệt!{RESET}")
            continue

        if choice.lower().startswith("o "):
            parts = choice.split()
            if len(parts) >= 2 and parts[1].isdigit():
                idx = int(parts[1]) - 1
                if 0 <= idx < len(analyses):
                    repo_url = analyses[idx].url
                    print(f"{CYAN}Đang mở {repo_url}...{RESET}")
                    webbrowser.open(repo_url)
                else:
                    print(f"{MAGENTA}Số thứ tự không hợp lệ.{RESET}")
            continue

        if choice.lower().startswith("ask "):
            parts = choice.split(maxsplit=2)
            if len(parts) >= 3 and parts[1].isdigit():
                idx = int(parts[1]) - 1
                if 0 <= idx < len(analyses):
                    question = parts[2]
                    target_repo = analyses[idx]
                    print(f"\n{CYAN}⏳ Đang phân tích câu hỏi cho {target_repo.name}...{RESET}")
                    from src.repo_chat import ask_repo
                    ans_data = ask_repo(
                        full_name=target_repo.name,
                        question=question,
                        cached_analysis=target_repo.to_dict(),
                    )
                    print(f"\n{GREEN}{BOLD}💬 Trả lời ({ans_data['engine_used']}):{RESET}")
                    print(f"{WHITE}{ans_data['answer']}{RESET}\n")
                else:
                    print(f"{MAGENTA}Số thứ tự không hợp lệ.{RESET}")
            else:
                print(f"{YELLOW}Cú pháp đúng: ask <số thứ tự> <câu hỏi>{RESET}")
            continue

        if choice.isdigit():
            idx = int(choice) - 1
            if 0 <= idx < len(analyses):
                card = format_repo_card(analyses[idx], idx + 1, len(analyses), width=90)
                print(f"\n{card}")
            else:
                print(f"{MAGENTA}Số thứ tự không hợp lệ.{RESET}")
        else:
            print(f"{MAGENTA}Lệnh không nhận diện được.{RESET}")


def main():
    args = parse_arguments()
    use_ai = bool(
        args.ai
        or args.deepseek_key
        or args.openai_key
        or args.gemini_key
        or args.api_key
        or args.base_url
        or (args.provider in ("deepseek", "openai", "gemini", "custom"))
    )

    if getattr(args, "export_task", None):
        from src.scheduler import export_cron_script, export_windows_task_command
        cli_path = os.path.abspath(__file__)
        py_exe = sys.executable
        if args.export_task == "windows":
            cmd = export_windows_task_command(py_exe, cli_path, start_time=args.daemon_time or "08:00")
            print(f"\n{BOLD}{GREEN}✓ Lệnh tạo tác vụ Windows Task Scheduler:{RESET}")
            print(f"{YELLOW}{cmd}{RESET}\n")
        else:
            cron = export_cron_script(py_exe, cli_path, timeframe=args.since)
            print(f"\n{BOLD}{GREEN}✓ Dòng cấu hình Crontab (Linux/macOS):{RESET}")
            print(f"{YELLOW}{cron}{RESET}\n")
        return

    if getattr(args, "daemon", False) or getattr(args, "schedule_once", False):
        from src.scheduler import run_daemon
        run_daemon(
            target_time=args.daemon_time if not args.schedule_once else None,
            run_once=args.schedule_once,
            job_kwargs={
                "timeframe": args.since,
                "language": args.language,
                "limit": args.limit,
                "use_ai": use_ai,
                "provider": args.provider,
                "model": args.model,
                "deep": args.deep,
                "webhook_url": getattr(args, "webhook", None),
                "refresh_cache": args.refresh_cache,
            }
        )
        return

    if args.serve:
        from src.search_server import serve_dashboard
        serve_dashboard(port=args.port, use_ai=use_ai, model=args.model, deep=args.deep,
                        refresh_cache=args.refresh_cache, open_browser=not args.no_browser,
                        provider=args.provider)
        return

    source = "hn" if args.hn else args.source
    if not args.json:
        src_name = "Hacker News discussions" if source == "hn" else "https://github.com/trending"
        print(f"{CYAN}⏳ Đang cào dữ liệu từ {src_name}...{RESET}")

    has_post_filter = bool(
        args.min_maturity
        or args.alternatives_only
        or args.repo_type
        or args.watchlist
        or args.match
    )
    fetch_limit = None if (has_post_filter and source == "github" and not getattr(args, "topic", None)) else (
        max(args.limit * 3, 25) if (has_post_filter and args.limit) else args.limit
    )

    try:
        if getattr(args, "topic", None):
            from src.search_server import search_github
            if not args.json:
                print(f"{CYAN}🔍 Đang tìm kiếm repository theo topic #{args.topic} từ GitHub...{RESET}")
            repos, _, _ = search_github(
                query=args.topic,
                limit=fetch_limit or 10,
                scope="topic",
                language=args.language or "",
            )
        elif source == "hn":
            from src.hacker_news import get_hn_trending_repos
            repos = get_hn_trending_repos(
                timeframe=args.since,
                limit=fetch_limit,
            )
        else:
            repos = get_trending_repos(
                language=args.language,
                since=args.since,
                limit=fetch_limit,
            )
    except Exception as e:
        src_label = "Hacker News" if source == "hn" else "GitHub Trending"
        if args.json:
            print(json.dumps({"error": f"Lỗi khi tải dữ liệu từ {src_label}: {e}"}, ensure_ascii=False))
        else:
            print(f"\n{BOLD}\033[31m❌ Lỗi khi tải dữ liệu từ {src_label}:{RESET} {e}")
            print(f"{DIM}Gợi ý: Kiểm tra kết nối Internet hoặc thử lại sau giây lát.{RESET}\n")
        sys.exit(1)

    if not repos:
        if args.json:
            print("[]")
        else:
            print(f"\n{YELLOW}⚠️  Không tìm thấy repository trending nào với tiêu chí đã chọn.{RESET}")
        sys.exit(0)

    if not args.json:
        fetch_msg = "và tải README" if not args.no_readme else "(bỏ qua README)"
        print(f"{CYAN}🧠 Đang phân tích tác dụng {len(repos)} repository {fetch_msg}...{RESET}")

    # Prepare Watchlist if enabled
    active_watchlist = None
    if args.watchlist or args.match:
        base_wl = load_watchlist() if args.watchlist else {"keywords": [], "languages": [], "categories": []}
        match_wl = parse_match_argument(args.match) if args.match else {"keywords": [], "languages": [], "categories": []}
        active_watchlist = merge_watchlists(base_wl, match_wl)
        if not args.json:
            criteria_str = []
            if active_watchlist.get("keywords"):
                criteria_str.append(f"Keywords: {', '.join(active_watchlist['keywords'][:4])}")
            if active_watchlist.get("languages"):
                criteria_str.append(f"Langs: {', '.join(active_watchlist['languages'][:3])}")
            print(f"{YELLOW}⭐ Chế độ sở thích đã bật ({' | '.join(criteria_str)}){RESET}")

    # Analyze repositories
    analyses = analyze_batch(
        repos=repos,
        use_ai=use_ai,
        fetch_readme=not args.no_readme,
        gemini_api_key=args.gemini_key,
        watchlist=active_watchlist,
        deep=args.deep,
        model=args.model,
        refresh_cache=args.refresh_cache,
        provider=args.provider,
        deepseek_api_key=args.deepseek_key,
        openai_api_key=args.openai_key,
        api_key=args.api_key,
        base_url=args.base_url,
    )

    # Filter by minimum maturity if requested
    if args.min_maturity:
        orig_count = len(analyses)
        if args.min_maturity == "production":
            analyses = [a for a in analyses if a.maturity_level == "production"]
        elif args.min_maturity == "beta":
            analyses = [a for a in analyses if a.maturity_level in ("production", "beta")]
        elif args.min_maturity == "experimental":
            analyses = [a for a in analyses if a.maturity_level in ("production", "beta", "experimental", "comprehensive", "active_dev")]
        if not args.json:
            print(f"{MAGENTA}🔍 Đã lọc theo độ chín '{args.min_maturity}': còn {len(analyses)}/{orig_count} repos.{RESET}")

    # Filter by commercial alternatives if requested
    if args.alternatives_only:
        orig_count = len(analyses)
        analyses = [a for a in analyses if a.is_commercial_alt]
        if not args.json:
            print(f"{MAGENTA}💡 Đã lọc theo giải pháp thay thế thương mại: còn {len(analyses)}/{orig_count} repos.{RESET}")

    # Filter by repository type if requested
    if args.repo_type:
        type_mapping = {
            "tool": "tool_app",
            "library": "library_sdk",
            "model": "ai_model",
            "course": "course_tutorial",
            "awesome": "awesome_list",
            "dataset": "dataset_benchmark",
        }
        target_type = type_mapping.get(args.repo_type, args.repo_type)
        orig_count = len(analyses)
        analyses = [a for a in analyses if getattr(a, "repo_type", "") == target_type]
        if not args.json:
            print(f"{MAGENTA}🏷️  Đã lọc theo loại dự án '{args.repo_type}': còn {len(analyses)}/{orig_count} repos.{RESET}")

    # Prioritize & sort by Match Score if watchlist active
    if active_watchlist:
        analyses.sort(key=lambda a: (a.match_score, a.velocity_score), reverse=True)

    # Apply requested --limit after filtering & sorting
    if args.limit and args.limit > 0:
        analyses = analyses[:args.limit]

    # Output JSON if requested
    if args.json:
        print(json.dumps([a.to_dict() for a in analyses], indent=2, ensure_ascii=False))
    else:
        # Print Terminal Banner & Cards
        print_banner(timeframe=args.since, language=args.language, total=len(analyses))

        for i, a in enumerate(analyses, 1):
            card = format_repo_card(a, i, len(analyses))
            print(card)
            print()

    # Export Markdown if requested
    if args.output:
        md_content = generate_markdown_report(analyses, timeframe=args.since, language=args.language)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(md_content)
        log_stream = sys.stderr if args.json else sys.stdout
        print(f"{GREEN}✓ Đã xuất báo cáo Markdown ra file:{RESET} {BOLD}{args.output}{RESET}", file=log_stream)

    # HTML Dashboard if requested
    if args.open_web:
        html_file = save_and_open_html_dashboard(
            analyses,
            output_path="trending_dashboard.html",
            timeframe=args.since,
            language=args.language,
            open_browser=True,
        )
        log_stream = sys.stderr if args.json else sys.stdout
        print(f"{GREEN}✓ Đã tạo và mở Dashboard HTML:{RESET} {BOLD}{html_file}{RESET}", file=log_stream)

    # Interactive mode if requested
    if args.interactive and not args.json:
        interactive_menu(analyses)


if __name__ == "__main__":
    main()
