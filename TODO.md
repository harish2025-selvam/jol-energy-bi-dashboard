# UI/UX Enhancement Phase (Enterprise BI)

## Step 1 — Design system + dark mode
- [ ] Update `static/css/style.css` with Inter font, deep-blue/emerald/cyan palette
- [ ] Implement `data-theme="dark"` CSS variables with accessible contrast
- [ ] Create glassmorphism KPI base styles + consistent sizing

## Step 2 — Premium pagination + table polish (suppliers first)
- [ ] Redesign `buildPagination()` and add pagination summary (“Showing x–y of z”)
- [ ] Add records-per-page selector UI (front-end only, backend already supports `per_page`)
- [ ] Add sticky headers, compact rows, alternating colors, hover effects

## Step 3 — Chart containers + loading/skeleton
- [ ] Make `.chart-card`/`.chart-body` heights equal per row with responsive behavior
- [ ] Add chart fade-in animations
- [ ] Add skeleton loaders for KPIs and charts while fetch runs

## Step 4 — Template spacing density + hierarchy
- [ ] Reduce excessive Bootstrap spacing across: index, suppliers, buyers, collection, market, analytics, reports
- [ ] Ensure consistent alignment and remove dead space
- [ ] Add trend badges/indicators in KPI markup

## Step 5 — Sidebar premium navigation + animations
- [ ] Sidebar spacing/typography/icon alignment polish
- [ ] Smooth collapse animation + better active indicator

## Step 6 — Dark mode persistence + mobile sidebar drawer
- [ ] Persist theme in `localStorage`
- [ ] Implement mobile drawer behavior for sidebar

## Step 7 — Final UI audit
- [ ] Check alignment, typography, colors, responsiveness, empty/ loading states
- [ ] Validate pagination controls on suppliers page
- [ ] Run app and visually verify all pages

