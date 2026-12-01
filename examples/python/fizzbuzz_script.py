# Example of a plain script (no functions): reads input() and prints.
# mltest wraps it into a function with one parameter per input() call.
n = int(input("How many numbers? "))
for i in range(1, n + 1):
    if i % 15 == 0:
        print("FizzBuzz")
    elif i % 3 == 0:
        print("Fizz")
    elif i % 5 == 0:
        print("Buzz")
    else:
        print(i)
