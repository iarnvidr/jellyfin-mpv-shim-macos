import Foundation
import CryptoKit

func fail(_ message: String, _ status: Int32) -> Never {
    fputs("verify_update: \(message)\n", stderr)
    exit(status)
}

func verify(publicKeyURL: URL, archiveURL: URL, signatureURL: URL) throws {
    let keyData = try Data(contentsOf: publicKeyURL)
    guard let key = Data(base64Encoded: keyData, options: .ignoreUnknownCharacters), key.count == 32 else {
        throw NSError(domain: "verify_update", code: 1, userInfo: [NSLocalizedDescriptionKey: "public key must be base64-encoded 32-byte Curve25519 key"])
    }
    let metadata = try JSONSerialization.jsonObject(with: Data(contentsOf: signatureURL))
    guard let object = metadata as? [String: Any], let encoded = object["edSignature"] as? String,
          let signature = Data(base64Encoded: encoded), signature.count == 64 else {
        throw NSError(domain: "verify_update", code: 2, userInfo: [NSLocalizedDescriptionKey: "signature JSON must contain base64 edSignature (64 bytes)"])
    }
    let publicKey = try Curve25519.Signing.PublicKey(rawRepresentation: key)
    let archive = try Data(contentsOf: archiveURL)
    guard publicKey.isValidSignature(signature, for: archive) else {
        throw NSError(domain: "verify_update", code: 3, userInfo: [NSLocalizedDescriptionKey: "signature verification failed"])
    }
}

func selfTest() -> Bool {
    do {
        let privateKey = Curve25519.Signing.PrivateKey()
        let message = Data("Sparkle update verifier self-test fixture".utf8)
        let signature = try privateKey.signature(for: message)
        guard privateKey.publicKey.isValidSignature(signature, for: message) else { return false }
        var tampered = message
        tampered.append(0)
        return !privateKey.publicKey.isValidSignature(signature, for: tampered)
    } catch { return false }
}

let args = Array(CommandLine.arguments.dropFirst())
if args == ["--self-test"] {
    guard selfTest() else { fail("self-test failed", 1) }
    print("VERIFIED")
    exit(0)
}
guard args.count == 3 else { fail("usage: verify_update PUBLIC_KEY_FILE ARCHIVE SIGNATURE_JSON [--self-test]", 2) }
do {
    try verify(publicKeyURL: URL(fileURLWithPath: args[0]), archiveURL: URL(fileURLWithPath: args[1]), signatureURL: URL(fileURLWithPath: args[2]))
    print("VERIFIED")
    exit(0)
} catch { fail(error.localizedDescription, 1) }
