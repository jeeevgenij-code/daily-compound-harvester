import ccxt

class ExchangePluginManager:
    @staticmethod
    def get_exchange_client(exchange_name: str, api_key: str, api_secret: str):
        exchange_name = exchange_name.lower()
        if not hasattr(ccxt, exchange_name):
            raise ValueError(f"Биржа {exchange_name} не поддерживается библиотекой CCXT.")
        exchange_class = getattr(ccxt, exchange_name)
        # Создаём экземпляр клиента с ключами и основными опциями
        return exchange_class({
            'apiKey': api_key,
            'secret': api_secret,
            'enableRateLimit': True,
            'options': {'defaultType': 'future'}  # Поддержка фьючерсов по умолчанию
        })

    @staticmethod
    def fetch_user_portfolio(exchange_name: str, api_key: str, api_secret: str):
        client = ExchangePluginManager.get_exchange_client(exchange_name, api_key, api_secret)
        # В продакшне добавьте обработку ошибок сети и rate limit
        balance = client.fetch_balance()
        return {
            "free": balance.get('free', {}),
            "used": balance.get('used', {}),
            "total": balance.get('total', {}),
        }
