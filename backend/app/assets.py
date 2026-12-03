from __future__ import annotations

from mimetypes import guess_type
from stat import S_ISREG

from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import Headers
from starlette.types import Scope


def _accepts_gzip(accept_encoding: str) -> bool:
    quality: dict[str, float] = {}
    for entry in accept_encoding.lower().split(","):
        coding, separator, parameter = entry.strip().partition(";")
        coding = coding.strip()
        if coding not in {"gzip", "identity", "*"}:
            continue
        if not separator:
            quality[coding] = 1
            continue
        name, _, value = parameter.partition("=")
        try:
            weight = float(value) if name.strip() == "q" else 0
        except ValueError:
            weight = 0
        quality[coding] = weight if 0 <= weight <= 1 else 0
    gzip_quality = quality.get("gzip", quality.get("*", 0))
    return gzip_quality > 0 and gzip_quality >= quality.get("identity", 0)


class PrecompressedAssets(StaticFiles):
    async def get_response(self, path: str, scope: Scope):
        headers = Headers(scope=scope)
        if (
            scope["method"] in {"GET", "HEAD"}
            and "range" not in headers
            and _accepts_gzip(",".join(headers.getlist("accept-encoding")))
        ):
            compressed, compressed_stat = await run_in_threadpool(self.lookup_path, f"{path}.gz")
            if compressed_stat and S_ISREG(compressed_stat.st_mode):
                _, original_stat = await run_in_threadpool(self.lookup_path, path)
                if original_stat and S_ISREG(original_stat.st_mode):
                    response = self.file_response(compressed, compressed_stat, scope)
                    if isinstance(response, FileResponse):
                        response.headers["content-type"] = guess_type(path)[0] or "application/octet-stream"
                        response.headers["content-encoding"] = "gzip"
                    response.headers.add_vary_header("Accept-Encoding")
                    return response

        response = await super().get_response(path, scope)
        response.headers.add_vary_header("Accept-Encoding")
        return response
