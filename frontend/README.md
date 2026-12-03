# One Door: web app

React 19 + Vite + TypeScript + Tailwind v4. Chat with citation chips, the detected intent shown as a
tag, an empty state with one example question per domain, and a Sources page listing every indexed
document. Keyboard accessible (skip link, labelled controls, visible focus, `aria-live` answers),
respects `prefers-reduced-motion`, and works on mobile widths.

```bash
npm ci
npm run dev        # http://localhost:5173 - proxies /api to http://127.0.0.1:8000
npm test           # Vitest + Testing Library
npm run typecheck
npm run build      # static files in dist/
```

**Deploy (Vercel/Netlify):** build command `npm run build`, output `dist`. Set `VITE_API_URL` to
the backend URL (for example `https://one-door-api.onrender.com`), and add the frontend's URL to
the backend's `CORS_ORIGINS`.

| File | What it is |
|---|---|
| `src/api.ts` | Typed API client and the `[n]` citation parser |
| `src/components/Chat.tsx` | Conversation, input, typing indicator, empty state |
| `src/components/Answer.tsx` | Answer text with inline citation links, intent tag, citation chips |
| `src/components/Sources.tsx` | Sources page grouped by domain |
