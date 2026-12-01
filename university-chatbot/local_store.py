"""Small persistent document store used when MongoDB Atlas is unreachable.

It implements the slice of the pymongo collection API that this project uses,
backed by a single JSON file. Atlas stays the primary database; this keeps the
app usable offline (demo, travel, or an Atlas outage) without changing callers.

Performance notes
-----------------
The previous version re-read the JSON file before *every* collection
operation.  A single admin dashboard refresh performs dozens of reads, which
made the local fallback noticeably slow.  The file's modification time and
size are now cached, so reads are free until another writer changes the file.
Writes are atomic (temporary file + replace) so a crash or a OneDrive lock
cannot leave a half-written database behind.
"""

from __future__ import annotations

import base64
import json
import os
import tempfile
import threading
import time
import uuid
from copy import deepcopy
from datetime import datetime
from pathlib import Path

_LOCK = threading.RLock()


class _Encoder(json.JSONEncoder):
    def default(self, o):  # noqa: D102
        if isinstance(o, datetime):
            return {"__dt__": o.isoformat()}
        if isinstance(o, bytes):
            return {"__b64__": base64.b64encode(o).decode("ascii")}
        return str(o)


def _decode(value):
    if isinstance(value, dict):
        if set(value) == {"__dt__"}:
            try:
                return datetime.fromisoformat(value["__dt__"])
            except ValueError:
                return value["__dt__"]
        if set(value) == {"__b64__"}:
            try:
                return base64.b64decode(value["__b64__"])
            except Exception:
                return value["__b64__"]
        return {k: _decode(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_decode(v) for v in value]
    return value


def _get(doc, path: str):
    current = doc
    for part in path.split("."):
        if not isinstance(current, dict):
            return None
        current = current.get(part)
    return current


def _naive(value):
    """Strip timezone info so mixed aware/naive datetimes stay comparable.

    Chat timestamps are stored with an IST offset while dashboard date
    pickers produce naive bounds. Comparing the two raises ``TypeError``,
    which used to make every range query silently return nothing.
    """
    if isinstance(value, datetime) and value.tzinfo is not None:
        return value.astimezone().replace(tzinfo=None)
    return value


def _compare(left, right, op: str) -> bool:
    if left is None or right is None:
        return op == "$ne" and left != right
    left, right = _naive(left), _naive(right)
    try:
        if op == "$gte":
            return left >= right
        if op == "$gt":
            return left > right
        if op == "$lte":
            return left <= right
        if op == "$lt":
            return left < right
    except TypeError:
        return False
    return False


def _match(doc: dict, flt: dict | None) -> bool:
    for key, cond in (flt or {}).items():
        value = _get(doc, key)
        if isinstance(cond, dict) and any(k.startswith("$") for k in cond):
            for op, arg in cond.items():
                if op == "$ne":
                    if value == arg:
                        return False
                elif op == "$in":
                    if value not in arg:
                        return False
                elif op == "$nin":
                    if value in arg:
                        return False
                elif op in ("$gte", "$gt", "$lte", "$lt"):
                    if not _compare(value, arg, op):
                        return False
                elif op == "$exists":
                    if bool(value is not None) != bool(arg):
                        return False
                else:
                    return False
        elif value != cond:
            return False
    return True


def _project(doc: dict, projection: dict | None) -> dict:
    if not projection:
        return deepcopy(doc)
    included = {k for k, v in projection.items() if v and k != "_id"}
    if included:
        out = {k: deepcopy(v) for k, v in doc.items() if k in included}
        if projection.get("_id", 1) and "_id" in doc:
            out["_id"] = doc["_id"]
        return out
    out = deepcopy(doc)
    for key, keep in projection.items():
        if not keep:
            out.pop(key, None)
    return out


class LocalCursor:
    def __init__(self, docs: list[dict]):
        self._docs = docs

    def sort(self, key, direction: int = 1):
        reverse = direction == -1

        def sort_key(doc):
            value = _naive(_get(doc, key))
            if value is None:
                return (1, "")
            return (0, value)

        try:
            self._docs = sorted(self._docs, key=sort_key, reverse=reverse)
        except TypeError:
            self._docs = sorted(
                self._docs, key=lambda d: str(_get(d, key) or ""), reverse=reverse
            )
        return self

    def limit(self, count: int):
        self._docs = self._docs[: max(count, 0)]
        return self

    def __iter__(self):
        return iter(self._docs)

    def __len__(self):
        return len(self._docs)

    def __getitem__(self, item):
        return self._docs[item]


class LocalCollection:
    def __init__(self, database: "LocalDatabase", name: str):
        self.database = database
        self.name = name

    # -- internals -----------------------------------------------------
    @property
    def _docs(self) -> list[dict]:
        # Disk is the source of truth. _load() is a cheap stat() check unless
        # the file changed, which keeps multi-instance module reloads in sync.
        self.database._load()
        return self.database._data.setdefault(self.name, [])

    def _flush(self):
        self.database._flush()

    # -- reads ---------------------------------------------------------
    def find(self, query: dict | None = None, projection: dict | None = None) -> LocalCursor:
        docs = [_project(d, projection) for d in self._docs if _match(d, query)]
        return LocalCursor(docs)

    def find_one(self, query: dict | None = None, projection: dict | None = None):
        for doc in self._docs:
            if _match(doc, query):
                return _project(doc, projection)
        return None

    def count_documents(self, query: dict | None = None) -> int:
        return sum(1 for doc in self._docs if _match(doc, query))

    def distinct(self, key: str, query: dict | None = None) -> list:
        seen = []
        for doc in self._docs:
            if not _match(doc, query):
                continue
            value = _get(doc, key)
            if value not in seen:
                seen.append(value)
        return seen

    # -- writes --------------------------------------------------------
    def insert_one(self, doc: dict):
        stored = deepcopy(doc)
        stored.setdefault("_id", str(uuid.uuid4()))
        self._docs.append(stored)
        self._flush()
        return type("InsertResult", (), {"inserted_id": stored["_id"]})()

    def insert_many(self, docs):
        stored = []
        for doc in docs:
            item = deepcopy(doc)
            item.setdefault("_id", str(uuid.uuid4()))
            stored.append(item)
        if not stored:
            return type("InsertManyResult", (), {"inserted_ids": []})()
        self._docs.extend(stored)
        self._flush()
        return type(
            "InsertManyResult", (), {"inserted_ids": [d["_id"] for d in stored]}
        )()

    def update_one(self, flt: dict | None, update: dict, upsert: bool = False):
        for doc in self._docs:
            if _match(doc, flt):
                self._apply(doc, update)
                self._flush()
                return type(
                    "UpdateResult", (), {"modified_count": 1, "matched_count": 1}
                )()
        if upsert:
            base = {k: v for k, v in (flt or {}).items() if not isinstance(v, dict)}
            self._apply(base, update)
            return self.insert_one(base)
        return type(
            "UpdateResult", (), {"modified_count": 0, "matched_count": 0}
        )()

    def replace_one(self, flt: dict | None, replacement: dict, upsert: bool = False):
        for index, doc in enumerate(self._docs):
            if _match(doc, flt):
                stored = deepcopy(replacement)
                stored.setdefault("_id", doc.get("_id", str(uuid.uuid4())))
                self._docs[index] = stored
                self._flush()
                return type("UpdateResult", (), {"modified_count": 1})()
        if upsert:
            return self.insert_one(replacement)
        return type("UpdateResult", (), {"modified_count": 0})()

    def delete_one(self, flt: dict | None):
        for index, doc in enumerate(self._docs):
            if _match(doc, flt):
                del self._docs[index]
                self._flush()
                return type("DeleteResult", (), {"deleted_count": 1})()
        return type("DeleteResult", (), {"deleted_count": 0})()

    def delete_many(self, flt: dict | None):
        docs = self._docs
        kept = [doc for doc in docs if not _match(doc, flt)]
        removed = len(docs) - len(kept)
        if removed:
            self.database._data[self.name] = kept
            self._flush()
        return type("DeleteResult", (), {"deleted_count": removed})()

    def create_index(self, *_args, **_kwargs):
        """pymongo compatibility shim. The local store needs no indexes."""
        return None

    @staticmethod
    def _apply(doc: dict, update: dict):
        for op, values in update.items():
            if op == "$set":
                doc.update(deepcopy(values))
            elif op == "$inc":
                for key, amount in values.items():
                    doc[key] = (doc.get(key) or 0) + amount
            elif op == "$unset":
                for key in values:
                    doc.pop(key, None)
            else:
                doc.update(deepcopy(values))

    # -- aggregation ---------------------------------------------------
    def aggregate(self, pipeline: list[dict]):
        docs = [deepcopy(d) for d in self._docs]
        for stage in pipeline:
            if "$match" in stage:
                docs = [d for d in docs if _match(d, stage["$match"])]
            elif "$sort" in stage:
                for key, direction in reversed(list(stage["$sort"].items())):
                    docs = LocalCursor(docs).sort(key, direction)._docs
            elif "$limit" in stage:
                docs = docs[: stage["$limit"]]
            elif "$group" in stage:
                docs = self._group(docs, stage["$group"])
        return iter(docs)

    @staticmethod
    def _group(docs: list[dict], spec: dict) -> list[dict]:
        key_expr = spec.get("_id")
        buckets: dict = {}
        for doc in docs:
            if isinstance(key_expr, str) and key_expr.startswith("$"):
                key = _get(doc, key_expr[1:])
            elif isinstance(key_expr, dict) and "$dateToString" in key_expr:
                fmt = key_expr["$dateToString"].get("format", "%Y-%m-%d")
                value = _get(doc, str(key_expr["$dateToString"].get("date", ""))[1:])
                key = value.strftime(fmt) if isinstance(value, datetime) else None
            else:
                key = key_expr

            bucket = buckets.setdefault(key, {"_id": key})
            for field, accumulator in spec.items():
                if field == "_id" or not isinstance(accumulator, dict):
                    continue
                if "$sum" in accumulator:
                    value = accumulator["$sum"]
                    if value == 1:
                        bucket[field] = bucket.get(field, 0) + 1
                    elif isinstance(value, str) and value.startswith("$"):
                        bucket[field] = bucket.get(field, 0) + (
                            _get(doc, value[1:]) or 0
                        )
                    else:
                        bucket[field] = bucket.get(field, 0) + value
        return list(buckets.values())


class LocalDatabase:
    """File-backed stand-in for a pymongo Database."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._data: dict[str, list[dict]] = {}
        self._stamp: tuple[int, int] | None = None
        self._load()

    def __getitem__(self, name: str) -> LocalCollection:
        return LocalCollection(self, name)

    def _load(self):
        with _LOCK:
            try:
                stat = self.path.stat()
            except FileNotFoundError:
                self._data = {}
                self._stamp = None
                return

            stamp = (stat.st_mtime_ns, stat.st_size)
            if stamp == self._stamp:
                return

            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                self._data = {name: _decode(docs) for name, docs in raw.items()}
                self._stamp = stamp
            except Exception as exc:  # corrupt file should not break startup
                print(f"Local store could not be read ({exc}); keeping current data.")
                # Keep whatever is already in memory. If this is the first load,
                # start empty and let the next write repair the file.
                if not self._data:
                    self._data = {}
                self._stamp = stamp

    def _flush(self):
        with _LOCK:
            payload = json.dumps(self._data, cls=_Encoder, indent=1)
            last_error = None
            for _ in range(3):
                tmp_name = None
                try:
                    fd, tmp_name = tempfile.mkstemp(
                        prefix=self.path.name + ".",
                        suffix=".tmp",
                        dir=str(self.path.parent),
                    )
                    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                        handle.write(payload)
                        handle.flush()
                        os.fsync(handle.fileno())
                    os.replace(tmp_name, self.path)
                    last_error = None
                    break
                except (PermissionError, OSError) as exc:  # OneDrive / antivirus
                    last_error = exc
                    if tmp_name:
                        try:
                            os.unlink(tmp_name)
                        except OSError:
                            pass
                    time.sleep(0.05)

            if last_error is not None:
                print(f"Local store write failed: {last_error}")

            try:
                stat = self.path.stat()
                self._stamp = (stat.st_mtime_ns, stat.st_size)
            except OSError:
                self._stamp = None

    def command(self, *_args, **_kwargs):
        return {"ok": 1}
