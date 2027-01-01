"""The command field type of an optional, unique code."""

from typing import Annotated

from pydantic import AfterValidator

from src.modules.catalogue.domain.policies.optional_code import optional_code

# On the commands and not on the request schemas, so every way in gets it: the
# web and `pat` routes, the spreadsheet import and the PDM ingest.
OptionalCode = Annotated[str | None, AfterValidator(optional_code)]
