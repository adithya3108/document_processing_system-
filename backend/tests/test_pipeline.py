from __future__ import annotations

import json
from pathlib import Path
import unittest

from document_processing_system.factory import PipelineConfig, PipelineFactory


class DocumentProcessingPipelineTests(unittest.TestCase):
    def test_text_pipeline_detects_invoice_intent(self) -> None:
        pipeline = PipelineFactory.build(
            PipelineConfig(
                input_handler="text",
                parser="plain_text",
                analyzer="keyword_entity",
            )
        )

        result = pipeline.run("Invoice 42 is due on 2026-05-10. Amount due: $1,250.00")

        self.assertEqual(result.decision.intent, "invoice")
        self.assertIn("$1,250.00", result.analysis.entities["amounts"])
        self.assertFalse(result.cache_hit)

    def test_repeated_input_hits_cache(self) -> None:
        pipeline = PipelineFactory.build(
            PipelineConfig(
                input_handler="text",
                parser="plain_text",
                analyzer="keyword_entity",
            )
        )

        first = pipeline.run("Please help, I keep getting an error in the portal.")
        second = pipeline.run("Please help, I keep getting an error in the portal.")

        self.assertFalse(first.cache_hit)
        self.assertTrue(second.cache_hit)
        self.assertEqual(second.decision.intent, "support")

    def test_json_file_pipeline_supports_plug_and_play_parser(self) -> None:
        temp_path = Path("sample_document.json")
        temp_path.write_text(
            json.dumps(
                {
                    "title": "Team Meeting",
                    "body": "Please schedule a meeting for 2026-06-01 with ops@example.com",
                    "notes": "Calendar invite required",
                }
            ),
            encoding="utf-8",
        )
        self.addCleanup(lambda: temp_path.unlink(missing_ok=True))

        pipeline = PipelineFactory.build(
            PipelineConfig(
                input_handler="file",
                parser="json",
                analyzer="keyword_entity",
            )
        )

        result = pipeline.run(temp_path)

        self.assertEqual(result.decision.intent, "scheduling")
        self.assertIn("2026-06-01", result.analysis.entities["dates"])
        self.assertIn("ops@example.com", result.analysis.entities["emails"])

    def test_pipeline_without_cache_keeps_cache_hit_false(self) -> None:
        pipeline = PipelineFactory.build(
            PipelineConfig(
                input_handler="text",
                parser="plain_text",
                analyzer="keyword_entity",
                cache_enabled=False,
            )
        )

        first = pipeline.run("General memo about office supplies.")
        second = pipeline.run("General memo about office supplies.")

        self.assertEqual(first.decision.intent, "general")
        self.assertEqual(second.decision.intent, "general")
        self.assertFalse(first.cache_hit)
        self.assertFalse(second.cache_hit)


if __name__ == "__main__":
    unittest.main()
