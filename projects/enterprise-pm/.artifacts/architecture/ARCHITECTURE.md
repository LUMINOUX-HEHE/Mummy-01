# Frontend-Only Architecture

## Overview
This is a **frontend-only project** with no backend or database components.

## Project Type
- Static Website / Landing Page
- No server-side processing required
- No database required

## Frontend Architecture

### Technology Stack
- **Frontend Framework**: React (with JSX)
- **CSS Framework**: Tailwind CSS (utility-first)
- **Language**: TypeScript

### File Structure
```
/
    src/
    main.tsx          # Entry point
    App.tsx           # Main App component
    components/         # Reusable components
        Header.tsx
        Footer.tsx
        ui/
    styles/
        main.css        # Main styles
    public/
    index.html          # HTML template
    package.json            # Dependencies
    vite.config.tsx       # Build configuration

```

### Component Structure
Based on the project plan:
# Project Plan

## 1. Project Summary
- **Product overview**: BrewHub – a responsive, production‑ready front‑end for a coffee shop that showcases the menu, enables online ordering, and provides staff order monitoring.
- **Primary user value**: Customers can browse, customize, and place orders quickly on any device; staff can view live order status; the site drives foot traffic through SEO, accessibility, and performance excellence.
- **Delivery approach**: Incremental, feature‑driven development using a component‑first UI library, TypeScript, and a CI/CD pipeline that publishes a static bundle to Vercel (or Netlify). Each phase produces testable artifacts that feed the next phase.

## 2. Technical Strategy
- **Frontend stack**: React 18 with TypeScript, built on Next.js 14 for SSR‑free static generation, Tailwind CSS for styling, Radix UI primitives, Framer Motion for animations.
- **Backend stack**: Not in scope; the front‑end consumes documented REST/GraphQL APIs secured by JWT. A mock service layer (MSW) will be used during early development.
- **Data layer**: Typed API clients generated from OpenAPI spec, Zustand for global cart/auth state, React Query for data fetching and caching.
- **Platform services**:  
  - Service Worker & Workbox for PWA offline support.  
  - WebSocket client (or long‑poll fallback) for staff order feed.  
  - i18next for internationalization (EN/ES).  
  - Sentry SDK for error monitoring.  
  - LaunchDarkly (or simple feature‑flag config) for toggling experimental UI.

## 3. Delivery Principles
- **Architecture & code organization**: Feature‑folder layout (`src/pages`, `src/components`, `src/features/*`), shared contracts in `src/api/types`, and a strict separation between UI, state, and data‑access layers.
- **Quality gates**: Lint (`eslint` + `prettier`), type checking (`tsc --noEmit`), unit test coverage ≥ 90 %, Cypress end‑to‑end suite with required critical flows, and Lighthouse audit as part of CI.
- **Cross‑cutting concerns**:  
  - **Security**: CSP, HTTPS‑only, HttpOnly JWT cookies, CSRF token handling.  
  - **Observability**: Sentry error reporting, performance metrics sent to GA4.  
  - **Accessibility**: axe‑core CI step, WCAG 2.1 AA compliance baked into component library.  
  - **SEO**: `next/head` meta generation, JSON‑LD schema for `Restaurant` and `MenuItem`.  
  - **Internationalization**: All user‑visible strings externalised, locale‑aware number/currency formatting.

## 4. Phase Plan

### Phase 1: Project Foundation & Workspace Setup
**Objective**
- Establish a reproducible development environment and version‑control baseline.

**Scope**
- Repository initialization, monorepo tooling, CI workflow skeleton, and basic Next.js app scaffold.

**Deliverables**
- `package.json` with React, Next.js, TypeScript, Tailwind, ESLint, Prettier.  
- GitHub Actions workflow file (`.github/workflows/ci.yml`) executing lint, type‑check, and test steps.  
- `.env.example` exposing `NEXT_PUBLIC_API_BASE`.  
- README with setup instructions and branch strategy.

**Dependencies**
- None (first phase).

**Exit Criteria**
- New developer can run `npm ci && npm run dev` and see a placeholder home page.  
- CI pipeline passes lint and type checks on every push to `main`.

### Phase 2: Design System & UI Kit
**Objective**
- Create a reusable, brand‑consistent component library.

**Scope**
- Colors, typography, spacing tokens, and core UI primitives (Button, Input, Card, Modal, Toast, Icon).

**Deliverables**
- `src/design/tokens.ts` exporting CSS variables.  
- Tailwind configuration (`tailwind.config.js`) using brand palette.  
- `src/components/*` library with documented Storybook stories.  
- Storybook setup (`.storybook/main.js`) and CI step to build static storybook.

**Dependencies**
- Phase 1 (workspace).

**Exit Criteria**
- All components render without visual regressions in Storybook.  
- Design tokens match supplied branding assets.  
- Storybook build succeeds in CI.

### Phase 3: Core Architecture & Shared Contracts
**Objective**
- Define the contract layer between UI and back‑end services.

**Scope**
- TypeScript interfaces for API payloads, API client wrappers, routing skeleton, i18n bootstrap, and global state stores.

**Deliverables**
- `src/api/types.ts` containing `Product`, `CartItem`, `Order`, `User`, `LoyaltyTransaction`, `PageContent`.  
- `src/api/client.ts` exposing `fetchMenu`, `fetchCart`, `submitOrder`, etc., using `fetch` with JWT header injection.  
- `src/store/auth.ts` (Zustand) handling login, token refresh, and logout.  
- `src/store/cart.ts` (Zustand) persisting cart to `localStorage` and syncing with `/api/cart`.  
- `i18n` folder with `en.json`, `es.json`, and initialization code.

**Dependencies**
- Phase 1 (repo) and Phase 2 (design tokens for error UI).

**Exit Criteria**
- TypeScript compilation succeeds with no `any` usage.  
- Mock API (MSW) returns typed data and is usable in dev mode.  
- Routing (`pages/*.tsx`) renders placeholder pages for each major route.

### Phase 4: Authentication & Authorization
**Objective**
- Implement secure sign‑in/out flow and role‑based UI gating.

**Scope**
- Login page, token storage, auto‑refresh, protected route HOC, and role‑based navigation menus.

**Deliverables**
- `pages/login.tsx` with form validation (React Hook Form + Zod).  
- Auth context/provider exposing `isAuthenticated`, `userRole`, and `refreshToken`.  
- `components/ProtectedRoute.tsx` wrapper for staff/admin routes.  
- UI updates to navigation bar showing “Sign In”, “My Account”, and staff/admin icons conditionally.

**Dependencies**
- Phase 3 (API contracts, auth store).

**Exit Criteria**
- Successful login stores JWT in HttpOnly cookie (simulated via mock).  
- Authenticated UI shows loyalty badge and staff dashboard link.  
- Automatic token refresh occurs before expiry (simulated with short TTL in mock).  
- Logout clears state and redirects to home.

### Phase 5: Menu Browsing & Product Detail
**Objective**
- Deliver a fast, searchable, and filterable product catalog with detailed view and customization UI.

**Scope**
- Home carousel, category navigation, infinite‑scroll menu list, search debounce, product detail page with dynamic options and price calculation.

**Deliverables**
- `pages/index.tsx` with hero carousel component.  
- `pages/menu.tsx` implementing category tabs, search bar, and virtualized list (`react-window`).  
- `pages/menu/[productId].tsx` rendering product details, option selectors (size, milk, extras), real‑time price logic, and “Add to Cart” button.  
- API calls to `/api/menu` and `/api/products/:id` using React Query.  
- Unit tests for option logic and price calculation.

**Dependencies**
- Phase 3 (API types) and Phase 4 (auth for optional “Add to Favorites” UI).

**Exit Criteria**
- Menu loads ≤ 1 s on throttled 3G network (verified with Lighthouse).  
- Search returns results with highlighted terms.  
- Adding a product with valid options enables “Add to Cart” and shows a toast confirmation.

### Phase 6: Cart Management & Checkout Flow
**Objective**
- Provide a persistent, editable cart and a handoff to Stripe Checkout.

**Scope**
- Mini‑cart toast, cart page with line‑item editing, tax calculation, checkout form, API order creation, redirection to payment URL, and order‑confirmation handling.

**Deliverables**
- `components/MiniCart.tsx` (global floating cart).  
- `pages/cart.tsx` with quantity controls, option editing, and subtotal/tax/total display.  
- `pages/checkout.tsx` collecting name, phone, address, and time slot; invoking `/api/checkout`.  
- `pages/order-confirmation.tsx` parsing `orderId` query param and displaying summary.  
- Integration with Stripe via redirect URL returned from back‑end.  
- Cypress flow covering cart persistence across reloads and successful redirect.

**Dependencies**
- Phase 5 (product data) and Phase 3 (cart API client).

**Exit Criteria**
- Cart state survives page reloads and new tabs.  
- Tax matches back‑end response within $0.01.  
- Order creation returns a valid payment URL and user is redirected without errors.  
- Order‑confirmation page displays order details fetched from `/api/orders/:id`.

### Phase 7: Loyalty & Rewards UI
**Objective**
- Show authenticated customers their points balance, tier badge, and recent transactions.

**Scope**
- “My Rewards” modal accessible from user menu, badge component, transaction list, and periodic refresh.

**Deliverables**
- `components/RewardsModal.tsx` with API call to `/api/loyalty`.  
- Tier badge component (`Bronze`, `Silver`, `Gold`).  
- Integration into navigation dropdown for logged‑in users.  
- Unit test confirming data loads within 2 seconds (mocked timer).

**Dependencies**
- Phase 4 (auth) and Phase 3 (loyalty types).

**Exit Criteria**
- Opening the modal displays up‑to‑date points with thousand separators.  
- Badge color matches tier definition.  
- No UI errors when API returns empty transaction list.

### Phase 8: Staff Dashboard (Read‑Only Order Feed)
**Objective**
- Provide a real‑time order monitoring view for staff members.

**Scope**
- Protected `/staff` route, WebSocket connection (fallback polling), live order list with status, and auto‑refresh UI.

**Deliverables**
- `pages/staff.tsx` guarded by `ProtectedRoute` (staff role).  
- `components/OrderFeed.tsx` handling WebSocket (`wss://api.coffeeshop.com/ws/orders`) with reconnection logic, and a 30‑second polling fallback.  
- UI showing order ID, items, time placed, and current status.  
- Cypress test simulating incoming order events.

**Dependencies**
- Phase 4 (role‑based auth) and Phase 3 (order types).

**Exit Criteria**
- New order appears in UI ≤ 5 seconds after mock server emits event.  
- No more than two concurrent WebSocket connections per client (verified via network tab).  
- Fallback polling updates list every 30 seconds when WebSocket is unavailable.

### Phase 9: Content Pages & CMS Integration
**Objective**
- Render static informational pages and a simple blog with SEO meta handling.

**Scope**
- About, Contact, Blog index, Blog post pages, content fetching from headless CMS endpoint or markdown files, contact form with reCAPTCHA.

**Deliverables**
- `pages/about.tsx`, `pages/contact.tsx`, `pages/blog/index.tsx`, `pages/blog/[slug].tsx`.  
- `src/api/cms.ts` fetching page content (`/api/pages/:slug`).  
- Contact form component with Google reCAPTCHA v3 token injection and POST to `/api/contact`.  
- Dynamic `<Head>` meta tags per page (title, description, OG image).  
- Markdown loader (`remark`) for static blog content fallback.

**Dependencies**
- Phase 3 (CMS types) and Phase 2 (design system for typography).

**Exit Criteria**
- Each page loads < 800 ms on throttled mobile network.  
- Form submission returns 200 OK and displays success toast.  
- SEO meta tags are present in rendered HTML (verified with `curl`).

### Phase 10: PWA, Offline & Performance Optimizations
**Objective**
- Enable offline capability, add‑to‑home prompt, and meet Lighthouse performance targets.

**Scope**
- Service worker registration, asset caching strategy, offline fallback page, add‑to‑home logic, code‑splitting, image optimization, and critical CSS extraction.

**Deliverables**
- `public/manifest.json` with icons and display settings.  
- Workbox configuration (`next-pwa` plugin) caching HTML, CSS, JS, fonts, and product images.  
- `src/components/OfflineBanner.tsx` displaying “You are offline” banner.  
- Lazy loading of route bundles via Next.js dynamic imports.  
- Image components using `next/image` with WebP/AVIF support.  
- CI step running Lighthouse CI and failing on scores < 90.

**Dependencies**
- All previous UI phases (must have assets to cache).  

**Exit Criteria**
- Service worker registers without errors on a fresh device.  
- Offline mode shows cached menu within 1 second and displays the offline banner.  
- Lighthouse scores: Performance ≥ 90, Accessibility ≥ 95, Best Practices ≥ 90, SEO ≥ 85.

### Phase 11: Testing, Quality Gates & CI/CD Pipeline
**Objective**
- Enforce high quality through automated testing and continuous delivery.

**Scope**
- Unit tests (Jest + React Testing Library), integration tests (React Query mocks), end‑to‑end Cypress suite covering critical flows, and deployment automation.

**Deliverables**
- `jest.config.js` with coverage thresholds (≥ 90 %).  
- `cypress/integration/*` covering login, menu browsing, cart manipulation, checkout redirect, staff dashboard updates, and loyalty modal.  
- GitHub Actions workflow extended to run tests, upload coverage to Codecov, and deploy to Vercel on merge to `main`.  
- `vercel.json` configuration for redirects and headers (CSP, HSTS).

**Dependencies**
- Completion of all functional UI phases (5‑9).  

**Exit Criteria**
- All test suites pass in CI.  
- Coverage report shows ≥ 90 % line coverage.  
- Deploy preview URLs are generated for every PR and are accessible.

### Phase 12: Release Preparation & Documentation
**Objective**
- Package the application for production, verify compliance, and hand over to operations.

**Scope**
- Final security header audit, accessibility audit report, SEO audit, performance benchmark, runbooks for feature‑flag toggles, and user‑testing sign‑off.

**Deliverables**
- `SECURITY.md` listing CSP, HSTS, X‑Content‑Type‑Options, and cookie settings.  
- Accessibility audit PDF (axe report).  
- SEO audit checklist with meta tag verification.  
- Performance report with Lighthouse scores.  
- Deployment runbook describing environment variables, rollback procedure, and monitoring dashboards.  
- Stakeholder sign‑off document confirming successful user testing with ≥ 5 customers and ≥ 2 staff members.

**Dependencies**
- Phase 11 (CI/CD) and Phase 10 (performance).  

**Exit Criteria**
- All audit reports meet acceptance criteria (WCAG 2.1 AA, Lighthouse ≥ 90, SEO tags present).  
- Production build deployed to the chosen CDN without errors.  
- Stakeholder sign‑off obtained and documented.

## 5. Critical Path
1. **Phase 3 (Core Architecture & Shared Contracts)** – all later features depend on typed API contracts and global stores.  
2. **Phase 4 (Authentication)** – required for protected routes, loyalty UI, and staff dashboard.  
3. **Phase 5 (Menu & Product Detail)** – the core customer journey; must be stable before cart and checkout.  
4. **Phase 6 (Cart & Checkout)** – integrates menu data, auth, and external payment flow; blocking for end‑to‑end tests.  
5. **Phase 10 (PWA & Performance)** – final Lighthouse thresholds cannot be met without earlier optimization work.

## 6. Launch Readiness Checklist
- [ ] **Code Quality**: Lint passes, TypeScript builds with no errors, unit test coverage ≥ 90 %.  
- [ ] **End‑to‑End Tests**: Cypress suite runs on CI and all critical flows succeed.  
- [ ] **Performance**: Lighthouse scores – Performance ≥ 90, Accessibility ≥ 95, Best Practices ≥ 90, SEO ≥ 85.  
- [ ] **Accessibility**: WCAG 2.1 AA audit completed with zero critical issues (axe report).  
- [ ] **SEO**: Meta tags, Open Graph, and JSON‑LD present on every public page; sitemap generated.  
- [ ] **PWA**: Manifest and service worker register without errors; offline fallback works.  
- [ ] **Internationalization**: Language toggle switches UI between English and Spanish; numbers/currency formatted per locale.  
- [ ] **Security**: CSP, HSTS, X‑Content‑Type‑Options headers verified via security scan; JWT stored securely.  
- [ ] **Observability**: Sentry SDK initialized, error events captured, and performance metrics sent to GA4.  
- [ ] **CI/CD**: Automated build, test, and deployment to Vercel (or Netlify) on every merge to `main`.  
- [ ] **Stakeholder Sign‑off**: User‑testing completed with ≥ 5 customers and ≥ 2 staff members; sign‑off documented.

### Key Frontend Components
1. **Hero Section** - Main landing area with call-to-action
2. **Content Sections** - Static content display
3. **Interactive Elements** - Form handling, animations
4. **Responsive Design** - Mobile-first approach

### Multipage Configuration
- **Is Multipage**: No
- Single page application

### No Backend Required
- All interactions are client-side only

### No Database Required
- No data persistence needed
- All content is static or hardcoded

## Deployment
- Can be deployed to any static hosting service:
  - GitHub Pages
  - Netlify
  - Vercel
  - AWS S3 + CloudFront

---
**Architecture Type**: Frontend-Only (Static)
**Framework**: REACT
**CSS Framework**: TAILWIND
**Generated by**: MUMMY Workflow Manager
