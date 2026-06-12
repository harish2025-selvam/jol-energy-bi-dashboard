# TODO.md — Phase 3 (Enterprise Auth & UX Enhancement)

## Auth + Security
- [ ] Add session secret key and Flask session configuration in `app.py`
- [ ] Implement `GET /login`, `POST /login`, and `GET /logout`
- [ ] Implement password verification using `users` table in `database.py`
- [ ] Add `@login_required` decorator
- [ ] Protect dashboard page routes and all `/api/*` routes
- [ ] Redirect unauthenticated users to login (with `next`)

## UI: Login + Session-Aware Layout
- [ ] Create `templates/login.html` (glassmorphism card, email/password, demo credentials)
- [ ] Update `templates/base.html`:
  - [ ] Welcome banner (user role badge + login status + dynamic datetime)
  - [ ] Top navigation user menu (avatar/name/role + logout)
  - [ ] Ensure layout stays compatible with existing dark mode

## Enterprise Widgets
- [ ] Add backend endpoint(s) for notifications + compute dynamic values from DB
- [ ] Add activity endpoint returning latest 10 activities
- [ ] Update `templates/index.html` to render notifications + activity timeline

## UI Polish
- [ ] Add toast helper + API error handling
- [ ] Add skeleton loading states
- [ ] Add empty state handling for notifications/activity
- [ ] Ensure hover effects + mobile responsiveness

## Validation
- [ ] Run server and verify redirects
- [ ] Confirm existing analytics/charts/KPI APIs are unchanged
- [ ] Smoke test notifications/activity on authenticated session

