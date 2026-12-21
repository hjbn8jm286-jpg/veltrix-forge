# VELTRIX FORGE — Autonomous Forum Genesis

Independent from **V-Lens PluginForge**.

## Quick start

Use Python 3.13 and Git. From the root of a fresh clone or extracted ZIP, run

```bash
python3 -m forge.setup_foedus
python3 -B -m unittest tests.test_forge_genesis_e2e -v
```

The first command fetches [FOEDUS at 5265c4a](https://github.com/hjbn8jm286-jpg/veltrix-foedus/commit/5265c4a77012ab473cfb3914fe028a4ad13e718d)
into `$XDG_CACHE_HOME/veltrix-forge/<commit>` (default `~/.cache/veltrix-forge/<commit>`).
Subsequent runs reuse that checkout offline. Importing Forge never downloads code.

## Existing FOEDUS checkout

To use a local checkout, set `FORGE_FOEDUS_ROOT` to the directory containing
`genesis/`, `sovereign/`, `foedus/` and `treaty/` before running the tests.
The setup command validates that directory without changing it.

Forge checks the explicit `ForumEngine(..., foedus_federation_root=...)` argument
first, then `FORGE_FOEDUS_ROOT`, then the pinned cache. The original
`~/Veltrix-Federation-Foedus/veltrix-federation` directory remains a fallback.
Use one FOEDUS version per Python process.

## Additional checks

The local federation test uses the Python `cryptography` package. In a virtual
environment, after the setup step, run

```bash
python3 -m pip install cryptography
python3 -B -m unittest tests.test_foedus_paths tests.test_forge_genesis_e2e \
  tests.test_forge_constitutio_e2e tests.test_forge_foederatio_e2e -v
```

These checks cover the host forum and local federation. Optional PRISMA and
EVOLUTIO integrations have separate prerequisites.

See [FORGE architecture](docs/FORGE-ARCHITECTURE.md).
