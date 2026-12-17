import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import yaml


TOOLS = Path(__file__).resolve().parents[1]
URL = "https://en.wikipedia.org/wiki/Example"
SOURCE = {"type": "wikipedia", "location": URL}


def run_retrieval(args, article):
    with TemporaryDirectory() as directory:
        root = Path(directory)
        tools = root / ".github" / "tools"
        shutil.copytree(TOOLS, tools, ignore=shutil.ignore_patterns("tests", "__pycache__"))
        run = root / ".cache" / ("a" * 32)
        run.mkdir(parents=True)
        (run / "source.json").write_text(json.dumps({"topic": "Example"}))
        (run / "document.json").write_text(json.dumps(article))
        result = invoke(tools, "retrieval.query", "--run-id", run.name, *args)
        if result.returncode == 0:
            if json.loads(result.stdout) != {"status": "success", "run_id": run.name}:
                raise AssertionError("retrieval must return only the run ID and status")
            return result, json.loads((run / "results.json").read_text())
        return result, None


def invoke(tools, module, *args, draft=None):
    return subprocess.run([sys.executable, "-B", "-m", module, *args], cwd=tools,
                          input=json.dumps(draft), capture_output=True, text=True)


def run_with_excerpt(args, excerpt):
    result, data = run_retrieval(args, {
        "title": "Example", "source": SOURCE, "sections": [{"text": excerpt, "page": None}],
    })
    result.check_returncode()
    return data


class AgentTransitionsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        agent = TOOLS.parent / "agents" / "document-search.agent.md"
        header, table = agent.read_text(encoding="utf-8").split("```yaml\n")
        cls.skills = yaml.safe_load(header.split("---\n")[1])["skills"]
        cls.workflow = yaml.safe_load(table.split("\n```", 1)[0])
        cls.states = cls.workflow["steps"]
        cls.steps = {name: state["next"] for name, state in cls.states.items()}

    def test_every_step_is_reachable_and_destinations_are_defined(self):
        terminals = set(self.workflow["terminals"])
        self.assertTrue(terminals.isdisjoint(self.steps))
        seen = set()
        pending = {self.workflow["entry"]}
        while pending:
            step = pending.pop()
            seen.add(step)
            if step not in terminals:
                self.assertIn(step, self.steps)
                edges = self.steps[step]
                self.assertIsInstance(edges, dict)
                self.assertTrue(edges)
                pending.update(set(edges.values()) - seen)
        self.assertEqual(seen, set(self.steps) | terminals)

    def test_invalid_input_stops_before_any_skill_or_module(self):
        entry = self.workflow["entry"]
        self.assertNotIn("skill", self.states[entry])
        self.assertNotIn("module", self.states[entry])
        self.assertEqual(self.follow(entry, "invalid"), "reject")
        self.assertEqual(self.follow(entry, "valid", "explicit_source"), "extract")

    def test_workflow_references_declared_skills_and_existing_modules(self):
        for name, state in self.states.items():
            with self.subTest(step=name):
                if "skill" in state:
                    skill = state["skill"]
                    self.assertIn(skill, self.skills)
                    self.assertTrue((TOOLS.parent / "skills" / skill / "SKILL.md").is_file())
                if "module" in state:
                    module = TOOLS.joinpath(*state["module"].split(".")).with_suffix(".py")
                    self.assertTrue(module.is_file(), module)

    def follow(self, step, *outcomes):
        for outcome in outcomes:
            step = self.steps[step][outcome]
        return step

    def test_only_inferred_lookups_can_try_one_alternate(self):
        lookup = self.follow("select", "implicit_wikipedia", "valid", "remaining")
        alternate = self.follow(lookup, "no_match_with_alternate")
        self.assertEqual(self.follow(alternate, "no_match", "reported"), "next_topic")
        self.assertEqual(set(self.steps[alternate]), {"success", "no_match"})
        self.assertEqual(set(self.steps["extract"]), {"success", "pdf_unimplemented"})

    def test_refinement_goes_straight_to_drafting_after_second_ranking(self):
        rank = self.follow("terms", "explicit_keywords", "explanation")
        self.assertEqual(rank, "rank")
        rerank = self.follow(rank, "success", "missing_or_irrelevant", "ready")
        self.assertEqual(rerank, "rerank")
        self.assertEqual(self.follow(rerank, "success", "ready"), "deliver_draft")

    def test_delivery_recovery_never_resubmits_a_saved_draft(self):
        self.assertEqual(self.states["deliver_draft"]["flags"], ["--draft"])
        self.assertEqual(self.states["deliver_saved"]["flags"], [])
        self.assertEqual(self.states["fallback"]["flags"], ["--chat-only"])
        self.assertNotIn("stdin", self.states["fallback"])
        for mode in ("original_passages", "keywords_only"):
            self.assertEqual(self.follow("retrieve", mode, "success"), "deliver_saved")
        self.assertEqual(self.follow("select", "rerender"), "deliver_saved")
        self.assertEqual(self.follow("deliver_draft", "invalid_draft", "fixed"), "deliver_draft")
        for delivery in ("deliver_saved", "deliver_draft"):
            self.assertEqual(self.follow(delivery, "render_failed"), "fallback")
            self.assertEqual(self.follow(delivery, "cleanup_failed"), "preserve")
        self.assertEqual(self.steps["fallback"], {"success": "completed", "cleanup_failed": "preserve"})


class DocumentToolsTest(unittest.TestCase):
    def test_missing_extract_is_an_error_not_empty_passages(self):
        result, _ = run_retrieval(["war"], {"title": "Example", "source": SOURCE})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("sections", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_repeated_passages_do_not_fill_the_result_limit(self):
        result = run_with_excerpt(
            ["--limit", "2", "--", "test", "match"],
            "A test match.\n A test match. \n== Match ==\nAnother match.",
        )
        self.assertEqual(result["passages"], [
            {"text": "A test match.", "matched_terms": ["test", "match"], "page": None},
            {"text": "Another match.", "matched_terms": ["match"], "page": None},
        ])

    def test_global_ranking_across_sections(self):
        document = {
            "title": "Report", "source": {"type": "pdf", "location": "report.pdf"},
            "sections": [{"page": 1, "text": "Growth."},
                         {"page": 2, "text": "Revenue growth."}],
        }
        ranked, data = run_retrieval(["--limit", "1", "growth", "revenue"], document)
        ranked.check_returncode()
        self.assertEqual(data["passages"], [
            {"page": 2, "text": "Revenue growth.", "matched_terms": ["growth", "revenue"]},
        ])
        self.assertEqual(data["source"], document["source"])

    def test_pdf_extractor_reports_capability_error_without_a_document(self):
        result = invoke(TOOLS, "extractors.pdf", "--", "private report.PDF")
        self.assertEqual(result.returncode, 3)
        self.assertEqual(result.stdout, "")
        self.assertEqual(json.loads(result.stderr), {
            "error": "TOOL_NOT_IMPLEMENTED", "message": "PDF extraction is not implemented yet.",
        })


class RunContractTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.tools = self.root / ".github" / "tools"
        shutil.copytree(TOOLS, self.tools, ignore=shutil.ignore_patterns("tests", "__pycache__"))
        self.run_id = "a" * 32
        self.run_dir = self.root / ".cache" / self.run_id
        self.run_dir.mkdir(parents=True)

    def stage(self, module, *args, draft=None, success=True):
        result = invoke(self.tools, module, "--run-id", self.run_id, *args, draft=draft)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result

    def render(self):
        result = json.loads(self.stage("renderers.html_report").stdout)
        self.assertEqual(result["run_id"], self.run_id)
        self.assertEqual(result["status"], "success")
        return Path(result["artifact"])

    def document(self):
        (self.run_dir / "source.json").write_text(json.dumps({"topic": "Example"}))
        (self.run_dir / "document.json").write_text(json.dumps({
            "title": "Example", "source": SOURCE,
            "sections": [{"text": "Unselected line.\nGrowth & revenue.", "page": None}],
        }))

    def test_synthesis_uses_only_ranked_evidence_and_cached_citations(self):
        self.document()
        result = self.stage("retrieval.query", "--", "growth")
        self.assertEqual(json.loads(result.stdout), {"run_id": self.run_id, "status": "success"})
        self.assertEqual(json.loads(self.stage("retrieval.evidence").stdout),
                         [{"id": 1, "text": "Growth & revenue."}])
        draft = {"title": "Revenue", "summary": "Growth", "findings": [
            {"title": "Example", "text": "A finding", "evidence_id": 2},
        ]}
        self.stage("response", draft=draft, success=False)
        self.assertFalse((self.run_dir / "response.json").exists())
        draft["findings"][0]["evidence_id"] = 1
        result = self.stage("response", draft=draft)
        self.assertEqual(json.loads(result.stdout), {"run_id": self.run_id, "status": "success"})
        self.stage("retrieval.query", "revenue", success=False)
        path = self.render()
        self.assertEqual(path.parent, (self.root / "artifacts").resolve())
        html = path.read_text()
        self.assertIn("A finding", html)
        self.assertIn(URL, html)
        self.assertNotIn("Unselected", html)
        latest = self.render()
        self.assertNotEqual(path, latest)
        answer = json.loads(self.stage("response", "--show").stdout)
        self.assertEqual(answer, {"title": "Revenue", "artifact": str(latest)})
        self.assertFalse(self.run_dir.exists())
        self.assertEqual(path.read_text(), html)

    def test_final_read_preserves_unfinished_and_unrelated_runs(self):
        self.document()
        self.stage("response", "--show", success=False)
        self.assertTrue((self.run_dir / "document.json").exists())
        other = self.root / ".cache" / ("b" * 32)
        other.mkdir()
        (other / "document.json").write_text("other run")
        self.stage("retrieval.query", "--raw", "--", "growth")
        answer = json.loads(self.stage("response", "--show", "--chat-only").stdout)
        self.assertNotIn("artifact", answer)
        self.assertFalse((self.root / "artifacts").exists())
        self.assertFalse(self.run_dir.exists())
        self.assertEqual((other / "document.json").read_text(), "other run")

    def test_raw_skips_synthesis_but_requires_html_before_cleanup(self):
        self.document()
        self.stage("retrieval.query", "--raw", "--", "growth")
        early = self.stage("response", "--show", success=False)
        self.assertIn("renderers.html_report", early.stderr)
        self.assertEqual(early.stdout, "")
        path = self.render()
        report = json.loads(self.stage("response", "--show").stdout)
        self.assertEqual(report, {"title": "Example", "artifact": str(path)})
        self.assertIn("Growth &amp; revenue.", path.read_text())
        self.assertFalse(self.run_dir.exists())

    def test_render_failure_allows_explicit_chat_delivery(self):
        self.document()
        self.stage("retrieval.query", "--raw", "--", "growth")
        (self.root / "artifacts").write_text("blocked")
        self.stage("renderers.html_report", success=False)
        self.assertFalse((self.run_dir / "artifact.json").exists())
        answer = json.loads(self.stage("response", "--show", "--chat-only").stdout)
        self.assertEqual(answer["findings"][0]["text"], "Growth & revenue.")
        self.assertFalse(self.run_dir.exists())

    def test_pdf_error_and_invalid_run_do_not_create_artifacts(self):
        result = invoke(self.tools, "extractors.pdf", "--", "secret.pdf")
        self.assertEqual(result.returncode, 3)
        self.assertEqual(json.loads(result.stderr)["error"], "TOOL_NOT_IMPLEMENTED")
        self.assertEqual(result.stdout, "")
        self.assertEqual(list((self.root / ".cache").iterdir()), [self.run_dir])
        self.run_id = "../outside"
        self.stage("renderers.html_report", success=False)
        self.assertFalse((self.root / "artifacts").exists())

    def test_ranked_evidence_workflow_ranks_and_returns_bounded_evidence(self):
        self.document()
        result = self.stage("workflows.ranked_evidence", "--", "growth")
        self.assertEqual(json.loads(result.stdout), [{"id": 1, "text": "Growth & revenue."}])
        self.stage("retrieval.query", "--raw", "--", "growth")
        finalized = self.stage("workflows.ranked_evidence", "--", "revenue", success=False)
        self.assertEqual(finalized.stdout, "")
        self.assertIn("retrieval.query failed", finalized.stderr)

    def test_deliver_workflow_saves_renders_and_clears_only_after_each_receipt(self):
        self.document()
        self.stage("retrieval.query", "--", "growth")
        draft = {"title": "Revenue", "summary": "Growth", "findings": [
            {"title": "Example", "text": "A finding", "evidence_id": 2},
        ]}
        bad = self.stage("workflows.deliver", "--draft", draft=draft, success=False)
        self.assertEqual(bad.stdout, "")
        self.assertFalse((self.root / "artifacts").exists())
        self.assertFalse((self.run_dir / "response.json").exists())
        draft["findings"][0]["evidence_id"] = 1
        answer = json.loads(self.stage("workflows.deliver", "--draft", draft=draft).stdout)
        self.assertEqual(set(answer), {"title", "artifact"})
        self.assertEqual(answer["title"], "Revenue")
        html = Path(answer["artifact"]).read_text()
        for content in ("Growth", "A finding", "Example (growth)", URL):
            self.assertIn(content, html)
        self.assertFalse(self.run_dir.exists())

    def test_deliver_workflow_stops_before_cleanup_when_rendering_fails(self):
        self.document()
        self.stage("retrieval.query", "--raw", "--", "growth")
        (self.root / "artifacts").write_text("blocked")
        failed = self.stage("workflows.deliver", success=False)
        self.assertEqual(failed.stdout, "")
        self.assertIn("renderers.html_report failed", failed.stderr)
        self.assertTrue((self.run_dir / "response.json").exists())
        answer = json.loads(self.stage("workflows.deliver", "--chat-only").stdout)
        self.assertNotIn("artifact", answer)
        self.assertEqual(answer["findings"][0]["text"], "Growth & revenue.")
        self.assertFalse(self.run_dir.exists())

    def test_deliver_workflow_preserves_report_link_when_cleanup_fails(self):
        self.document()
        self.stage("retrieval.query", "--raw", "--", "unmatched")
        extra = self.run_dir / "unrelated.txt"
        extra.write_text("keep")
        result = self.stage("workflows.deliver", success=False)
        report = json.loads(result.stdout)
        self.assertEqual(set(report), {"title", "artifact"})
        self.assertEqual(report["title"], "Example")
        self.assertIn("No relevant passages were found.", Path(report["artifact"]).read_text())
        self.assertIn("cleanup failed", result.stderr)
        self.assertEqual(extra.read_text(), "keep")

    def test_report_citations_preserve_wikipedia_links_and_local_page_numbers(self):
        report = {
            "title": "Results", "summary": "Summary", "queries": ["growth"],
            "findings": [
                {"title": "Online", "text": "Growth", "source": SOURCE, "source_title": "Example"},
                {"title": "Local", "text": "Growth", "page": 2,
                 "source": {"type": "pdf", "location": "/private/A&B.pdf"}},
            ],
        }
        (self.run_dir / "response.json").write_text(json.dumps(report))
        path = self.render()
        html = path.read_text(encoding="utf-8")
        self.assertIn(f'href="{URL}"', html)
        self.assertIn("A&amp;B.pdf, page 2", html)
        self.assertNotIn("/private/", html)
