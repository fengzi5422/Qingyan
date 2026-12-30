"""Maintainer-only pack builder. Signing keys stay in the ignored .signing directory."""

import argparse
import base64
import shutil
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from qingyan.model import digest
from qingyan.packs import MAX_SIZE, PROFILES, PUBLIC, ROOT, valid_id, version

PRIVATE = ROOT / ".signing" / "model-release.pem"


def sign(key, message):
    data = message.encode("ascii")
    signature = key.sign(data, padding.PKCS1v15(), hashes.SHA256())
    return base64.b64encode(signature) + b"\n" + data + b"\n"


def package(key, source, label, output, engine="sv1"):
    valid_id(label)
    magic, minimum, entries = PROFILES[engine]
    assets = []
    for filename in entries:
        path = source / filename
        if filename == "NOTICE.txt":
            path = ROOT / "docs/QWEN-NOTICE.txt"
        elif not path.is_file() and engine == "qwen1":
            path = source / "tokenizer" / filename
        assets.append(path)
    fields = [magic, label, engine, minimum]
    if sum(path.stat().st_size for path in assets) > MAX_SIZE - 2048:
        raise ValueError("模型包过大")
    for asset, limit in zip(assets, entries.values()):
        if not 0 < asset.stat().st_size <= limit:
            raise ValueError("文件大小不符合要求")
        fields.extend((str(asset.stat().st_size), digest(asset)))
    with output.open("wb") as out:
        out.write(sign(key, "|".join(fields)))
        for asset in assets:
            with asset.open("rb") as f:
                shutil.copyfileobj(f, out, 1024 * 1024)


def public_bytes(key):
    return key.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--init", action="store_true")
    parser.add_argument("--source", type=Path)
    parser.add_argument("--id")
    parser.add_argument("--release")
    parser.add_argument("--engine", choices=list(PROFILES), default="sv1")
    parser.add_argument("--separate", action="store_true", help="使用独立的 models-<id> 发布标签")
    args = parser.parse_args()
    if args.init:
        if PUBLIC.exists():
            raise SystemExit("签名身份已存在，换机需恢复原密钥")
        PRIVATE.parent.mkdir(exist_ok=True)
        PUBLIC.parent.mkdir(exist_ok=True)
        if PRIVATE.exists():
            PUBLIC.write_bytes(
                public_bytes(
                    serialization.load_pem_private_key(PRIVATE.read_bytes(), password=None)
                )
            )
            return
        key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        with PRIVATE.open("xb") as f:
            f.write(
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                )
            )
        PUBLIC.write_bytes(public_bytes(key))
        return
    if not args.source or not args.id or not args.release:
        parser.error("--source --id --release required")
    version(args.release)
    key = serialization.load_pem_private_key(PRIVATE.read_bytes(), password=None)
    if public_bytes(key) != PUBLIC.read_bytes():
        raise ValueError("签名身份不匹配")
    valid_id(args.id)
    output = ROOT / "dist" / (args.id + ".qymodel")
    output.parent.mkdir(exist_ok=True)
    package(key, args.source, args.id, output, args.engine)
    minimum = PROFILES[args.engine][1]
    feed = ROOT / "updates" / "stable.txt"
    feed.parent.mkdir(exist_ok=True)
    tag = "models-" + args.id if args.separate else "v" + args.release
    feed.write_bytes(
        sign(
            key,
            f"QYF1|{args.release}|{args.id}|{output.stat().st_size}|{digest(output)}|{tag}|{minimum}",
        )
    )
    print("已生成数据包与签名清单", output.name)


if __name__ == "__main__":
    main()
