# Robot Assistant Dashboard

React, TypeScript, Vite and Tailwind frontend for the Python backend.

```sh
npm ci
npm run dev
```

Open http://localhost:3000 and run the backend separately on port 8000.
Vite proxies `/api` and `/ws` to the backend during development.
Run `npm run lint` for TypeScript checks and `npm run build` for a production bundle.
Provider API keys belong in the repository root `.env`, consumed by Python.
