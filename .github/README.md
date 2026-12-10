<div align="center">

# BoomDeal — AI Car Marketplace Aggregator

### A live, AI-powered web app that searches thousands of used-car listings across multiple marketplaces and answers buyers' questions in plain English.

[![Live Site](https://img.shields.io/badge/🚗_Live_Site-boomdeal.net-2ea44f?style=for-the-badge)](https://boomdeal.net)
[![Status](https://img.shields.io/badge/Status-Live_%26_in_production-blue?style=for-the-badge)](#)
[![License](https://img.shields.io/badge/License-Proprietary-lightgrey?style=for-the-badge)](#license)

</div>

---

## The Problem

Used-car buyers in Oman face a frustrating reality: the good listings are scattered across
**three different websites** (Dubizzle, OpenSooq, and SooqCars). Buyers have to open each site,
search separately, manually compare results, and re-run the same search across every platform.

On top of that, searching is clunky — buyers think in natural language
(_"a family SUV under 8,000 OMR from 2021 or newer"_), but the websites only accept rigid
dropdown filters, and many listings are stale or already sold.

## The Solution

**BoomDeal** is a single, unified portal that does the hard work for the buyer:

1. **Collects** listings from all the major marketplaces automatically and continuously.
2. **Cleans and merges** them into one consistent, deduplicated catalog (~49,000 live listings).
3. **Lets buyers search the way they actually talk**, via an AI chat assistant that understands
   plain-English requests and returns real, available cars — not generic suggestions.
4. **Keeps the catalog fresh** by automatically detecting and hiding expired or sold listings.

The result is a faster, simpler buying experience — one place to search everything, or just
ask a question and get an answer.

> **Live and in production:** [boomdeal.net](https://boomdeal.net)

---

## What Makes It Different

### 💬 An AI assistant that never makes things up
Most AI chatbots "hallucinate" — they confidently invent cars, prices, and options that don't
exist. BoomDeal's assistant is built so that **every answer comes from the real, current
inventory in the database.**

When a buyer asks for "a Toyota Camry 2020," the AI's job is only to *understand* the request.
The actual cars, prices, and counts are then pulled straight from the live catalog. If a car
doesn't exist, it won't appear — full stop.

### 🔍 It understands messy, real-world input
Real buyers don't type perfectly. They write:
- **Typos:** `"BWM M4"` → BMW M4
- **Voice-to-text errors:** `"rav 4"` → RAV4, `"cr v"` → CR-V
- **Shorthand:** just `"S400"` or `"X5"` and the assistant knows what they mean
- **Weird spacing:** `"c class"` → C-Class

The assistant normalizes all of this and still finds the right cars.

### 🧠 Smart when results are empty
If a buyer asks for a "Camry 2013" and none are available, the app doesn't just say
"no results." It knows that's unhelpful — instead it offers what's *actually* available,
like _"I don't have a Camry 2013, but I have 2015, 2017, and 2021 models — want to see those?"_
That keeps the conversation moving instead of dead-ending.

### 🔄 Always up to date
Listings vanish when a car is sold. BoomDeal runs automated background jobs that
regularly check every listing and hide the ones that no longer exist, so buyers don't
waste time on cars that are gone.

### 🧭 Two ways to search, one catalog
- **Chat mode** — ask in plain English, get a conversational answer.
- **Guided wizard** — a simple step-by-step filter flow for buyers who prefer to click.
  Both draw from the exact same live catalog, so results are always consistent.

---

## At a Glance

| What | Detail |
| ---- | ------ |
| **Live product** | [boomdeal.net](https://boomdeal.net) — in production, used by real customers |
| **Listings aggregated** | ~49,000 live used-car listings |
| **Data sources** | Dubizzle, OpenSooq, SooqCars |
| **Core experiences** | AI chat search + guided filter wizard |
| **Automatic data hygiene** | Scheduled listing validation and expiry detection |
| **Platform** | Full-stack web app, cloud-hosted, with automated deployment |

---

## A Look at the Flow

Here's what a typical buyer session looks like:

```
Buyer:   "I'm looking for a Toyota Camry 2020"
BoomDeal: "Got it — Toyota Camry 2020. Here are 14 matching cars in Muscat."
          [ live listings, prices, and market analysis appear ]

Buyer:   "Actually show me a BMW X5 instead"
BoomDeal: [understands the brand change, ignores the old Camry context]
          "BMW X5 in Muscat. I found 23 listings — want to narrow by year?"

Buyer:   "any year is fine"
BoomDeal: [returns all available BMW X5 listings, newest first]
```

No dropdowns, no re-typing, no dead ends.

---

## Why the Code Is Built This Way (for the technically curious)

The app is deliberately engineered to be reliable and trustworthy, not just to "work once":

- **The AI understands, the database decides.** The language model only extracts what the buyer
  wants; a separate, deterministic layer runs the real search and formats the answer. This
  separation is why the assistant can be clever *and* accurate at the same time.
- **Shared search logic.** The chat assistant and the filter wizard use the same centralized
  search engine, so they can never disagree or drift apart over time.
- **Built to grow.** Adding a new website to aggregate, a new search filter, or a new
  conversational behavior doesn't require rewriting the core — it slots into a clean,
  well-defined structure.
- **Tested where it matters.** The most important logic — the conversation handling and the
  fuzzy matching that catches typos — has automated tests that run fast and guard against
  regressions.

More detail for reviewers is available in the architecture notes and design decisions:
- [Architecture & API overview](docs/ARCHITECTURE.md)
- [Design decisions (ADRs)](docs/adr/)

---

## Technology Stack

A modern, industry-standard stack chosen for reliability and maintainability:

| Area | Tools used |
| ---- | ---------- |
| **Frontend** | Angular 19, TailwindCSS, Angular Material |
| **Backend** | Python · Django · Django REST Framework |
| **Database** | PostgreSQL 15 |
| **Background jobs** | Celery + Redis (scheduled scraping & cleanup) |
| **AI** | OpenRouter (LLM chat completions) |
| **Hosting & deploy** | Docker, Nginx, GitHub Actions (automated CI/CD) |

## Screenshots

| AI chat search | Guided filter wizard |
| -------------- | -------------------- |
| _(screenshot coming soon)_ | _(screenshot coming soon)_ |

---

## About This Project

This is a real, production web application — not a tutorial or a demo. It was designed, built,
and shipped end to end: from the automated data collection pipeline and database, through the
full-stack web application and AI assistant, to the deployment, monitoring, and upkeep of the
live site.

It demonstrates:
- **End-to-end full-stack ownership** — data pipeline → API → UI → deployment.
- **Practical, responsible AI integration** — an assistant that is genuinely useful because it's
  grounded in real data, not flashy-but-unreliable.
- **Production discipline** — automated testing, safe deployments, and clean, maintainable code.

## License

Proprietary. All rights reserved. The code in this repository is shared for evaluation and
portfolio review only. See [LICENSE](LICENSE).

---

<div align="center">
<sub>Django · Angular · PostgreSQL · Celery · OpenRouter — built for the Omani used-car market</sub>
</div>
