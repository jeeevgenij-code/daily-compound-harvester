import random

class AICompoundEngine:
    @staticmethod
    def calculate_optimal_compound(balance: float, risk_profile: str = "medium"):
        multipliers = {
            "low": 0.15,
            "medium": 0.30,
            "high": 0.50,
        }
        rate = multipliers.get(risk_profile, 0.30)
        compound_amount = balance * rate
        # Простейшая симуляция прироста — в реальности используйте модели/ML
        projected_growth = compound_amount * 0.045  # 4.5% ожидаемого роста для примера
        return {
            "current_balance": round(balance, 2),
            "risk_profile": risk_profile,
            "recommended_compound_usdt": round(compound_amount, 2),
            "projected_next_day_balance": round(balance + projected_growth, 2),
        }
