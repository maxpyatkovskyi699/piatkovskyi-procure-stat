from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from playwright.sync_api import Page, ViewportSize, expect

VIEWPORTS: list[ViewportSize] = [
    {"width": 320, "height": 568},
    {"width": 375, "height": 812},
    {"width": 425, "height": 926},
    {"width": 768, "height": 1024},
    {"width": 1366, "height": 768},
    {"width": 1920, "height": 1080},
]


@pytest.mark.parametrize(
    "viewport",
    VIEWPORTS,
    ids=[
        "small-mobile",
        "mobile",
        "large-mobile",
        "tablet",
        "desktop",
        "large-desktop",
    ],
)
def test_all_pages_are_responsive(
    page: Page,
    live_server: str,
    e2e_database_path: Path,
    viewport: ViewportSize,
) -> None:
    """Checks page responsiveness and browser errors across viewport sizes."""
    page.set_viewport_size(viewport)

    browser_errors: list[str] = []
    failed_requests: list[str] = []

    page.on(
        "pageerror",
        lambda error: browser_errors.append(str(error)),
    )
    page.on(
        "console",
        lambda message: browser_errors.append(message.text) if message.type == "error" else None,
    )
    page.on(
        "requestfailed",
        lambda request: (
            failed_requests.append(f"{request.method} {request.url}: {request.failure}")
            if request.url.startswith(live_server)
            else None
        ),
    )

    email = f"responsive.{viewport['width']}.{viewport['height']}@example.com"
    password = "StrongPassword123"

    # Create a unique procurement record for this viewport.
    title = f"Responsive Test Procurement {viewport['width']}"
    company = f"Responsive Test Company {viewport['width']}"

    api_response = page.request.post(
        f"{live_server}/procurements",
        data={
            "title": title,
            "company": company,
            "amount": 12500.0,
            "category": "IT",
        },
    )

    assert api_response.status == 201, api_response.text()
    procurement_id = api_response.json()["id"]

    # Register a test administrator.
    page.goto(f"{live_server}/register")

    page.locator('input[name="email"]').fill(email)
    page.locator('input[name="password"]').fill(password)
    page.locator('input[name="confirm_password"]').fill(password)
    page.locator('form[action="/register"] button[type="submit"]').click()

    expect(page).to_have_url(f"{live_server}/")

    # Promote the test account in the isolated E2E database.
    with sqlite3.connect(e2e_database_path) as connection:
        cursor = connection.execute(
            "UPDATE users SET role = 'admin' WHERE email = ?",
            (email,),
        )
        assert cursor.rowcount == 1, "Could not promote the E2E user to admin."

    # Check all authenticated and administrator pages.
    protected_pages = [
        "/",
        "/tenders",
        f"/tenders/{procurement_id}",
        "/analytics",
        "/profile",
        "/watchlist",
        "/admin",
        "/admin/users",
        "/admin/sync",
    ]

    for path in protected_pages:
        page_response = page.goto(f"{live_server}{path}")

        assert page_response is not None, f"No response for {path}"
        assert page_response.status == 200, f"{path} returned HTTP {page_response.status}"

        expect(page.locator("body")).to_be_visible()

        dimensions = page.evaluate(
            """() => ({
                viewport: window.innerWidth,
                document: document.documentElement.scrollWidth,
                body: document.body.scrollWidth
            })"""
        )

        assert dimensions["document"] <= dimensions["viewport"], (
            f"Horizontal overflow on {path}: {dimensions}"
        )
        assert dimensions["body"] <= dimensions["viewport"], (
            f"Body overflow on {path}: {dimensions}"
        )

    # Check login and registration pages as a guest.
    page.context.clear_cookies()

    for path in ["/login", "/register"]:
        page_response = page.goto(f"{live_server}{path}")

        assert page_response is not None, f"No response for {path}"
        assert page_response.status == 200, f"{path} returned HTTP {page_response.status}"

        expect(page.locator("body")).to_be_visible()

        dimensions = page.evaluate(
            """() => ({
                viewport: window.innerWidth,
                document: document.documentElement.scrollWidth,
                body: document.body.scrollWidth
            })"""
        )

        assert dimensions["document"] <= dimensions["viewport"], (
            f"Horizontal overflow on {path}: {dimensions}"
        )
        assert dimensions["body"] <= dimensions["viewport"], (
            f"Body overflow on {path}: {dimensions}"
        )

    # Verify that no local requests or browser scripts failed.
    assert not failed_requests, "Failed local requests:\n" + "\n".join(failed_requests)

    assert not browser_errors, "Browser errors:\n" + "\n".join(browser_errors)
