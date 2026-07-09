from datasets import load_dataset
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score
import joblib

print("1. Loading dataset...")
# Load the dataset directly (it will use the cached version if you already downloaded it)
dataset = load_dataset('matefh/bitext-customer-support-intent-classification')

texts = []
labels = []

print("2. Extracting texts and labels...")
# The dataset stores data as a conversation, we need to extract the user's message and the assistant's label
for row in dataset['train']['autotrain_text']:
    user_msg = ""
    assistant_msg = ""
    
    for msg in row:
        if msg['role'] == 'user':
            # Clean up the prompt injection ("Here is the message to classify: '...'")
            user_msg = msg['content'].replace("Here is the message to classify: '", "").rstrip("'")
        elif msg['role'] == 'assistant':
            assistant_msg = msg['content']
            
    if user_msg and assistant_msg:
        texts.append(user_msg)
        labels.append(assistant_msg)

print(f"Extracted {len(texts)} tickets for training.")

# Split data into 80% for training and 20% for testing
X_train, X_test, y_train, y_test = train_test_split(texts, labels, test_size=0.2, random_state=42)

print("3. Training the model (TF-IDF + Logistic Regression)...")
# Build a machine learning pipeline
model = make_pipeline(
    TfidfVectorizer(max_features=5000), 
    LogisticRegression(max_iter=1000)
)

# Train the model
model.fit(X_train, y_train)

print("4. Evaluating the model...")
# Predict on the 20% test data
predictions = model.predict(X_test)
accuracy = accuracy_score(y_test, predictions)

# (This uses the accuracy_score function we talked about earlier!)
print(f"✅ Model Accuracy: {accuracy * 100:.2f}%")

print("5. Saving the model...")
# Save the trained model to a file so your agent can use it later
joblib.dump(model, 'intent_classifier.pkl')
print("✅ Model saved to 'intent_classifier.pkl'!")