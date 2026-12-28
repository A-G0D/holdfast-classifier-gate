from io import BytesIO
import json
import struct
import unittest
import zipfile

from holdfast import artifact as art
from holdfast.model import dataset, digest


class ImportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = dataset()
        cls.blob = art.build(8, 17, cls.data).blob

    def test_exact(self):
        self.assertEqual(art.replay(self.blob, self.data, digest(self.blob)).blob, self.blob)
        with self.assertRaisesRegex(ValueError, "reference.pin"):
            art.replay(self.blob, self.data, "0" * 64)
        self.assertLess(len(art.build(32, 2**31 - 1, self.data).blob), art.LIMIT)

    def test_rehashed_forgeries(self):
        for name in art.NAMES[:-1]:
            with self.subTest(name=name):
                files = art.unpack(self.blob)
                files[name] += b" "
                files["manifest.json"] = art.index(files)
                with self.assertRaisesRegex(ValueError, "provenance|replay"):
                    art.replay(art.pack(files), self.data)

    def test_forged_predictions_and_centers(self):
        for name, key in [("model.json", "centers"), ("evaluation.json", "predictions")]:
            files = art.unpack(self.blob)
            doc = json.loads(files[name])
            doc[key].reverse()
            files[name] = art.encode(doc)
            files["manifest.json"] = art.index(files)
            with self.assertRaisesRegex(ValueError, "replay." + name):
                art.replay(art.pack(files), self.data)

    def test_untrusted_recipe(self):
        for raw in [b'{"k":true,"seed":0}', b'{"k":1,"seed":NaN}', b'{"k":999,"seed":1}',
                    b'{"k":9,"k":8,"method":"digit-prototypes-v1","rounds":8,"scale":8,"seed":17}',
                    b'[]', b'[' * 999, b'\xff', b'{"k":1,"seed":-1}', b'{"k":8.0,"seed":17}']:
            files = art.unpack(self.blob)
            files["recipe.json"] = raw
            files["manifest.json"] = art.index(files)
            with self.assertRaises(ValueError):
                art.replay(art.pack(files), self.data)

    def test_zip_attacks(self):
        attacks = [self.blob[:-1], b"MZ" + self.blob, self.blob + self.blob,
                   self.blob.replace(b"LICENSE", b"../oops"),
                   self.blob.replace(b"LICENSE", b"DATA.JS"),
                   self.blob.replace(b"split.json", b"model.json"),
                   bytes(art.LIMIT + 1), b"", b"PK\x03\x04"]
        for offset, value in [(6, 1), (8, 8), (14, 99), (18, 2**32 - 1),
                              (self.blob.index(b"PK\x01\x02") + 38, 0o120777 << 16)]:
            buf = bytearray(self.blob)
            struct.pack_into("<I", buf, offset, value)
            attacks.append(buf)
        bomb = BytesIO()
        with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("LICENSE", bytes(2**20))
        attacks.append(bomb.getvalue())
        for blob in attacks:
            with self.assertRaises(ValueError):
                art.unpack(blob)
