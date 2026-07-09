from datasets import load_dataset
import pandas as pd
import os

print("Downloading dataset from Hugging Face...")
# Load the dataset
dataset = load_dataset("matefh/bitext-customer-support-intent-classification")

# Convert the 'train' split of the dataset to a Pandas DataFrame
df = dataset['train'].to_pandas()

# Make sure the data directory exists
os.makedirs("data", exist_ok=True)

# Save the dataset to a JSON file in your data folder
output_path = "data/hf_tickets.json"
df.to_json(output_path, orient="records")

print(f"Success! Downloaded {len(df)} tickets and saved to {output_path}")