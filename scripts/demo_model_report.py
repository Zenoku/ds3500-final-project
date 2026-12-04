"""Optional standalone demo only. Person 1 supplies the final evaluated model."""
import argparse
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from person3.export import export_model_info

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default="data/raw/AmesHousing.csv")
    parser.add_argument("--output", default="models/model_info.json")
    args = parser.parse_args()
    data = pd.read_csv(args.csv)
    numeric = ["Gr Liv Area", "Bedroom AbvGr", "Full Bath", "Year Built", "Overall Qual", "Garage Cars"]
    X_train, X_test, y_train, y_test = train_test_split(data[numeric + ["Neighborhood"]], data.SalePrice, test_size=0.2, random_state=3500)
    preprocess = ColumnTransformer([
        ("numeric", SimpleImputer(strategy="median"), numeric),
        ("categorical", Pipeline([("impute", SimpleImputer(strategy="most_frequent")),
            ("encode", OneHotEncoder(handle_unknown="ignore"))]), ["Neighborhood"])])
    model = Pipeline([("preprocess", preprocess), ("model", RandomForestRegressor(
        n_estimators=100, min_samples_leaf=2, random_state=3500, n_jobs=-1))])
    model.fit(X_train, y_train)
    report = export_model_info(model, X_test, y_test, args.output,
        model_id="standalone-demo-rf-seed3500", model_name="DEMO ONLY — Random Forest",
        split_description="Fixed random 80/20 split; seed 3500; training rows excluded from evaluation")
    print(report["metrics"])
    print("Standalone demo report only. Replace with the report exported from Person 1's final model before the team demo.")
