"""Unit & integration tests for the Multi-Agent Trip Planner engine."""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine.agents import TripOrchestrator
from engine.availability import check_attraction_availability, check_hotel_availability
from engine.customizer import customize_trip_plan, haversine_miles
from engine.link_resolver import clean_place_name, match_citation_url, sanitize_url
from engine.nearby_cities import (
    SPOT_TYPE_CATALOG,
    discover_nearby_city_spots,
    suggest_nearby_cities,
)
from engine.trip_math import (
    compute_effective_rating,
    estimate_trip_cost,
    normalize_brand,
    plan_bmw_x3_fuel_budget,
    recommend_trip_duration,
    select_best_fuel_stop,
)
from engine.vehicle_specs import (
    VEHICLE_CATALOG,
    _parse_tank_gallons_from_text,
    compute_safe_refuel_interval,
    lookup_vehicle_specs,
)


class TestFuelArbitrage(unittest.TestCase):
    def test_brand_aliases(self):
        self.assertEqual(normalize_brand("Sam Gas"), "Sam's Club Gas")
        self.assertEqual(normalize_brand("Mobbil"), "Mobil")
        self.assertEqual(normalize_brand("Murphy USA"), "Walmart Gas")
        self.assertEqual(normalize_brand("Costco Wholesale"), "Costco")

    def test_rejects_87_octane_always(self):
        res = select_best_fuel_stop([
            {"brand": "Costco", "name": "Costco", "grades": {"87": 2.75, "93": 3.55}},
            {"brand": "Sam Gas", "name": "Sam's", "grades": {"87": 2.70, "89": 3.48}},
        ])
        self.assertEqual(res["selected"]["brand"], "Costco")
        self.assertEqual(res["selected"]["octane"], 93)
        self.assertEqual(res["rejected_below_min_octane"], 2)

    def test_shell_top_tier_wins_within_20_cents(self):
        res = select_best_fuel_stop([
            {"brand": "Shell", "name": "Shell Exit 1", "grades": {"89": 3.59, "93": 3.65}},
            {"brand": "Costco", "name": "Costco", "grades": {"93": 3.50}},
            {"brand": "Walmart Gas", "name": "Walmart", "grades": {"89": 3.55}},
        ])
        self.assertEqual(res["selected"]["brand"], "Shell")
        self.assertEqual(res["selected"]["octane"], 93)
        self.assertFalse(res["price_override_triggered"])

    def test_costco_93_wins_when_shell_exceeds_20_cents(self):
        res = select_best_fuel_stop([
            {"brand": "Shell", "name": "Shell", "grades": {"89": 3.79, "93": 3.99}},
            {"brand": "Costco", "name": "Costco", "grades": {"93": 3.49}},
            {"brand": "Walmart Gas", "name": "Walmart", "grades": {"89": 3.59}},
        ])
        self.assertEqual(res["selected"]["brand"], "Costco")
        self.assertEqual(res["selected"]["octane"], 93)
        self.assertTrue(res["price_override_triggered"])

    def test_walmart_89_wins_via_price_override(self):
        res = select_best_fuel_stop([
            {"brand": "Shell", "name": "Shell", "grades": {"89": 3.85, "93": 4.10}},
            {"brand": "Walmart Gas", "name": "Walmart", "grades": {"89": 3.45}},
            {"brand": "Exxon", "name": "Exxon", "grades": {"89": 3.60}},
        ])
        self.assertEqual(res["selected"]["brand"], "Walmart Gas")
        self.assertEqual(res["selected"]["octane"], 89)
        self.assertTrue(res["price_override_triggered"])

    def test_shell_89_wins_when_shell_93_too_expensive_but_shell_89_within_20_cents(self):
        res = select_best_fuel_stop([
            {"brand": "Shell", "name": "Shell", "grades": {"89": 3.59, "93": 3.99}},
            {"brand": "Walmart Gas", "name": "Walmart", "grades": {"89": 3.50}},
        ])
        self.assertEqual(res["selected"]["brand"], "Shell")
        self.assertEqual(res["selected"]["octane"], 89)
        self.assertFalse(res["price_override_triggered"])

    def test_bmw_x3_30mpg_fuel_budget(self):
        fb = plan_bmw_x3_fuel_budget(
            one_way_miles=600,
            round_trip=True,
            local_miles=150,
            mpg=30.0,
            fallback_price_per_gal=3.60,
        )
        self.assertEqual(fb["total_miles"], 1350.0)
        self.assertEqual(fb["gallons_needed"], 45.0)
        self.assertAlmostEqual(fb["estimated_fuel_cost"], 162.0, places=2)


class TestRatingsDurationBudget(unittest.TestCase):
    def test_cross_platform_effective_rating_normalization(self):
        out = compute_effective_rating(
            platforms=[
                {"platform": "Google", "rating": 4.6, "scale": 5, "review_count": 1500},
                {"platform": "Hotels.com", "rating": 9.2, "scale": 10, "review_count": 700},
                {"platform": "TripAdvisor", "rating": 4.5, "scale": 5, "review_count": 900},
            ],
            recent_rating_5=4.7,
        )
        self.assertGreater(out["effective_rating"], 4.5)
        self.assertLessEqual(out["effective_rating"], 5.0)
        self.assertEqual(out["confidence"], "High")
        self.assertEqual(out["platform_count"], 3)

    def test_declining_trend_penalizes_score(self):
        base = [{"platform": "Google", "rating": 4.6, "scale": 5, "review_count": 800}]
        stable = compute_effective_rating(base, recent_trend="stable")
        declining = compute_effective_rating(base, recent_trend="declining")
        self.assertLess(declining["effective_rating"], stable["effective_rating"])

    def test_duration_recommendation_flags_rushed_road_trip(self):
        rec = recommend_trip_duration(mode="road", requested_days=3, one_way_drive_hours=10.5, must_see_spots=7)
        self.assertEqual(rec["verdict"], "too_rushed")
        self.assertGreater(rec["recommended_days"], 3)

    def test_budget_includes_free_breakfast_and_zero_hotel_parking(self):
        b = estimate_trip_cost(mode="road", nights=3, travelers=2, one_way_miles=600, vehicle_mpg=30.0, avg_fuel_price=3.60, free_breakfast_included=True)
        self.assertEqual(b["transportation_details"]["hotel_parking"], 0.0)
        self.assertGreater(b["breakfast_savings_applied"], 0.0)
        self.assertGreater(b["total_expected"], b["total_low"])
        self.assertLess(b["total_expected"], b["total_high"])


class TestMultiAgentOrchestrator(unittest.TestCase):
    def test_road_orchestrator_runs_all_8_agents(self):
        events = []
        orch = TripOrchestrator(force_demo=True)
        plan = orch.execute(
            {"mode": "road", "origin": "Dallas, TX", "destination": "Santa Fe, NM", "days": 4, "travelers": 2},
            emit=lambda ev, data: events.append(ev),
        )
        self.assertEqual(len(plan["agent_runs"]), 8)
        for aid, meta in plan["agent_runs"].items():
            self.assertEqual(meta["status"], "completed", f"Agent {aid} failed: {meta.get('error')}")
        self.assertIn("plan_complete", events)

    def test_flight_orchestrator_runs_all_8_agents(self):
        orch = TripOrchestrator(force_demo=True)
        plan = orch.execute({"mode": "flight", "origin": "Austin, TX", "destination": "Seattle, WA", "days": 4, "travelers": 2})
        self.assertEqual(len(plan["agent_runs"]), 8)
        self.assertEqual(plan["results"]["cost-estimator-agent"]["requested_budget"]["mode"], "flight")
        self.assertIn("customization", plan)


class TestInteractiveMapAndCustomizer(unittest.TestCase):
    def test_haversine_distance_sanity(self):
        # Dallas to Santa Fe straight-line is roughly ~560-570 miles
        d = haversine_miles(32.7767, -96.7970, 35.6870, -105.9378)
        self.assertIsNotNone(d)
        self.assertTrue(530 <= d <= 600, f"Unexpected Dallas->Santa Fe distance: {d}")

    def test_switching_hotel_changes_distances_breakfast_and_cost(self):
        plan = TripOrchestrator(force_demo=True).execute(
            {"mode": "road", "origin": "Dallas, TX", "destination": "Santa Fe, NM", "days": 4, "travelers": 2}
        )
        base_cust = customize_trip_plan(plan, selected_hotel_name="El Rey Court")
        lodge_cust = customize_trip_plan(plan, selected_hotel_name="Hotel Glorieta (formerly The Lodge at Santa Fe)")

        # Hotel Glorieta is closer to Santa Fe Plaza than El Rey Court, and has no free breakfast
        plaza_base = next(s for s in base_cust["spots"] if "Plaza" in s["name"])
        plaza_lodge = next(s for s in lodge_cust["spots"] if "Plaza" in s["name"])
        self.assertLess(plaza_lodge["distance_from_hotel_miles"], plaza_base["distance_from_hotel_miles"])
        self.assertGreater(base_cust["budget"]["breakfast_savings_applied"], 0.0)
        self.assertEqual(lodge_cust["budget"]["breakfast_savings_applied"], 0.0)
        self.assertGreater(lodge_cust["budget"]["total_expected"], base_cust["budget"]["total_expected"])
        # Itinerary mentions selected hotel
        self.assertTrue(any("Hotel Glorieta" in d["title"] for d in lodge_cust["custom_itinerary_days"]))

    def test_scenic_route_option_updates_mileage_fuel_and_waypoints(self):
        plan = TripOrchestrator(force_demo=True).execute(
            {"mode": "road", "origin": "Dallas, TX", "destination": "Santa Fe, NM", "days": 4, "travelers": 2}
        )
        fast = customize_trip_plan(plan, selected_route_option_id="fastest")
        scenic = customize_trip_plan(plan, selected_route_option_id="scenic")

        self.assertGreater(scenic["active_route_option"]["one_way_miles"], fast["active_route_option"]["one_way_miles"])
        self.assertGreater(scenic["fuel_budget"]["gallons_needed"], fast["fuel_budget"]["gallons_needed"])
        self.assertGreater(scenic["fuel_budget"]["estimated_fuel_cost"], fast["fuel_budget"]["estimated_fuel_cost"])
        self.assertGreaterEqual(len(scenic["active_route_option"]["waypoints"]), 6)

    def test_spot_selection_updates_tickets_and_custom_itinerary(self):
        plan = TripOrchestrator(force_demo=True).execute(
            {"mode": "road", "origin": "Dallas, TX", "destination": "Santa Fe, NM", "days": 4, "travelers": 2}
        )
        all_spots = [s["name"] for s in plan["results"]["route-stopover-agent"]["spots_to_visit"]]
        two_free_spots = ["Canyon Road Arts District", "Turquoise Trail & Madrid Scenic Byway"]

        cust_all = customize_trip_plan(plan, selected_spot_names=all_spots)
        cust_two = customize_trip_plan(plan, selected_spot_names=two_free_spots)

        self.assertEqual(cust_two["selections"]["selected_spot_count"], 2)
        self.assertEqual(cust_two["budget"]["items"]["attractions"], 0.0)
        self.assertGreater(cust_all["budget"]["items"]["attractions"], 0.0)
        self.assertLess(cust_two["budget"]["total_expected"], cust_all["budget"]["total_expected"])

    def test_mexican_and_mediterranean_with_user_feedback_present(self):
        for mode, origin, dest in [("road", "Dallas, TX", "Santa Fe, NM"), ("flight", "Austin, TX", "Seattle, WA")]:
            plan = TripOrchestrator(force_demo=True).execute(
                {"mode": mode, "origin": origin, "destination": dest, "days": 4, "travelers": 2}
            )
            rests = plan["customization"]["restaurants"]
            groups = {r["cuisine_group"] for r in rests}
            self.assertIn("Mexican", groups, f"Missing Mexican option in {mode} mode")
            self.assertIn("Mediterranean", groups, f"Missing Mediterranean option in {mode} mode")
            for r in rests:
                self.assertTrue(r.get("user_feedback_summary"), f"Missing user_feedback_summary on {r['name']}")
                self.assertTrue(r.get("booking_links"), f"Missing booking_links on {r['name']}")

    def test_hotel_availability_and_prefilled_booking_links(self):
        avail = check_hotel_availability(
            hotel={"name": "El Rey Court", "nightly_rate": 188.0, "official_booking_url": "https://www.elreycourt.com/"},
            destination="Santa Fe, NM",
            start_date="2026-05-15",
            nights=3,
            travelers=2,
            rooms=1,
        )
        self.assertEqual(avail["checkin_date"], "2026-05-15")
        self.assertEqual(avail["checkout_date"], "2026-05-18")
        providers = [l["provider"] for l in avail["booking_links"]]
        self.assertIn("Official Website", providers)
        self.assertIn("Google Hotels", providers)
        self.assertIn("Hotels.com", providers)
        self.assertIn("Booking.com", providers)
        hotels_com = next(l["url"] for l in avail["booking_links"] if l["provider"] == "Hotels.com")
        self.assertIn("startDate=2026-05-15", hotels_com)
        self.assertIn("endDate=2026-05-18", hotels_com)
        self.assertIn("adults=2", hotels_com)

    def test_attraction_closed_day_detection_and_smart_avoidance(self):
        # 2026-05-19 is a Tuesday; Georgia O'Keeffe Museum closes Tuesdays & Wednesdays
        closed_spot = {
            "name": "Georgia O'Keeffe Museum & Railyard Market",
            "closed_days": ["Tuesday", "Wednesday"],
            "hours": "Thu–Mon 10:00 AM – 5:00 PM",
            "timed_entry_required": True,
            "ticket_estimate": 22.0,
            "official_booking_url": "https://www.okeeffemuseum.org/visit/",
        }
        av = check_attraction_availability(
            spot=closed_spot,
            destination="Santa Fe, NM",
            target_date_str="2026-05-19",
            scheduled_day_num=2,
            trip_start_date="2026-05-18",
            trip_days=4,
        )
        self.assertFalse(av["is_open"])
        self.assertEqual(av["severity"], "danger")
        self.assertIn("Tuesday", av["status"])
        self.assertIsNotNone(av["alternate_open_day"])
        self.assertTrue(any(l["url"] == "https://www.okeeffemuseum.org/visit/" for l in av["booking_links"]))

        # When trip runs Mon May 18 -> Thu May 21 (Day 2 = Tue, Day 3 = Wed, Day 4 = Thu),
        # and Mon May 18 -> Fri May 22 (Day 2 = Tue, Day 3 = Wed, Day 4 = Thu [open!]),
        # customizer should automatically assign O'Keeffe Museum to Day 4 (Thursday)!
        plan = TripOrchestrator(force_demo=True).execute(
            {"mode": "road", "origin": "Dallas, TX", "destination": "Santa Fe, NM", "start_date": "2026-05-18", "days": 5, "travelers": 2}
        )
        okeeffe = next(s for s in plan["customization"]["spots"] if "O'Keeffe" in s["name"])
        self.assertEqual(okeeffe["scheduled_day"], 4)
        self.assertTrue(okeeffe["availability"]["is_open"])


class TestCustomizableVehicleAndCuisines(unittest.TestCase):
    def test_tank_capacity_text_parser(self):
        self.assertEqual(_parse_tank_gallons_from_text("Fuel capacity: 14.5 US gal (55 L)"), 14.5)
        self.assertEqual(_parse_tank_gallons_from_text("The fuel tank capacity is 65 L."), 17.2)
        self.assertEqual(_parse_tank_gallons_from_text("Standard 18.8 gallons tank"), 18.8)

    def test_vehicle_catalog_and_offline_lookup(self):
        self.assertGreaterEqual(len(VEHICLE_CATALOG), 20)
        specs = lookup_vehicle_specs("Toyota RAV4 Hybrid", use_live=False, allow_network=False)
        self.assertEqual(specs["tank_gallons"], 14.5)
        self.assertEqual(specs["typical_mpg"], 40.0)
        self.assertEqual(specs["recommended_min_octane"], 87)
        self.assertEqual(specs["full_tank_range_miles"], 580.0)
        self.assertEqual(specs["safe_refuel_interval_miles"], compute_safe_refuel_interval(14.5, 40.0))

        # Strips model year gracefully when matching catalog
        yr_specs = lookup_vehicle_specs("2025 Honda CR-V", use_live=False, allow_network=False)
        self.assertEqual(yr_specs["tank_gallons"], 14.0)

    def test_custom_vehicle_mileage_tank_and_87_octane_flow(self):
        plan = TripOrchestrator(force_demo=True).execute({
            "mode": "road",
            "origin": "Dallas, TX",
            "destination": "Santa Fe, NM",
            "days": 4,
            "travelers": 2,
            "vehicle_name": "Toyota RAV4 Hybrid",
            "mpg": 42.0,
            "tank_gallons": 14.5,
            "min_octane": 87,
        })
        fb = plan["customization"]["fuel_budget"]
        self.assertEqual(fb["vehicle"], "Toyota RAV4 Hybrid")
        self.assertEqual(fb["mpg"], 42.0)
        self.assertEqual(fb["tank_gallons"], 14.5)
        self.assertAlmostEqual(fb["full_tank_range_miles"], 609.0, places=1)
        # With min_octane=87, Regular 87 is allowed and wins cheaper than 89/93
        first_stop = plan["results"]["fuel-optimizer-agent"]["stops"][0]["selected"]
        self.assertEqual(first_stop["octane"], 87)
        self.assertIn("Toyota RAV4 Hybrid", plan["results"]["fuel-optimizer-agent"]["policy_summary"])
        self.assertIn("Toyota RAV4 Hybrid", plan["customization"]["custom_itinerary_days"][0]["blocks"][0]["activity"])

    def test_custom_cuisines_and_dietary_preferences(self):
        plan = TripOrchestrator(force_demo=True).execute({
            "mode": "road",
            "origin": "Dallas, TX",
            "destination": "Santa Fe, NM",
            "days": 4,
            "travelers": 2,
            "cuisines": ["Italian", "Thai", "Korean"],
            "dietary_options": ["Chicken", "Vegetarian (Veg)", "Seafood"],
        })
        rests = plan["customization"]["restaurants"]
        groups = {r["cuisine_group"] for r in rests}
        self.assertIn("Italian", groups)
        self.assertIn("Thai", groups)
        self.assertIn("Korean", groups)
        self.assertEqual(plan["customization"]["preferences"]["cuisines"], ["Italian", "Thai", "Korean"])
        self.assertEqual(plan["customization"]["preferences"]["dietary_options"], ["Chicken", "Vegetarian (Veg)", "Seafood"])


class TestVerifiedLinksAndResolver(unittest.TestCase):
    def test_sanitize_and_citation_matching(self):
        self.assertIsNone(sanitize_url("https://vertexaisearch.cloud.google.com/grounding-api-redirect/abc"))
        self.assertIsNone(sanitize_url("https://www.yelp.com/biz/foo", allow_aggregators=False))
        self.assertEqual(sanitize_url("www.elreycourt.com/"), "https://www.elreycourt.com/")
        self.assertEqual(clean_place_name("Indian Oven (Amarillo Stopover Lunch)"), "Indian Oven")
        self.assertEqual(clean_place_name("Palo Duro Canyon Overlook (En-Route Detour)"), "Palo Duro Canyon Overlook")

        matched = match_citation_url(
            "Paper Dosa",
            [
                {"title": "TripAdvisor reviews", "url": "https://www.tripadvisor.com/paper-dosa"},
                {"title": "Paper Dosa Official Site", "url": "https://paper-dosa.com/"},
            ],
        )
        self.assertEqual(matched, "https://paper-dosa.com/")

    def test_demo_road_links_are_actual_and_accurate(self):
        plan = TripOrchestrator(force_demo=True).execute(
            {"mode": "road", "origin": "Dallas, TX", "destination": "Santa Fe, NM", "days": 4, "travelers": 2}
        )
        cust = plan["customization"]
        # Hotel Glorieta (rebranded from The Lodge at Santa Fe) has actual URL
        glorieta = next(h for h in cust["hotels"] if "Glorieta" in h["name"])
        self.assertEqual(glorieta["availability"]["booking_links"][0]["url"], "https://www.hotelglorietasantafe.com/")
        # Hotels.com uses separate destination + hotelName; Google Hotels uses checkin/checkout params
        hc = next(l["url"] for l in glorieta["availability"]["booking_links"] if l["provider"] == "Hotels.com")
        gh = next(l["url"] for l in glorieta["availability"]["booking_links"] if l["provider"] == "Google Hotels")
        self.assertIn("hotelName=", hc)
        self.assertIn("destination=Santa+Fe", hc)
        self.assertIn("&checkin=", gh)

        # Amarillo stopover restaurant must NOT search Santa Fe & must use actual official URL
        indian_oven = next(r for r in cust["restaurants"] if "Indian Oven" in r["name"])
        self.assertEqual(indian_oven["booking_links"][0]["url"], "https://www.indian-oven.com/")
        yelp_link = next(l["url"] for l in indian_oven["booking_links"] if l["provider"] == "Yelp")
        self.assertIn("find_loc=Amarillo", yelp_link)
        self.assertNotIn("Santa+Fe", yelp_link)
        # Walk-in restaurants must NOT have bogus OpenTable search links
        for r in cust["restaurants"]:
            if not r.get("accepts_opentable"):
                self.assertFalse(any(l["provider"] == "OpenTable" for l in r["booking_links"]))

        # Free parks/overlooks must NOT show paid Viator search links; Palo Duro has direct parkId=1200105
        palo = next(s for s in cust["spots"] if "Palo Duro" in s["name"])
        self.assertIn("parkId=1200105", palo["availability"]["booking_links"][0]["url"])
        self.assertFalse(any(l["provider"] == "Viator" for l in palo["availability"]["booking_links"]))
        meow = next(s for s in cust["spots"] if "Meow Wolf" in s["name"])
        self.assertEqual(meow["availability"]["booking_links"][0]["url"], "https://meowwolf.com/visit/santa-fe")

    def test_demo_flight_links_are_actual_and_accurate(self):
        plan = TripOrchestrator(force_demo=True).execute(
            {"mode": "flight", "origin": "Austin, TX", "destination": "Seattle, WA", "days": 4, "travelers": 2}
        )
        cust = plan["customization"]
        kerry = next(s for s in cust["spots"] if "Kerry Park" in s["name"])
        self.assertEqual(kerry["availability"]["booking_links"][0]["url"], "https://www.seattle.gov/parks/find/parks/kerry-park")
        self.assertFalse(any(l["provider"] == "Viator" for l in kerry["availability"]["booking_links"]))
        rainier = next(s for s in cust["spots"] if "Rainier" in s["name"])
        self.assertEqual(rainier["availability"]["booking_links"][0]["url"], "https://www.nps.gov/mora/index.htm")
        ferry = next(s for s in cust["spots"] if "Bainbridge" in s["name"])
        self.assertIn("route=sea-bi", ferry["availability"]["booking_links"][0]["url"])
        fogon = next(r for r in cust["restaurants"] if "Fogón" in r["name"])
        self.assertEqual(fogon["booking_links"][0]["url"], "https://www.fogonseattle.com/")

    def test_epa_verify_link_has_no_broken_powersearch_param(self):
        specs = lookup_vehicle_specs("BMW X3", use_live=False, allow_network=False)
        for lnk in specs["verify_links"]:
            self.assertNotIn("PowerSearch.do", lnk["url"])


class TestNearbyCitiesAndPhoneNavLinks(unittest.TestCase):
    def test_suggest_nearby_cities_returns_concrete_named_cities(self):
        sf_cities = suggest_nearby_cities("Santa Fe, NM")
        sf_names = [c["city"] for c in sf_cities]
        self.assertIn("Taos, NM", sf_names)
        self.assertIn("Albuquerque, NM", sf_names)
        self.assertIn("Los Alamos, NM", sf_names)

        sea_cities = suggest_nearby_cities("Seattle, WA")
        sea_names = [c["city"] for c in sea_cities]
        self.assertIn("Tacoma, WA", sea_names)
        self.assertIn("Leavenworth, WA", sea_names)
        self.assertGreaterEqual(len(SPOT_TYPE_CATALOG), 5)

    def test_discover_nearby_city_spots_filters_by_spot_types_with_real_urls(self):
        res = discover_nearby_city_spots(
            nearby_city="Taos, NM",
            spot_types=["museums", "heritage"],
            destination="Santa Fe, NM",
            allow_network=False,
        )
        self.assertEqual(res["nearby_city"], "Taos, NM")
        spots = res["spots"]
        self.assertGreaterEqual(len(spots), 2)
        for sp in spots:
            self.assertIn(sp["spot_type"], ("museums", "heritage"))
            self.assertTrue(sp["added_from_nearby_city"])
            self.assertTrue(sp["official_booking_url"].startswith("https://"))

        # Scenic drives filter returns Rio Grande Gorge Bridge
        scenic_res = discover_nearby_city_spots(
            nearby_city="Taos, NM",
            spot_types=["scenic_drives"],
            destination="Santa Fe, NM",
            allow_network=False,
        )
        self.assertTrue(any("Rio Grande Gorge" in s["name"] for s in scenic_res["spots"]))

    def test_adding_nearby_city_spots_clusters_same_city_and_updates_phone_links(self):
        # 5-day trip starting Thu May 14, 2026 -> Day 2 = Fri, Day 3 = Sat, Day 4 = Sun (all open for Taos!)
        plan = TripOrchestrator(force_demo=True).execute({
            "mode": "road",
            "origin": "Dallas, TX",
            "destination": "Santa Fe, NM",
            "start_date": "2026-05-14",
            "days": 5,
            "travelers": 2,
        })
        taos_data = discover_nearby_city_spots(
            nearby_city="Taos, NM",
            spot_types=["museums", "scenic_drives", "heritage"],
            destination="Santa Fe, NM",
            allow_network=False,
        )
        taos_spots = taos_data["spots"]
        plan["results"]["route-stopover-agent"]["spots_to_visit"].extend(taos_spots)
        selected_names = list(plan["customization"]["selections"]["selected_spot_names"]) + [
            s["name"] for s in taos_spots
        ]
        cust = customize_trip_plan(plan, selected_spot_names=selected_names)

        # Nearby-city spots (even >75 road miles away) must NOT be treated as Day 1 en-route stopovers
        enriched_taos = [s for s in cust["spots"] if s.get("nearby_city") == "Taos, NM"]
        self.assertEqual(len(enriched_taos), len(taos_spots))
        for sp in enriched_taos:
            self.assertFalse(sp["is_en_route"])
            self.assertTrue(sp["is_nearby_city"])
            self.assertIn(sp["scheduled_day"], (2, 3, 4))

        # All open Taos spots cluster onto the SAME exploration day!
        taos_days = {sp["scheduled_day"] for sp in enriched_taos}
        self.assertEqual(len(taos_days), 1)
        taos_day = next(iter(taos_days))

        # Verify separate Phone Google Maps Links: Outbound, Each Stay Day (Days 2, 3, 4), and Return Trip!
        nav = cust["navigation_links"]
        self.assertEqual(nav["outbound"]["leg_type"], "outbound")
        self.assertIn("https://www.google.com/maps/dir/?api=1", nav["outbound"]["google_maps_url"])
        self.assertIn("origin=Dallas", nav["outbound"]["google_maps_url"])
        self.assertIn("El+Rey+Court", nav["outbound"]["google_maps_url"])

        daily = nav["daily_itineraries"]
        self.assertEqual([d["day"] for d in daily], [2, 3, 4])
        for d in daily:
            self.assertIn("https://www.google.com/maps/dir/?api=1", d["google_maps_url"])
            self.assertIn("origin=El+Rey+Court", d["google_maps_url"])
            self.assertIn("destination=El+Rey+Court", d["google_maps_url"])

        taos_leg = next(d for d in daily if d["day"] == taos_day)
        self.assertEqual(taos_leg["nearby_city"], "Taos, NM")
        self.assertIn("Taos+Pueblo", taos_leg["google_maps_url"])

        ret = nav["return_trip"]
        self.assertEqual(ret["leg_type"], "return")
        self.assertEqual(ret["day"], 5)
        self.assertIn("origin=El+Rey+Court", ret["google_maps_url"])
        self.assertIn("destination=Dallas", ret["google_maps_url"])
        self.assertIn("Outbound:", nav["combined_phone_pack_text"])
        self.assertIn("Return Trip:", nav["combined_phone_pack_text"])

        # Every custom itinerary day also exposes its own google_maps_url
        for day_obj in cust["custom_itinerary_days"]:
            self.assertTrue(day_obj["google_maps_url"].startswith("https://www.google.com/maps/dir/?api=1"))

    def test_separate_phone_google_maps_links_flight_mode(self):
        plan = TripOrchestrator(force_demo=True).execute({
            "mode": "flight",
            "origin": "Austin, TX",
            "destination": "Seattle, WA",
            "start_date": "2026-06-12",
            "days": 4,
            "travelers": 2,
        })
        nav = plan["customization"]["navigation_links"]
        self.assertIn("Seattle-Tacoma", nav["outbound"]["google_maps_url"])
        self.assertEqual([d["day"] for d in nav["daily_itineraries"]], [2, 3])
        self.assertIn("Seattle-Tacoma", nav["return_trip"]["google_maps_url"])


if __name__ == "__main__":
    unittest.main()
