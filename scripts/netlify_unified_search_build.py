'''Retired compatibility entry point; never publish to the legacy provider.'''
def main():
    raise SystemExit("HOLD: Netlify publication retired. Use AGENTS.md and the canonical Cloudflare build.")

if __name__ == "__main__":
    main()
