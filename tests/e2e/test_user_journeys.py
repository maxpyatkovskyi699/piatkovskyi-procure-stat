from __future__ import annotations

from playwright.sync_api import Page, expect


def test_user_can_register_and_access_authenticated_dashboard(
    page: Page,
    live_server: str,
) -> None:
    email = "e2e.registration@example.com"
    password = "StrongPassword123"

    page.goto(f"{live_server}/register")

    page.locator('input[name="email"]').fill(email)
    page.locator('input[name="password"]').fill(password)
    page.locator('input[name="confirm_password"]').fill(password)

    page.locator('form[action="/register"] button[type="submit"]').click()

    expect(page).to_have_url(f"{live_server}/")
    expect(page.get_by_text(email, exact=True)).to_be_visible()
    expect(page.locator('form[action="/logout"]')).to_be_visible()
    expect(page.locator('a[href="/watchlist"]')).to_be_visible()


def test_user_can_log_in_and_log_out(
    page: Page,
    live_server: str,
) -> None:
    email = "e2e.login@example.com"
    password = "StrongPassword123"

    page.goto(f"{live_server}/register")

    page.locator('input[name="email"]').fill(email)
    page.locator('input[name="password"]').fill(password)
    page.locator('input[name="confirm_password"]').fill(password)
    page.locator('form[action="/register"] button[type="submit"]').click()

    expect(page).to_have_url(f"{live_server}/")

    page.locator('form[action="/logout"] button[type="submit"]').click()

    expect(page).to_have_url(f"{live_server}/")
    expect(page.locator('a[href="/login"]')).to_be_visible()
    expect(page.locator('form[action="/logout"]')).to_have_count(0)

    page.goto(f"{live_server}/login")

    page.locator('input[name="email"]').fill(email)
    page.locator('input[name="password"]').fill(password)
    page.locator('form[action="/login"] button[type="submit"]').click()

    expect(page).to_have_url(f"{live_server}/")
    expect(page.get_by_text(email, exact=True)).to_be_visible()
    expect(page.locator('form[action="/logout"]')).to_be_visible()

    page.locator('form[action="/logout"] button[type="submit"]').click()

    expect(page.locator('a[href="/login"]')).to_be_visible()
    expect(page.locator('form[action="/logout"]')).to_have_count(0)


def test_user_can_add_and_remove_procurement_from_watchlist(
    page: Page,
    live_server: str,
) -> None:
    email = "e2e.watchlist@example.com"
    password = "StrongPassword123"
    title = "E2E Test Procurement"

    response = page.request.post(
        f"{live_server}/procurements",
        data={
            "title": title,
            "company": "E2E Test Company",
            "amount": 12500.0,
            "category": "IT",
        },
    )

    assert response.status == 201, response.text()

    page.goto(f"{live_server}/register")

    page.locator('input[name="email"]').fill(email)
    page.locator('input[name="password"]').fill(password)
    page.locator('input[name="confirm_password"]').fill(password)
    page.locator('form[action="/register"] button[type="submit"]').click()

    expect(page).to_have_url(f"{live_server}/")

    page.goto(f"{live_server}/tenders")

    procurement_row = page.get_by_role("row").filter(has_text=title)
    expect(procurement_row).to_be_visible()

    procurement_row.locator('form[action*="/add"] button[type="submit"]').click()

    page.goto(f"{live_server}/watchlist")

    expect(page.get_by_role("heading", name="Saved procurements")).to_be_visible()
    expect(page.get_by_text(title, exact=True)).to_be_visible()

    page.locator('form[action*="/remove"] button[type="submit"]').click()

    expect(page.get_by_role("heading", name="Your watchlist is empty")).to_be_visible()
    expect(page.get_by_text(title, exact=True)).to_have_count(0)


def test_anonymous_user_cannot_access_watchlist(
    page: Page,
    live_server: str,
) -> None:
    response = page.goto(f"{live_server}/watchlist")

    assert response is not None
    assert response.status == 401
    expect(page.locator("body")).to_contain_text("Authentication required.")


def test_procurement_created_through_api_is_visible_in_web(
    page: Page,
    live_server: str,
) -> None:
    title = "API Integration Test Procurement"

    response = page.request.post(
        f"{live_server}/procurements",
        data={
            "title": title,
            "company": "Integration Test Company",
            "amount": 25000.0,
            "category": "IT",
        },
    )

    assert response.status == 201, response.text()

    procurement = response.json()
    assert procurement["title"] == title

    page.goto(f"{live_server}/tenders")

    expect(page.get_by_text(title, exact=True)).to_be_visible()
    expect(page.get_by_text("Integration Test Company", exact=True)).to_be_visible()

    page.goto(f"{live_server}/tenders/{procurement['id']}")

    expect(page.get_by_role("heading", name=title)).to_be_visible()
