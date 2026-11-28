"""Writes that must land together, or not at all (MongoDB transactions).

A move saves the game and logs the move in the trade history; with both in
one transaction, a crash or error between the two can't leave the game
changed with no record of the move, or a move logged that never happened.

Transactions need a replica set: Atlas is one, and so is CI's real-MongoDB
job. The in-memory test database (mongomock) and a plain local mongod
aren't, so there the writes simply run one after the other, as before.
"""
from backend import db

_supported = None


def transactions_supported() -> bool:
    global _supported
    if _supported is None:
        try:
            hello = db.client.admin.command("hello")
            _supported = bool(hello.get("setName")) or hello.get("msg") == "isdbgrid"
        except Exception:
            _supported = False
    return _supported


def run_in_transaction(write):
    """Call write(session) inside a transaction and return what it returns.
    The driver retries it if the transaction hits a temporary conflict, so
    write must be safe to run again. Without transaction support, write gets
    session=None and runs once."""
    if not transactions_supported():
        return write(None)
    with db.client.start_session() as session:
        return session.with_transaction(write)
