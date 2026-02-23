#!/usr/bin/env python3
"""
Amazon.co.uk Deals Scraper  v5  --  ScrapFly Edition
=====================================================
Architecture:
  PRIMARY   -- Amazon Deals pages (/deals?category=X)
               Every product is a verified Amazon deal with guaranteed RRP.
               High quality, fast, no fake RRP problem.
  SECONDARY -- Simple category pages (/s?i=X&rh=n:X)
               20 pages per category, supplements deals page results.
               No brand splitting -- clean and fast.

Usage:
    python amazon_scraper.py
    python amazon_scraper.py --mode deals
    python amazon_scraper.py --mode categories
    python amazon_scraper.py --source tvs laptops
    python amazon_scraper.py --min-discount 20
    python amazon_scraper.py --list-sources
    python amazon_scraper.py --debug
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime
from typing import Optional

try:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
except ImportError:
    sys.exit("ERROR: pip install requests")

try:
    from bs4 import BeautifulSoup
except ImportError:
    sys.exit("ERROR: pip install beautifulsoup4")

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ---------------------------------------------------------------------------
SCRAPFLY_URL     = "https://api.scrapfly.io/scrape"
REQ_DELAY        = 2.0
MAX_PAGES        = 20
EARLY_STOP_PAGES = 3
BASE_URL         = "https://www.amazon.co.uk"

# ---------------------------------------------------------------------------
# SOURCES
# deals_tag  = category tag used on amazon.co.uk/deals?category=TAG
# node       = category node ID for supplementary category search
# index      = Amazon search index
# ---------------------------------------------------------------------------
SOURCES: dict[str, dict] = {
    "tvs": {
        "deals_tag": "televisions",
        "node":      "560864",
        "index":     "electronics",
        "label":     "TVs",
    },
    "smartphones": {
        "deals_tag": "mobile-phones",
        "node":      "203887624031",
        "index":     "electronics",
        "label":     "Smartphones",
    },
    "tablets": {
        "deals_tag": "tablets",
        "node":      "5726578031",
        "index":     "electronics",
        "label":     "Tablets",
    },
    "laptops": {
        "deals_tag": "laptops",
        "node":      "429886031",
        "index":     "computers",
        "label":     "Laptops",
    },
    "gaming-laptops": {
        "deals_tag": "pc-gaming-laptops",
        "node":      "1716576031",
        "index":     "computers",
        "label":     "Gaming Laptops",
    },
    "monitors": {
        "deals_tag": "monitors",
        "node":      "428652031",
        "index":     "computers",
        "label":     "Monitors",
    },
    "gaming-monitors": {
        "deals_tag": "pc-gaming-monitors",
        "node":      "16218990031",
        "index":     "computers",
        "label":     "Gaming Monitors",
    },
    "desktops": {
        "deals_tag": "desktop-pcs",
        "node":      "21617906031",
        "index":     "computers",
        "label":     "Desktop Computers",
    },
    "printers": {
        "deals_tag": "printers",
        "node":      "428653031",
        "index":     "computers",
        "label":     "Printers",
    },
    "projectors": {
        "deals_tag": "projectors",
        "node":      "10392531",
        "index":     "electronics",
        "label":     "Projectors",
    },
    "digital-cameras": {
        "deals_tag": "digital-cameras",
        "node":      "560836",
        "index":     "electronics",
        "label":     "Digital Cameras",
    },
    "action-cameras": {
        "deals_tag": "camcorders",
        "node":      "3077037031",
        "index":     "electronics",
        "label":     "Action Cameras",
    },
    "home-speakers": {
        "deals_tag": "home-audio-speakers",
        "node":      "1338425031",
        "index":     "electronics",
        "label":     "Home Speakers & Audio",
    },
    "smart-home": {
        "deals_tag": "smart-home-devices",
        "node":      "11730849031",
        "index":     "electronics",
        "label":     "Smart Home",
    },
    "gaming-consoles": {
        "deals_tag": "video-game-consoles",
        "node":      "2961712031",
        "index":     "videogames",
        "label":     "Gaming Consoles",
    },
    "gaming-headsets": {
        "deals_tag": "pc-gaming-headsets",
        "node":      "2962007031",
        "index":     "videogames",
        "label":     "Gaming Headsets",
    },
    "washing-machines": {
        "deals_tag": "large-appliances-washing-machines",
        "node":      "11712521",
        "index":     "appliances",
        "label":     "Washing Machines",
    },
    "tumble-dryers": {
        "deals_tag": "large-appliances-tumble-dryers",
        "node":      "11712531",
        "index":     "appliances",
        "label":     "Tumble Dryers",
    },
    "washer-dryers": {
        "deals_tag": "large-appliances-washer-dryers",
        "node":      "11712541",
        "index":     "appliances",
        "label":     "Washer Dryers",
    },
    "fridges": {
        "deals_tag": "large-appliances-refrigerators",
        "node":      "13528548031",
        "index":     "appliances",
        "label":     "Fridges",
    },
    "fridge-freezers": {
        "deals_tag": "large-appliances-fridge-freezers",
        "node":      "10706361",
        "index":     "appliances",
        "label":     "Fridge Freezers",
    },
    "dishwashers": {
        "deals_tag": "large-appliances-dishwashers",
        "node":      "11712551",
        "index":     "appliances",
        "label":     "Dishwashers",
    },
    "vacuum-cleaners": {
        "deals_tag": "floorcare-vacuum-cleaners",
        "node":      "125698031",
        "index":     "kitchen",
        "label":     "Vacuum Cleaners",
    },
    "coffee-machines": {
        "deals_tag": "coffee-espresso-machines",
        "node":      "13528598031",
        "index":     "kitchen",
        "label":     "Coffee Machines",
    },
}

# ---------------------------------------------------------------------------
# Filters
# ---------------------------------------------------------------------------
REFURB_WORDS = {
    "refurbished", "pre-owned", "preowned", "pre-loved", "preloved",
    "renewed", "open-box", "open box", "secondhand", "second-hand",
    "reconditioned", "remanufactured", "ex-display", "ex display",
    "like new used", "very good - used", "good - used", "acceptable - used",
    "used -", "- used",
}

ACCESSORY_KEYWORDS = {
    "hdmi cable", "hdmi lead", "display cable", "displayport cable",
    "usb cable", "usb-c cable", "thunderbolt cable", "ethernet cable",
    "optical cable", "aux cable", "audio cable", "rca cable",
    "extension cable", "power cable", "charging cable", "lightning cable",
    "coaxial cable", "vga cable", "dvi cable", "speaker cable",
    "speaker wire", "xlr cable", "phono lead",
    "hdmi adapter", "usb adapter", "usb hub", "usb splitter",
    "hdmi splitter", "hdmi switch", "display adapter", "vga adapter",
    "thunderbolt adapter", "usb-c adapter", "usb-c hub",
    "docking station", "kvm switch", "signal booster",
    "wifi adapter", "usb to rj45", "ethernet adapter", "usb ethernet",
    "wall mount", "tv bracket", "tv stand", "tv mount",
    "monitor mount", "monitor arm", "monitor stand",
    "laptop stand", "laptop riser", "phone stand", "phone mount",
    "car mount", "selfie stick", "ring light", "tripod head",
    "phone case", "phone cover", "mobile case", "mobile cover",
    "laptop bag", "laptop case", "laptop sleeve", "laptop backpack",
    "tablet case", "ipad case", "ipad cover", "ipad stand",
    "camera bag", "camera case", "lens cap", "lens filter",
    "screen protector", "tempered glass", "privacy screen",
    "carry case", "storage bag", "travel case", "protective case",
    "wireless charger", "car charger", "wall charger", "fast charger",
    "charging pad", "charging dock", "charging stand", "charging station",
    "power bank", "portable charger", "laptop charger",
    "play and charge", "charge kit",
    "wireless mouse", "wired mouse", "gaming mouse", "trackball",
    "wireless keyboard", "mechanical keyboard", "gaming keyboard",
    "keyboard and mouse", "mouse and keyboard",
    "mouse mat", "mouse pad", "mousepad", "desk mat",
    "external hard drive", "external ssd", "portable hard drive",
    "portable ssd", "usb drive", "flash drive", "memory stick",
    "memory card", "sd card", "microsd card", "micro sd card",
    "headphone stand", "headphone amp", "headphone adapter",
    "ear tips", "ear cushion", "ear pad", "earbud tip",
    "replacement ear pad", "headphone case",
    "microphone stand", "mic stand", "pop filter", "shock mount",
    "boom arm", "phono preamp", "turntable cartridge", "turntable needle",
    "tv aerial", "indoor aerial", "outdoor aerial",
    "set top box", "freeview box", "freesat box",
    "tv remote", "universal remote", "media player",
    "streaming stick", "fire tv stick",
    "gaming controller", "wireless controller", "wired controller",
    "controller charger", "headset stand", "console stand",
    "console skin", "controller skin", "ps5 cover", "vr cable",
    "vr strap", "vr grip", "joy-con controller",
    "lens hood", "uv filter", "camera grip", "battery grip",
    "remote shutter", "camera cleaning", "sensor cleaning",
    "washing machine cleaner", "drum cleaner", "descaler",
    "dryer ball", "dryer pedestal", "washer pedestal",
    "lint filter", "drain hose", "inlet hose", "plumbing kit",
    "laundry bag", "coffee pod", "coffee capsule", "descaling kit",
    "filter cartridge", "water filter",
    "vacuum bag", "vacuum filter", "replacement brush",
    "ink cartridge", "toner cartridge", "inkjet cartridge",
    "printer paper", "photo paper", "label tape", "refill ink",
    "ipad keyboard", "tablet keyboard", "folio case",
    "stylus pen", "drawing pen", "sim card",
    "surge protector", "extension lead", "power strip", "multi-plug",
    "rechargeable battery", "battery pack",
    "wireless earbuds", "bluetooth earbuds", "in ear earbuds",
    "bone conduction", "sleep earbuds", "sport earbuds",
    "earbuds sport", "earphones wireless", "wireless earphones",
    "in-ear headphones", "in ear headphones",
    "de-icer spray", "ice remover", "fridge de-icer",
    "ice cube tray", "ice mould",
    "smarttag", "smart tag", "bluetooth tracker", "item tracker",
    "cable tidy", "cable management", "cable clip",
    "cleaning kit", "screen cleaner", "lens cloth", "microfibre cloth",
    "care plan", "support plan", "wall bracket", "mount bracket",
}

DIGITAL_KEYWORDS = {
    "digital code", "digital download", "game pass", "psn card",
    "ps plus", "xbox live", "xbox game pass", "nintendo eshop",
    "gift card", "prepaid card", "v-bucks", "fc points",
    "steam code", "epic games code", "top-up card",
    "membership - digital", "membership \u2013 digital",
}

def is_refurbished(title: str) -> bool:
    t = title.lower()
    return any(w in t for w in REFURB_WORDS)

def is_accessory(title: str) -> bool:
    t = title.lower()
    return any(kw in t for kw in ACCESSORY_KEYWORDS)

def is_digital(title: str) -> bool:
    t = title.lower()
    return any(kw in t for kw in DIGITAL_KEYWORDS)

def _passes_product_sanity(now_price: float, discount_pct: float) -> bool:
    if now_price < 15:
        return False
    if discount_pct > 65 and now_price < 50:
        return False
    return True

# ---------------------------------------------------------------------------
# Price helpers
# ---------------------------------------------------------------------------
def _parse_price(text: str) -> Optional[float]:
    if not text:
        return None
    cleaned = re.sub(r"[^0-9.]", "", text.replace(",", ""))
    try:
        v = float(cleaned)
        return v if v > 0 else None
    except ValueError:
        return None

# ---------------------------------------------------------------------------
# ScrapFly client
# ---------------------------------------------------------------------------
class ScrapFlyClient:

    def __init__(self, api_key: str, debug: bool = False):
        self.api_key = api_key
        self.debug   = debug
        self.session = requests.Session()
        retry = Retry(total=3, backoff_factor=2.5,
                      status_forcelist={500, 502, 503, 504},
                      allowed_methods={"GET"})
        self.session.mount("https://", HTTPAdapter(max_retries=retry))

    def get_html(self, target_url: str) -> Optional[str]:
        from urllib.parse import quote, urlencode as _ue
        if self.debug:
            print(f"\n      [ScrapFly] GET {target_url}")
        sf_params = _ue({"key": self.api_key, "asp": "true",
                         "render_js": "true", "country": "gb"})
        sf_url = f"{SCRAPFLY_URL}?{sf_params}&url={quote(target_url, safe='')}"
        try:
            r = self.session.get(sf_url, timeout=90)
            if r.status_code == 429:
                wait = int(r.headers.get("Retry-After", 30))
                print(f"    [429] Rate limited -- waiting {wait}s ...")
                time.sleep(wait)
                return self.get_html(target_url)
            if not r.ok:
                print(f"    [ScrapFly] HTTP {r.status_code}")
                return None
            result       = r.json().get("result", {})
            inner_status = result.get("status_code", 0)
            if inner_status not in (200,):
                print(f"    [ScrapFly] Inner {inner_status}")
                return None
            return result.get("content") or None
        except Exception as e:
            print(f"    [ScrapFly] Error: {e}")
            return None

# ---------------------------------------------------------------------------
# PRIMARY: Deals page
# ---------------------------------------------------------------------------
def build_deals_url(deals_tag: str, page: int = 1) -> str:
    url = (f"{BASE_URL}/deals"
           f"?deals-widget=aw_all_deals_widget"
           f"&category={deals_tag}"
           f"&sortOrder=BY_SCORE"
           f"&language=en_GB")
    if page > 1:
        url += f"&page={page}"
    return url


def parse_deals_page(html: str, label: str, scraped_at: str,
                     min_disc: float, debug: bool) -> tuple[list[dict], int]:
    soup  = BeautifulSoup(html, "html.parser")

    # Try multiple card selectors -- Amazon A/B tests layouts constantly
    cards = (soup.select("[data-testid='deal-card']") or
             soup.select("[data-component-type='s-search-result']") or
             soup.select(".DealCard") or
             [el for el in soup.select("div[data-asin]")
              if "%" in el.get_text() and "£" in el.get_text()])

    deals = []
    for card in cards:
        p = _parse_deal_card(card, label, scraped_at, min_disc, debug)
        if p:
            deals.append(p)
    return deals, len(cards)


def _parse_deal_card(card, label: str, scraped_at: str,
                     min_disc: float, debug: bool) -> Optional[dict]:
    # Title -- Amazon deals page uses CSS modules (ProductCard-module__title)
    # so standard h2/h3 selectors fail. We try multiple approaches:
    title = ""
    title_el = (
        card.select_one("[data-testid='deal-title']") or
        card.select_one("[data-testid='product-title']") or
        card.select_one("span[data-testid='title']") or
        card.select_one("[class*='title']") or
        card.select_one("[class*='Title']") or
        card.select_one("h2") or
        card.select_one("h3")
    )
    if title_el:
        title = title_el.get_text(strip=True)

    # Fallback: extract from card text -- title appears after price block
    # Card text pattern: "20% off Limited time deal Deal Price: £X RRP: £Y TITLE HERE"
    if not title:
        card_text = card.get_text(" ", strip=True)
        # Strip the known prefix patterns to isolate the title
        # Find where the title starts - it comes after the last £X.XX price block
        # Pattern: "20% off Limited time deal Deal Price: £119.00 £ 119 . 00 RRP: RRP: £149.00 £149.00 TITLE"
        idx = card_text.rfind("£")
        if idx > 0:
            # Move past the last price digits
            rest = card_text[idx:]
            price_end = re.search(r"£[\s\d,\.]+", rest)
            if price_end:
                cleaned = card_text[idx + price_end.end():].strip()
            else:
                cleaned = ""
        else:
            cleaned = ""
        if cleaned and len(cleaned) > 5:
            title = cleaned[:150]   # cap at 150 chars

    if not title:
        return None

    if is_refurbished(title) or is_digital(title) or is_accessory(title):
        return None

    # ASIN
    asin = card.get("data-asin", "") or card.get("data-deal-asin", "")
    if not asin:
        link = card.select_one("a[href*='/dp/']")
        if link:
            m = re.search(r"/dp/([A-Z0-9]{10})", link.get("href", ""))
            if m:
                asin = m.group(1)

    # Discount badge
    discount_pct = None
    for sel in ["[data-testid='deal-badge']", ".DealBadge",
                "span.a-badge-text", "[aria-label*='% off']", "[aria-label*='% Off']"]:
        el = card.select_one(sel)
        if el:
            m = re.search(r"(\d+)%",
                          el.get_text() + el.get("aria-label", ""))
            if m:
                discount_pct = float(m.group(1))
                break
    if discount_pct is None:
        m = re.search(r"-\s*(\d+)\s*%", card.get_text(" ", strip=True))
        if m:
            discount_pct = float(m.group(1))

    # Prices -- deals page puts "Deal Price: £X" and "RRP: £Y" in
    # two sequential .a-price .a-offscreen spans (confirmed from debug output)
    price_els = card.select(".a-price .a-offscreen")
    card_text = card.get_text(" ", strip=True)

    # Now price: first .a-offscreen ("Deal Price: £119.00")
    now_price = None
    if price_els:
        now_price = _parse_price(price_els[0].get_text())
    if now_price is None:
        m = re.search(r"Deal\s*Price\s*:\s*£([\d,]+\.?\d*)", card_text)
        if m:
            now_price = _parse_price(m.group(1))
    if not now_price or now_price <= 0:
        return None

    # RRP: second .a-offscreen ("RRP: £149.00")
    rrp_price = None
    if len(price_els) >= 2:
        rrp_price = _parse_price(price_els[1].get_text())
    if rrp_price is None:
        m = re.search(r"RRP\s*:\s*£([\d,]+\.?\d*)", card_text)
        if m:
            rrp_price = _parse_price(m.group(1))
    if rrp_price is None:
        strike = card.select_one(".a-text-strike")
        if strike:
            rrp_price = _parse_price(strike.get_text())
    # Reconstruct from badge as last resort
    if rrp_price is None and discount_pct and discount_pct > 0:
        rrp_price = round(now_price / (1 - discount_pct / 100), 2)

    if not rrp_price or rrp_price <= now_price:
        return None

    saving       = round(rrp_price - now_price, 2)
    discount_pct = round((saving / rrp_price) * 100, 1)

    if saving <= 0 or discount_pct < min_disc:
        return None
    if not _passes_product_sanity(now_price, discount_pct):
        return None

    # URL
    product_url = f"{BASE_URL}/dp/{asin}" if asin else ""
    link = card.select_one("a[href*='/dp/']") or card.select_one("a[href*='/deal/']")
    if link:
        href  = link.get("href", "")
        dp_m  = re.search(r"(/(?:[^/]+/)?dp/[A-Z0-9]{10})", href)
        if dp_m:
            product_url = BASE_URL + dp_m.group(1)
        elif not product_url:
            product_url = BASE_URL + href.split("?")[0]

    img_el    = card.select_one("img")
    image_url = img_el.get("src", "") if img_el else ""
    is_prime  = "prime" in card.get_text().lower() or bool(card.select_one("i.a-icon-prime"))

    if debug:
        print(f"\n      [DEAL/deals] {title[:60]}")
        print(f"             now=£{now_price:.2f}  rrp=£{rrp_price:.2f}  ({discount_pct}% off)")

    return {
        "source":       label,
        "asin":         asin,
        "title":        title,
        "url":          product_url,
        "image_url":    image_url,
        "now_price":    now_price,
        "rrp_price":    rrp_price,
        "saving":       saving,
        "discount_pct": discount_pct,
        "avg_rating":   None,
        "review_count": 0,
        "prime":        is_prime,
        "sponsored":    False,
        "deal_source":  "deals_page",
        "currency":     "GBP",
        "scraped_at":   scraped_at,
    }

# ---------------------------------------------------------------------------
# SECONDARY: Category search pages
# ---------------------------------------------------------------------------
def build_category_url(node: str, index: str, page: int = 1) -> str:
    return (f"{BASE_URL}/s?i={index}&rh=n%3A{node}"
            f"&page={page}&language=en_GB&fs=true")


def parse_category_page(html: str, label: str, scraped_at: str,
                        min_disc: float, debug: bool) -> tuple[list[dict], int, int, int]:
    soup  = BeautifulSoup(html, "html.parser")
    cards = soup.select('[data-component-type="s-search-result"]')
    deals = []
    no_rrp = filtered = 0

    for card in cards:
        asin = card.get("data-asin", "").strip()
        if not asin:
            continue
        title_el = card.select_one("h2 span")
        if not title_el:
            continue
        title = title_el.get_text(strip=True)
        if not title:
            continue
        if is_refurbished(title) or is_digital(title) or is_accessory(title):
            filtered += 1
            continue
        card_text = card.get_text(" ", strip=True).lower()
        if "currently unavailable" in card_text or "out of stock" in card_text:
            filtered += 1
            continue

        now_price = None
        el = card.select_one(".a-price .a-offscreen")
        if el:
            now_price = _parse_price(el.get_text())
        if not now_price or now_price <= 0:
            continue

        rrp_price = None
        full_text = card.get_text(" ", strip=True)
        m = re.search(r"RRP\s*:?\s*£([\d,]+\.?\d*)", full_text)
        if m:
            rrp_price = _parse_price(m.group(1))
        if rrp_price is None:
            strike = card.select_one(".a-text-strike")
            if strike:
                rrp_price = _parse_price(strike.get_text())
        if rrp_price is None:
            offscreen = card.select(".a-price .a-offscreen")
            if len(offscreen) >= 2:
                rrp_price = _parse_price(offscreen[1].get_text())

        if not rrp_price or rrp_price <= now_price:
            no_rrp += 1
            continue

        saving       = round(rrp_price - now_price, 2)
        discount_pct = round((saving / rrp_price) * 100, 1)

        if saving <= 0 or discount_pct < min_disc:
            filtered += 1
            continue
        if not _passes_product_sanity(now_price, discount_pct):
            filtered += 1
            continue

        link = (card.select_one("[data-cy='title-recipe'] a") or
                card.select_one("h2 a") or
                card.select_one("a.a-link-normal[href*='/dp/']"))
        product_url = f"{BASE_URL}/dp/{asin}"
        if link:
            href = link.get("href", "")
            dp_m = re.search(r"(/(?:[^/]+/)?dp/[A-Z0-9]{10})", href)
            if dp_m:
                product_url = BASE_URL + dp_m.group(1)

        img_el    = card.select_one("img.s-image")
        image_url = img_el.get("src", "") if img_el else ""
        is_prime  = bool(card.select_one(".s-prime") or card.select_one("i.a-icon-prime"))

        if debug:
            print(f"\n      [DEAL/cat] {title[:60]}")
            print(f"             now=£{now_price:.2f}  rrp=£{rrp_price:.2f}  ({discount_pct}% off)")

        deals.append({
            "source":       label,
            "asin":         asin,
            "title":        title,
            "url":          product_url,
            "image_url":    image_url,
            "now_price":    now_price,
            "rrp_price":    rrp_price,
            "saving":       saving,
            "discount_pct": discount_pct,
            "avg_rating":   _extract_rating(card),
            "review_count": _extract_review_count(card),
            "prime":        is_prime,
            "sponsored":    bool(card.select_one(".s-sponsored-label-info-icon")),
            "deal_source":  "category_page",
            "currency":     "GBP",
            "scraped_at":   scraped_at,
        })

    return deals, len(cards), no_rrp, filtered


def _extract_rating(card) -> Optional[float]:
    el = card.select_one("a[aria-label*='out of 5 stars']")
    if el:
        m = re.search(r"([\d.]+)\s+out of 5", el.get("aria-label", ""))
        if m:
            try:
                return float(m.group(1))
            except ValueError:
                pass
    return None


def _extract_review_count(card) -> int:
    el = card.select_one("a[aria-label*='rating']")
    if el:
        m = re.search(r"([\d,]+)\s+rating", el.get("aria-label", ""))
        if m:
            try:
                return int(m.group(1).replace(",", ""))
            except ValueError:
                pass
    return 0


def get_total_pages(html: str, max_pages: int) -> int:
    soup = BeautifulSoup(html, "html.parser")
    nums = []
    for a in soup.select("a.s-pagination-item"):
        m = re.search(r"\d+", a.get("aria-label", ""))
        if m:
            nums.append(int(m.group()))
        t = a.get_text(strip=True)
        if t.isdigit():
            nums.append(int(t))
    for s in soup.select("span.s-pagination-item"):
        t = s.get_text(strip=True)
        if t.isdigit():
            nums.append(int(t))
    if nums:
        return min(max(nums), max_pages)
    if soup.select_one("a.s-pagination-next"):
        return max_pages
    return 1


def has_next_page(html: str) -> bool:
    soup = BeautifulSoup(html, "html.parser")
    btn  = soup.select_one("a.s-pagination-next")
    return bool(btn) and "s-pagination-disabled" not in btn.get("class", [])


def is_captcha_page(html: str) -> bool:
    return any(s in html.lower() for s in [
        "type the characters you see",
        "enter the characters you see below",
        "sorry, we just need to make sure you",
        "robot check",
    ])


def has_no_results(html: str) -> bool:
    soup = BeautifulSoup(html, "html.parser")
    if soup.select_one("[data-component-type='s-no-results']"):
        return True
    if not soup.select('[data-component-type="s-search-result"]'):
        text = soup.get_text().lower()
        if "no results for" in text or "did not match any products" in text:
            return True
    return False

# ---------------------------------------------------------------------------
# Main Scraper
# ---------------------------------------------------------------------------
class AmazonScraper:

    def __init__(self, scrapfly_key: str, min_price: float = 0.0,
                 min_saving: float = 0.0, min_discount_pct: float = 20.0,
                 max_pages: int = MAX_PAGES, mode: str = "both",
                 skip_sponsored: bool = False, debug: bool = False):
        self.min_price        = min_price
        self.min_saving       = min_saving
        self.min_discount_pct = min_discount_pct
        self.max_pages        = max_pages
        self.mode             = mode
        self.skip_sponsored   = skip_sponsored
        self.debug            = debug
        self._seen: set[str]  = set()
        self.client           = ScrapFlyClient(api_key=scrapfly_key, debug=debug)

    def _passes_filters(self, p: dict) -> bool:
        if p["now_price"] < self.min_price:
            return False
        if self.min_saving > 0 and p["saving"] < self.min_saving:
            return False
        if self.skip_sponsored and p.get("sponsored"):
            return False
        return True

    def _dedup(self, p: dict) -> bool:
        key = p.get("asin") or p.get("url") or p.get("title", "")
        if key in self._seen:
            return False
        self._seen.add(key)
        return True

    # -- Deals page -----------------------------------------------------------
    def scrape_deals_page(self, source: dict) -> list[dict]:
        deals_tag  = source.get("deals_tag", "")
        label      = source["label"]
        scraped_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if not deals_tag:
            return []

        print(f"\n  [deals page] {label}")
        results = []
        kept = consecutive_empty = 0

        # Deals pages repeat after page 1 -- only scrape page 1
        deals_max_pages = 1
        for page_num in range(1, deals_max_pages + 1):
            url  = build_deals_url(deals_tag, page_num)
            html = self.client.get_html(url)
            if html is None or is_captcha_page(html):
                break

            deals, n_cards = parse_deals_page(
                html, label, scraped_at, self.min_discount_pct, self.debug)

            if n_cards == 0:
                break

            page_kept = 0
            for p in deals:
                if self._dedup(p) and self._passes_filters(p):
                    results.append(p)
                    kept      += 1
                    page_kept += 1

            print(f"    Page {page_num} -- {n_cards} cards | {page_kept} kept")

            # Debug: if 0 kept on first page, dump raw card info to diagnose
            if page_num == 1 and page_kept == 0 and self.debug:
                soup = BeautifulSoup(html, "html.parser")
                cards = (soup.select("[data-testid='deal-card']") or
                         soup.select("[data-component-type='s-search-result']") or
                         soup.select(".DealCard") or
                         [el for el in soup.select("div[data-asin]")
                          if "%" in el.get_text() and "£" in el.get_text()])
                print(f"\n      [DEALS PAGE DEBUG] Dumping first 3 cards:")
                for i, card in enumerate(cards[:3]):
                    print(f"\n      --- Card {i+1} ---")
                    print(f"      data-asin    : {card.get('data-asin','')}")
                    print(f"      data-testid  : {card.get('data-testid','')}")
                    print(f"      classes      : {card.get('class','')}")
                    price_els = card.select(".a-price .a-offscreen")
                    print(f"      .a-price els : {[e.get_text(strip=True) for e in price_els]}")
                    strike = card.select_one(".a-text-strike")
                    print(f"      strikethrough: {strike.get_text(strip=True) if strike else 'None'}")
                    pound_spans = [s.get_text(strip=True) for s in card.select("span") if "£" in s.get_text()][:5]
                    print(f"      £-spans      : {pound_spans}")
                    pct_spans = [s.get_text(strip=True) for s in card.select("span") if "%" in s.get_text()][:5]
                    print(f"      %-spans      : {pct_spans}")
                    title_el = (card.select_one("[data-testid='deal-title']") or
                                card.select_one("span[data-testid='title']") or
                                card.select_one("h2") or card.select_one("h3"))
                    print(f"      title        : {title_el.get_text(strip=True)[:60] if title_el else 'NONE'}")
                    print(f"      card text    : {card.get_text(' ', strip=True)[:150]}")

            if page_kept == 0:
                consecutive_empty += 1
                if consecutive_empty >= EARLY_STOP_PAGES:
                    print(f"    [stop] {EARLY_STOP_PAGES} empty pages.")
                    break
            else:
                consecutive_empty = 0

            # Deals page uses infinite scroll -- no s-pagination-next button.
            # We keep going via ?page= until n_cards == 0 (caught above) or
            # we hit max_pages. Do NOT call has_next_page() here.
            time.sleep(REQ_DELAY)

        print(f"    SUBTOTAL: {kept} deals")
        return results

    # -- Category pages -------------------------------------------------------
    def scrape_category_pages(self, source: dict) -> list[dict]:
        node       = source["node"]
        index      = source["index"]
        label      = source["label"]
        scraped_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        print(f"\n  [category page] {label}")
        results = []
        kept = no_rrp_t = filt_t = consecutive_empty = 0
        total_pages = self.max_pages

        for page_num in range(1, self.max_pages + 1):
            url  = build_category_url(node, index, page_num)
            html = self.client.get_html(url)
            if html is None or is_captcha_page(html):
                break
            if has_no_results(html):
                break
            if page_num == 1:
                total_pages = get_total_pages(html, self.max_pages)

            deals, n_cards, no_rrp, filtered = parse_category_page(
                html, label, scraped_at, self.min_discount_pct, self.debug)
            no_rrp_t += no_rrp
            filt_t   += filtered

            page_kept = 0
            for p in deals:
                if self._dedup(p) and self._passes_filters(p):
                    results.append(p)
                    kept      += 1
                    page_kept += 1

            print(f"    Page {page_num}/{total_pages} -- {n_cards} cards | "
                  f"{page_kept} new | {no_rrp} no-RRP | {filtered} filtered")

            if page_kept == 0:
                consecutive_empty += 1
                if consecutive_empty >= EARLY_STOP_PAGES:
                    print(f"    [stop] {EARLY_STOP_PAGES} empty pages.")
                    break
            else:
                consecutive_empty = 0

            if not has_next_page(html) or page_num >= total_pages:
                break
            time.sleep(REQ_DELAY)

        print(f"    SUBTOTAL: {kept} deals | no-RRP={no_rrp_t} | filtered={filt_t}")
        return results

    # -- Run ------------------------------------------------------------------
    def run(self, selected: Optional[list[str]] = None) -> list[dict]:
        self._seen = set()
        sources = {}
        if selected:
            for k in selected:
                if k in SOURCES:
                    sources[k] = SOURCES[k]
                else:
                    print(f"WARNING: unknown source '{k}'")
        else:
            sources = dict(SOURCES)

        all_products: list[dict] = []
        for key, src in sources.items():
            label = src["label"]
            print(f"\n{'='*60}\n  {label}\n{'='*60}")
            cat_results = []
            if self.mode in ("deals", "both"):
                cat_results.extend(self.scrape_deals_page(src))
                time.sleep(REQ_DELAY)
            if self.mode in ("categories", "both"):
                cat_results.extend(self.scrape_category_pages(src))
                time.sleep(REQ_DELAY)
            print(f"  TOTAL [{label}]: {len(cat_results)} deals")
            all_products.extend(cat_results)
        return all_products

# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------
def save_csv(products: list[dict], path: str) -> None:
    if not products:
        print("  No products to save.")
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(products[0].keys()))
        writer.writeheader()
        writer.writerows(products)
    print(f"  CSV  -> {path}  ({len(products)} products)")


def save_json(products: list[dict], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(products, f, indent=2, ensure_ascii=False)
    print(f"  JSON -> {path}  ({len(products)} products)")


def print_summary(products: list[dict]) -> None:
    if not products:
        print("\nNo deals found.")
        return
    bar         = "=" * 78
    total_saved = sum(p["saving"] for p in products)
    avg_disc    = sum(p["discount_pct"] for p in products) / len(products)
    deals_src   = sum(1 for p in products if p.get("deal_source") == "deals_page")
    cat_src     = sum(1 for p in products if p.get("deal_source") == "category_page")
    prime       = sum(1 for p in products if p.get("prime"))

    print(f"\n{bar}")
    print(f"  AMAZON.CO.UK -- DEALS SUMMARY")
    print(bar)
    print(f"  Total confirmed deals       : {len(products)}")
    print(f"    from Deals pages          : {deals_src}")
    print(f"    from Category pages       : {cat_src}")
    print(f"  Prime-eligible              : {prime}")
    print(f"  Average discount            : {avg_disc:.1f}%")
    print(f"  Combined saving vs RRP      : £{total_saved:,.2f}")

    by_source = Counter(p["source"] for p in products)
    print("\n  By category:")
    for src, cnt in sorted(by_source.items(), key=lambda x: -x[1]):
        print(f"    {src:<42}  {cnt:>4}")

    pcts = [p["discount_pct"] for p in products]
    print("\n  Discount breakdown:")
    for lo, hi in [(20,30),(30,40),(40,50),(50,65),(65,100)]:
        cnt = sum(1 for p in pcts if lo <= p < hi)
        if cnt:
            print(f"    {lo}-{hi}%: {cnt}")

    top = sorted(products, key=lambda x: (x["discount_pct"], x["saving"]), reverse=True)[:20]
    if top:
        print(f"\n  TOP {len(top)} DEALS\n")
        print(f"  {'%OFF':>5}  {'RRP':>8}  {'NOW':>8}  {'SAVE':>7}  {'SRC':<8}  TITLE")
        print(f"  {'-'*5}  {'-'*8}  {'-'*8}  {'-'*7}  {'-'*8}  {'-'*38}")
        for p in top:
            src_flag = "Deals" if p.get("deal_source") == "deals_page" else "Cat"
            print(f"  {str(p['discount_pct'])+'%':>5}  "
                  f"£{p['rrp_price']:>6.2f}  "
                  f"£{p['now_price']:>6.2f}  "
                  f"£{p['saving']:>5.2f}  "
                  f"{src_flag:<8}  "
                  f"{p['title'][:38]}")
    print(bar)

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser(description="Amazon.co.uk Deals Scraper v5 (ScrapFly)")
    ap.add_argument("--scrapfly-key", "-k", default=os.environ.get("SCRAPFLY_KEY", ""))
    ap.add_argument("--source",       "-s", nargs="+", metavar="KEY")
    ap.add_argument("--mode",         "-m",
                    choices=["deals", "categories", "both"], default="both",
                    help="deals=deals pages only | categories=search pages only | both (default)")
    ap.add_argument("--min-price",          type=float, default=0.0)
    ap.add_argument("--min-saving",         type=float, default=0.0)
    ap.add_argument("--min-discount",       type=float, default=20.0)
    ap.add_argument("--max-pages",          type=int,   default=MAX_PAGES)
    ap.add_argument("--skip-sponsored",     action="store_true")
    ap.add_argument("--output",       "-o", default=None)
    ap.add_argument("--format",       "-f", choices=["csv","json","both"], default="both")
    ap.add_argument("--list-sources",       action="store_true")
    ap.add_argument("--debug",              action="store_true")
    args = ap.parse_args()

    if args.list_sources:
        print(f"\n  {'KEY':<22}  {'DEALS TAG':<35}  {'NODE':<14}  LABEL")
        print(f"  {'-'*22}  {'-'*35}  {'-'*14}  {'-'*25}")
        for k, s in SOURCES.items():
            print(f"  {k:<22}  {s.get('deals_tag',''):<35}  {s['node']:<14}  {s['label']}")
        print()
        return

    if not args.scrapfly_key:
        sys.exit("ERROR: ScrapFly API key required.\n"
                 "  Set SCRAPFLY_KEY env var or pass --scrapfly-key")

    bar = "=" * 78
    print(f"\n{bar}")
    print(f"  Amazon.co.uk Deals Scraper  v5 (ScrapFly)")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(bar)
    print(f"  Sources        : {', '.join(args.source) if args.source else 'ALL (' + str(len(SOURCES)) + ' categories)'}")
    print(f"  Mode           : {args.mode}")
    print(f"  Min price      : £{args.min_price:.2f}")
    print(f"  Min saving     : £{args.min_saving:.2f}")
    print(f"  Min discount   : {args.min_discount:.1f}%")
    print(f"  Max pages      : {args.max_pages}")
    print(f"  Filters        : refurbished [on]  accessories [on]  digital [on]")
    print(f"  ScrapFly key   : {args.scrapfly_key[:16]}...")
    print(bar)

    scraper = AmazonScraper(
        scrapfly_key     = args.scrapfly_key,
        min_price        = args.min_price,
        min_saving       = args.min_saving,
        min_discount_pct = args.min_discount,
        max_pages        = args.max_pages,
        mode             = args.mode,
        skip_sponsored   = args.skip_sponsored,
        debug            = args.debug,
    )

    products = scraper.run(args.source)
    products.sort(key=lambda x: (x["discount_pct"], x["saving"]), reverse=True)
    print_summary(products)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    print()
    if args.output:
        if args.output.endswith(".json"):
            save_json(products, args.output)
        else:
            save_csv(products, args.output)
    else:
        fmt = args.format
        if fmt in ("csv",  "both"): save_csv(products,  f"amazon_deals_{ts}.csv")
        if fmt in ("json", "both"): save_json(products, f"amazon_deals_{ts}.json")

    print(f"\n  Done. {len(products)} confirmed deal(s) saved.\n")


if __name__ == "__main__":
    main()