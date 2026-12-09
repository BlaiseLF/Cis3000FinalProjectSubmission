# Fairs — Ethical AI Hiring (Frontend)

React/Typescript/Vite Based frontend for Fairs

## Requirements
- Node.js 18 or newer
- npm

## Run locally

```
npm install
npm run dev
```

Open the local URL printed by Vite (normally http://localhost:5173).

## Production build

```bash
npm run build
npm run preview
```

## Project structure

```text
fairs-frontend/
├── index.html
├── package.json
├── tsconfig.json
├── vite.config.ts
└── src/
    ├── App.tsx       # Screens, navigation, and frontend interactions
    ├── data.ts       # Synthetic applicant demonstration data
    ├── types.ts      # Shared TypeScript types
    ├── main.tsx      # React entry point
    └── styles.css    # Application styling
```

## Frontend/backend boundary

This project currently runs entirely in the browser using local synthetic data. No API, database, authentication, model, or backend service is included.

The project currently runs completely within the browser using local synthetic data. Once backend is ready, keep API calls in seperate integration/service module and replace the local data access in 'App.tsx'.


## Data from Frontend

All names, profiles, scores, and outcomes are fictional and are for classroom demonstration only.
