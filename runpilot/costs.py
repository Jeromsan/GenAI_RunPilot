"""Optional cost estimates configured from the provider's current tariff."""

import os


def estimate_usd(input_tokens: int | None, output_tokens: int | None) -> float | None:
    if input_tokens is None or output_tokens is None:
        return None
    try:
        input_rate = float(os.environ["RUNPILOT_INPUT_USD_PER_1M"])
        output_rate = float(os.environ["RUNPILOT_OUTPUT_USD_PER_1M"])
    except (KeyError, ValueError):
        return None
    if input_rate < 0 or output_rate < 0:
        return None
    return (input_tokens * input_rate + output_tokens * output_rate) / 1_000_000
