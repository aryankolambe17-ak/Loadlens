from dataclasses import dataclass


class HouseholdValidationError(ValueError):
    pass


@dataclass(frozen=True)
class Appliance:
    name: str
    power_watts: float
    quantity: int
    hours_per_day: float
    days_per_month: float

    def __post_init__(self):
        if not self.name.strip():
            raise HouseholdValidationError("Every appliance requires a name")
        if self.power_watts <= 0 or self.quantity < 1:
            raise HouseholdValidationError("Power and quantity must be positive")
        if not 0 <= self.hours_per_day <= 24:
            raise HouseholdValidationError("Hours per day must be between 0 and 24")
        if not 0 <= self.days_per_month <= 31:
            raise HouseholdValidationError("Days per month must be between 0 and 31")

    @property
    def monthly_kwh(self):
        return self.power_watts * self.quantity * self.hours_per_day * self.days_per_month / 1000


def calculate_slab_cost(kwh, slabs):
    if kwh < 0:
        raise HouseholdValidationError("Energy cannot be negative")
    if not slabs:
        raise HouseholdValidationError("At least one tariff slab is required")
    ordered = sorted(slabs, key=lambda item: item["up_to_kwh"])
    remaining = kwh
    previous = 0.0
    cost = 0.0
    for slab in ordered:
        upper = float(slab["up_to_kwh"])
        rate = float(slab["rate"])
        if upper <= previous or rate < 0:
            raise HouseholdValidationError("Tariff slabs must be increasing with non-negative rates")
        amount = min(remaining, upper - previous)
        cost += amount * rate
        remaining -= amount
        previous = upper
        if remaining <= 0:
            break
    if remaining > 1e-9:
        raise HouseholdValidationError("Tariff slabs do not cover the calculated energy")
    return cost


def calculate_household(appliances, tariff, fixed_charges=0, other_charges=0):
    if not appliances:
        raise HouseholdValidationError("Add at least one appliance")
    appliance_results = []
    total_kwh = 0.0
    for item in appliances:
        appliance = Appliance(**item)
        total_kwh += appliance.monthly_kwh
        appliance_results.append({
            "name": appliance.name,
            "monthly_kwh": round(appliance.monthly_kwh, 3),
            "monthly_cost": None,
        })
    if isinstance(tariff, dict) and tariff.get("slabs"):
        energy_cost = calculate_slab_cost(total_kwh, tariff["slabs"])
    else:
        rate = float(tariff.get("rate", 0)) if isinstance(tariff, dict) else float(tariff)
        if rate < 0:
            raise HouseholdValidationError("Tariff rate cannot be negative")
        energy_cost = total_kwh * rate
    fixed_charges = float(fixed_charges)
    other_charges = float(other_charges)
    if fixed_charges < 0 or other_charges < 0:
        raise HouseholdValidationError("Charges cannot be negative")
    total_cost = energy_cost + fixed_charges + other_charges
    for result in appliance_results:
        result["contribution_percent"] = round(result["monthly_kwh"] / total_kwh * 100, 2) if total_kwh else 0
    return {
        "appliances": appliance_results,
        "monthly_kwh": round(total_kwh, 3),
        "daily_average_kwh": round(total_kwh / 30, 3),
        "energy_cost": round(energy_cost, 2),
        "fixed_charges": round(fixed_charges, 2),
        "other_charges": round(other_charges, 2),
        "monthly_cost": round(total_cost, 2),
        "annual_kwh": round(total_kwh * 12, 3),
        "annual_cost": round(total_cost * 12, 2),
        "assumptions": "Monthly estimate uses 30 days; actual bills vary by meter rules and tariff periods.",
    }

