# -*- coding: utf-8 -*-
"""WeChat/WeCom callback signature and AES message helpers.

The encryption protocol is the official AES-256-CBC callback format.
Only dependencies already shipped with Odoo 20 (cryptography) are used.
"""

import base64
import hashlib
import hmac
import struct
import xml.etree.ElementTree as ET

from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


def parse_xml_dict(xml_text):
    """Convert a flat WeChat XML payload to a dictionary."""
    if isinstance(xml_text, bytes):
        xml_text = xml_text.decode("utf-8", "replace")
    root = ET.fromstring(xml_text)
    return {child.tag: (child.text or "") for child in root}


def verify_plain_signature(token, timestamp, nonce, signature):
    items = sorted([token or "", str(timestamp or ""), str(nonce or "")])
    digest = hashlib.sha1("".join(items).encode("utf-8")).hexdigest()
    return hmac.compare_digest(digest, signature or "")


class WeChatCallbackCrypto:
    def __init__(self, token, encoding_aes_key, receive_id):
        self.token = token or ""
        self.receive_id = receive_id or ""
        aes_key = (encoding_aes_key or "") + "="
        self.key = base64.b64decode(aes_key)
        if len(self.key) != 32:
            raise ValueError("EncodingAESKey must decode to 32 bytes")
        self.iv = self.key[:16]

    def verify_signature(self, signature, timestamp, nonce, encrypted):
        items = sorted(
            [
                self.token,
                str(timestamp or ""),
                str(nonce or ""),
                encrypted or "",
            ]
        )
        digest = hashlib.sha1("".join(items).encode("utf-8")).hexdigest()
        return hmac.compare_digest(digest, signature or "")

    def decrypt(self, encrypted_b64):
        ciphertext = base64.b64decode(encrypted_b64)
        decryptor = Cipher(
            algorithms.AES(self.key),
            modes.CBC(self.iv),
            backend=default_backend(),
        ).decryptor()
        plaintext = decryptor.update(ciphertext) + decryptor.finalize()

        padding_size = plaintext[-1]
        if padding_size < 1 or padding_size > 32:
            raise ValueError("Invalid PKCS#7 padding")
        plaintext = plaintext[:-padding_size]

        content = plaintext[16:]
        message_length = struct.unpack("!I", content[:4])[0]
        message = content[4 : 4 + message_length].decode("utf-8")
        receive_id = content[4 + message_length :].decode("utf-8")

        if self.receive_id and receive_id != self.receive_id:
            raise ValueError("Callback receive ID does not match AppID/CorpID")
        return message

    def extract_and_decrypt(self, xml_text):
        data = parse_xml_dict(xml_text)
        encrypted = data.get("Encrypt", "")
        if not encrypted:
            raise ValueError("Encrypt node is missing")
        return self.decrypt(encrypted), encrypted
