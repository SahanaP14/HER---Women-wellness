"""Print the first 5 lines of glucose.csv"""

import csv

with open("mcDatasets/glucose.csv", "r", encoding="utf-8") as f:
    reader = csv.reader(f)
    for i, row in enumerate(reader):
        if i >= 5:
            break
        print(row)
