# Movixuniverse Search Bot — V2 (Premium)

মিজানুর রহমান মেহেদীর Movixuniverse মুভি সার্চ বটের নতুন উন্নত সংস্করণ।
পুরনো বটের সব ফিচার (বাংলা UI, প্রিমিয়াম, রিকোয়েস্ট বাটন, ভেরিফিকেশন,
স্ট্রিম/ডাউনলোড পেজ, ওয়েবসাইট deep-link) হুবহু আছে — তার উপর দ্রুত সার্চ,
অটো মরা-ফাইল পরিষ্কার, নিরাপত্তা ও স্থিতিশীলতার বড় আপগ্রেড।

- চ্যানেল: https://t.me/MovixUniverse
- বট: @Movixuniverse_search_bot
- ওয়েবসাইট: https://movixuniverse.blogspot.com/?m=0

## চালানোর উপায় (সংক্ষেপে)
পুরো বাংলা গাইড: `GUIDE-Bangla.md` (ডেলিভারি ফোল্ডারে)

```bash
cp .env.example .env   # তারপর .env পূরণ করুন
docker compose up -d --build
docker compose logs -f
```

Docker ছাড়া: Python 3.12 + `pip install -r requirements.txt` + `python bot.py`
(systemd ফাইল: `deploy/movixuniverse-bot.service`)

## নিরাপত্তা
- সব সিক্রেট শুধু `.env`-এ — কোডে কোনো টোকেন/key নেই।
- `.env` কখনো GitHub-এ তুলবেন না।
