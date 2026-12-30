"""Checks the groups a supplier refers to before it is saved. The repository
links only the rows it finds, so an unknown id would be dropped in silence."""

from collections.abc import Sequence

from src.modules.catalogue.domain.errors import ArticleGroupNotFoundError
from src.modules.catalogue.domain.errors import FabricationMethodNotFoundError
from src.modules.catalogue.ports.outbound.repositories.article_group_repository import (
    IArticleGroupRepository,
)
from src.modules.catalogue.ports.outbound.repositories.fabrication_method_repository import (
    IFabricationMethodRepository,
)


class SupplierReferences:
    def __init__(
        self,
        fabrication_method_repo: IFabricationMethodRepository,
        article_group_repo: IArticleGroupRepository,
    ) -> None:
        self._methods = fabrication_method_repo
        self._groups = article_group_repo

    async def assert_exist(
        self, capability_ids: Sequence[int], article_group_ids: Sequence[int]
    ) -> None:
        missing = [
            id_ for id_ in sorted(set(capability_ids)) if await self._methods.get_by_id(id_) is None
        ]
        if missing:
            raise FabricationMethodNotFoundError(f"Fabrication method(s) {missing} not found.")
        found = {group.id for group in await self._groups.get_by_ids(list(article_group_ids))}
        missing = sorted(set(article_group_ids) - found)
        if missing:
            raise ArticleGroupNotFoundError(f"Article group(s) {missing} not found.")
