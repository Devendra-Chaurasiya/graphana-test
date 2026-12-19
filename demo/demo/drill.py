"""Run only against the local mock. Restore normal behavior even on failure."""
import asyncio
import httpx


async def main():
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000", timeout=30) as client:
        health = (await client.get("/health")).json()
        if health["llm_mode"] != "mock" or health["chaos_profile"]:
            raise RuntimeError("Start with the mock in normal mode")
        try:
            for profile, route, count in [
                (None, "ask", 15), ("v2_regression", "rag", 30),
                ("poor_retrieval", "rag", 40), ("mcp_retry_loop", "agent", 12),
                ("rate_limit", "ask", 20), ("slow_rag", "rag", 20),
                ("silent_bad", "ask", 8)]:
                (await client.post("/admin/chaos", json={"profile": profile})).raise_for_status()
                for start in range(0, count, 5):
                    responses = await asyncio.gather(*[
                        client.post("/" + route, json={"question": "refund policy",
                            "email": "canary@example.invalid", "pan": "ABCDE1234F",
                            "phone": "+91-9876543210"}) for _ in range(min(5, count-start))])
                    assert all(r.status_code == (429 if profile == "rate_limit" else 200)
                               for r in responses), responses
                print(profile, route, count, flush=True)
        finally:
            (await client.post("/admin/chaos", json={"profile": None})).raise_for_status()


if __name__ == "__main__":
    asyncio.run(main())
