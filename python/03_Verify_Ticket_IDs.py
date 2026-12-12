import pandas as pd

df = pd.read_csv("issues.csv")

print("TOTAL ROWS:", len(df))
print("UNIQUE TICKET IDs:", df["id"].nunique())
print("UNIQUE PROJECTS:", df["issue_proj"].nunique())

print("UNIQUE PROJECT + ISSUE NUMBER:",
      df[["issue_proj", "issue_num"]].drop_duplicates().shape[0])

print("\nSAMPLE TICKET RECORDS:")
print(df[df["issue_num"] == 186][
    ["id", "issue_proj", "issue_num", "issue_created"]
].head(10).to_string(index=False))
