import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

df = pd.read_csv("D:/Learn & Grow/Session 5 - Local Agent/workspace/data.csv")

plt.figure(figsize=(10, 6))
plt.plot(df["Month"], df["Sales"], marker='o')
plt.title("Monthly Sales Data")
plt.xlabel("Month")
plt.ylabel("Sales")
plt.grid(True)
plt.savefig("D:/Learn & Grow/Session 5 - Local Agent/workspace/plot.png")
plt.close()
