"""跨月：11 月任務完成 → 12/1（台北時間）自動變成新的一期「等待開獎」。"""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import worker
from app.core.db import engine
from app.core.time import current_period
from app.models import GachaDraw
from app.services import gacha as gacha_service
from tests.conftest import auth, login, subscribe_push


def test_period_boundary_is_taipei_midnight() -> None:
    assert (
        current_period(datetime(2026, 11, 30, 15, 59, 59, tzinfo=UTC)) == "2026-11"
    )  # 台北 23:59:59
    assert (
        current_period(datetime(2026, 11, 30, 16, 0, 0, tzinfo=UTC)) == "2026-12"
    )  # 台北 12/1 00:00


def test_schedule_fires_on_dec_1_and_nov_30(monkeypatch: pytest.MonkeyPatch) -> None:
    from zoneinfo import ZoneInfo

    tpe = ZoneInfo("Asia/Taipei")
    jobs = {j.id: j for j in worker.build_scheduler().get_jobs()}
    now = datetime(2026, 11, 28, 22, 0, tzinfo=tpe)
    assert jobs["gacha_open"].trigger.get_next_fire_time(None, now) == datetime(
        2026, 12, 1, 0, 0, tzinfo=tpe
    )
    assert jobs["gacha_settle"].trigger.get_next_fire_time(None, now) == datetime(
        2026, 11, 30, 23, 59, tzinfo=tpe
    )
    # 12 月的月底是 31 號
    dec = datetime(2026, 12, 2, tzinfo=tpe)
    assert jobs["gacha_settle"].trigger.get_next_fire_time(None, dec) == datetime(
        2026, 12, 31, 23, 59, tzinfo=tpe
    )


def test_done_november_becomes_new_december_draw(
    client: TestClient, setup_done: None, monkeypatch: pytest.MonkeyPatch, pushes: list[dict]
) -> None:
    ta = login(client, 0)
    login(client, 1)
    subscribe_push(client, ta)
    monkeypatch.setattr(gacha_service, "current_period", lambda now=None: "2026-11")
    with Session(engine) as s:
        s.add(GachaDraw(period="2026-11", status="done", rarity="SR", card_content="十一月的任務"))
        s.commit()
    cur = client.get("/api/v1/gacha/current", headers=auth(ta)).json()
    assert (
        cur["draw"]["period"] == "2026-11"
        and cur["draw"]["status"] == "done"
        and cur["streak"] == 1
    )

    # 11/30 23:59 月底結算：已完成的不受影響
    monkeypatch.setattr(worker, "current_period", lambda now=None: "2026-11")
    worker.gacha_settle()
    # 12/1 00:00：開放新的一期、推播
    monkeypatch.setattr(gacha_service, "current_period", lambda now=None: "2026-12")
    worker.gacha_open()
    assert any("本月扭蛋開放了" in p["title"] for p in pushes)

    cur = client.get("/api/v1/gacha/current", headers=auth(ta)).json()
    assert cur["draw"]["period"] == "2026-12" and cur["draw"]["status"] == "waiting"
    assert cur["draw"]["ready_users"] == [] and cur["draw"]["reroll_count"] == 0
    assert cur["streak"] == 1  # 11 月完成的連續紀錄延續
    with Session(engine) as s:
        nov = s.exec(select(GachaDraw).where(GachaDraw.period == "2026-11")).one()
        assert nov.status == "done"
    hist = client.get("/api/v1/gacha/history", headers=auth(ta)).json()
    assert [h["period"] for h in hist] == ["2026-12", "2026-11"]
