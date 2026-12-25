from hashlib import sha256

from app.reader.base import ReaderUnavailable
from app.schemas import BillData
from app.uploads import prepare
from app.workspaces import SAMPLES, sample_bills


class SavedReader:
    """Answers from saved results. Used without an AI key, for example on a new developer's computer."""

    def __init__(self, results: dict[str, BillData]):
        self.results = results  # sha256 of the prepared file -> bill

    @classmethod
    def from_samples(cls) -> "SavedReader":
        return cls({_key(prepare((SAMPLES / f"{name}.png").read_bytes())[0]): data for name, data in sample_bills()})

    def read(self, content: bytes, mime: str) -> BillData:
        try:
            return self.results[_key(content)]
        except KeyError:
            raise ReaderUnavailable from None


def _key(content: bytes) -> str:
    return sha256(content).hexdigest()
