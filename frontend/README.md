# PROJECT GENESIS — Module 01: User & Research Interface

Frontend workspace for **PROJECT GENESIS**, an autonomous multi-agent scientific discovery platform.

## Tech Stack

- **Framework**: Next.js (App Router), React 19, TypeScript (`strict: true`)
- **Styling**: Tailwind CSS v4, light/dark themes (`next-themes`)
- **State & Data**: TanStack Query, Zustand, React Hook Form, Zod, Axios
- **Visualization**: React Flow (`@xyflow/react`) for agent DAG & knowledge graph, Recharts for analytics
- **Testing**: Vitest, React Testing Library, Playwright

## Getting Started

1. **Install dependencies**
   ```bash
   cd frontend
   npm install
   ```

2. **Configure environment variables**
   Copy `.env.example` to `.env.local`:
   ```env
   NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1
   NEXT_PUBLIC_WS_BASE_URL=ws://localhost:8000/api/v1
   NEXT_PUBLIC_ENABLE_MOCK_MODE=true
   ```
   - Set `NEXT_PUBLIC_ENABLE_MOCK_MODE=true` to use the isolated development mock adapter (`src/services/mock/`).
   - Set `NEXT_PUBLIC_ENABLE_MOCK_MODE=false` to connect to the live FastAPI backend.

3. **Run development server**
   ```bash
   npm run dev
   ```
   Open [http://localhost:3000](http://localhost:3000).

## Verification Commands

```bash
npm run typecheck   # Strict TypeScript check
npm run lint        # ESLint
npm run test        # Vitest unit & component tests
npm run build       # Production Next.js build
npm run test:e2e    # Playwright end-to-end tests
```

## Backend Integration

See [../documentation/API_CONTRACT.md](../documentation/API_CONTRACT.md) for the complete FastAPI endpoint specification, request/response schemas, and SSE live-stream format.
