import unittest
from unittest.mock import patch

from s5ip import dns
from s5ip.models import Candidate


class DomainTests(unittest.TestCase):
    def test_normalizes_domain_and_idna(self):
        self.assertEqual(dns.normalize_domain(" ExAmPle.COM. "), "example.com")
        self.assertEqual(dns.normalize_domain("bücher.example"), "xn--bcher-kva.example")

    def test_rejects_url_and_invalid_labels(self):
        for value in ("https://example.com", "bad..example", "-bad.example", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                dns.normalize_domain(value)

    def test_public_ipv4_filter(self):
        self.assertTrue(dns.is_public_ipv4("1.1.1.1"))
        for value in ("127.0.0.1", "10.0.0.1", "192.0.2.1", "224.0.0.1", "::1", "bad"):
            with self.subTest(value=value):
                self.assertFalse(dns.is_public_ipv4(value))

    @patch("s5ip.dns._request_answers")
    def test_follows_cname_and_deduplicates_public_answers(self, request_answers):
        def response(_endpoint, name, _timeout):
            if name == "example.com":
                return [
                    {"type": 5, "data": "edge.example.net."},
                    {"type": 1, "data": "192.168.1.2"},
                ]
            return [
                {"type": 1, "data": "1.1.1.1"},
                {"type": 1, "data": "1.1.1.1"},
            ]

        request_answers.side_effect = response
        self.assertEqual(dns.resolve_domain("example.com"), [Candidate("1.1.1.1", "example.com")])
        self.assertIn(unittest.mock.call(dns.DOH_ENDPOINTS[0], "edge.example.net", 5.0), request_answers.call_args_list)

    @patch("s5ip.dns._request_answers")
    def test_cname_loop_terminates(self, request_answers):
        request_answers.return_value = [{"type": 5, "data": "example.com."}]
        self.assertEqual(dns.resolve_domain("example.com"), [])


if __name__ == "__main__":
    unittest.main()
