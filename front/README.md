# LegalBot AR — Frontend

Next.js 15 (App Router, Turbopack) + Tailwind + Supabase Auth.

## Setup

```bash
cd front
cp .env.local.example .env.local   # completar con datos de Supabase
npm install
npm run dev                         # http://localhost:3000
```

Requiere el backend corriendo en `http://localhost:8000` (o seteá `NEXT_PUBLIC_API_URL`).

## Estructura

```
front/
├── app/
│   ├── page.tsx              Landing
│   ├── login/page.tsx        Auth (login + signup)
│   ├── chat/page.tsx         Chat con streaming SSE
│   └── documento/page.tsx    Wizard 3 pasos + preview
├── components/
│   └── Markdown.tsx          Renderer de markdown (citas)
├── lib/
│   ├── supabase/
│   │   ├── client.ts         Browser client
│   │   ├── server.ts         Server client (RSC, route handlers)
│   │   └── middleware.ts     Refresh de sesión + protección de rutas
│   └── useLegalChat.ts       Hook custom: parsea SSE de /api/chat/stream
└── middleware.ts             Bootstrap del middleware Supabase
```

## Cómo funciona el streaming

El back emite SSE con eventos custom (`session`, `token`, `tool_start`, `tool_end`, `done`). El hook `useLegalChat`:

1. Hace fetch a `/api/chat/stream` con `{ message, session_id }`.
2. Lee `response.body` con `ReadableStreamReader`.
3. Parsea eventos `data: {...}\n\n` y actualiza el estado:
   - `token` → concatena al `content` del último mensaje assistant.
   - `tool_start` → agrega un chip "Buscando en la base legal" arriba del texto.
   - `session` → guarda el `session_id` (la primera vez).

## Rutas protegidas

`middleware.ts` redirige a `/login?redirect=...` si no hay sesión Supabase. Rutas protegidas: `/chat`, `/documento`, `/historial`.
