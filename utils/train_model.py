import pandas as pd
import pickle
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
import os

DATA_PATH = "../data/complaints_data.csv"
MODEL_PATH = "../model/model.pkl"

def train():
    data = pd.read_csv(DATA_PATH)

    X = data["text"]
    y = data["priority"]

    vectorizer = TfidfVectorizer(stop_words="english")
    X_vec = vectorizer.fit_transform(X)

    model = MultinomialNB()
    model.fit(X_vec, y)

    os.makedirs("../model", exist_ok=True)

    with open(MODEL_PATH, "wb") as f:
        pickle.dump((model, vectorizer), f)

    print("Model trained and saved successfully")

if __name__ == "__main__":
    train()
