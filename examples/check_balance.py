from capdecode import CapDecode

client = CapDecode()
print(f"Balance: ${client.get_balance():.4f}")
