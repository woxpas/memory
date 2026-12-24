"""Exercise duplicate handling before any object-store writes."""

from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from woxpas_adapters import IngestPayload
from woxpas_core import ContentRef, IngestEnvelope, SourceChannel
from woxpas_pipeline.ingress.stage import DuplicateDocument, IngressStage


class TestDuplicatePolicy(IsolatedAsyncioTestCase):
    async def test_existing_content(self) -> None:
        ctx = MagicMock()
        ctx.session_dek = AsyncMock(side_effect=AssertionError("unexpected storage path"))
        tenant_id, doc_id = uuid4(), uuid4()
        payload = IngestPayload(
            envelope=IngestEnvelope(
                tenant_id=tenant_id,
                source_id=uuid4(),
                source_channel=SourceChannel.API_CUSTOM,
                content_ref=ContentRef(uri="inline:"),
            ),
            content=b"same note",
        )
        stage = IngressStage(ctx)
        with patch("woxpas_pipeline.ingress.stage.DocumentRepo") as repo:
            repo.return_value.by_sha256 = AsyncMock(return_value={"doc_id": doc_id})
            touch = AsyncMock()
            repo.return_value.touch_access = touch
            for policy in ("fail", "reject"):
                with self.assertRaises(DuplicateDocument) as raised:
                    await stage.submit(payload, on_duplicate=policy)
                self.assertEqual(raised.exception.doc_id, doc_id)
            touch.assert_not_awaited()
            self.assertEqual(await stage.submit(payload), (doc_id, False))
            touch.assert_awaited_once_with(tenant_id, doc_id)
            ctx.session_dek.assert_not_awaited()
