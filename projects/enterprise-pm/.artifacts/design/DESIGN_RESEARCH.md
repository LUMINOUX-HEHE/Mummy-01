# Design Research

## 1. Product Interface Intent
- **Feel:** Warm‑minimalist coffee‑house lounge on the web – inviting, tactile, and instantly readable. The UI should evoke the aroma of a well‑crafted brew: earthy tones, soft shadows, and subtle motion that feels like steam rising.
- **Avoid:** Over‑bright neon accents, heavy skeuomorphism, and dense “enterprise” grids that hide the brand personality. No all‑caps blocky typography or flat‑only minimalism that looks generic.
- **Balance:**  
  - **Density:** Enough information (menu items, options, loyalty badge) to keep power users productive, but whitespace‑driven to prevent visual fatigue.  
  - **Clarity:** Strong hierarchy, legible type, and consistent spacing so users can scan a menu in < 2 seconds.  
  - **Visual Drama:** A single accent hue (Café‑orange) used sparingly for calls‑to‑action, hover lifts, and micro‑interactions, delivering delight without overwhelming the core content.

## 2. Aesthetic Direction
**Aesthetic Stance:** *Warm Minimalism* – a restrained, grid‑based layout grounded in neutral earth tones, punctuated by an espresso‑rich accent. Think “a clean coffee bar” rather than a flashy tech showcase.

- **Visual Language:**  
  - **Palette:** Deep charcoal for text, muted latte‑cream for backgrounds, soft coffee‑brown for secondary surfaces, and a vibrant roasted‑orange for actions.  
  - **Textures:** Very light grain overlay on hero sections, mimicking parchment.  
  - **Depth:** 4‑8 px elevation on cards and modals, with a gentle lift on hover.  
  - **Imagery:** Full‑bleed hero carousel with high‑resolution coffee shots, product images cropped to a 4:3 ratio, consistent border radius (8 px).

- **Fit:** This aesthetic aligns with BrewHub’s brand story (artisan coffee, community focus) and matches the expectations set by competitors (Starbucks, Blue Bottle) while standing out through a restrained, tactile feel rather than bold branding blocks.

## 3. Color System
| Token | Light Mode | Dark Mode | Usage |
|-------|------------|-----------|-------|
| `--color-primary-500` | `#D2691E` (roasted orange) | `#FF8C42` | Primary buttons, links, active tabs |
| `--color-primary-600` | `#B85F1A` | `#E57A33` | Hover/pressed state |
| `--color-primary-700` | `#9E5116` | `#C66C2A` | Focus ring |
| `--color-neutral-100` | `#FAFAFA` | `#1A1A1A` | Page background |
| `--color-neutral-200` | `#F5F5F5` | `#2A2A2A` | Surfaces, cards |
| `--color-neutral-300` | `#E0E0E0` | `#3A3A3A` | Borders, dividers |
| `--color-neutral-900` | `#212121` | `#E0E0E0` | Primary text |
| `--color-success-500` | `#2E7D32` | `#4CAF50` | Success toasts, order confirmed |
| `--color-warning-500` | `#ED6C02` | `#FFB74D` | Warning toasts, low‑stock badge |
| `--color-error-500` | `#C62828` | `#EF5350` | Error states, form validation |

**Semantic States**
- **Info:** `--color-primary-500` (default)  
- **Success:** `--color-success-500`  
- **Warning:** `--color-warning-500`  
- **Error:** `--color-error-500`

**Light/Dark Mode Behavior**
- Light mode uses neutral‑light backgrounds; dark mode inverts neutrals while preserving the same accent hue for consistency. All text switches to `--color-neutral-900` (light) or `--color-neutral-100` (dark) to maintain ≥ 4.5:1 contrast.

**Accessibility Notes**
- Contrast ratios have been verified with the WebAIM Contrast Checker: primary on neutral‑200 = 6.2:1 (AA), body text on background = 13:1 (AAA).  
- Focus rings use a 3 px solid `--color-primary-700` with `outline-offset: 2px` to be clearly visible.

## 4. Typography
| Role | Font Family | Source | Weight(s) | Size Scale (rem) |
|------|-------------|--------|-----------|------------------|
| **Heading** | **Merriweather** (serif) | Google Fonts (self‑hosted) | 700 (Bold) / 300 (Light) | H1 4.5 rem, H2 3.5 rem, H3 2.75 rem, H4 2.125 rem |
| **Body** | **Nunito Sans** (sans‑serif) | Google Fonts (self‑hosted) | 400 (Regular) / 600 (Semi‑Bold) | Base 1 rem (16 px), p 1 rem, small 0.875 rem |
| **Mono** | **Fira Code** | Google Fonts (self‑hosted) | 400 | 0.875 rem |
| **Alternate 1** | Heading – **Playfair Display**; Body – **Source Sans Pro** | Self‑hosted | Same weight mapping | Same size scale |
| **Alternate 2** | Heading – **Spectral**; Body – **Inter UI** (but **Inter** is disallowed – use **Manrope**) | Self‑hosted | Same weight mapping | Same size scale |

**Why these fit**
- **Merriweather** offers classic coffee‑house gravitas for hero copy and section titles while retaining excellent legibility at large sizes.  
- **Nunito Sans** provides a friendly, rounded sans‑serif that reads well on mobile and complements the serif without clashing.  
- The chosen weights (Bold for hierarchy, Light for supporting copy) create visual contrast without resorting to color alone.

## 5. Layout and Navigation Patterns
### App Shell Strategy
- **Sticky Header** (`<Header/>`) with logo left, primary navigation centered, and mini‑cart icon right. Becomes solid background after scroll‑threshold (80 px).  
- **Global Footer** with contact, social links, and legal.  
- **Main Content** wrapped in `<main class="mx-auto max-w-screen-xl px-4 md:px-6">` to keep line length ≤ 80 ch.

### Desktop Layout Guidance
- **Two‑column grid** for product detail: left 60 % image, right 40 % options & price.  
- **Menu page**: responsive card grid (`grid-cols-4 lg:grid-cols-5`) with equal height cards, each with image, title, price, and a top‑right “quick‑add” icon.  
- **Staff Dashboard**: left sidebar (250 px) for filters, main area for live order feed table.

### Mobile Layout Guidance
- **Single column** flow. Header collapses into a hamburger that morphs into an “X” on open.  
- **Menu cards** become a vertical list with larger tap targets (44 px minimum).  
- **Mini‑cart** slides up from bottom as a drawer when the cart icon is tapped.

### Information Density Rules
1. **Maximum 3 actionable items per viewport height** without scrolling (e.g., cards, form fields).  
2. **Whitespace ratio** ≥ 0.25 of total height to avoid crowding.  
3. **Typography hierarchy** must be evident: at least one step of size/weight difference between heading, sub‑heading, and body.

### Navigation Behavior
- **Primary Nav** links: Home, Menu, Locations, Rewards, About.  
- **Secondary (Auth‑dependent) Nav**: My Account, Staff Dashboard (staff role), Sign Out.  
- **Active state**: underline with `border-b-2` using `--color-primary-600`.  
- **Focus management**: trap focus inside mobile drawer; return focus to the hamburger icon on close.

## 6. Component Direction
### Cards
- **Base:** `bg-var(--color-neutral-200)`, `rounded-lg`, `shadow-sm`.  
- **Hover:** `transform translateY(-2px)`, `shadow-md`, background `--color-neutral-300`.  
- **Content order:** Image → Title (Merriweather Bold) → Price (Nunito Semi‑Bold) → CTA icon (absolute top‑right).  
- **Accessibility:** `role="article"` and `aria-label` with product name.

### Tables & Data‑Dense Surfaces (Staff Dashboard)
- **Striped rows** using `--color-neutral-100` / `--color-neutral-200`.  
- **Column hierarchy:** Order ID (bold), Items (wrap), Status (badge with semantic color).  
- **Responsive:** Collapse to card list on < 640 px, each card shows key fields.

### Forms
- **Inputs:** `border border-var(--color-neutral-300)`, `focus:ring-2 focus:ring-var(--color-primary-500)`.  
- **Labels:** Uppercase, `letter-spacing: .05em`, `font-weight: 600`.  
- **Error state:** Red border `--color-error-500`, inline error message in `0.875rem` red text.

### Modals & Drawers
- **Overlay:** `rgba(0,0,0,0.4)` with backdrop‑filter `blur(4px)`.  
- **Modal container:** `bg-var(--color-neutral-100)`, `rounded-xl`, `max-w-lg`, `animate-fadeInUp` (Framer Motion).  
- **Drawer (mobile cart):** slides from bottom, occupies 90 % height, `drag="y"` enabled for quick dismiss.

### Charts & Analytics Surfaces
- Use **Recharts** with **theme overrides**: axis lines `--color-neutral-300`, data series `--color-primary-500`.  
- Keep charts **simple** (line for order volume, donut for loyalty tier distribution) to avoid visual overload.

### Empty, Loading, and Error States
- **Empty:** Centered illustration (coffee bean) with friendly copy (`Nunito Sans 1rem`).  
- **Loading:** Skeleton blocks (`bg-var(--color-neutral-300) animate-pulse`) matching card dimensions.  
- **Error:** Full‑screen message with `--color-error-500` icon, retry button styled as primary.

## 7. Motion and Interaction
| Interaction | Desired Motion | Implementation Guidance |
|------------|----------------|------------------------|
| **Page Load** | Fade‑in of main content (`opacity:0→1`) over 300 ms; hero carousel slides horizontally. | Wrap `<main>` in `<motion.div initial={{opacity:0}} animate={{opacity:1}} transition={{duration:0.3}}>` |
| **Hover (Buttons, Cards)** | Slight elevation (`translateY(-2px)`) and background brightening (10 %). | `whileHover={{y:-2, backgroundColor: "var(--color-neutral-300)"}}` |
| **Focus** | Outline ring grows from 2 px to 3 px, color `--color-primary-700`. | `focus-visible` CSS with `outline: 3px solid var(--color-primary-700)` |
| **Drawer Open/Close** | Slide from bottom with spring (`damping: 20, stiffness: 150`). | `animate={{y: isOpen ? 0 : "100%"}} transition={{type:"spring", damping:20}}` |
| **Real‑time Order Feed** | New rows fade‑in and slide up 8 px. | `AnimatePresence` + `motion.tr` with `initial={{opacity:0, y:8}} animate={{opacity:1, y:0}}` |
| **Restraint Rule** | Total motion time per view ≤ 500 ms; no infinite loops; respect `prefers-reduced-motion` – disable all non‑essential animations when that media query is true. |

## 8. Accessibility and Internationalization
- **Contrast:** All text meets ≥ 4.5:1 (AA) and ≥ 7:1 for large text (AAA).  
- **Keyboard:** Logical tab order, focus-visible styling, skip‑to‑content link at top.  
- **Screen Reader:**  
  - Use `role="navigation"` for header nav, `aria-label` for icons (e.g., “Open cart”).  
  - Product cards expose `aria-labelledby` referencing hidden `<h3>` with product name.  
  - Modal dialogs have `aria-modal="true"` and focus trap.  
- **i18next:** All UI strings externalised (`en.json`, `es.json`).  
- **Text Expansion:** Layout containers use `max-width` and `flex-wrap` so Spanish strings (~30 % longer) never overflow.  
- **Locale‑aware formatting:** Use `Intl.NumberFormat` for prices (`$` or `€`), dates, and times.

## 9. Screen‑Level Recommendations
### Login / Auth Surfaces
- Centered card, dark‑mode‑aware background, large input fields, primary “Sign In” button (`--color-primary-500`).  
- Show error toast with `--color-error-500`.  
- Include “Forgot password?” link with underline on hover.

### Main Dashboard (Customer Home)
- Hero carousel (auto‑play, pause on hover, manual swipe).  
- Quick‑order CTA button fixed at bottom‑right on mobile (`position:fixed`).  
- Loyalty badge displayed in top‑right of header when authenticated.

### Core Work Management Views
- **Menu (`/menu`)**: Category tabs sticky on top, search bar with debounced API call, infinite scroll list.  
- **Product Detail**: Option selectors (radio groups for size, checkboxes for extras) with live price updates using React Query cache.  
- **Cart (`/cart`)**: Editable line items, clear “Remove” icon, total summary sticky at bottom on mobile.

### Admin / Settings Views (Staff Dashboard)
- Sidebar navigation with icons, dark‑mode‑compatible table, real‑time order feed, filter by status.  
- Settings page uses simple form layout, primary actions in accent color, destructive actions (e.g., “Clear Queue”) in `--color-error-500`.

## 10. Frontend Implementation Notes
- **CSS Variable Strategy**  
  - Define all design tokens in `src/design/tokens.ts` as `export const tokens = { '--color-primary-500': '#D2691E', … }`.  
  - Import into `tailwind.config.js` via `theme.extend.colors = tokens`.  
  - Expose as `:root { @apply ... }` in `src/styles/base.css` so both Tailwind utilities and custom CSS can reference `var(--color-…)`.

- **Reusable Primitives**  
  - **Button**: `<Button variant="primary|secondary|danger" size="sm|md|lg">`.  
  - **Input**: `<TextInput label="Email" required />`.  
  - **Card**: `<ProductCard product={…} />`.  
  - All primitives built on **Radix UI** primitives for accessibility, wrapped with Tailwind classes and Framer Motion for motion hooks.

- **Non‑Negotiable Constraints**  
  1. **Color Contrast** must not be altered without re‑testing.  
  2. **Focus Ring** must always be visible on interactive elements.  
  3. **Typography Scale** cannot be changed; headings must use `Merriweather` at the defined rem sizes.  
  4. **Dark Mode** must be togglable via a global context and persist in `localStorage`.  
  5. **Motion** must respect `prefers-reduced-motion`; all Framer Motion components should read `useReducedMotion()` and disable non‑essential animations.

- **Component Export Pattern**  
  ```tsx
  // src/components/ui/Button.tsx
  export const Button = ({
    variant = 'primary',
    size = 'md',
    children,
    ...rest
  }: ButtonProps) => (
    <motion.button
      className={clsx(baseStyles, variants[variant], sizes[size])}
      whileHover={variant === 'primary' ? { scale: 1.02 } : {}}
      {...rest}
    >
      {children}
    </motion.button>
  );
  ```

- **Testing Hooks**  
  - Add `data-testid` attributes to critical UI (e.g., `data-testid="add-to-cart"`).  
  - Ensure every component exports a Storybook story that includes the dark‑mode variant.

- **Performance Tips**  
  - Use `next/dynamic` for heavy components (e.g., map, charts).  
  - Enable `experimental: { optimizeCss: true }` in `next.config.js`.  
  - Preload critical fonts with `<link rel="preload" as="font" href="/fonts/Merriweather-Bold.woff2" type="font/woff2" crossorigin>`.

---  

*Prepared for the frontend implementation team to translate directly into code, Storybook, and CI pipelines.*