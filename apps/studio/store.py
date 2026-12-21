"""One locked aggregate per tournament. Network operations happen outside transactions."""

import contextlib
import hashlib
import secrets
import time

from sqlalchemy import (
    JSON,
    BigInteger,
    Column,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    delete,
    event,
    func,
    insert,
    select,
    update,
)

from .rules import current, need

meta = MetaData()
cups = Table(
    "studio_cups",
    meta,
    Column("id", String(16), primary_key=True),
    Column("binding", String(16), unique=True),
    Column("created", BigInteger),
    Column("state", JSON, nullable=False),
)
history = Table(
    "studio_history",
    meta,
    Column("cup", String(16), primary_key=True),
    Column("key", String(96), primary_key=True),
    Column("serial", Integer),
    Column("entry", JSON),
)
links = Table(
    "studio_access",
    meta,
    Column("digest", String(64), primary_key=True),
    Column("cup", String(16)),
    Column("match", String(16)),
    Column("role", String(12)),
    Column("expires", BigInteger),
)


# A small index of pending work avoids decoding every tournament twice a second.
outbox = Table("studio_outbox", meta, Column("cup", String(16), primary_key=True))


def has_work(t):
    m = current(t)
    return bool(t["live"] and not t.get("practice") and m and m["pending"])


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def active(t):
    m = current(t)
    return m["id"] if m else None


class Store:
    def __init__(self, url):
        self.db = create_engine(url, pool_pre_ping=True, pool_recycle=900)
        self.sqlite = self.db.dialect.name == "sqlite"
        if self.sqlite:

            @event.listens_for(self.db, "connect")
            def setup(conn, _):
                conn.execute("PRAGMA busy_timeout=10000")
                conn.execute("PRAGMA journal_mode=WAL")

        meta.create_all(self.db)
        # Rebuild once on launch, including pending commands from pre-outbox versions.
        with self.write() as conn:
            conn.execute(delete(outbox))
            for t in conn.scalars(
                select(cups.c.state).where(cups.c.binding.isnot(None))
            ):
                if has_work(t):
                    conn.execute(insert(outbox).values(cup=t["id"]))

    def waiting(self):
        with self.db.connect() as conn:
            return conn.scalars(
                select(cups.c.state).join(outbox, cups.c.id == outbox.c.cup)
            ).all()

    @contextlib.contextmanager
    def write(self):
        with self.db.begin() as conn:
            if self.sqlite:
                conn.exec_driver_sql("BEGIN IMMEDIATE")
            yield conn

    def all(self):
        with self.db.connect() as conn:
            return (
                conn.execute(select(cups.c.state).order_by(cups.c.created.desc()))
                .scalars()
                .all()
            )

    def create(self, t):
        with self.write() as conn:
            conn.execute(
                insert(cups).values(
                    id=t["id"], state=t, binding=active(t), created=time.time_ns()
                )
            )

            if has_work(t):
                conn.execute(insert(outbox).values(cup=t["id"]))

    def get(self, cup):
        with self.db.connect() as conn:
            t = conn.scalar(select(cups.c.state).where(cups.c.id == cup))
            need(t, "Турнир не найден.")
            return t

    def protocol(self, cup):
        # Exclude actions committed after the snapshot, even during concurrent updates.
        t = self.get(cup)
        return t, self.journal(cup, through=t["rev"])

    def journal(self, cup, limit=None, through=None):
        with self.db.connect() as conn:
            return (
                conn.execute(
                    select(history.c.entry)
                    .where(
                        history.c.cup == cup,
                        history.c.entry["text"].as_string() != "",
                        history.c.serial <= through if through is not None else True,
                    )
                    .order_by(history.c.serial.desc())
                    .limit(limit)
                )
                .scalars()
                .all()
            )

    def change(
        self,
        cup,
        callback,
        *,
        key=None,
        version=None,
        who="system",
        binding=None,
        grant=None,
        bump_version=True,
    ):
        with self.write() as conn:
            query = select(cups.c.state).where(
                cups.c.binding == binding if binding else cups.c.id == cup
            )
            t = conn.scalar(query.with_for_update())
            need(t, "Нет активного матча с этим ID.")
            cup = t["id"]
            if grant:
                permission = self.permission(grant, conn)
                need(
                    permission["match"] == active(t) and permission["cup"] == cup,
                    "Ссылка устарела.",
                )
            if key and conn.scalar(
                select(history.c.serial).where(
                    history.c.cup == cup, history.c.key == key
                )
            ):
                return False
            if version is not None:
                need(
                    version == t["version"],
                    "Состояние изменилось. Проверьте данные и повторите.",
                )
            mid = active(t)
            previous_scene = t["scene"]
            pending = has_work(t)
            action = callback(t)
            if t["scene"] != previous_scene:
                t["effect"] = time.time()
            if action is False:
                return False
            if pending != has_work(t):
                if pending:
                    conn.execute(delete(outbox).where(outbox.c.cup == cup))
                else:
                    conn.execute(insert(outbox).values(cup=cup))
            t["rev"] += 1
            if action and bump_version:
                t["version"] += 1
            if action or key:
                entry = {
                    "time": int(time.time()),
                    "text": action or "",
                    "actor": who,
                    "match": mid,
                    "version": t["version"],
                }
                conn.execute(
                    insert(history).values(
                        cup=cup,
                        key=key or secrets.token_hex(16),
                        serial=t["rev"],
                        entry=entry,
                    )
                )
            conn.execute(
                update(cups).where(cups.c.id == cup).values(state=t, binding=active(t))
            )
            return True

    def issue(self, role, cup="", match="", hours=12):
        token = secrets.token_urlsafe(32)
        with self.write() as conn:
            conn.execute(delete(links).where(links.c.expires <= time.time()))
            conn.execute(
                insert(links).values(
                    digest=digest(token),
                    role=role,
                    cup=cup,
                    match=match,
                    expires=int(time.time() + hours * 3600),
                )
            )
        return token

    def count_links(self, cup, match):
        with self.db.connect() as conn:
            return dict(
                conn.execute(
                    select(links.c.role, func.count())
                    .where(
                        links.c.cup == cup,
                        links.c.match == match,
                        links.c.expires > time.time(),
                    )
                    .group_by(links.c.role)
                ).all()
            )

    def logout(self, token):
        with self.write() as conn:
            conn.execute(delete(links).where(links.c.digest == digest(token)))

    def revoke(self, cup, role, match):
        with self.write() as conn:
            conn.execute(
                delete(links).where(
                    links.c.cup == cup, links.c.role == role, links.c.match == match
                )
            )

    def permission(self, token, conn=None):
        if conn is None:
            with self.db.connect() as c:
                return self.permission(token, c)
        row = (
            conn.execute(
                select(links).where(
                    links.c.digest == digest(token), links.c.expires > time.time()
                )
            )
            .mappings()
            .first()
        )
        if not row:
            raise PermissionError
        return dict(row)
