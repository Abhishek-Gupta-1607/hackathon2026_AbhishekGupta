from sklearn.metrics import accuracy_score, precision_score, f1_score, mean_squared_error
import numpy as np

# --- CLASSIFICATION METRICS ---
# Example: True labels vs. Model predictions for ticket categories
y_true_class = ["Refund", "Shipping", "Refund", "Technical"]
y_pred_class = ["Refund", "Shipping", "Technical", "Technical"]

accuracy = accuracy_score(y_true_class, y_pred_class)

# For multi-class precision and f1, use average='weighted' or 'macro'
precision = precision_score(y_true_class, y_pred_class, average='weighted', zero_division=0)
f1 = f1_score(y_true_class, y_pred_class, average='weighted', zero_division=0)

print(f"Accuracy:  {accuracy:.2f}")
print(f"Precision: {precision:.2f}")
print(f"F1 Score:  {f1:.2f}")

# --- REGRESSION METRICS ---
# Example: True resolution time (hours) vs. Model predicted time
y_true_reg = [2.5, 4.0, 1.2, 8.5]
y_pred_reg = [2.0, 4.5, 1.5, 7.0]

# Calculate Mean Squared Error (MSE), then take the square root for RMSE
rmse = np.sqrt(mean_squared_error(y_true_reg, y_pred_reg))

print(f"RMSE:      {rmse:.2f}")