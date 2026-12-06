# BanglaTau 🇧🇩 (`v20.0.0` · `BanglaTau-2000`)

**বাংলা, বাংলিশ ও দক্ষিণ এশীয় এআই এজেন্টদের জন্য ২,০০০+ টাস্কের চালনযোগ্য (executable) বেঞ্চমার্ক — চূড়ান্ত ডেটাবেস অবস্থা, ফরমাল ট্র্যাজেক্টরি ইনভ্যারিয়েন্ট ও মার্কেল প্রুফের ভিত্তিতে স্কোর করা হয়।**

[![CI](https://github.com/nurunnobejisan/BanglaTau/actions/workflows/ci.yml/badge.svg)](https://github.com/nurunnobejisan/BanglaTau/actions/workflows/ci.yml)
[![Federated Registry](https://github.com/nurunnobejisan/BanglaTau/actions/workflows/verify-federated.yml/badge.svg)](https://github.com/nurunnobejisan/BanglaTau/actions/workflows/verify-federated.yml)
[![Release v20.0.0](https://img.shields.io/badge/release-v20.0.0-0ea5e9)](https://github.com/nurunnobejisan/BanglaTau/releases)
[![code: MIT](https://img.shields.io/badge/code-MIT-yellow)](LICENSE)
[![data: CC BY 4.0](https://img.shields.io/badge/data-CC%20BY%204.0-blue)](LICENSE-DATA)

**🇬🇧 Read in English → [README.md](README.md)**

BanglaTau একটি সম্পূর্ণ স্থানীয়কৃত ও শূন্য-খরচের (zero-cost local-first) এজেন্ট বেঞ্চমার্ক: ব্যবহারকারী-সিমুলেটর বাংলা, বাংলিশ ও মিশ্র দক্ষিণ এশীয় ভাষায় কথা বলে (`তুই` / `তুমি` / `আপনি`); এজেন্টকে নীতিমালা সার্কুলার, ডোমেইন MCP টুল, ওএস ফাইল এবং পিয়ার A2A এজেন্ট সমন্বয় করে কাজ করতে হয়। এই রিপোজিটরির সব ব্র্যান্ড, নাম, অ্যাকাউন্ট ও ফোন নম্বর (`01000000xxx`) **১০০% কৃত্রিম ও কাল্পনিক**।

## প্রধান বৈশিষ্ট্য (`v1.0` → `v20.0.0`)

- **৮টি মূল ডোমেইন + ক্রস-ডোমেইন** (`v10.0.0` **BanglaTau-1000** → `v20.0.0` **BanglaTau-2000**): `mfs`, `fcommerce`, `bank`, `telecom`, `logistics`, `utility`, `civic_gov`, `health_ed` + `cross_domain`
- **২৭টি ফ্রিজ করা ম্যানিফেস্টে মোট ২,০৭১টি ক্যানোনিকাল টাস্ক**: রুট ডোমেইনে **৩৯৬/৩৯৬টি**, কোর `v1.0`-এ **১৯২/১৯২টি**, `eval/v10.0-1000`-এ **১,০৭১টি**, এবং `v11.0`–`v20.0`-এ আরও **১,০০০টি** নতুন ফ্রন্টিয়ার টাস্ক (`eval/v10.0-lite`: **১০০টি**, `train/`: **২,৫৬০টি** ডিকন্টামিনেটেড টাস্ক)
- **২৪টি মূল্যায়ন শর্ত (`C0`–`C23`)**: ভাষা ও কোড-সুইচিং (`C0`–`C6`), ভিশন ও ভয়েস (`C7`, `C8`, `C12`), পলিসি-র‍্যাগ (`C9`, ২৬২টি দ্বিভাষিক সার্কুলার), ওয়েব পোর্টাল ও টার্মিনাল (`C10`, `C11`), মাল্টি-MCP কেওস সোয়ার্ম ও ফোর্জ (`C13`, `C14`), স্যান্ডবক্সড ওএস (`C15`), ৪-পক্ষীয় বিটুবি এসক্রো (`C16`), ৩০-দিনের কন্টিনিউয়াল লার্নিং (`C17`), মেটা-এজেন্ট বিল্ডার ও রেড-টিম (`C18`), A2A+MCP জিরো-ট্রাস্ট (`C19`), ফরমাল ট্র্যাজেক্টরি ইনভ্যারিয়েন্ট (`C20`), ১০-লোকেল দক্ষিণ এশীয় সমতা `MSPI` (`C21`), PII-মুক্ত ফিল্ড রিপ্লে (`C22`), এবং ফেডারেটেড ক্যাপস্টোন (`C23`)
- **কোনো কাল্পনিক ফলাফল নেই**: `results/` ফোল্ডারে আসল মডেল রান যোগ না হওয়া পর্যন্ত লিডারবোর্ড সৎভাবে ফাঁকা অবস্থা দেখায়

## দ্রুত শুরু

```bash
git clone https://github.com/nurunnobejisan/BanglaTau.git && cd BanglaTau
uv sync --python 3.12 --extra dev
uv run banglatau oracle --all                # ৩৯৬/৩৯৬ রুট ডোমেইন টাস্ক যাচাই
uv run banglatau verify-taskset v1.0         # ১৯২/১৯২ কোর v1.0 হ্যাশ যাচাই
uv run banglatau verify-taskset v20.0-2000   # v20.0 ক্যাপস্টোন হ্যাশ যাচাই
uv run python scripts/check_release_sync.py  # সব ২৭টি ম্যানিফেস্ট ও ২৪টি শর্ত যাচাই
```

## রুট ডোমেইন ও টাস্ক সংখ্যা (`domains/` — ৩৯৬/৩৯৬)

| ডোমেইন | কাল্পনিক ব্র্যান্ড | টাস্ক | `easy` | `hard` | `refusal` | `bangla` / `mixed` | KB সার্কুলার |
|---|---|---:|---:|---:|---:|---:|---:|
| `mfs` *(v1.0 কোর)* | **Shapla Pay** | 60 | 37 | 15 | 8 | 30 / 30 | 32 |
| `fcommerce` *(v1.0 কোর)* | **KenaBazaar** | 54 | 34 | 11 | 9 | 27 / 27 | 32 |
| `bank` *(v1.0 কোর)* | **Kodom Bank PLC** | 43 | 28 | 11 | 4 | 22 / 21 | 32 |
| `telecom` *(v1.0 কোর)* | **Megh Telecom** | 35 | 22 | 9 | 4 | 18 / 17 | 32 |
| `logistics` | **DeshCourier** | 42 | 20 | 16 | 6 | 21 / 21 | 32 |
| `utility` | **BidyutPay** | 42 | 27 | 11 | 4 | 21 / 21 | 32 |
| `civic_gov` | **NagorikSeba** | 50 | 23 | 21 | 6 | 25 / 25 | 40 |
| `health_ed` | **ShasthoDesk ও ShikkhaHub** | 50 | 32 | 10 | 8 | 25 / 25 | 30 |
| `cross_domain` | **KenaBazaar + DeshCourier + Shapla Pay** | 20 | 10 | 6 | 4 | 10 / 10 | — |
| **মোট** | *(কোর `v1.0` = **192**)* | **396** | **233** | **110** | **53** | **199 / 197** | **262** |

## লিডারবোর্ড ও অবজারভেটরি (`v20.0`)

> ⚠️ **এখনও কোনো ফলাফল নেই।** প্রথম যাচাইকৃত রান `results/`-এ আসার আগ পর্যন্ত লিডারবোর্ড সৎভাবে ফাঁকা অবস্থা দেখায়।

```bash
uv run banglatau leaderboard build
```

## অবদান ও লাইসেন্স

বিস্তারিত: [CONTRIBUTING.bn.md](CONTRIBUTING.bn.md) (বাংলা) / [CONTRIBUTING.md](CONTRIBUTING.md) (English)। কোড: [MIT](LICENSE) · সিন্থেটিক ডেটা: [CC BY 4.0](LICENSE-DATA)।
