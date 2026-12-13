"""Internal synthetic CRM change feed. Event identifiers are contiguous and immutable."""
import json
import os
from urllib.parse import parse_qs
from wsgiref.simple_server import make_server


def page(after: int, limit: int, total: int) -> dict:
    events = []
    for event_id in range(after + 1, min(after + limit, total) + 1):
        customer = (event_id - 1) % 80
        events.append({"event_id": event_id, "customer_id": f"C-{customer:03}",
                       "region": ("Nord", "Süd", "Ost", "West")[customer % 4],
                       "segment": ("Industrie", "Handel")[(customer + (event_id - 1) // 80) % 2]})
    return {"events": events, "has_more": after + len(events) < total}


def application(environ, start_response):
    status = "200 OK"
    if environ["PATH_INFO"] != "/customers":
        status, body = "404 Not Found", {}
    else:
        query = parse_qs(environ["QUERY_STRING"])
        try:
            after = int(query.get("after", ["0"])[0])
            limit = int(query.get("limit", ["25"])[0])
            if after < 0 or not 1 <= limit <= 500:
                raise ValueError
            body = page(after, limit, int(os.environ.get("CRM_EVENT_COUNT", "80")))
        except ValueError:
            status, body = "400 Bad Request", {"error": "invalid page parameters"}
    data = json.dumps(body, ensure_ascii=False).encode()
    start_response(status, [("Content-Type", "application/json"), ("Content-Length", str(len(data)))])
    return [data]


if __name__ == "__main__":
    with make_server("0.0.0.0", 8080, application) as server:
        server.serve_forever()
