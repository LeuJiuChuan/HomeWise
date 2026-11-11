from data_manager.analysis.stats_calculator import StatsCalculator
from data_manager.dataset.transaction_dataset import TransactionDataset
from data_manager.search.search_criteria import SearchCriteria


class RelaxationAnalyser:
    """Counts the matches there would be if each criterion alone were dropped.

    Association: it uses a dataset and a calculator that are created elsewhere.
    """

    def __init__(self, dataset: TransactionDataset, calculator: StatsCalculator):
        self._dataset = dataset
        self._calculator = calculator

    def report(self, criteria: SearchCriteria, names: list[str]) -> list[dict]:
        firm = criteria.firm
        report = []
        for name in names:
            result = self._calculator.compute(self._dataset.filter(criteria, skip=name))
            report.append({
                "criterion": name,
                "firm": name in firm,
                "matches_if_relaxed": result.count,
                "median_price": result.get("price", {}).get("median"),
                "median_lease_years": result.get("median_lease_years"),
                "median_floor_area_sqm": result.get("median_floor_area_sqm"),
                "typical_storey_band": result.get("typical_storey_band"),
            })
        return report
