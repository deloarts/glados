"""
What a made item would cost if a lot of it were made today, over HTTP: the
planned time of its work plan at today's rates, where each run was last done
or would be done, and its purchases at the last price paid.
"""

from datetime import UTC
from datetime import datetime
from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.catalogue.adapters.outbound.persistence.models.made_item_model import (
    MadeItemOrmModel,
)
from src.modules.catalogue.adapters.outbound.persistence.repositories.made_item_repository import (
    SqlAlchemyMadeItemRepository,
)
from src.modules.catalogue.domain.entities.made_item_process import MadeItemProcess
from src.modules.catalogue.domain.value_objects.step_role import StepRole
from src.modules.fulfillment.adapters.outbound.persistence.models.lot_step_model import (
    LotStepOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.models.production_machine_model import (
    ProductionMachineOrmModel,
)
from src.modules.fulfillment.adapters.outbound.persistence.repositories.production_machine_repository import (
    SqlAlchemyProductionMachineRepository,
)
from src.modules.fulfillment.domain.entities.production_machine import ProductionMachine
from src.modules.platform.domain.value_objects.permission import Permission
from tests.integration import _lifecycle_seed as seed
from tests.integration.repository_reads._graph import Graph
from tests.integration.repository_reads._graph import make
from tests.integration.test_api_learned_estimates import API
from tests.integration.test_production_order_costs import PERMISSIONS
from tests.integration.test_production_order_costs import RATES

TODAY = datetime.now(UTC)

pytestmark = pytest.mark.usefixtures("allow_lifecycle_drift")


@pytest.fixture
async def client(auth_client: Any) -> Any:
    return await auth_client(permissions=PERMISSIONS)


@pytest.fixture
async def graph(db: AsyncSession, create_user: Any) -> Graph:
    """Made item 1 with a source item, and no work plan yet."""
    user = await create_user(username="seeder", email="seeder@example.com")
    graph = Graph(db, user, user)
    assert (await graph.project()).id == 1
    assert (await graph.made_item()).id == 1
    return graph


async def _method(client: Any, name: str = "Work", **values: Any) -> int:
    body = {"name": {"enGB": name}, **values}
    created = await client.post(f"{API}/fabrication-methods/", json=body)
    assert created.status_code == 201, created.text
    return created.json()["id"]


async def _machine(graph: Graph, name: str, *method_ids: int) -> int:
    saved = await SqlAlchemyProductionMachineRepository(graph.db).save(
        make(
            ProductionMachine,
            internal_name=name,
            fabrication_method_ids=list(method_ids),
            creator_id=graph.uid,
        )
    )
    await graph.db.commit()
    return saved.id


async def _process(graph: Graph, position: int, method_id: int | None, **values: Any) -> None:
    await SqlAlchemyMadeItemRepository(graph.db).save_process(
        make(
            MadeItemProcess,
            made_item_id=1,
            position=position,
            fabrication_method_id=method_id,
            creator_id=graph.uid,
            **{
                "group_index": position,
                "estimated_setup_minutes": 30,
                "estimated_minutes_per_piece": 20.0,
                **values,
            },
        )
    )
    await graph.db.commit()


async def _rate(client: Any, kind: str, amount: int, machine_id: int | None = None) -> None:
    body = {
        "kind": kind,
        "machine_id": machine_id,
        "valid_from": (TODAY - timedelta(days=5)).date().isoformat(),
        "amount": amount,
    }
    created = await client.post(f"{RATES}/", json=body)
    assert created.status_code == 201, created.text


async def _made_position(graph: Graph, kind: str, method_id: int) -> Any:
    """A position of an earlier lot with one step of the method."""
    lot = await seed.lot(graph.db, "completed")
    position = await seed.position(graph.db, lot, kind, "completed")
    await seed.add(
        graph.db,
        LotStepOrmModel(
            created=TODAY,
            sequence=1,
            creator_id=1,
            fabrication_method_id=method_id,
            lot_id=lot.id,
            position_id=position.id,
        ),
    )
    return position


async def _buy(graph: Graph, price: int | None, *, days: int = 1, **values: Any) -> None:
    at = TODAY - timedelta(days=days)
    order = await seed.order(graph.db, "delivered", ordered_date=at)
    await seed.line(graph.db, order, "delivered", price=price, ordered_date=at, **values)
    await graph.db.commit()


async def _expected(client: Any, quantity: int = 10) -> dict[str, Any]:
    answer = await client.get(
        f"{API}/production-costs/made-items/1/expected", params={"quantity": quantity}
    )
    assert answer.status_code == 200, answer.text
    return answer.json()


async def test_setup_is_spread_over_the_pieces(client: Any, graph: Graph) -> None:
    method = await _method(client)
    mill = await _machine(graph, "MILL", method)
    await _process(graph, 1, method)
    await _rate(client, "machine", 6000, mill)
    await _rate(client, "production_labour", 5000)
    bought = await graph.bought_item()
    await graph.db.execute(
        update(MadeItemOrmModel).values(source_item_id=None, bought_item_id=bought.id)
    )
    await _buy(graph, 2000, days=9, bought_item_id=bought.id)
    await _buy(graph, 2300, days=2, bought_item_id=bought.id)

    ten = await _expected(client)
    run = ten["runs"][0]
    assert (run["machine_name"], run["gaps"], run["external"]) == ("MILL", [], False)
    assert (run["setup_minutes"], run["processing_minutes"]) == (30.0, 200.0)
    assert (run["machine"], run["labour"]) == (23000, 19167)
    assert (ten["purchase"]["basis"], ten["material"]) == ("last_price", 23000)
    assert (ten["total"], ten["per_piece"], ten["missing"]) == (65167, 6517, 0)

    one = await _expected(client, 1)
    assert one["per_piece"] == one["total"] == 5000 + 4167 + 2300


async def test_a_run_goes_where_it_was_last_done(client: Any, graph: Graph) -> None:
    method = await _method(client)
    first = await _machine(graph, "FIRST", method)
    second = await _machine(graph, "SECOND", method)
    await _process(graph, 1, method)
    assert (await _expected(client))["runs"][0]["machine_id"] == first

    position = await _made_position(graph, "internal", method)
    await seed.production_order(graph.db, position, "completed", machine_id=second)
    await graph.db.commit()
    assert (await _expected(client))["runs"][0]["machine_id"] == second

    await graph.db.execute(
        update(ProductionMachineOrmModel)
        .where(ProductionMachineOrmModel.id == second)
        .values(archived=True)
    )
    await graph.db.commit()
    assert (await _expected(client))["runs"][0]["machine_id"] == first

    bought = await _made_position(graph, "external", method)
    await _buy(graph, 700, at=bought, quantity=5.0)
    run = (await _expected(client))["runs"][0]
    assert (run["external"], run["external_work"], run["machine_id"]) == (True, 7000, None)


async def test_outsourced_work_has_no_cost_until_it_was_bought_at_a_price(
    client: Any, graph: Graph
) -> None:
    hardening = await _method(client, "Hardening", required_external=True)
    manual = await _method(client, requires_machine=False, persons_required=2)
    await _rate(client, "production_labour", 6000)
    await _process(graph, 1, manual)
    await _process(graph, 2, hardening)

    found = await _expected(client)
    assert [r["external"] for r in found["runs"]] == [False, True]
    by_hand = found["runs"][0]
    assert (by_hand["machine_name"], by_hand["machine"]) == (None, 0)
    assert by_hand["labour"] == round(230 / 60 * 6000 * 2)
    assert found["runs"][1]["external_work"] is None
    # The hardening and the raw material, which was never bought either.
    assert (found["missing"], found["purchase"]["basis"]) == (2, "no_purchase")

    position = await _made_position(graph, "external", hardening)
    await _buy(graph, 400, at=position)
    newer = await _made_position(graph, "external", hardening)
    await _buy(graph, None, at=newer)
    found = await _expected(client)
    assert (found["external_work"], found["missing"]) == (4000, 1)


async def test_the_supplier_of_the_first_run_brings_the_material(client: Any, graph: Graph) -> None:
    await _process(graph, 1, await _method(client, required_external=True))
    found = await _expected(client)
    assert (found["purchase"], found["material"]) == (None, 0)


async def test_what_is_missing_is_named(client: Any, graph: Graph) -> None:
    method = await _method(client)
    await _process(graph, 1, method, estimated_minutes_per_piece=None)
    assert (await _expected(client))["runs"][0]["gaps"] == ["machine", "labour_rate", "time"]
    await _machine(graph, "MILL", method)
    await _rate(client, "production_labour", 5000)
    found = await _expected(client)
    assert found["runs"][0]["gaps"] == ["machine_rate", "time"]
    assert (found["total"], found["runs"][0]["machine"]) == (0, None)


async def test_processes_of_one_group_are_one_run_and_an_inspection_is_its_own(
    client: Any, graph: Graph
) -> None:
    method = await _method(client)
    await _machine(graph, "MILL", method)
    check = await graph.inspection_method()
    await _process(graph, 1, method, group_index=1)
    await _process(graph, 2, method, group_index=1)
    await _process(graph, 3, None, role=StepRole.INSPECTION, inspection_method_id=check.id)
    runs = (await _expected(client))["runs"]
    assert [[s["enGB"] for s in r["steps"]] for r in runs] == [["Work", "Work"], ["Visual check"]]
    assert runs[1]["gaps"] == ["labour_rate"], "an inspection needs no machine"


async def test_who_and_what_is_refused(auth_client: Any, client: Any, graph: Graph) -> None:
    url = f"{API}/production-costs/made-items"
    assert (await client.get(f"{url}/999/expected")).status_code == 404
    assert (await client.get(f"{url}/1/expected", params={"quantity": 0})).status_code == 422
    empty = await _expected(client)
    assert empty["runs"] == []
    outsider = await auth_client(
        permissions=[Permission.WRITE_LOTS], username="outsider", email="outsider@example.com"
    )
    assert (await outsider.get(f"{url}/1/expected")).status_code == 403
