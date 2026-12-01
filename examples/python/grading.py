"""Example external program: no ProgramSpec, no type hints. mltest infers everything."""


def grade(score):
    if score < 0 or score > 100:
        return "invalid"
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def is_leap(year):
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def electricity_bill(units):
    """Slab tariff: first 100 units at 5, next 100 at 7, the rest at 10, minimum charge 50."""
    if units < 0:
        raise ValueError("negative units")
    if units <= 100:
        bill = units * 5
    elif units <= 200:
        bill = 500 + (units - 100) * 7
    else:
        bill = 1200 + (units - 200) * 10
    return max(bill, 50)


def bmi_category(weight: float, height: float):
    bmi = weight / (height * height)
    if bmi < 18.5:
        return "underweight"
    elif bmi < 25.0:
        return "normal"
    elif bmi < 30.0:
        return "overweight"
    return "obese"
