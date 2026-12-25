from typing import Protocol

from app.schemas import BillData


class NotABill(Exception):
    """The file was read, but it is not a bill."""


class ReaderUnavailable(Exception):
    """The bill could not be read now: no connection, a limit, a timeout or an answer that makes no sense."""


class Reader(Protocol):
    def read(self, content: bytes, mime: str) -> BillData: ...
