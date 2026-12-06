"""Battery Service parsing, independent of a manufacturer or device list."""
def decode_battery(data: bytes) -> int:
    """Battery Level is one unsigned percentage; reserved values are not levels."""
    if len(data) != 1 or data[0] > 100:
        raise ValueError(f"Invalid standard battery level: {data.hex()}")
    return data[0]
