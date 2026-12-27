"""Read the public xBloom share response. Share IDs are opaque."""
import json
import math
import re
from urllib.parse import parse_qs, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

SHARE_HOST = "share-h5.xbloom.com"
ENDPOINT = "https://client-api.xbloom.com/RecipeDetail.html"
MAX_RESPONSE = 256 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def share_id(url):
    parsed = urlsplit(url.strip())
    if parsed.scheme != "https" or parsed.netloc.lower() != SHARE_HOST or parsed.path not in ("", "/"):
        raise ValueError("invalid_share")
    ids = parse_qs(parsed.query, max_num_fields=12).get("id", [])
    if len(ids) != 1 or not re.fullmatch(r"[A-Za-z0-9+/_-]{1,510}={0,2}", ids[0]):
        raise ValueError("invalid_share")
    return ids[0]


def measure(value):
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def preview(response):
    if response.get("result") != "success" or not isinstance(response.get("recipeVo"), dict):
        raise ValueError("share_unavailable")
    recipe = response["recipeVo"]
    pours = recipe.get("pourList")
    if not pours and isinstance(recipe.get("pourDataJSONStr"), str):
        pours = json.loads(recipe["pourDataJSONStr"])
    pours = pours if isinstance(pours, list) else []
    fields = ("volume", "temperature", "flowRate", "pausing", "pattern",
              "isEnableVibrationBefore", "isEnableVibrationAfter")
    return {
        "name": str(recipe.get("theName") or "")[:160],
        "dose": measure(recipe.get("dose")),
        "ratio": measure(recipe.get("grandWater")),
        "grind": measure(recipe.get("grinderSize")),
        "rpm": measure(recipe.get("rpm")),
        "pourCount": measure(recipe.get("pourCount")),
        "pours": [{key: measure(p.get(key)) for key in fields} for p in pours[:32] if isinstance(p, dict)],
    }


def fetch(url):
    identifier = share_id(url)
    body = json.dumps({"tableIdOfRSA": identifier, "interfaceVersion": 19700101, "skey": "testskey"})
    request = Request(ENDPOINT, data=body.encode(), headers={
        "Content-Type": "application/json", "Accept": "application/json",
        "Referer": "https://" + SHARE_HOST + "/",
    })
    with build_opener(NoRedirect()).open(request, timeout=8) as response:
        raw = response.read(MAX_RESPONSE + 1)
    if len(raw) > MAX_RESPONSE:
        raise ValueError("share_unavailable")
    return preview(json.loads(raw))
