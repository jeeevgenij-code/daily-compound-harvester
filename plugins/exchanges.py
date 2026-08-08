from typing import List


class ExchangePlugin:
    supported_exchanges = ["binance", "bybit"]

    def list_supported(self) -> List[str]:
        return self.supported_exchanges


def get_supported_exchanges() -> List[str]:
    return ExchangePlugin().list_supported()
