#!/usr/bin/env python3
"""Scrape Olympic medal counts by country for each Games edition from Olympedia."""

import csv
import time
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://www.olympedia.org"
STATS_URL = f"{BASE_URL}/statistics/medal/country"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}

# All Olympic editions: (edition_id, year, city, season)
# Excludes future games (2028+) and youth games
EDITIONS = [
    # Summer Olympics
    (1, 1896, "Athens", "Summer"),
    (2, 1900, "Paris", "Summer"),
    (3, 1904, "St. Louis", "Summer"),
    (5, 1908, "London", "Summer"),
    (6, 1912, "Stockholm", "Summer"),
    (7, 1920, "Antwerp", "Summer"),
    (8, 1924, "Paris", "Summer"),
    (9, 1928, "Amsterdam", "Summer"),
    (10, 1932, "Los Angeles", "Summer"),
    (11, 1936, "Berlin", "Summer"),
    (12, 1948, "London", "Summer"),
    (13, 1952, "Helsinki", "Summer"),
    (14, 1956, "Melbourne", "Summer"),
    (15, 1960, "Rome", "Summer"),
    (16, 1964, "Tokyo", "Summer"),
    (17, 1968, "Mexico City", "Summer"),
    (18, 1972, "Munich", "Summer"),
    (19, 1976, "Montreal", "Summer"),
    (20, 1980, "Moscow", "Summer"),
    (21, 1984, "Los Angeles", "Summer"),
    (22, 1988, "Seoul", "Summer"),
    (23, 1992, "Barcelona", "Summer"),
    (24, 1996, "Atlanta", "Summer"),
    (25, 2000, "Sydney", "Summer"),
    (26, 2004, "Athens", "Summer"),
    (53, 2008, "Beijing", "Summer"),
    (54, 2012, "London", "Summer"),
    (59, 2016, "Rio de Janeiro", "Summer"),
    (61, 2020, "Tokyo", "Summer"),
    (63, 2024, "Paris", "Summer"),
    # Winter Olympics
    (29, 1924, "Chamonix", "Winter"),
    (30, 1928, "St. Moritz", "Winter"),
    (31, 1932, "Lake Placid", "Winter"),
    (32, 1936, "Garmisch-Partenkirchen", "Winter"),
    (33, 1948, "St. Moritz", "Winter"),
    (34, 1952, "Oslo", "Winter"),
    (35, 1956, "Cortina d'Ampezzo", "Winter"),
    (36, 1960, "Squaw Valley", "Winter"),
    (37, 1964, "Innsbruck", "Winter"),
    (38, 1968, "Grenoble", "Winter"),
    (39, 1972, "Sapporo", "Winter"),
    (40, 1976, "Innsbruck", "Winter"),
    (41, 1980, "Lake Placid", "Winter"),
    (42, 1984, "Sarajevo", "Winter"),
    (43, 1988, "Calgary", "Winter"),
    (44, 1992, "Albertville", "Winter"),
    (45, 1994, "Lillehammer", "Winter"),
    (46, 1998, "Nagano", "Winter"),
    (47, 2002, "Salt Lake City", "Winter"),
    (49, 2006, "Turin", "Winter"),
    (57, 2010, "Vancouver", "Winter"),
    (58, 2014, "Sochi", "Winter"),
    (60, 2018, "PyeongChang", "Winter"),
    (62, 2022, "Beijing", "Winter"),
]


def get_csrf_token(session):
    resp = session.get(STATS_URL, headers=HEADERS)
    soup = BeautifulSoup(resp.text, "lxml")
    token = soup.find("meta", {"name": "csrf-token"})
    return token["content"] if token else None


def fetch_medals_for_edition(edition_id, year, city, season, retries=5):
    for attempt in range(retries):
        try:
            session = requests.Session()
            csrf_token = get_csrf_token(session)
            if not csrf_token:
                raise ValueError("No CSRF token")

            resp = session.post(
                STATS_URL,
                data={"edition_id": str(edition_id)},
                headers={
                    **HEADERS,
                    "X-CSRF-Token": csrf_token,
                    "X-Requested-With": "XMLHttpRequest",
                    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                    "Referer": STATS_URL,
                },
                timeout=30,
            )

            soup = BeautifulSoup(resp.text, "lxml")
            table = soup.find("table")
            if table:
                break
            if attempt < retries - 1:
                wait = 2 ** attempt + 2
                print(f"  Retry {attempt + 1}/{retries} in {wait}s...")
                time.sleep(wait)
        except Exception as e:
            if attempt < retries - 1:
                wait = 2 ** attempt + 2
                print(f"  Error: {e}. Retry {attempt + 1}/{retries} in {wait}s...")
                time.sleep(wait)
            else:
                print(f"  FAILED after {retries} attempts: {e}")
                return []
    else:
        print(f"  WARNING: No table found for edition {edition_id} ({year} {season})")
        return []

    rows = []
    for tr in table.find_all("tr")[1:]:  # skip header
        cells = tr.find_all("td")
        if len(cells) < 5:
            continue
        country = cells[0].text.strip()
        noc = cells[1].text.strip()
        gold = cells[2].text.strip().replace(",", "") or "0"
        silver = cells[3].text.strip().replace(",", "") or "0"
        bronze = cells[4].text.strip().replace(",", "") or "0"
        total = cells[5].text.strip().replace(",", "") if len(cells) > 5 else str(int(gold) + int(silver) + int(bronze))
        rows.append({
            "year": year,
            "season": season,
            "city": city,
            "edition_id": edition_id,
            "noc": noc,
            "country": country,
            "gold": int(gold),
            "silver": int(silver),
            "bronze": int(bronze),
            "total": int(total),
        })
    return rows


def main():
    output_file = "olympic_medals_by_country.csv"
    fieldnames = ["year", "season", "city", "edition_id", "noc", "country", "gold", "silver", "bronze", "total"]

    # Find which editions are already scraped
    existing_edition_ids = set()
    try:
        with open(output_file, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                existing_edition_ids.add(int(row["edition_id"]))
        print(f"Resuming: {len(existing_edition_ids)} editions already done")
    except FileNotFoundError:
        pass

    missing = [(eid, yr, city, season) for eid, yr, city, season in EDITIONS if eid not in existing_edition_ids]
    if not missing:
        print("All editions already scraped!")
        return

    all_rows = []
    for edition_id, year, city, season in missing:
        print(f"Fetching {year} {season} Olympics ({city})...")
        rows = fetch_medals_for_edition(edition_id, year, city, season)
        print(f"  Got {len(rows)} countries")
        all_rows.extend(rows)
        time.sleep(2)  # be polite

    write_header = not existing_edition_ids
    with open(output_file, "a" if existing_edition_ids else "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()
        writer.writerows(all_rows)

    print(f"\nDone! Appended {len(all_rows)} rows to {output_file}")


if __name__ == "__main__":
    main()
