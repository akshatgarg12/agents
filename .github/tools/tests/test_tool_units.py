"""In-process tool tests with isolated storage and no live network calls."""

from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit


with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path]):
    import cache
    import cli
    import document
    from extractors import pdf, wikipedia
    from renderers import html_report
    import response
    from retrieval import evidence, query


URL = "https://en.wikipedia.org/wiki/Example"
SOURCE = {"type": "wikipedia", "location": URL}


class ToolCase(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        root = patch.object(cache, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)

    def call(self, tool, *args, draft=None, status=0):
        stdout, stderr = StringIO(), StringIO()
        with (patch.object(sys, "argv", [tool.__name__, *args]),
              patch.object(sys, "stdin", StringIO(json.dumps(draft))),
              redirect_stdout(stdout), redirect_stderr(stderr)):
            code = cli.execute(tool.main)
        self.assertEqual(code, status, stderr.getvalue())
        if status == 0:
            self.assertEqual(stderr.getvalue(), "")
        else:
            self.assertTrue(stderr.getvalue())
        return stdout.getvalue(), stderr.getvalue()

    def seed(self, text="Example"):
        run = cache.create_run()
        cache.save(run / "source.json", {"topic": "Example"})
        cache.save(run / "document.json", {
            "title": "Example", "source": SOURCE, "sections": [{"text": text, "page": None}],
        })
        return run


class ExtractorTests(ToolCase):
    @patch.object(wikipedia, "urlopen")
    def test_new_run_per_request_and_full_article(self, request):
        ids = set()
        for size in (1, 5001):
            text = "\n\t".join(f"word{i}" for i in range(size))
            page = {"title": "Example", "fullurl": URL, "extract": text}
            request.return_value = BytesIO(json.dumps({"query": {"pages": [page]}}).encode())
            stdout, _ = self.call(wikipedia, "--", "Example")
            receipt = json.loads(stdout)
            run_id = receipt["run_id"]
            self.assertRegex(run_id, r"^[0-9a-f]{32}$")
            self.assertEqual(receipt, {"run_id": run_id, "status": "success"})
            self.assertNotIn(run_id, ids)
            ids.add(run_id)
            run = cache.run_path(run_id)
            self.assertEqual(document.read_document(run)["sections"][0]["text"], text)
            self.assertEqual(cache.load(run / "source.json"), {"topic": "Example"})

    @patch.object(wikipedia, "urlopen")
    def test_removed_count_option_is_rejected_before_lookup(self, request):
        with self.assertRaises(SystemExit) as error:
            self.call(wikipedia, "--count", "--", "Example")
        self.assertEqual(error.exception.code, 2)
        request.assert_not_called()

    @patch.object(wikipedia, "urlopen")
    def test_local_or_blank_topics_never_reach_wikipedia(self, request):
        for topic in (" ", "private.PDF", "../report", "/local/file", "~/notes"):
            with self.subTest(topic=topic), self.assertRaises(SystemExit) as error:
                self.call(wikipedia, "--", topic)
            self.assertEqual(error.exception.code, 2)
        request.assert_not_called()

    @patch.object(wikipedia, "urlopen")
    def test_lookup_failures_create_no_run(self, request):
        request.side_effect = [
            TimeoutError(), URLError("offline"), BytesIO(b"not json"),
            BytesIO(b'{"error":{"info":"busy"}}'), BytesIO(b'{"query":{"pages":null}}'),
            BytesIO(b'{"query":{"pages":[{"extract":null}]}}'),
            BytesIO(b'{"query":{"pages":[{"extract":"text"}]}}'),
        ]
        for expected in ("request failed", "offline", "request failed", "busy", "pages must be a list",
                         "article extract", "Unexpected Wikipedia response"):
            with self.subTest(expected=expected):
                stdout, stderr = self.call(wikipedia, "Example", status=1)
                self.assertEqual(stdout, "")
                self.assertIn(expected, stderr)
        self.assertFalse((self.root / ".cache").exists())

    @patch.object(wikipedia, "urlopen")
    def test_no_match_is_retryable_and_alternate_phrase_gets_a_fresh_run(self, request):
        page = {"title": "Example", "fullurl": URL, "extract": "Example article text"}
        request.side_effect = [
            BytesIO(b'{"query":{"pages":[]}}'),
            BytesIO(json.dumps({"query": {"pages": [page]}}).encode()),
        ]
        stdout, stderr = self.call(wikipedia, "--", "first search phrase", status=4)
        self.assertEqual(stdout, "")
        self.assertIn("No matching English Wikipedia article found.", stderr)
        self.assertFalse((self.root / ".cache").exists())

        stdout, _ = self.call(wikipedia, "--", "alternate search phrase")
        run = cache.run_path(json.loads(stdout)["run_id"])
        self.assertEqual(document.read_document(run)["title"], "Example")
        self.assertEqual(cache.load(run / "source.json"), {"topic": "alternate search phrase"})
        self.assertEqual(
            [parse_qs(urlsplit(call.args[0].full_url).query)["gsrsearch"]
             for call in request.call_args_list],
            [["first search phrase"], ["alternate search phrase"]],
        )

    def test_pdf_capability_error_is_distinct_from_wrong_extension(self):
        with self.assertRaises(SystemExit) as error:
            self.call(pdf, "report.pdf.txt")
        self.assertEqual(error.exception.code, 2)
        stdout, stderr = self.call(pdf, "--", "report.PDF", status=3)
        self.assertEqual(stdout, "")
        self.assertEqual(json.loads(stderr)["error"], "TOOL_NOT_IMPLEMENTED")


class StorageTests(ToolCase):
    def test_malformed_documents_are_not_searchable(self):
        run = self.seed()
        path = run / "document.json"
        valid = cache.load(path)
        for change in ({"title": " "}, {"source": None}, {"source": {"type": "pdf"}},
                       {"sections": []}, {"sections": [None]}, {"sections": [{"text": 2}]},
                       *({"sections": [{"text": "ok", "page": p}]} for p in (False, 0, -1, 1.5))):
            with self.subTest(change=change):
                cache.save(path, {**valid, **change}, replace=True)
                with self.assertRaises(ValueError):
                    document.read_document(run)

    def test_cache_refuses_non_objects_and_accidental_overwrite(self):
        path = self.seed() / "source.json"
        with self.assertRaises(FileExistsError):
            cache.save(path, {})
        for text in ("not json", "[]", "null"):
            path.write_text(text)
            with self.assertRaises(ValueError):
                cache.load(path)

    def test_unknown_and_linked_runs_cannot_delete_another_run(self):
        run = self.seed()
        alias = run.parent / ("f" * 32)
        alias.symlink_to(run, target_is_directory=True)
        for run_id in ("../outside", "z" * 32, "1" * 32, alias.name):
            with self.subTest(run_id=run_id), self.assertRaises(ValueError):
                cache.drop_run(run_id)
        self.assertTrue((run / "document.json").exists())

    def test_cache_rejects_linked_files_and_workspace_directories(self):
        run = self.seed()
        link = run / "results.json"
        link.symlink_to(run / "document.json")
        with self.assertRaises(ValueError):
            cache.load(link)
        with self.assertRaises(ValueError):
            cache.save(link, {}, replace=True)
        (self.root / "artifacts").symlink_to(run, target_is_directory=True)
        with self.assertRaises(ValueError):
            cache.workspace("artifacts")


class RetrievalTests(ToolCase):
    def test_literal_terms_boundaries_deduplication_and_stable_ties(self):
        run = self.seed("scatter\n== CAT ==\nCAT cat cat\nc++ and Cat\n c++ and Cat \nC++ only\ncat last")
        self.call(query, "--run-id", run.name, "--", "cat", "CAT", "C++")
        ranked = cache.load(run / "results.json")["passages"]
        self.assertEqual([p["text"] for p in ranked], ["c++ and Cat", "CAT cat cat", "C++ only"])
        self.assertEqual(ranked[0]["matched_terms"], ["cat", "C++"])

    def test_refinement_replaces_stale_evidence_but_preserves_search_history(self):
        run = self.seed("First\nSecond")
        for term in ("First", "Absent"):
            self.call(query, "--run-id", run.name, "--", term)
        stdout, _ = self.call(evidence, "--run-id", run.name)
        self.assertEqual(json.loads(stdout), [])
        self.assertEqual(cache.load(run / "queries.json")["queries"],
                         ["Example (First)", "Example (Absent)"])

    def test_invalid_arguments_leave_no_partial_results(self):
        for options in ([" "], ["--limit", "4", "a"]):
            run = self.seed()
            with self.subTest(options=options), self.assertRaises(SystemExit):
                self.call(query, "--run-id", run.name, *options)
            self.assertFalse((run / "results.json").exists())

    def test_finalized_runs_reject_retrieval(self):
        run = self.seed()
        self.call(query, "--run-id", run.name, "--raw", "Example")
        self.call(query, "--run-id", run.name, "different", status=1)
        self.assertEqual(cache.load(run / "response.json")["findings"][0]["text"], "Example")


class ResponseTests(ToolCase):
    def test_evidence_view_limits_content_and_omits_metadata(self):
        run = cache.create_run()
        cache.save(run / "results.json", {"source": SOURCE, "passages": [
            {"text": str(n), "matched_terms": ["hidden"], "page": n} for n in range(1, 6)
        ]})
        stdout, _ = self.call(evidence, "--run-id", run.name)
        self.assertEqual(json.loads(stdout), [{"id": n, "text": str(n)} for n in range(1, 4)])

    def test_invalid_drafts_never_publish_a_response(self):
        run = self.seed("growth one\ngrowth two")
        self.call(query, "--run-id", run.name, "growth")
        item = {"title": "A", "text": "B"}
        for ids in ([0], [-1], [True], ["1"], [3], [1, 1], [1, 2, 3]):
            with self.subTest(ids=ids):
                draft = {"title": "Report", "summary": "Summary",
                         "findings": [dict(item, evidence_id=i) for i in ids]}
                self.call(response, "--run-id", run.name, draft=draft, status=1)
                self.assertFalse((run / "response.json").exists())

    def test_source_is_taken_from_evidence_not_draft(self):
        run = self.seed()
        self.call(query, "--run-id", run.name, "Example")
        draft = {"title": "Report", "summary": "Summary", "findings": [
            {"title": "A", "text": "B", "evidence_id": 1, "source": "ignored", "page": 42},
        ]}
        self.call(response, "--run-id", run.name, draft=draft)
        stdout, _ = self.call(response, "--run-id", run.name, "--show", "--chat-only")
        item = json.loads(stdout)["findings"][0]
        self.assertEqual(item["source"], SOURCE)
        self.assertIsNone(item["page"])
        self.assertFalse(run.exists())

    def test_failed_cleanup_preserves_answer_and_unowned_files(self):
        run = self.seed()
        cache.save(run / "response.json", {"summary": "Ready"})
        extra = run / "unrelated.txt"
        extra.write_text("keep")
        stdout, stderr = self.call(response, "--run-id", run.name, "--show", "--chat-only", status=1)
        self.assertEqual(json.loads(stdout)["summary"], "Ready")
        self.assertIn("cleanup failed", stderr)
        self.assertEqual(extra.read_text(), "keep")


class RendererTests(ToolCase):
    def setUp(self):
        super().setUp()
        self.report = {"title": "A & B", "summary": "<summary>", "queries": ["<term>"], "findings": []}

    def test_empty_search_message(self):
        self.assertIn("No relevant passages", html_report.render(self.report))

    def test_malformed_report_never_creates_artifact(self):
        run = self.seed()
        for change in ({"queries": []}, {"queries": [" "]}, {"findings": None},
                       {"findings": [{}]}, {"summary": " "}):
            with self.subTest(change=change):
                cache.save(run / "response.json", {**self.report, **change}, replace=True)
                self.call(html_report, "--run-id", run.name, status=1)
                self.assertFalse((self.root / "artifacts").exists())

    def test_citations_reject_invalid_sources_and_page_numbers(self):
        for url in ("http://en.wikipedia.org/wiki/A", "https://example.org/wiki/A",
                    "https://en.wikipedia.org/search", URL + " space", URL + "\\path"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                html_report.citation({"source": dict(SOURCE, location=url), "source_title": "A"})
        for page in (None, False, 0, -1, "1"):
            with self.subTest(page=page), self.assertRaises(ValueError):
                html_report.citation({"source": {"type": "pdf", "location": "x.pdf"}, "page": page})
        with self.assertRaises(ValueError):
            html_report.citation({"source": {"type": "other", "location": "x"}})

    def test_render_escapes_text_and_supports_legacy_and_local_citations(self):
        run = self.seed()
        self.report["findings"] = [
            {"title": "<heading>", "text": "x < y", "source": "A & B", "url": URL},
            {"title": "Local", "text": "PDF", "page": 3,
             "source": {"type": "pdf", "location": "/private/notes&data.pdf"}},
        ]
        cache.save(run / "response.json", self.report)
        stdout, _ = self.call(html_report, "--run-id", run.name)
        path = Path(json.loads(stdout)["artifact"])
        self.assertEqual(path.parent, self.root / "artifacts")
        html = path.read_text()
        for expected in ("A &amp; B", "&lt;summary&gt;", "&lt;term&gt;", "&lt;heading&gt;",
                         "x &lt; y", URL, "notes&amp;data.pdf, page 3"):
            self.assertIn(expected, html)
        self.assertNotIn("/private/", html)
