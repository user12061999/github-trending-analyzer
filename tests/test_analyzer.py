"""Unit tests for Analyzer Engine."""

import unittest
import json
from unittest.mock import patch, MagicMock
from src.analyzer import (
    analyze_repo_heuristic,
    analyze_repository,
    detect_category,
    extract_features_from_markdown,
    generate_architecture_mermaid,
)
from src.fetcher import extract_release_highlights, fetch_repo_release, calculate_pulse_status, fetch_repo_community_pulse
from src.scraper import TrendingRepo
from tests.storage import IsolatedStorageTestCase

SAMPLE_README = """
# Awesome AI Agent Framework

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

An open-source autonomous agent framework designed for orchestrating multi-agent systems and LLMs with ease.

## Key Features

- Autonomous multi-agent coordination with specialized roles
- Built-in RAG integration with vector databases like Chroma and Pinecone
- Support for OpenAI, Claude, and local Ollama models
- Low-latency streaming responses with WebSocket support

## Getting Started

Run `pip install awesome-agent` to begin.
"""


class TestAnalyzerEngine(IsolatedStorageTestCase):

    def test_detect_category(self):
        cat1 = detect_category("Autonomous LLM agent and prompt chaining framework", "Python")
        self.assertEqual(cat1, "AI & Machine Learning")

        cat2 = detect_category("Blazingly fast terminal file manager and shell navigation", "Rust")
        self.assertEqual(cat2, "Developer Tooling & CLI")

        cat3 = detect_category("Next-generation Kubernetes cluster monitoring and deploy", "Go")
        self.assertEqual(cat3, "DevOps & Infrastructure")

    def test_extract_features_from_markdown(self):
        features = extract_features_from_markdown(SAMPLE_README)
        self.assertTrue(len(features) >= 3)
        self.assertTrue(any("Autonomous multi-agent coordination" in f for f in features))
        self.assertTrue(any("Built-in RAG integration" in f for f in features))

    def test_analyze_repo_heuristic(self):
        repo = TrendingRepo(
            name="cool-team/agent-orchestrator",
            owner="cool-team",
            repo="agent-orchestrator",
            url="https://github.com/cool-team/agent-orchestrator",
            description="Autonomous multi-agent orchestration framework for LLMs",
            language="Python",
            language_color="#3572A5",
            stars_total="5200",
            forks_total="450",
            stars_since="620",
            timeframe="daily",
        )

        analysis = analyze_repo_heuristic(repo, readme_raw=SAMPLE_README)
        self.assertEqual(analysis.category, "AI & Machine Learning")
        self.assertIn("agent", analysis.core_purpose.lower())
        self.assertTrue(len(analysis.key_features) >= 2)
        self.assertTrue(len(analysis.target_audience) > 0)
        self.assertTrue(len(analysis.use_cases) > 0)
        self.assertEqual(analysis.engine_used, "heuristic")

    def test_generate_architecture_mermaid_flows(self):
        # 1. RAG flow
        rag_m = generate_architecture_mermaid("org/rag-app", category="AI & Machine Learning", description="Advanced RAG vector retrieval")
        self.assertTrue(rag_m.startswith("flowchart TD"))
        self.assertIn("VectorDB", rag_m)
        self.assertIn("Retriever", rag_m)

        # 2. Multi-agent flow
        agent_m = generate_architecture_mermaid("org/agentic", category="AI & Machine Learning", description="Multi-agent orchestration system")
        self.assertTrue(agent_m.startswith("flowchart TD"))
        self.assertIn("Planner", agent_m)
        self.assertIn("ToolExec", agent_m)

        # 3. Compiler / AST Tooling flow
        ast_m = generate_architecture_mermaid("org/oxlint", category="Developer Tooling & CLI", description="Linter with AST parser")
        self.assertTrue(ast_m.startswith("flowchart LR"))
        self.assertIn("ASTParser", ast_m)

        # 4. CLI Tool flow
        cli_m = generate_architecture_mermaid("org/fast-cli", repo_type="tool_app", description="Fast terminal workspace tool")
        self.assertTrue(cli_m.startswith("flowchart LR"))
        self.assertIn("CLIParser", cli_m)

        # 5. Web / Frontend flow
        web_m = generate_architecture_mermaid("facebook/react", category="Web & Frontend", description="UI library for web apps")
        self.assertTrue(web_m.startswith("flowchart TD"))
        self.assertIn("UIComponent", web_m)
        self.assertIn("StateManager", web_m)

        # 6. Library / SDK flow
        sdk_m = generate_architecture_mermaid("stripe/stripe-python", repo_type="library_sdk", description="Official client SDK")
        self.assertTrue(sdk_m.startswith("flowchart LR"))
        self.assertIn("SDK", sdk_m)

    def test_architecture_mermaid_integrated_in_analysis(self):
        repo = TrendingRepo(
            name="cool-team/agent-orchestrator",
            owner="cool-team",
            repo="agent-orchestrator",
            url="https://github.com/cool-team/agent-orchestrator",
            description="Autonomous multi-agent orchestration framework for LLMs",
            language="Python",
            language_color="#3572A5",
            stars_total="5200",
            forks_total="450",
            stars_since="620",
            timeframe="daily",
        )
        analysis = analyze_repository(repo, fetch_readme=False)
        self.assertTrue(analysis.architecture_mermaid.startswith("flowchart"))
        self.assertIn("agent-orchestrator", analysis.architecture_mermaid)

        data = analysis.to_dict()
        self.assertIn("architecture_mermaid", data)
        self.assertEqual(data["architecture_mermaid"], analysis.architecture_mermaid)

    def test_extract_release_highlights(self):
        body = '''
## What's Changed
* Add new high-performance parser ([#123](https://github.com/foo/bar/pull/123))
- Fix memory leak in buffer allocation (a1b2c3d)
• Full Changelog: https://github.com/foo/bar/compare/v1.0...v1.1
* Enhanced CLI diagnostics with color support
        '''
        highlights = extract_release_highlights(body)
        self.assertEqual(len(highlights), 3)
        self.assertIn("Add new high-performance parser", highlights[0])
        self.assertIn("Fix memory leak in buffer allocation", highlights[1])
        self.assertIn("Enhanced CLI diagnostics with color support", highlights[2])

    @patch("src.fetcher.urllib.request.urlopen")
    def test_fetch_repo_release_success(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.read.return_value = json.dumps({
            "tag_name": "v2.0.0",
            "name": "Major 2.0 Release",
            "published_at": "2026-10-25T12:00:00Z",
            "html_url": "https://github.com/org/repo/releases/tag/v2.0.0",
            "body": "- Revolutionary new architecture\n- 50% faster inference",
            "prerelease": False
        }).encode("utf-8")
        mock_urlopen.return_value.__enter__.return_value = mock_resp

        res = fetch_repo_release("org", "repo", use_cache=False)
        self.assertIsNotNone(res)
        self.assertEqual(res["tag_name"], "v2.0.0")
        self.assertEqual(len(res["highlights"]), 2)
        self.assertFalse(res["is_tag_only"])

    @patch("src.fetcher.urllib.request.urlopen")
    def test_fetch_repo_release_tag_fallback(self, mock_urlopen):
        # 1st call to /releases/latest raises 404
        import urllib.error
        err_404 = urllib.error.HTTPError("url", 404, "Not Found", {}, None)

        mock_resp_tag = MagicMock()
        mock_resp_tag.status = 200
        mock_resp_tag.read.return_value = json.dumps([
            {"name": "v1.0.0-rc1"}
        ]).encode("utf-8")

        mock_urlopen.side_effect = [err_404, MagicMock(__enter__=MagicMock(return_value=mock_resp_tag))]

        res = fetch_repo_release("org", "repo-no-rel", use_cache=False)
        self.assertIsNotNone(res)
        self.assertEqual(res["tag_name"], "v1.0.0-rc1")
        self.assertTrue(res["is_tag_only"])

    def test_calculate_pulse_status(self):
        import datetime
        now = datetime.datetime.now(datetime.timezone.utc)
        
        # 1. Pushed today -> active
        today_iso = now.isoformat()
        status, vi, en, days = calculate_pulse_status(today_iso)
        self.assertEqual(status, "active")
        self.assertIn("🟢", vi)
        self.assertEqual(days, 0)

        # 2. Pushed 15 days ago -> steady
        steady_iso = (now - datetime.timedelta(days=15)).isoformat()
        status, vi, en, days = calculate_pulse_status(steady_iso)
        self.assertEqual(status, "steady")
        self.assertIn("🟡", vi)
        self.assertEqual(days, 15)

        # 3. Pushed 50 days ago -> slow
        slow_iso = (now - datetime.timedelta(days=50)).isoformat()
        status, vi, en, days = calculate_pulse_status(slow_iso)
        self.assertEqual(status, "slow")
        self.assertIn("🟠", vi)

        # 4. Pushed 120 days ago -> dormant
        dormant_iso = (now - datetime.timedelta(days=120)).isoformat()
        status, vi, en, days = calculate_pulse_status(dormant_iso)
        self.assertEqual(status, "dormant")
        self.assertIn("🔴", vi)

        # 5. Invalid / empty -> unknown
        status, vi, en, days = calculate_pulse_status("")
        self.assertEqual(status, "unknown")
        self.assertEqual(days, -1)

    @patch("src.fetcher.urllib.request.urlopen")
    def test_fetch_repo_community_pulse(self, mock_urlopen):
        repo_data = {
            "pushed_at": "2026-10-28T10:00:00Z",
            "created_at": "2024-01-01T00:00:00Z",
            "default_branch": "main",
            "open_issues_count": 42,
            "subscribers_count": 150,
            "forks_count": 890,
            "license": {"key": "mit", "name": "MIT License", "spdx_id": "MIT"}
        }
        contrib_data = [
            {"login": "lead-dev", "avatar_url": "https://avatars.com/u1", "contributions": 120, "html_url": "https://github.com/lead-dev"}
        ]

        mock_resp_repo = MagicMock(status=200, read=MagicMock(return_value=json.dumps(repo_data).encode("utf-8")))
        mock_resp_contrib = MagicMock(status=200, read=MagicMock(return_value=json.dumps(contrib_data).encode("utf-8")))

        mock_urlopen.side_effect = [
            MagicMock(__enter__=MagicMock(return_value=mock_resp_repo)),
            MagicMock(__enter__=MagicMock(return_value=mock_resp_contrib)),
        ]

        pulse = fetch_repo_community_pulse("test-org", "test-repo", use_cache=False)
        self.assertIsNotNone(pulse)
        self.assertEqual(pulse["open_issues_count"], 42)
        self.assertEqual(pulse["license_spdx"], "MIT")
        self.assertEqual(pulse["watchers_count"], 150)
        self.assertEqual(len(pulse["top_contributors"]), 1)
        self.assertEqual(pulse["top_contributors"][0]["login"], "lead-dev")

    def test_repo_analysis_has_playground(self):
        repo = TrendingRepo(
            name="pallets/flask",
            owner="pallets",
            repo="flask",
            url="https://github.com/pallets/flask",
            description="The Python micro framework for building web applications.",
            language="Python",
            language_color="#3572A5",
            stars_total="68,000",
            forks_total="15,000",
            stars_since="150",
            timeframe="daily",
        )
        analysis = analyze_repository(repo, use_ai=False, fetch_readme=False)
        self.assertIsNotNone(analysis.playground)
        self.assertEqual(analysis.playground["port"], 5000)
        self.assertEqual(analysis.playground["framework"], "Flask")
        as_dict = analysis.to_dict()
        self.assertIn("playground", as_dict)
        self.assertIsNotNone(as_dict["playground"])





    def test_extract_features_from_markdown_table_and_subheadings(self):
        readme_table = """# Project
## Features
| Feature | Description |
|---|---|
| Native Backend | Direct integration with actual software backends without UI lag |
| JSON Output | Built-in structured JSON output for seamless agent consumption |
"""
        feats = extract_features_from_markdown(readme_table)
        self.assertTrue(len(feats) >= 2)
        self.assertTrue(any("Native Backend" in f or "Direct integration" in f for f in feats))

    def test_synthesize_rich_features_and_use_cases(self):
        from src.analyzer import (
            synthesize_rich_features,
            synthesize_real_world_impact,
            synthesize_practical_use_cases,
        )
        # Test compound description clauses
        desc = "A specialized AI red-team bundle - 80 automated skills, 15 slash commands, plus enterprise cloud IAM escalation matrices."
        rich_feats = synthesize_rich_features(
            repo_name="org/security-tool",
            category="Security & Privacy",
            description=desc,
            language="Python",
            readme_text="## How it works\nAudits cloud vulnerabilities.",
        )
        self.assertTrue(len(rich_feats) >= 2)
        self.assertTrue(any("80 automated skills" in f or "kỹ năng" in f for f in rich_feats))

        # Test practical use cases
        use_cases = synthesize_practical_use_cases(
            repo_name="org/security-tool",
            category="Security & Privacy",
            description=desc,
            language="Python",
        )
        self.assertEqual(len(use_cases), 3)
        self.assertTrue(any("🏢" in uc for uc in use_cases))
        self.assertTrue(any("💻" in uc for uc in use_cases))
        self.assertTrue(any("🔗" in uc for uc in use_cases))

        # Test real world impact
        impact = synthesize_real_world_impact(
            repo_name="org/security-tool",
            category="Security & Privacy",
            description=desc,
            language="Python",
        )
        self.assertIn("Vấn đề giải quyết", impact)
        self.assertIn("bảo mật", impact.lower())

    def test_resolve_ai_provider_prioritizes_deepseek_and_explicit_overrides(self):
        import os
        from src.analyzer import resolve_ai_provider

        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "ds-env-key", "GEMINI_API_KEY": "gm-env-key"}, clear=False):
            prov, key, model = resolve_ai_provider()
            self.assertEqual(prov, "deepseek")
            self.assertEqual(key, "ds-env-key")
            self.assertEqual(model, "deepseek-chat")

            prov2, key2, model2 = resolve_ai_provider(provider="gemini")
            self.assertEqual(prov2, "gemini")
            self.assertEqual(key2, "gm-env-key")
            self.assertEqual(model2, "gemini-3.1-flash-lite")

            prov3, key3, model3 = resolve_ai_provider(model="deepseek-reasoner")
            self.assertEqual(prov3, "deepseek")
            self.assertEqual(key3, "ds-env-key")
            self.assertEqual(model3, "deepseek-reasoner")

            prov4, key4, _ = resolve_ai_provider(gemini_api_key="explicit-gm")
            self.assertEqual(prov4, "gemini")
            self.assertEqual(key4, "explicit-gm")

    @patch("src.few_shot.find_liked_exemplar_from_db", return_value=None)
    @patch("src.analyzer.urllib.request.urlopen")
    def test_analyze_repo_ai_deepseek_chat_and_reasoner(self, mock_urlopen, mock_find_db):
        from src.analyzer import analyze_repo_ai

        ai_json = {
            "category": "AI & Machine Learning",
            "core_purpose": "Framework điều phối đa tác tử xử lý luồng tác vụ phức tạp [S1].",
            "key_features": ["Planner phân tách tác vụ [S1]", "RAG vector retrieval [S1]"],
            "target_audience": "AI Engineer",
            "use_cases": ["🏢 Doanh nghiệp: Tự động hóa hỗ trợ kỹ thuật [S1]"],
            "why_trending": "Tăng trưởng stars; chưa có số liệu độc lập.",
            "quick_verdict": "Nên thử với bài toán điều phối công cụ.",
            "suitable_major": "Trí tuệ nhân tạo",
            "target_roles": "AI Engineer",
            "real_world_impact": "Giảm thao tác điều phối thủ công [S1].",
            "how_it_works": ["Nhận prompt -> Planner -> ToolExec -> Output [S1]."],
            "practical_examples": ["Chạy CLI ví dụ và đo độ trễ [S1]."],
            "limitations": ["Cần API key LLM ngoài [S1]."],
            "adoption_notes": ["Cài qua pip install awesome-agent [S1]."],
            "comparisons": ["Tập trung vào điều phối nhẹ [S1]."],
            "research_gaps": ["Chưa có benchmark tải cao."],
        }
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({
            "choices": [{"message": {"content": "```json\n" + json.dumps(ai_json) + "\n```"}}]
        }).encode("utf-8")
        mock_urlopen.return_value.__enter__.return_value = mock_resp

        repo = TrendingRepo(
            name="cool-team/agent-orchestrator",
            owner="cool-team",
            repo="agent-orchestrator",
            url="https://github.com/cool-team/agent-orchestrator",
            description="Autonomous multi-agent orchestration framework",
            language="Python",
            language_color="#3572A5",
            stars_total="5200",
            forks_total="450",
            stars_since="620",
            timeframe="daily",
        )

        # 1. deepseek-chat
        analysis = analyze_repo_ai(repo, SAMPLE_README, provider="deepseek", deepseek_api_key="ds-test-key")
        self.assertIsNotNone(analysis)
        self.assertTrue(analysis.engine_used.startswith("ai (deepseek: deepseek-chat"))
        self.assertIn("Planner", analysis.how_it_works[0])
        req = mock_urlopen.call_args.args[0]
        self.assertEqual(req.full_url, "https://api.deepseek.com/chat/completions")
        headers_lower = {k.lower(): v for k, v in req.header_items()}
        self.assertEqual(headers_lower.get("authorization"), "Bearer ds-test-key")
        sent_body = json.loads(req.data.decode("utf-8"))
        self.assertEqual(sent_body.get("response_format"), {"type": "json_object"})
        example = sent_body["messages"][-1]["content"].rsplit("Trả về JSON đúng cấu trúc sau:", 1)[1]
        self.assertIn('A["Input"]', json.loads(example)["architecture_mermaid"])

        # 2. DeepSeek Reasoner supports JSON output but ignores temperature.
        analysis_r1 = analyze_repo_ai(repo, SAMPLE_README, provider="deepseek", deepseek_api_key="ds-test-key", model="deepseek-reasoner")
        self.assertIsNotNone(analysis_r1)
        self.assertTrue(analysis_r1.engine_used.startswith("ai (deepseek: deepseek-reasoner"))
        sent_r1 = json.loads(mock_urlopen.call_args.args[0].data.decode("utf-8"))
        self.assertNotIn("temperature", sent_r1)
        self.assertEqual(sent_r1["response_format"], {"type": "json_object"})
        self.assertGreater(sent_r1['max_tokens'], sent_body['max_tokens'])
        mock_resp.read.return_value = json.dumps({
            'choices': [{'finish_reason': 'length', 'message': {'content': json.dumps(ai_json)}}]
        }).encode()
        self.assertIsNotNone(analyze_repo_ai(repo, SAMPLE_README, provider='deepseek', deepseek_api_key='test', raise_on_error=True))

        from src.analyzer import AIProviderError
        for reason, content, error in [('length', '{', 'giới hạn token'), ('stop', None, 'trống'), ('stop', '{', 'dòng 1')]:
            with self.subTest(error=error), self.assertRaisesRegex(AIProviderError, error):
                mock_resp.read.return_value = json.dumps({
                    'choices': [{'finish_reason': reason, 'message': {'content': content}}]
                }).encode()
                analyze_repo_ai(repo, SAMPLE_README, provider='deepseek', deepseek_api_key='test', raise_on_error=True)

    def test_analysis_json_multiline_mermaid_and_wrappers(self):
        from src.analyzer import _parse_analysis_json, AIProviderError
        text = '```json\n{"core_purpose":"{demo}","architecture_mermaid":"flowchart TD\nA --> B"}\n```\nGhi chú'
        self.assertEqual(_parse_analysis_json(text, 'deepseek')['architecture_mermaid'], 'flowchart TD\nA --> B')
        for invalid in ('[{"core_purpose":"demo"}]', '{} {}', '{"core_purpose":"demo"'):
            with self.assertRaises(AIProviderError):
                _parse_analysis_json(invalid, 'deepseek')

    def test_resolve_ai_provider_openai_and_custom_base_url(self):
        from src.analyzer import resolve_ai_provider, resolve_ai_base_url

        prov_oa, key_oa, mod_oa = resolve_ai_provider(provider="openai", openai_api_key="sk-oa-test")
        self.assertEqual(prov_oa, "openai")
        self.assertEqual(key_oa, "sk-oa-test")
        self.assertEqual(mod_oa, "gpt-4o-mini")
        self.assertEqual(resolve_ai_base_url("openai"), "https://api.openai.com/v1")

        prov_cu, key_cu, mod_cu = resolve_ai_provider(
            provider="custom",
            api_key="or-test",
            model="qwen/qwen-2.5-72b-instruct",
            base_url="https://openrouter.ai/api/v1/",
        )
        self.assertEqual(prov_cu, "custom")
        self.assertEqual(key_cu, "or-test")
        self.assertEqual(mod_cu, "qwen/qwen-2.5-72b-instruct")
        self.assertEqual(resolve_ai_base_url("custom", "https://openrouter.ai/api/v1/"), "https://openrouter.ai/api/v1")

    @patch("src.few_shot.find_liked_exemplar_from_db", return_value=None)
    @patch("src.analyzer.urllib.request.urlopen")
    def test_analyze_repo_ai_tracks_usage_and_http_errors(self, mock_urlopen, mock_find_db):
        import io
        import urllib.error
        from src.analyzer import AIProviderError, analyze_repo_ai

        ai_json = {
            "category": "AI & Machine Learning",
            "core_purpose": "Điều phối đa tác tử [S1].",
            "core_purpose_en": "Multi-agent orchestration engine [S1].",
            "key_features": ["Planner [S1]"],
            "target_audience": "AI Engineer",
            "use_cases": ["🏢 Enterprise [S1]"],
            "why_trending": "Stars growth",
            "quick_verdict": "Try in staging",
            "how_it_works": ["Query -> Planner -> Output [S1]"],
            "practical_examples": ["Run demo CLI and check latency [S1]"],
            "limitations": ["Needs API key [S1]"],
            "research_gaps": ["Needs load test"],
        }
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({
            "choices": [{"message": {"content": json.dumps(ai_json)}}],
            "usage": {
                "prompt_tokens": 1200,
                "completion_tokens": 350,
                "total_tokens": 1550,
                "prompt_cache_hit_tokens": 400,
            },
        }).encode("utf-8")
        mock_urlopen.return_value.__enter__.return_value = mock_resp

        repo = TrendingRepo(
            name="cool-team/agent-orchestrator",
            owner="cool-team",
            repo="agent-orchestrator",
            url="https://github.com/cool-team/agent-orchestrator",
            description="Agent runner",
            language="Python",
            language_color="#3572A5",
            stars_total="100",
            forks_total="10",
            stars_since="20",
            timeframe="daily",
        )
        analysis = analyze_repo_ai(repo, SAMPLE_README, provider="custom", api_key="or-key", model="qwen-72b", base_url="https://openrouter.ai/api/v1")
        self.assertIsNotNone(analysis)
        self.assertEqual(analysis.ai_usage["total_tokens"], 1550)
        self.assertEqual(analysis.ai_usage["cached_tokens"], 400)
        self.assertEqual(analysis.core_purpose_en, "Multi-agent orchestration engine [S1].")
        self.assertEqual(mock_urlopen.call_args.args[0].full_url, "https://openrouter.ai/api/v1/chat/completions")

        # HTTP 402 insufficient credit error surfaced when raise_on_error=True
        err_body = io.BytesIO(json.dumps({"error": {"message": "Insufficient Balance"}}).encode("utf-8"))
        mock_urlopen.side_effect = urllib.error.HTTPError(
            "https://api.deepseek.com/chat/completions", 402, "Payment Required", {}, err_body
        )
        with self.assertRaises(AIProviderError) as ctx:
            analyze_repo_ai(repo, SAMPLE_README, provider="deepseek", deepseek_api_key="ds-key", raise_on_error=True)
        self.assertEqual(ctx.exception.status_code, 402)
        self.assertIn("402", str(ctx.exception))

    def test_analyze_batch_parallel_preserves_input_order(self):
        import time
        from src.analyzer import RepoAnalysis, analyze_batch

        repos = [
            TrendingRepo(
                name=f"org/repo-{i}",
                owner="org",
                repo=f"repo-{i}",
                url=f"https://github.com/org/repo-{i}",
                description=f"Tool {i}",
                language="Python",
                language_color="#3572A5",
                stars_total="100",
                forks_total="10",
                stars_since="20",
                timeframe="daily",
            )
            for i in range(4)
        ]

        def fake_analyze(repo_item, **kwargs):
            # Reverse sleep so later items finish earlier
            idx = int(repo_item.repo.split("-")[1])
            time.sleep(0.01 * (4 - idx))
            return RepoAnalysis(
                name=repo_item.name,
                owner=repo_item.owner,
                repo=repo_item.repo,
                url=repo_item.url,
                language=repo_item.language,
                stars_total=repo_item.stars_total,
                stars_since=repo_item.stars_since,
                timeframe=repo_item.timeframe,
                description=repo_item.description,
                category="Developer Tool",
                core_purpose="ok",
            )

        with patch("src.analyzer.analyze_repository", side_effect=fake_analyze):
            results = analyze_batch(repos, max_workers=4)

        self.assertEqual([r.name for r in results], [f"org/repo-{i}" for i in range(4)])


if __name__ == "__main__":
    unittest.main()
