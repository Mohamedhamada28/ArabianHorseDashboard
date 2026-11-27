import re
from hashlib import sha256
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

MAX_FILE_BYTES = 100 * 1024 * 1024
KEY_RE = re.compile(r"^[0-9a-f]{32}\.[a-z0-9.]{1,12}$")
ALLOWED_SUFFIXES = (".xlsx", ".csv", ".tsv", ".vcf", ".vcf.gz", ".bed", ".bim", ".fam", ".pgen", ".pvar", ".psam", ".raw", ".ped", ".map", ".pdf", ".png", ".json", ".html")


class LocalStorage:
    """Private local object storage; artifacts are served only through authorized API routes."""

    def __init__(self, root: str | Path):
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def path_for(self, key: str) -> Path:
        if not KEY_RE.fullmatch(key):
            raise ValueError("Invalid storage key.")
        target = (self.root / key).resolve()
        if not target.is_relative_to(self.root):
            raise ValueError("Storage key is outside the private storage directory.")
        return target

    @staticmethod
    def _suffix(filename: str) -> str:
        leaf = Path(filename.replace("\\", "/")).name.lower()
        suffix = ".vcf.gz" if leaf.endswith(".vcf.gz") else Path(leaf).suffix
        if suffix not in ALLOWED_SUFFIXES:
            raise ValueError("Unsupported file type.")
        return suffix

    def save_stream(self, stream: BinaryIO, *, filename: str) -> tuple[str, int, str]:
        suffix = self._suffix(filename)
        key = f"{uuid4().hex}{suffix}"
        target = self.path_for(key)
        digest = sha256()
        size = 0
        try:
            with target.open("xb") as output:
                while chunk := stream.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_FILE_BYTES:
                        raise ValueError("File exceeds the 100 MB upload limit.")
                    digest.update(chunk)
                    output.write(chunk)
        except Exception:
            target.unlink(missing_ok=True)
            raise
        return key, size, digest.hexdigest()

    def save_bytes(self, content: bytes, *, filename: str) -> str:
        from io import BytesIO

        key, _, _ = self.save_stream(BytesIO(content), filename=filename)
        return key

    def read_bytes(self, key: str) -> bytes:
        return self.path_for(key).read_bytes()

    def delete(self, key: str) -> None:
        self.path_for(key).unlink(missing_ok=True)
