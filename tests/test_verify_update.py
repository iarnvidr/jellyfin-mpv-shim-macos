import base64
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "verify_update.swift"


class VerifyUpdateTests(unittest.TestCase):
    def test_cli_contract_and_public_only_crypto(self):
        source = SCRIPT.read_text()
        self.assertIn("Curve25519.Signing.PublicKey(rawRepresentation:", source)
        self.assertIn("isValidSignature(signature, for: archive)", source)
        self.assertIn('object["edSignature"] as? String', source)
        self.assertIn('args == ["--self-test"]', source)
        self.assertIn("Curve25519.Signing.PrivateKey()", source)
        self.assertIn("tampered", source)
        self.assertEqual(source.count("Curve25519.Signing.PrivateKey()"), 1)

    @unittest.skipUnless(shutil.which("xcrun") and shutil.which("swiftc"), "requires Apple Swift/CryptoKit toolchain")
    def test_native_self_test_and_arguments(self):
        with tempfile.TemporaryDirectory() as temp:
            binary = Path(temp) / "verify_update"
            subprocess.run(["xcrun", "swiftc", str(SCRIPT), "-o", str(binary)], check=True, capture_output=True)
            result = subprocess.run([str(binary), "--self-test"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("VERIFIED", result.stdout)
            bad = subprocess.run([str(binary)], capture_output=True, text=True)
            self.assertEqual(bad.returncode, 2)


if __name__ == "__main__":
    unittest.main()
