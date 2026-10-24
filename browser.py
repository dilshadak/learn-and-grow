"""Slow, visible Playwright walk of the CBSE SARAS school directory."""

import argparse
import json
import sys
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

URL = "https://saras.cbse.gov.in/saras/AffiliatedList/ListOfSchdirReport"
HEADING = "CBSE SCHOOLS DIRECTORY"
STATE_NAME = "DELHI"
OUTPUT_PATH = Path(__file__).with_name("schools.json")
SLOW_MO_MS = 800
STEP_PAUSE_MS = 1200
COLUMNS = (
    "s_no",
    "aff_no_school_code",
    "state_district",
    "status",
    "school_head",
    "address",
    "details",
)


def pause(page) -> None:
    page.wait_for_timeout(STEP_PAUSE_MS)


def real_options(page, selector: str) -> list[str]:
    options = []
    for text in page.locator(f"{selector} option").all_inner_texts():
        label = " ".join(text.split())
        if label and "select" not in label.lower():
            options.append(label)
    return options


def wrap_cell(text: str, width: int) -> list[str]:
    words = text.split() or [""]
    lines: list[str] = []
    current = ""
    for word in words:
        while len(word) > width:
            if current:
                lines.append(current)
                current = ""
            lines.append(word[:width])
            word = word[width:]
        candidate = word if not current else f"{current} {word}"
        if len(candidate) <= width:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current or not lines:
        lines.append(current)
    return lines


def render_table(headers: list[str], rows: list[list[str]], max_widths: list[int]) -> str:
    widths = [len(header) for header in headers]
    text_rows = [[str(cell) for cell in row] for row in rows]
    for row in text_rows:
        for index, cell in enumerate(row):
            widths[index] = min(max(widths[index], len(cell)), max_widths[index])

    def border() -> str:
        return "+" + "+".join("-" * (width + 2) for width in widths) + "+"

    def format_line(cells: list[str]) -> str:
        padded = [cell.ljust(widths[index]) for index, cell in enumerate(cells)]
        return "| " + " | ".join(padded) + " |"

    lines = [border(), format_line(headers), border()]
    for row in text_rows:
        wrapped = [wrap_cell(cell, widths[index]) for index, cell in enumerate(row)]
        height = max(len(parts) for parts in wrapped)
        for line_index in range(height):
            lines.append(
                format_line(
                    [parts[line_index] if line_index < len(parts) else "" for parts in wrapped]
                )
            )
    lines.append(border())
    return "\n".join(lines)


def labeled_value(text: str, label: str, following: tuple[str, ...] = ()) -> str:
    start = text.find(label)
    if start < 0:
        return text.strip()
    start += len(label)
    end = len(text)
    for marker in following:
        found = text.find(marker, start)
        if found != -1:
            end = min(end, found)
    return text[start:end].strip(" :")


def print_choice_table(title: str, options: list[str], selected: str | None = None) -> None:
    rows = [
        [str(index), option, "*" if selected and option.upper() == selected.upper() else ""]
        for index, option in enumerate(options, start=1)
    ]
    print(f"\n{title} ({len(options)})")
    print(render_table(["#", "Name", "Selected"], rows, [4, 28, 8]))


def print_school_table(district: str, schools: list[dict[str, str]]) -> None:
    rows = []
    for school in schools:
        rows.append(
            [
                school["s_no"],
                labeled_value(school["school_head"], "Name", ("Head/Principal Name",)),
                labeled_value(school["school_head"], "Head/Principal Name"),
                labeled_value(school["aff_no_school_code"], "Aff. No.", ("Sch. Code",)),
                school["status"],
                labeled_value(school["address"], "Address", ("Website",)),
            ]
        )
    print(f"\nSchools in {district} ({len(schools)})")
    print(
        render_table(
            ["#", "School", "Head", "Aff. No.", "Status", "Address"],
            rows,
            [4, 32, 24, 10, 22, 36],
        )
    )


def open_state_search(page, timeout_ms: int) -> None:
    response = page.goto(URL, wait_until="domcontentloaded", timeout=timeout_ms)
    if response is not None and response.status >= 400:
        raise RuntimeError(f"Directory returned HTTP {response.status}")
    page.get_by_role("heading", name=HEADING).wait_for(state="visible")
    page.locator("#SearchMainRadioState_wise").check()
    page.locator("#State").wait_for(state="visible")
    pause(page)


def choose_district(districts: list[str], requested: str | None, state: str) -> str:
    if requested:
        match = next((name for name in districts if name.lower() == requested.lower()), None)
        if match is None:
            raise RuntimeError(f"District {requested!r} is not in the {state} list.")
        return match
    if not districts:
        raise RuntimeError(f"{state} returned no districts.")
    return districts[0]


def read_current_page(page) -> list[dict[str, str]]:
    schools = []
    for row in page.locator("#myTable tbody tr").all():
        cells = [" ".join(cell.inner_text().split()) for cell in row.locator("td").all()]
        if len(cells) < len(COLUMNS) or "no data available" in " ".join(cells).lower():
            continue
        schools.append(dict(zip(COLUMNS, cells[: len(COLUMNS)])))
    return schools


def go_to_next_page(page) -> bool:
    nxt = page.locator("#myTable_next")
    if nxt.count() == 0:
        return False
    if "disabled" in (nxt.get_attribute("class") or ""):
        return False
    info_before = page.locator(".dataTables_info").inner_text()
    nxt.click()
    page.wait_for_function(
        """(previous) => {
            const info = document.querySelector('.dataTables_info');
            return info && info.innerText !== previous;
        }""",
        arg=info_before,
    )
    pause(page)
    return True


def collect_schools(page) -> list[dict[str, str]]:
    page.locator("#myTable tbody tr").first.wait_for(state="visible")
    page.wait_for_function(
        """() => {
            const row = document.querySelector('#myTable tbody tr');
            return row && !/no data available/i.test(row.innerText);
        }"""
    )
    schools = []
    seen = set()
    while True:
        for school in read_current_page(page):
            key = (school["aff_no_school_code"], school["school_head"])
            if key not in seen:
                seen.add(key)
                schools.append(school)
        if not go_to_next_page(page):
            break
    if not schools:
        raise RuntimeError("The directory table has no school rows for this district.")
    return schools


def collect(headless: bool, state_name: str, district: str | None, timeout_ms: int) -> dict:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=headless, slow_mo=SLOW_MO_MS)
        page = browser.new_page()
        page.set_default_timeout(timeout_ms)
        try:
            open_state_search(page, timeout_ms)
            states = real_options(page, "#State")
            state = next((name for name in states if name.upper() == state_name.upper()), None)
            if state is None:
                raise RuntimeError(f"{state_name} is not in the state list.")
            print_choice_table("States", states, state)
            page.select_option("#State", label=state)
            page.wait_for_function(
                "() => document.querySelectorAll('#District option').length > 1"
            )
            pause(page)

            districts = real_options(page, "#District")
            chosen = choose_district(districts, district, state)
            print_choice_table("Districts", districts, chosen)
            page.select_option("#District", label=chosen)
            pause(page)
            page.locator("input[type=submit][value='Search']").click()

            schools = collect_schools(page)
            return {
                "source": URL,
                "states": states,
                "state": state,
                "districts": districts,
                "district": chosen,
                "schools": schools,
            }
        except (PlaywrightTimeoutError, PlaywrightError, RuntimeError):
            page.screenshot(path="saras-error.png", full_page=True)
            raise
        finally:
            browser.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Browse the CBSE directory for one state's schools.")
    window = parser.add_mutually_exclusive_group()
    window.add_argument("--headed", action="store_true", help="Show the browser window. This is the default.")
    window.add_argument("--headless", action="store_true", help="Hide the browser window.")
    parser.add_argument("--state", default=STATE_NAME, help="State to search. Defaults to DELHI.")
    parser.add_argument("--district", help="District to search. Defaults to the first district.")
    parser.add_argument("--timeout", type=int, default=30000, help="Timeout in milliseconds.")
    args = parser.parse_args()
    try:
        payload = collect(args.headless, args.state, args.district, args.timeout)
    except PlaywrightTimeoutError as exc:
        print(f"Timed out waiting for the directory: {exc}", file=sys.stderr)
        print("Saved saras-error.png", file=sys.stderr)
        return 1
    except (PlaywrightError, RuntimeError) as exc:
        print(exc, file=sys.stderr)
        print("Saved saras-error.png", file=sys.stderr)
        return 1

    OUTPUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print_school_table(payload["district"], payload["schools"])
    print(f"\nSaved {len(payload['schools'])} schools to {OUTPUT_PATH.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
