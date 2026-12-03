from io import BytesIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator

from app.transcription import MAX_IMAGE_BYTES, transcribe
from app.web import application


class WebTests(unittest.TestCase):
    def fetch(self, path, payload=None, content_type="application/json"):
        environ = {}
        setup_testing_defaults(environ)
        data = b"" if payload is None else payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        environ.update(PATH_INFO=path, REQUEST_METHOD="GET" if payload is None else "POST", QUERY_STRING="")
        environ["wsgi.input"] = BytesIO(data)
        environ["CONTENT_TYPE"] = content_type
        environ["CONTENT_LENGTH"] = str(len(data))
        response = {}

        def start(status, headers, exc_info=None):
            response.update(status=status, headers=dict(headers))
            return lambda data: None

        result = validator(application)(environ, start)
        try:
            body = b"".join(result)
        finally:
            result.close()
        return response["status"], response["headers"], body

    def test_home_and_assets(self):
        for path in ("/", "/static/app.css", "/static/app.js", "/static/balance.jpg", "/static/signs.jpg"):
            with self.subTest(path=path):
                status, headers, body = self.fetch(path)
                self.assertEqual(status, "200 OK")
                self.assertEqual(int(headers["Content-Length"]), len(body))
                self.assertTrue(body)

    def test_photo_to_diagnosis_with_stubbed_provider(self):
        image = Path("app/static/balance.jpg").read_bytes()
        with patch("app.web.transcribe", return_value={"question": "3x + 5 = 20", "steps": ["3x = 25"], "notes": []}) as model:
            status, _, payload = self.fetch("/api/photo", image, "image/jpeg")
        self.assertEqual(status, "200 OK")
        model.assert_called_once_with(image, "image/jpeg")
        status, _, result = self.fetch("/api/inspect", json.loads(payload))
        self.assertEqual(status, "200 OK")
        self.assertEqual(json.loads(result)["status"], "repair")

    def test_invalid_overlimit_and_unconfigured_photo(self):
        self.assertTrue(self.fetch("/api/photo", b"bad image", "image/jpeg")[0].startswith("415"))
        self.assertTrue(self.fetch("/api/photo", b"x" * (MAX_IMAGE_BYTES + 1), "image/jpeg")[0].startswith("413"))
        with patch.dict("os.environ", {"GEMINI_API_KEY": ""}):
            image = Path("app/static/signs.jpg").read_bytes()
            status, _, body = self.fetch("/api/photo", image, "image/jpeg")
        self.assertTrue(status.startswith("503"))
        self.assertIn("try an example", json.loads(body)["error"])

    def test_model_request_and_schema_handling(self):
        transcription = {"question": "−2(x − ?) = 10", "steps": ["−2x − 6 = 10"], "notes": ["Check the bracket."]}
        payload = {"candidates": [{"content": {"parts": [{"text": json.dumps(transcription)}]}}]}
        with patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"}), patch("app.transcription.urlopen") as send:
            send.return_value.__enter__.return_value.read.return_value = json.dumps(payload).encode()
            result = transcribe(b"image", "image/jpeg")
        self.assertEqual(result, transcription)
        request = send.call_args.args[0]
        self.assertEqual(request.get_header("X-goog-api-key"), "test-key")
        self.assertEqual(json.loads(request.data)["contents"][0]["parts"][1]["inlineData"]["mimeType"], "image/jpeg")
