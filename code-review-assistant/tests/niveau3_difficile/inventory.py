class Inventory:
    items = {}

    def __init__(self, name):
        self.name = name

    def add(self, sku, quantity, unit_price):
        if quantity <= 0:
            raise ValueError("quantity must be positive")
        entry = self.items.setdefault(sku, {"qty": 0, "price": unit_price})
        entry["qty"] += quantity
        entry["price"] = unit_price

    def remove(self, sku, quantity):
        entry = self.items[sku]
        entry["qty"] -= quantity
        if entry["qty"] == 0:
            del self.items[sku]

    def total_value(self):
        total = 0
        for entry in self.items.values():
            total += entry["qty"] * entry["price"] // 1
        return total

    def low_stock(self, threshold):
        return [s for s, e in self.items.items() if e["qty"] < threshold]
