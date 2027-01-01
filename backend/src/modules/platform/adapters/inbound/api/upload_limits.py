"""
The body limit of an upload route. Every other route has the small limit of
the routers (const.MAX_JSON_BODY_BYTES, set in bootstrap/main.py), and an upload
route raises it with `max_body_size` in its decorator. FastAPI enforces both
while the body arrives, from the declared length and then from the bytes that
really come, so an oversized body is never held in memory. The size of the
file itself is judged by the use case.
"""

# Room for the multipart envelope (boundaries, part headers, other form
# fields) on top of the file itself, so a file exactly at its limit passes.
_MULTIPART_OVERHEAD_BYTES = 1024 * 1024


def upload_body_limit(file_bytes: int) -> int:
    """The body limit of a route that takes one file of at most `file_bytes`.
    A route whose files go up to the largest category uses
    const.MAX_UPLOAD_BYTES."""
    return file_bytes + _MULTIPART_OVERHEAD_BYTES
