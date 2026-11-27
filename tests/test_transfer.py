# Unit-тесты сериализации TEP-62 и ссылки открытия TON-кошелька.
import base64
import unittest
from decimal import Decimal
from urllib.parse import urlparse, parse_qs

from ton.transfer import build_nft_transfer_payload, build_ton_transfer_link, ton_to_nano

TEST_ADDRESS = "UQAcEKZKyVqwJf98Rl1Er8q9AfJz2QFqhP43Ee8uw8SemHiT"


class TransferTests(unittest.TestCase):
    def test_amount_conversion(self):
        self.assertEqual(ton_to_nano(Decimal("0.05")), 50_000_000)

    def test_boc_is_standard_base64(self):
        boc = build_nft_transfer_payload(
            TEST_ADDRESS, TEST_ADDRESS, query_id=123, forward_amount_nano=0
        )
        raw = base64.b64decode(boc, validate=True)
        self.assertTrue(raw.startswith(bytes.fromhex("b5ee9c72")))
        self.assertTrue(boc.startswith("te6"))

    def test_amount_rejects_zero(self):
        with self.assertRaises(ValueError):
            ton_to_nano(Decimal("0"))

    def test_wallet_link_contains_nft_amount_and_valid_boc(self):
        link = build_ton_transfer_link(TEST_ADDRESS, TEST_ADDRESS, TEST_ADDRESS)
        parsed = urlparse(link)
        self.assertEqual(parsed.scheme, "ton")
        self.assertEqual(parsed.netloc, "transfer")
        self.assertTrue(parsed.path.strip("/"))
        query = parse_qs(parsed.query)
        self.assertEqual(query["amount"], ["50000001"])
        boc = query["bin"][0]
        raw = base64.urlsafe_b64decode(boc + "=" * (-len(boc) % 4))
        self.assertTrue(raw.startswith(bytes.fromhex("b5ee9c72")))


if __name__ == "__main__":
    unittest.main()
