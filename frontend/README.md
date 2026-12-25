# Frontend

The Next.js app for the [Supply Chain Context Graph](../README.md): the overview, order replay, chat, network view and the **Add data** window.

The easiest way to run it is `make up` in the repository root, which also starts the backend and the database. To work on the frontend alone, keep those running and start a second copy with live reload. The backend accepts requests from port 3000 only, so stop the frontend container first:

```bash
docker compose stop frontend   # in the repository root
cd frontend
npm ci
npm run dev                    # http://localhost:3000
```

`NEXT_PUBLIC_API_URL` sets the backend address (default `http://localhost:8000`). It is read when the app is built. To use another port for the frontend, add its address to `CORS_ORIGINS` in the root `.env`.

## Checks

```bash
npm run lint
npx tsc --noEmit
npm test          # unit tests for src/lib
npm run build
```

`make test-frontend` in the repository root runs all four, and so does CI.

## Where things are

| Folder | What is in it |
|---|---|
| `src/app/` | the page, layout and global styles |
| `src/components/` | `overview`, `chat`, `graph`, `import` and `guide`, plus the header, main panel and status banner |
| `src/lib/` | API client, types, shared state and pure helpers, tested in `lib.test.ts` |
