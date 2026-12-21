"""Tests for inventory model and repository."""

import os
import tempfile
import pytest

os.environ["PIPBOY_DB"] = os.path.join(tempfile.gettempdir(), "pipboy_test.db")
os.environ["MOCK_GPIO"] = "1"

from src.utils.db import get_connection, close
from src.models.item import Item, ItemRepository


@pytest.fixture(autouse=True)
def fresh_db():
    close()
    db_path = os.environ["PIPBOY_DB"]
    if os.path.exists(db_path):
        os.remove(db_path)
    conn = get_connection()
    yield conn
    close()


def test_insert_and_get(fresh_db):
    repo = ItemRepository(fresh_db)
    item = Item(name="Laser Rifle", category="weapons", weight=2.5, value=350)
    item = repo.insert(item)
    assert item.id > 0

    fetched = repo.get_by_id(item.id)
    assert fetched is not None
    assert fetched.name == "Laser Rifle"
    assert fetched.weight == 2.5


def test_get_all_by_category(fresh_db):
    repo = ItemRepository(fresh_db)
    repo.insert(Item(name="Helmet", category="apparel"))
    repo.insert(Item(name="Nuka-Cola", category="aid"))
    repo.insert(Item(name="Vault Suit", category="apparel"))

    apparel = repo.get_all("apparel")
    assert len(apparel) == 2
    assert all(i.category == "apparel" for i in apparel)


def test_update(fresh_db):
    repo = ItemRepository(fresh_db)
    item = repo.insert(Item(name="Old Pistol", category="weapons", condition=80))
    item.condition = 45.0
    item.name = "Worn Pistol"
    repo.update(item)

    fetched = repo.get_by_id(item.id)
    assert fetched.condition == 45.0
    assert fetched.name == "Worn Pistol"


def test_delete(fresh_db):
    repo = ItemRepository(fresh_db)
    item = repo.insert(Item(name="Junk", category="misc"))
    repo.delete(item.id)
    assert repo.get_by_id(item.id) is None


def test_total_weight(fresh_db):
    repo = ItemRepository(fresh_db)
    repo.insert(Item(name="A", category="misc", weight=1.0, quantity=3))
    repo.insert(Item(name="B", category="misc", weight=2.5, quantity=1))
    total = repo.get_total_weight()
    assert abs(total - 5.5) < 0.001


def test_total_value(fresh_db):
    repo = ItemRepository(fresh_db)
    repo.insert(Item(name="A", category="misc", value=100, quantity=2))
    repo.insert(Item(name="B", category="misc", value=50, quantity=1))
    total = repo.get_total_value()
    assert abs(total - 250) < 0.001


def test_equipped(fresh_db):
    repo = ItemRepository(fresh_db)
    item = repo.insert(Item(name="Armor", category="apparel"))
    assert not item.equipped

    repo.set_equipped(item.id, True)
    equipped = repo.get_equipped()
    assert len(equipped) == 1
    assert equipped[0].id == item.id

    repo.set_equipped(item.id, False)
    assert len(repo.get_equipped()) == 0


def test_search(fresh_db):
    repo = ItemRepository(fresh_db)
    repo.insert(Item(name="Stimpak", category="aid", description="Heals radiation wounds"))
    repo.insert(Item(name="RadAway", category="aid"))

    results = repo.search("rad")
    assert len(results) >= 1
    names = [i.name for i in results]
    assert "RadAway" in names or any("rad" in i.description.lower() for i in results)


def test_condition_label():
    item = Item(name="Test", category="misc", condition=90)
    assert item.condition_label == "PRISTINE"
    item.condition = 50
    assert item.condition_label == "WORN"
    item.condition = 10
    assert item.condition_label == "BROKEN"
