# Trip Planner Scoring, Filtering & Fuel Arbitrage Rules

## 1. BMW X3 (30 MPG) Fuel Station Selection Policy

- **Vehicle Profile**: BMW X3, average **30 MPG**, ~17.2-gallon tank (~516 mi max theoretical range; plan safe refuel stops every **320–380 miles** so the tank never drops below ~25%).
- **Preferred Brands (Strict Order)**:
  1. **Shell** *(Top Tier)*
  2. **Costco** *(Top Tier — membership required)*
  3. **Walmart Gas** *(includes Murphy USA)*
  4. **Sam's Club Gas** *(membership required)*
  5. **Mobil** *(Top Tier)*
  6. **Exxon** *(Top Tier)*
- **Octane & Price Arbitrage Rules**:
  - **Minimum Octane**: **89 (Midgrade)**. Never recommend 87 Regular.
  - **Brand-Specific Target Grade**:
    - **Costco**: Prefer **91 or 93 (Premium)** (lower warehouse price; Costco typically skips 89).
    - **Shell**: Prefer **91 or 93 (Top Tier V-Power)** when within `$0.20/gal` of cheapest qualifying `>= 89` fuel, or **Shell 89** if Shell 91/93 exceeds the spread while Shell 89 stays within `$0.20/gal`.
    - **Walmart Gas, Sam's Club Gas, Mobil, Exxon**: Prefer **89 (Midgrade)** where available; fallback to **91/93** only if 89 is not offered.
  - **`$0.20/gal` Price Override Rule**:
    - Find `min_price`, the lowest price per gallon among all candidate stations offering `>= 89` octane at that stop.
    - Any station/grade (`>= 89`) within **`<= $0.20/gal`** of `min_price` qualifies to compete by brand preference order (`Shell > Costco > Walmart Gas > Sam's Club Gas > Mobil > Exxon`).
    - If a higher-preference brand costs **more than `$0.20/gal`** above `min_price`, **override brand preference** and select the highest-preference qualifying station within `$0.20/gal` (or the cheapest `>= 89` station outright).

## 2. Hotel Qualification Checklist (ALL Required)

Every shortlisted hotel must satisfy:
1. **Star Tier**: **3-star or higher** (3★, 3.5★, 4★, 4.5★, 5★).
2. **Reviews**: Strong recent ratings (target Effective Rating >= 4.2/5.0).
3. **Ambiance**: Inviting, clean, well-maintained atmosphere (modern, boutique, or upscale lodge/resort vibe — flag dated/worn properties).
4. **Dining**: **Free breakfast OR an on-site restaurant included** at the property.
5. **Heated Swimming Pool**: Explicitly verify the pool is **heated** (indoor heated or year-round heated outdoor; warn if seasonal/unheated or under renovation!).
6. **Included Parking**: Explicitly verify **free self-parking** (no hidden `$30+/night` garage/valet fees).
7. **Free Wi-Fi**: Complimentary Wi-Fi in rooms and public areas.

## 3. Culinary & Dining Checklist

Prioritize restaurants with strong recent reviews that offer genuine options across **all three** where possible (or pair complementary nearby restaurants so every day covers all three):
- **Chicken** dishes (grilled, tandoori, curry, roasted, biryani, etc.)
- **Vegetarian (Veg)** dishes (paneer, dal, roasted veg, plant-forward mains — not just side salads!)
- **Goat meat** dishes (Hyderabadi/Indian mutton/goat curry & biryani, Nepali khasi, Caribbean curry goat, Mexican birria de chivo, Middle Eastern/Mediterranean braised goat, Ethiopian/East African goat tibs/stew).

## 4. Cross-Platform Effective Rating Formula

Implemented deterministically in `scripts/trip_math.py`:
- Normalize each platform score to a 5.0 scale (`Hotels.com` / `Booking.com` 10-point scores divided by 2).
- Platform credibility weights: Google (`1.00`), TripAdvisor (`0.95`), Hotels.com (`0.95`), Booking.com (`0.95`), Expedia (`0.90`), AllTrails (`0.90`), Yelp (`0.85`).
- Volume weight: `log10(review_count + 10)`.
- Bayesian shrinkage toward `4.0` (`prior_weight = 1.5`) so low-review outliers cannot dominate high-volume favorites.
- Recency blend: `70%` multi-platform Bayesian baseline + `30%` recent (last 6–12 months) rating (or directional sentiment adjustment for improving/declining recent reviews).
