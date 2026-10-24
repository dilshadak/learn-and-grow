import pandas as pd

df = pd.read_csv("D:/Learn & Grow/Session 5 - Local Agent/workspace/data.csv")

sales_data = df["Sales"]

count = sales_data.count()
mean = sales_data.mean()
minimum = sales_data.min()
maximum = sales_data.max()

first_value = sales_data.iloc[0]
last_value = sales_data.iloc[-1]

if last_value > first_value:
    direction = "rises"
elif last_value < first_value:
    direction = "falls"
else:
    direction = "is mixed (or stable)"

analysis_results = f"Count: {count}\nMean: {mean:.2f}\nMinimum: {minimum}\nMaximum: {maximum}\nSeries direction: {direction}"

with open("D:/Learn & Grow/Session 5 - Local Agent/workspace/analysis_results.txt", "w") as f:
    f.write(analysis_results)
