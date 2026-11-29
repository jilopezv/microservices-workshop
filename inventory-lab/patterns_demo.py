"""Run a failed checkout and project its status in a small local example."""

import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from workshop_core.inventory import Inventory


class SagaInventory(Inventory):
    """Add compensation to Inventory for this standalone example."""

    def __init__(self, path):
        super().__init__(path)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS releases (order_id TEXT PRIMARY KEY)")

    def release(self, order_id):
        """Return reserved stock once, even if compensation is retried."""
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            reserved = db.execute(
                "SELECT sku, quantity FROM reservations WHERE order_id = ? AND decision = 'reserved'",
                (order_id,),
            ).fetchone()
            if not reserved:
                return False

            recorded = db.execute("INSERT OR IGNORE INTO releases VALUES (?)", (order_id,)).rowcount
            if not recorded:
                return False

            sku, quantity = reserved
            db.execute("UPDATE stock SET available = available + ? WHERE sku = ?", (quantity, sku))
            return True


class PaymentDeclined(Exception):
    pass


def authorize_payment(order_id):
    """Simulate a payment provider rejecting the order."""
    raise PaymentDeclined(f"Simulated decline for {order_id}")


def record_status(commands, order_id, status):
    """Commit the order change and its event together in the write model."""
    with commands:
        commands.execute(
            """
            INSERT INTO orders VALUES (?, ?)
            ON CONFLICT(order_id) DO UPDATE SET status = excluded.status
            """,
            (order_id, status),
        )
        commands.execute(
            "INSERT INTO order_events (order_id, status) VALUES (?, ?)",
            (order_id, status),
        )


def project_order_status(commands, queries):
    """Apply order events to the separate read model."""
    events = commands.execute(
        "SELECT order_id, status, event_id FROM order_events ORDER BY event_id"
    ).fetchall()
    with queries:
        queries.executemany(
            """
            INSERT INTO order_status VALUES (?, ?, ?)
            ON CONFLICT(order_id) DO UPDATE SET
                status = excluded.status,
                event_id = excluded.event_id
            WHERE excluded.event_id > order_status.event_id
            """,
            events,
        )


def read_status(queries, order_id):
    return queries.execute(
        "SELECT status FROM order_status WHERE order_id = ?", (order_id,)
    ).fetchone()[0]


def run_demo(folder):
    inventory = SagaInventory(folder / "inventory.sqlite")
    order = {"order_id": "patterns-01", "sku": "CAP", "quantity": 2}
    order_id, sku = order["order_id"], order["sku"]
    with (
        closing(sqlite3.connect(folder / "order-commands.sqlite")) as commands,
        closing(sqlite3.connect(folder / "order-queries.sqlite")) as queries,
    ):
        commands.executescript("""
            CREATE TABLE orders (order_id TEXT PRIMARY KEY, status TEXT NOT NULL);
            CREATE TABLE order_events (
                event_id INTEGER PRIMARY KEY, order_id TEXT NOT NULL, status TEXT NOT NULL
            );
        """)
        queries.execute("""
            CREATE TABLE order_status (
                order_id TEXT PRIMARY KEY, status TEXT NOT NULL, event_id INTEGER NOT NULL
            )
        """)
        record_status(commands, order_id, "pending")
        project_order_status(commands, queries)

        print(f"Saga | Order {order_id} starts pending with {inventory.remaining(sku)} CAP units")
        status, reservation, _ = inventory.reserve(order)
        if status != 200 or reservation.get("decision") != "reserved":
            raise RuntimeError("The demo needs a successful reservation.")
        print(f"  Inventory commits the reservation | CAP stock {inventory.remaining(sku)}")

        try:
            authorize_payment(order_id)
        except PaymentDeclined:
            print("  Payment declined (simulated)")
            if not inventory.release(order_id):
                raise RuntimeError("The demo reservation could not be released.")
            print(f"  Inventory commits the compensating release | CAP stock {inventory.remaining(sku)}")
            record_status(commands, order_id, "canceled")

        write_status = commands.execute(
            "SELECT status FROM orders WHERE order_id = ?", (order_id,)
        ).fetchone()[0]
        print("\nCQRS | Query the separate order-status read model")
        print(f"  Orders write model | {write_status}")
        print(f"  Status query before projection | {read_status(queries, order_id)}")
        project_order_status(commands, queries)
        print(f"  Status query after projection  | {read_status(queries, order_id)}")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="workshop-patterns-") as directory:
        run_demo(Path(directory))
