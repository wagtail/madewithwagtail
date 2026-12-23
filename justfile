# Task runner: https://github.com/casey/just
# Requires: `node` >= 22.12 (see .node-version), `pnpm`, and `just`.

# List all the justfile recipes.
help:
    just --list --list-prefix 'just '

# Install the dependencies and Git hooks.
install:
    pnpm install --frozen-lockfile
    prek install

# Lint the code with Biome, Stylelint, and prek.
lint:
    pnpm run lint

# Run all formatters.
format:
    pnpm run format

# Run the Astro type checker.
check:
    pnpm run check

# Build the production site to `dist/`.
build:
    pnpm run build

# Run the development server.
serve:
    pnpm run dev

# Run the submission pipeline tests.
test-submissions:
    uv run --with-requirements tests/submissions/requirements.txt pytest tests/submissions

# Refresh site listings (screenshots, technologies, canonical URLs).
refresh-sites *args:
    ./scripts/submissions/refresh_sites.py sites {{args}}

# Refresh developer profiles (logos, online profile links).
refresh-profiles *args:
    ./scripts/submissions/refresh_sites.py profiles {{args}}

# Update all site metrics from the global CrUX list or a local CSV / CSV.gz.
sync-crux *args:
    pnpm run sync:crux {{args}}

# Collect mobile Lighthouse reports, updating the central metrics file.
refresh-lighthouse *args:
    pnpm run refresh:lighthouse {{args}}
