from io import BytesIO

import httpx
import pytest
from kiota_abstractions.authentication import AnonymousAuthenticationProvider
from kiota_http.httpx_request_adapter import HttpxRequestAdapter

from msgraph_core.models import LargeFileUploadSession  # pylint: disable=no-name-in-module, import-error
from msgraph_core.tasks.large_file_upload import LargeFileUploadTask  # pylint: disable=no-name-in-module, import-error

UPLOAD_URL = "https://contoso.sharepoint.com/_api/uploadSession?guid='abc'&path=a%2Fb&tempauth=x.y"


@pytest.mark.asyncio
async def test_cancel_deletes_upload_session():
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(204)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        adapter = HttpxRequestAdapter(AnonymousAuthenticationProvider(), http_client=client)
        session = LargeFileUploadSession(upload_url=UPLOAD_URL)
        result = await LargeFileUploadTask(session, adapter, BytesIO(b"content")).cancel()

    assert [(request.method, str(request.url)) for request in requests] == [("DELETE", UPLOAD_URL)]
    assert result is session
    assert result.is_cancelled is True
