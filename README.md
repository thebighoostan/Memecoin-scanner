# Solana Meme Scanner — GitHub Actions edition

This is a read-only scheduled Telegram alert scanner. It runs on GitHub Actions every 5 minutes (schedule timing is best-effort; GitHub may delay scheduled jobs).

## Setup
1. Create a **public** GitHub repository for this project. The workflow uses GitHub-hosted standard runners; public repositories have free standard runner usage subject to GitHub policy.
2. Upload `scan_once.py`, `requirements.txt`, and the `.github/workflows/scan.yml` file while preserving the folder structure.
3. In the repository, open Settings → Secrets and variables → Actions → New repository secret.
4. Add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` as separate secrets. Never put either secret in a source file.
5. Open Actions → Solana Meme Scanner → Run workflow to test. Enable Actions if prompted.
6. Send `/start` to your Telegram bot before testing.

## Alert filters
Liquidity at least $5,000, 5-minute volume at least $1,000, pool age at most 48h where available, momentum score at least 55. Edit workflow environment values to tune.

## Limitations and safety
- DEX Screener profile/boost feeds do not list every newly created token.
- The scanner is heuristic, not a probability, audit, or investment recommendation.
- RugCheck is best-effort; missing reports are shown as unavailable.
- Scheduled GitHub Actions runs are not guaranteed to execute exactly on schedule. This is not millisecond real-time monitoring.
- Do not add private keys or seed phrases. This bot never trades.
- GitHub Actions usage/terms and public repository policy may change. Check current account usage before relying on it.
