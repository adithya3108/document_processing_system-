from __future__ import annotations

from document_processing_system.factory import PipelineConfig, PipelineFactory
from document_processing_system.logging_utils import get_logger


logger = get_logger("document_processing_system.document_demo", log_to_file=True)


def main() -> None:
    logger.info("Creating document processing pipeline demo.")
    pipeline = PipelineFactory.build(
        PipelineConfig(
            input_handler="text",
            parser="plain_text",
            analyzer="keyword_entity",
        )
    )

    sample_document = (
        "Invoice 42 is due on 2026-05-10. "
        "Amount due: $1,250.00. "
        "Please contact billing@example.com if there is an error."
    )

    logger.info("Running demo document through the pipeline.")
    result = pipeline.run(sample_document)

    logger.info("Demo completed with intent=%s and cache_hit=%s.", result.decision.intent, result.cache_hit)
    print("Intent:", result.decision.intent)
    print("Response:", result.response)


if __name__ == "__main__":
    main()
