import pytest


@pytest.mark.parametrize("page", ["privacy", "terms"])
async def test_legal_pages_are_public_html(client, page):
    r = await client.get(f"http://test/legal/{page}")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert 'dir="rtl"' in r.text and 'id="english"' in r.text and "/*STYLE*/" not in r.text


async def test_app_config_legal_urls(app, client):
    assert (await client.get("/app-config")).json()["privacy_policy_url"] is None
    app.state.settings.app_public_url = "https://app.example.com/"
    config = (await client.get("/app-config")).json()
    assert config["privacy_policy_url"] == "https://app.example.com/legal/privacy"
    assert config["terms_url"] == "https://app.example.com/legal/terms"
    app.state.settings.terms_url = "https://other.example.com/t"
    assert (await client.get("/app-config")).json()["terms_url"] == "https://other.example.com/t"
