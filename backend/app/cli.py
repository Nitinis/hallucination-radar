"""Hand-issued users and keys (MVP).

    python -m app.cli create-user --handle alice [--moderator]
    python -m app.cli issue-key --handle alice [--label laptop]

The key is printed once and only its SHA-256 is stored. Run `alembic upgrade head` first.
"""
import argparse
import re
import sys

from sqlalchemy import select

from .db import make_engine, make_session_factory
from .models import ApiKey, User, generate_api_key, hash_api_key

HANDLE_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")


def _handle(value: str) -> str:
    if not HANDLE_RE.match(value):
        raise argparse.ArgumentTypeError("handle must be 1-64 characters of A-Z a-z 0-9 _ . -")
    return value


def main(argv: list[str] | None = None, database_url: str | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    cu = sub.add_parser("create-user")
    cu.add_argument("--handle", required=True, type=_handle)
    cu.add_argument("--moderator", action="store_true")
    ik = sub.add_parser("issue-key")
    ik.add_argument("--handle", required=True, type=_handle)
    ik.add_argument("--label", default=None, help="optional note, max 64 characters")
    args = p.parse_args(argv)

    engine = make_engine(database_url)
    try:
        with make_session_factory(engine)() as db:
            existing = db.scalar(select(User).where(User.handle == args.handle))
            if args.cmd == "create-user":
                if existing:
                    print(f"error: user {args.handle!r} already exists", file=sys.stderr)
                    return 1
                db.add(User(handle=args.handle, is_moderator=args.moderator))
                db.commit()
                print(f"created user {args.handle}" + (" (moderator)" if args.moderator else ""))
                return 0
            if existing is None or existing.disabled_at is not None:
                print(f"error: no active user {args.handle!r}", file=sys.stderr)
                return 1
            key = generate_api_key()
            db.add(ApiKey(user_id=existing.id, key_hash=hash_api_key(key), label=(args.label or None) and args.label[:64]))
            db.commit()
            print("API key (shown once, store it now):")
            print(key)
            return 0
    except Exception as exc:  # e.g. migrations not applied
        print(f"error: {type(exc).__name__}. Did you run 'alembic upgrade head'?", file=sys.stderr)
        return 2
    finally:
        engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
