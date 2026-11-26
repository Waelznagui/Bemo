# Contributing

Install `.[api,dev]`, run `python -m pytest`, and run the dashboard's lint and build
commands before proposing changes. Tests must not open cameras, microphones or make
paid API calls. Put manual diagnostics in `experiments/`.

Use `robot_assistant` imports and shared paths from `robot_assistant.paths`.
Keep secrets in `.env` and all runtime data under `data/`; keep large downloaded
models under `models/`. Add new environment settings to `.env.example`.

Preserve component license notices. The original voice and dashboard MIT notices
are included; repository-wide licensing of the combined application needs an owner
decision before publication.
