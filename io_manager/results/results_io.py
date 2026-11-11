"""ResultsIO: prints the full assessment the Logic Manager returns for one search."""

from ..core.base_io import BaseIO
from ..formatting.formatter import Formatter


class ResultsIO(BaseIO):
    """Display of one search result."""

    def show_result(self, result: dict, window: tuple[str, str]):
        """Print the full assessment for one search."""
        money = Formatter.money
        print("\n" + self.LINE)
        print(f"Outcome: {result['label']}   (confidence {result['confidence']:.2f})")
        print(f"Flats matched: {result['match_count']} sales, {window[0]} to {window[1]}")
        print(self.LINE)

        price = result["price_range"]
        if price:
            # p25 to p75 is the middle half of prices, so outliers are left out
            print(f"Price range: {money(price['p25'])} to {money(price['p75'])} "
                  f"(middle half), median {money(price['median'])}")
            print(f"Full range: {money(price['min'])} to {money(price['max'])}; "
                  f"per sqm {money(price['per_sqm_p25'])} to {money(price['per_sqm_p75'])}")
        elif result["match_count"] > 0:
            print("Price range withheld: too few matching sales to be a reliable benchmark.")

        profile = result["profile"]
        if profile:
            print(f"\nTypical flat: {profile['common_flat_type']} {profile['common_flat_model']} in {profile['common_town']}, "
                  f"{profile['median_floor_area_sqm']:g} sqm, {profile['median_lease_years']:g} years lease left, "
                  f"storey {profile['typical_storey_band']}")
            sale = profile["representative"]
            print(f"Representative sale: Blk {sale['block']} {sale['street_name']}, {sale['storey_range']}, "
                  f"{sale['floor_area_sqm']:g} sqm, {sale['remaining_lease']}, "
                  f"{money(sale['resale_price'])} ({sale['month']})")
            if profile["summary"]:
                print(profile["summary"])

        binding = result["binding_constraint"]
        if binding:
            print(f"\nLimiting requirement: {binding['criterion']}")
            print(binding["explanation"])
            if binding["matches_if_relaxed"] is not None:
                print(f"Dropping it alone would give {binding['matches_if_relaxed']} matching sales.")

        if result["shortfall"]:
            print(f"Budget shortfall: about {money(result['shortfall'])} below typical prices for the rest of your criteria.")

        if result["relaxation_triggered"] and result["relaxation"]:
            print("\nMatches if each requirement were dropped on its own:")
            for item in result["relaxation"]:
                print(f"  - {item['criterion']}: {item['matches_if_relaxed']}")

        for heading, key in (("Pros", "pros"), ("Trade-offs", "cons")):
            if result[key]:
                print(f"\n{heading}:")
                for item in result[key]:
                    print(f"  - {item['point']} [{item['figure']}]")

        if result["reasoning"]:
            print("\n" + result["reasoning"])

        for text in result["flags"] + result["caveats"]:
            print(f"\nNote: {text}")

        print("\n" + self.DISCLAIMER)
