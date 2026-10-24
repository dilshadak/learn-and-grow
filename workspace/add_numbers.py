def add_numbers(a: int | float, b: int | float) -> int | float:
    """Return the sum of two numbers."""
    return a + b


if __name__ == "__main__":
    test_cases = [
        (15, 27),
        (-10.5, 4.2),
        (123456, 789012),
    ]

    print("Running Addition Tests:")
    print("-" * 30)
    for i, (num1, num2) in enumerate(test_cases, 1):
        result = add_numbers(num1, num2)
        print(f"Example {i}: {num1} + {num2} = {round(result, 4) if isinstance(result, float) else result}")
    print("-" * 30)

