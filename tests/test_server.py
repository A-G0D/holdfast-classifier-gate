from http.client import HTTPConnection
import json
import threading
import unittest

from holdfast import artifact, model, server


class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        blob = artifact.build(8, 17, model.dataset()).blob
        cls.httpd = server.create(blob, model.digest(blob), 0)
        cls.worker = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.worker.join()

    def test_http_guardrails(self):
        for status, body, extra in [(403, b"x", {"Origin": "http://evil.invalid"}),
                                    (403, b"x", {"Host": "evil.invalid"}),
                                    (415, b"x", {"Content-Type": "text/plain"}),
                                    (413, bytes(artifact.LIMIT + 1), {}),
                                    (400, b"x", {"Transfer-Encoding": "chunked"}),
                                    (422, b"demo-1", {})]:
            with self.subTest(status=status, extra=extra):
                conn = HTTPConnection(self.httpd.host, timeout=3)
                headers = {"Origin": "http://" + self.httpd.host,
                           "Content-Type": "application/octet-stream", **extra}
                conn.request("POST", "/audit", body, headers)
                response = conn.getresponse()
                self.assertEqual(response.status, status)
                self.assertIn("error", json.loads(response.read()))
                conn.close()
