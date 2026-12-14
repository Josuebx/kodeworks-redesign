# kodeworks-redesign

Redesign prototype of [kodeworks.no](https://www.kodeworks.no/) built with Astro.

- `/` landing page
- `/prosjekter` project index with sector filters and a project dialog (deep links: `/prosjekter#sunlitsea`)
- `/eksperter` people index with search (deep links: `/eksperter#eirik-larsen`)

Typography (Natural Grotesk), colours, photography and copy come from the client's current site.
`scripts/prepare.py` pulls that content into `src/data` and `public/`; the output is committed, so builds need no network.

```bash
npm install
npm run dev
npm run build
```
