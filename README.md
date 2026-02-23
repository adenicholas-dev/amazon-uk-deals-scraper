# 🛒 Amazon.co.uk Deals Scraper

A production-grade Python web scraper that extracts discounted electronics and home appliance deals from Amazon.co.uk across 21 product categories. Built with ScrapFly for anti-bot bypass, BeautifulSoup for HTML parsing, and outputs clean structured data in CSV and JSON formats.

---

## 🚀 Features

- **21 verified product categories** — electronics, computers, appliances, kitchen
- **Anti-bot bypass** via ScrapFly ASP (handles CAPTCHAs, fingerprinting, IP blocks)
- **UK proxy routing** — forces GBP pricing and UK product catalogue
- **Smart deal detection** — identifies genuine RRP discounts (not third-party seller prices)
- **Configurable discount threshold** — default 30% off RRP, fully adjustable
- **Robust pagination** — reads actual page count from Amazon's pagination bar
- **Comprehensive filtering:**
  - Refurbished / renewed / pre-owned products
  - Accessories (cables, cases, chargers, ink cartridges, etc.)
  - Digital codes and software
  - Out-of-stock items
- **Duplicate prevention** — global ASIN tracking across all categories
- **Early stop logic** — skips sources with no deals after N consecutive empty pages
- **Dual output** — CSV and JSON with timestamped filenames
- **Clean product URLs** — extracts stable `/dp/ASIN` paths, no tracking params

---

## 📦 Output Fields

| Field | Description |
|---|---|
| `asin` | Amazon Standard Identification Number |
| `title` | Full product title |
| `url` | Clean product page URL |
| `image_url` | Product image URL |
| `now_price` | Current selling price (GBP) |
| `rrp_price` | Original RRP price (GBP) |
| `saving` | Amount saved (GBP) |
| `discount_pct` | Discount percentage vs RRP |
| `avg_rating` | Average customer rating |
| `review_count` | Number of reviews |
| `prime` | Prime eligibility (bool) |
| `sponsored` | Sponsored listing flag (bool) |
| `source` | Category name |
| `currency` | Always GBP |
| `scraped_at` | Timestamp |

---

## 🗂️ Categories Covered

| Key | Category | Index |
|---|---|---|
| `tvs` | TVs | electronics |
| `home-speakers` | Home Speakers | electronics |
| `projectors` | Projectors | electronics |
| `headphones` | Headphones & Earphones | electronics |
| `smartphones` | Smartphones | electronics |
| `action-cameras` | Action Cameras | electronics |
| `digital-cameras` | Digital Cameras | electronics |
| `binoculars` | Binoculars | electronics |
| `telescopes` | Telescopes | electronics |
| `microscopes` | Microscopes | industrial |
| `laptops` | Laptops | computers |
| `monitors` | Monitors | computers |
| `printers` | Printers | computers |
| `computers` | Computers & Accessories | computers |
| `washing-machines` | Washing Machines | appliances |
| `fridges` | Fridges | appliances |
| `freezers` | Freezers | appliances |
| `fridge-freezers` | Fridge Freezers | appliances |
| `vacuum-cleaners` | Vacuum Cleaners | kitchen |
| `coffee-machines` | Coffee Machines | kitchen |
| `ice-cube-makers` | Ice Cube Makers | kitchen |

---

## 🛠️ Tech Stack

- **Python 3.10+**
- **BeautifulSoup4** — HTML parsing
- **Requests** — HTTP client with retry logic
- **ScrapFly API** — Anti-bot bypass, JS rendering, UK proxy routing
- **python-dotenv** — Secure API key management

---

## ⚙️ Setup

### 1. Clone the repository

```bash
git clone https://github.com/your-username/amazon-uk-deals-scraper.git
cd amazon-uk-deals-scraper
```

### 2. Install dependencies

```bash
pip install requests beautifulsoup4 python-dotenv
```

### 3. Configure your ScrapFly API key

Create a `.env` file in the project root:

```
SCRAPFLY_KEY=scp-live-your-key-here
```

> Get a free ScrapFly key at [scrapfly.io](https://scrapfly.io)

---

## 🔧 Usage

### Run all 21 categories (default: 30% off minimum)
```bash
python amazon_scraper_v3.py
```

### Run specific categories only
```bash
python amazon_scraper_v3.py --source tvs laptops smartphones
```

### Set a custom discount threshold
```bash
python amazon_scraper_v3.py --min-discount 40
```

### Filter by minimum price or saving
```bash
python amazon_scraper_v3.py --min-price 100 --min-saving 50
```

### Skip sponsored listings
```bash
python amazon_scraper_v3.py --skip-sponsored
```

### Output to a specific file
```bash
python amazon_scraper_v3.py --output deals.csv --format csv
```

### Debug mode (prints each deal as found with URL)
```bash
python amazon_scraper_v3.py --source tvs --debug
```

### List all available category keys
```bash
python amazon_scraper_v3.py --list-sources
```

---

## 📊 Sample Output

```
==============================================================================
  AMAZON.CO.UK -- DEALS SUMMARY  (30%+ off RRP, in-stock, main products)
==============================================================================
  Total confirmed deals       : 187
  Prime-eligible              : 143
  Average discount            : 36.4%
  Combined saving vs RRP      : £18,423.50

  By category:
    Laptops                                      52
    TVs                                          38
    Smartphones                                  29
    ...

  TOP 20 DEALS BY DISCOUNT %

  %OFF     RRP      NOW     SAVE   PRIME   TITLE
  -----  --------  --------  -------  ------  ------------------------------------------
  52.0%  £ 899.00  £ 431.52  £467.48  Prime   Samsung Galaxy S23 FE 5G ...
  49.0%  £1299.00  £ 662.49  £636.51  Prime   ASUS VivoBook 15 Laptop ...
  ...
==============================================================================
```

---

## 🏗️ Architecture

```
amazon_scraper_v3.py
├── SOURCES dict          # 21 verified category node IDs from live Amazon URLs
├── ScrapFlyClient        # API wrapper with retry logic and rate limit handling
├── parse_search_page()   # BeautifulSoup HTML parser (selectors verified via debug)
│   ├── _extract_now_price()    # .a-price .a-offscreen (confirmed selector)
│   ├── _extract_rrp_price()    # Regex scan for 'RRP: £X' pattern
│   ├── _extract_rating()       # aria-label on star link
│   └── _extract_product_url()  # Clean /dp/ASIN path extraction
├── AmazonScraper         # Orchestrator with pagination, dedup, early-stop
└── CLI                   # argparse interface with all filter flags
```

---

## 🔍 How Deal Detection Works

Amazon UK does not use CSS strikethrough elements for original prices on search cards. Instead, original prices appear as `RRP: £X,XXX.XX` text within the card. The scraper detects this via regex scanning and validates that:

1. An RRP price exists in the card text
2. The RRP price is strictly greater than the current selling price
3. The calculated discount meets the configured minimum threshold

This approach was confirmed by live HTML inspection and avoids false positives from third-party "More buying choices" prices which also appear in card text.

---

## ⚠️ Disclaimer

This project is for educational and personal research purposes. Web scraping should be done responsibly and in accordance with the target site's Terms of Service. Always respect `robots.txt` and implement appropriate rate limiting.

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

## 👤 Author

**Nicholas Adenikinju**  
Python Automation & Web Scraping Specialist  
📧 adenikinjunicholas@gmail.com  
🔗 [Upwork Profile](https://www.upwork.com/freelancers/~0128c2fc485a4d9d84)  
💼 [LinkedIn](https://linkedin.com/in/your-profile)
