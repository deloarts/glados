"""
The file storage providers Glados can use. The storage settings row names the
active one; where it lives comes from the env (STORAGE__*). A StrEnum, so the
value reads the same in logs, audit summaries and the API.
"""

from enum import StrEnum
from enum import unique


@unique
class StorageProvider(StrEnum):
    LOCAL = "local"
    S3 = "s3"
