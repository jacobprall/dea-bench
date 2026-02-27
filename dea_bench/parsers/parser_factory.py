from dea_bench.parsers.base_parser import BaseParser
from dea_bench.parsers.generic_parser import GenericParser


class ParserFactory:
    @staticmethod
    def get_parser(environment: str, **kwargs) -> BaseParser:
        """Return the appropriate parser for the given environment.

        All DEA-Bench environments currently use the generic parser.
        The factory exists so environment-specific parsers can be added later
        (e.g., an Airflow-aware parser that understands DAG test output).
        """
        return GenericParser(**kwargs)
